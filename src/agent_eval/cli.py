from pathlib import Path

import anthropic
import typer

from agent_eval.cases import load_cases
from agent_eval.compare import compare_scores
from agent_eval.judge import JUDGE_MODEL, judge_traces
from agent_eval.models import AgentConfig, RunTrace
from agent_eval.replay import replay
from agent_eval.runner import run_suite
from agent_eval.trace_io import load_traces, load_verdicts
from agent_eval.gate import evaluate_gate, render_markdown
from agent_eval.tools import TOOL_FUNCTIONS

app = typer.Typer(help="Agent evaluation and regression testing harness.")


@app.callback()
def main():
    """Keeps 'run' a named subcommand, so compare and replay can be added later."""


@app.command()
def run(
    out: Path = typer.Option(..., help="Folder to save traces into, for example traces/baseline"),
    cases: Path = typer.Option(Path("cases/support.yaml"), help="YAML file with test cases"),
    runs: int = typer.Option(3, help="Runs per case"),
    only: str | None = typer.Option(None, help="Run only this case id (cheap debugging)"),
    max_tokens: int | None = typer.Option(None, help="Override max_tokens, for building a candidate"),
    system_prompt_file: Path | None = typer.Option(None, help="Use the system prompt in this text file"),
    disable_tool: list[str] | None = typer.Option(None, help="Hide this tool from the agent (repeatable)"),
):
    """Run the agent on every test case and save the traces."""
    all_cases = load_cases(cases)
    if only is not None:
        all_cases = [case for case in all_cases if case.id == only]
        if not all_cases:
            raise typer.BadParameter(f"no case with id {only!r}")

    def show_progress(trace: RunTrace):
        typer.echo(
            f"{trace.case_id:<22} steps={len(trace.steps)} "
            f"stop={trace.stop_reason:<10} cost=${trace.cost_usd:.5f}"
        )

    overrides = {}
    if max_tokens:
        overrides["max_tokens"] = max_tokens
    if system_prompt_file is not None:
        overrides["system_prompt"] = system_prompt_file.read_text().strip()
    if disable_tool:
        unknown = [name for name in disable_tool if name not in TOOL_FUNCTIONS]
        if unknown:
            raise typer.BadParameter(f"unknown tool(s): {unknown}")
        overrides["disabled_tools"] = disable_tool
    config = AgentConfig(**overrides)

    client = anthropic.Anthropic()
    traces = run_suite(client, config, all_cases, runs, out, on_trace=show_progress)

    total_cost = sum(trace.cost_usd for trace in traces)
    typer.echo(f"\n{len(traces)} runs saved to {out}  total cost=${total_cost:.4f}")


@app.command()
def score(
    traces: Path = typer.Option(..., help="Folder of saved traces, for example traces/baseline"),
    cases: Path = typer.Option(Path("cases/support.yaml"), help="YAML file with test cases"),
):
    """Score saved traces. Makes no API calls."""
    case_list = load_cases(cases)
    scores = replay(case_list, load_traces(traces), load_verdicts(traces))

    for case in case_list:
        case_scores = [item for item in scores if item.case_id == case.id]
        if not case_scores:
            continue

        passed = sum(1 for item in case_scores if item.passed)
        avg_steps = sum(item.steps_used for item in case_scores) / len(case_scores)
        avg_cost = sum(item.cost_usd for item in case_scores) / len(case_scores)
        typer.echo(
            f"{case.id:<22} {passed}/{len(case_scores)} passed  "
            f"avg_steps={avg_steps:.1f}  avg_cost=${avg_cost:.5f}"
        )

        # Show why each failed run failed
        for item in case_scores:
            if not item.passed:
                reasons = [s.detail for s in (item.tool_calls, item.answer) if not s.passed]
                typer.echo(f"    FAIL {item.run_id[:8]}: {' | '.join(reasons)}")

    total_passed = sum(1 for item in scores if item.passed)
    typer.echo(f"\noverall: {total_passed}/{len(scores)} runs passed")


