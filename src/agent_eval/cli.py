from pathlib import Path

import anthropic
import typer

from agent_eval.cases import load_cases
from agent_eval.models import AgentConfig, RunTrace
from agent_eval.runner import run_suite
from agent_eval.judge import JUDGE_MODEL, judge_traces
from agent_eval.scorers import score_traces
from agent_eval.trace_io import load_traces, load_verdicts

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

    client = anthropic.Anthropic()
    traces = run_suite(client, AgentConfig(), all_cases, runs, out, on_trace=show_progress)

    total_cost = sum(trace.cost_usd for trace in traces)
    typer.echo(f"\n{len(traces)} runs saved to {out}  total cost=${total_cost:.4f}")

@app.command()
def score(
    traces: Path = typer.Option(..., help="Folder of saved traces, for example traces/baseline"),
    cases: Path = typer.Option(Path("cases/support.yaml"), help="YAML file with test cases"),
):
    """Score saved traces. Makes no API calls."""
    case_list = load_cases(cases)
    scores = score_traces(case_list, load_traces(traces), load_verdicts(traces))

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