@app.command()
def judge(
    traces: Path = typer.Option(..., help="Folder of saved traces, for example traces/baseline"),
    cases: Path = typer.Option(Path("cases/support.yaml"), help="YAML file with test cases"),
    judge_model: str = typer.Option(JUDGE_MODEL, help="Model used as the judge"),
):
    """Run the LLM judge on traces that need it and save the verdicts."""
    case_list = load_cases(cases)

    def show_verdict(verdict):
        label = "PASS" if verdict.passed else "FAIL"
        typer.echo(f"{verdict.case_id:<22} {label}  {verdict.reason}")

    client = anthropic.Anthropic()
    new_verdicts = judge_traces(
        client, case_list, load_traces(traces), traces,
        existing=load_verdicts(traces), judge_model=judge_model, on_verdict=show_verdict,
    )

    judge_cost = sum(verdict.cost_usd for verdict in new_verdicts)
    typer.echo(f"\n{len(new_verdicts)} new verdicts  judge cost=${judge_cost:.5f}")


@app.command()
def compare(
    baseline: Path = typer.Option(..., help="Folder of baseline traces"),
    candidate: Path = typer.Option(..., help="Folder of candidate traces"),
    cases: Path = typer.Option(Path("cases/support.yaml"), help="YAML file with test cases"),
):
    """Compare two trace folders. Makes no API calls."""
    case_list = load_cases(cases)
    baseline_scores = replay(case_list, load_traces(baseline), load_verdicts(baseline))
    candidate_scores = replay(case_list, load_traces(candidate), load_verdicts(candidate))
    result = compare_scores(baseline_scores, candidate_scores)

    total = len(result.cases)
    baseline_passed = sum(1 for case in result.cases if case.baseline_pass)
    candidate_passed = sum(1 for case in result.cases if case.candidate_pass)

    typer.echo(
        f"baseline   {', '.join(result.baseline_versions)}  cases passed {baseline_passed}/{total}  "
        f"avg cost ${result.baseline_avg_cost:.5f}  avg steps {result.baseline_avg_steps:.2f}"
    )
    typer.echo(
        f"candidate  {', '.join(result.candidate_versions)}  cases passed {candidate_passed}/{total}  "
        f"avg cost ${result.candidate_avg_cost:.5f}  avg steps {result.candidate_avg_steps:.2f}"
    )
    typer.echo(
        f"\nregressions={result.regressions}  improvements={result.improvements}  "
        f"McNemar exact p={result.p_value:.4f}"
    )
    typer.echo(f"cost change: {result.cost_change_pct:+.1f}%")

    for case in result.cases:
        if case.status != "same":
            typer.echo(
                f"  {case.status:<9} {case.case_id}  "
                f"({case.baseline_passes}/{case.baseline_runs} -> {case.candidate_passes}/{case.candidate_runs})"
            )

    if result.skipped_cases:
        typer.echo(f"\nwarning: cases in only one folder were skipped: {result.skipped_cases}")
    if len(result.baseline_versions) > 1 or len(result.candidate_versions) > 1:
        typer.echo("\nwarning: a folder contains traces from more than one agent version")

@app.command()
def gate(
    baseline: Path = typer.Option(..., help="Folder of baseline traces, for example baseline"),
    candidate: Path = typer.Option(..., help="Folder of candidate traces"),
    cases: Path = typer.Option(Path("cases/support.yaml"), help="YAML file with test cases"),
    alpha: float = typer.Option(0.05, help="Significance level for the pass-rate drop"),
    max_cost_increase: float = typer.Option(20.0, help="Largest allowed average cost increase, in percent"),
    report: Path | None = typer.Option(None, help="Write the markdown report to this file"),
):
    """Compare candidate to baseline and exit with code 1 if the gate fails. Makes no API calls."""
    case_list = load_cases(cases)
    baseline_scores = replay(case_list, load_traces(baseline), load_verdicts(baseline))
    candidate_scores = replay(case_list, load_traces(candidate), load_verdicts(candidate))
    comparison = compare_scores(baseline_scores, candidate_scores)

    result = evaluate_gate(comparison, alpha=alpha, max_cost_increase_pct=max_cost_increase)

    # Write the report first, so it exists even when the gate fails
    if report is not None:
        report.write_text(render_markdown(comparison, result))

    typer.echo(f"gate: {'PASSED' if result.passed else 'FAILED'}")
    for reason in result.reasons:
        typer.echo(f"  - {reason}")

    if not result.passed:
        raise typer.Exit(code=1)