from pydantic import BaseModel

from agent_eval.compare import Comparison

# Lets the GitHub Action find and update its own comment instead of posting a new one
REPORT_MARKER = "<!-- agent-eval-report -->"


class GateResult(BaseModel):
    passed: bool
    reasons: list[str]  # why the gate failed, empty when it passed


def evaluate_gate(
    comparison: Comparison,
    alpha: float = 0.05,
    max_cost_increase_pct: float = 20.0,
) -> GateResult:
    """Decide pass or fail. Fails closed: no comparable cases means fail."""
    reasons = []

    if not comparison.cases:
        reasons.append("No cases were shared between baseline and candidate, so nothing was compared.")

    # A drop only counts if regressions outnumber improvements AND it is statistically significant
    more_regressions = comparison.regressions > comparison.improvements
    is_significant = comparison.p_value < alpha
    if more_regressions and is_significant:
        reasons.append(
            f"Pass rate dropped significantly: {comparison.regressions} regressions vs "
            f"{comparison.improvements} improvements (p={format_p(comparison.p_value)}, limit {alpha})."
        )

    # Only an increase can fail. A cheaper agent that answers nothing is caught by the check above.
    if comparison.cost_change_pct > max_cost_increase_pct:
        reasons.append(
            f"Average cost per run rose {comparison.cost_change_pct:+.1f}% (limit +{max_cost_increase_pct:.0f}%)."
        )

    return GateResult(passed=not reasons, reasons=reasons)


def format_p(p_value: float) -> str:
    if p_value < 0.0001:
        return "<0.0001"
    return f"{p_value:.4f}"


def render_markdown(comparison: Comparison, gate: GateResult, max_listed: int = 15) -> str:
    """The text of the PR comment."""
    total = len(comparison.cases)
    baseline_passed = sum(1 for case in comparison.cases if case.baseline_pass)
    candidate_passed = sum(1 for case in comparison.cases if case.candidate_pass)
    baseline_rate = comparison.baseline_pass_rate * 100
    candidate_rate = comparison.candidate_pass_rate * 100
    steps_change = comparison.candidate_avg_steps - comparison.baseline_avg_steps
    status = "PASSED" if gate.passed else "FAILED"

    lines = [REPORT_MARKER, f"## Agent eval: {status}", ""]

    for reason in gate.reasons:
        lines.append(f"- **{reason}**")
    if gate.reasons:
        lines.append("")

    lines += [
        "| Metric | Baseline | Candidate | Change |",
        "|---|---|---|---|",
        f"| Agent version | `{', '.join(comparison.baseline_versions)}` | `{', '.join(comparison.candidate_versions)}` | |",
        f"| Cases passed (majority of runs) | {baseline_passed}/{total} | {candidate_passed}/{total} | {candidate_passed - baseline_passed:+d} |",
        f"| Pass rate | {baseline_rate:.1f}% | {candidate_rate:.1f}% | {candidate_rate - baseline_rate:+.1f} pts |",
        f"| Avg cost per run (USD) | {comparison.baseline_avg_cost:.5f} | {comparison.candidate_avg_cost:.5f} | {comparison.cost_change_pct:+.1f}% |",
        f"| Avg steps per run | {comparison.baseline_avg_steps:.2f} | {comparison.candidate_avg_steps:.2f} | {steps_change:+.2f} |",
        f"| Regressions / improvements | | | {comparison.regressions} / {comparison.improvements} |",
        f"| McNemar exact p | | | {format_p(comparison.p_value)} |",
    ]

    regressed = [case for case in comparison.cases if case.status == "regressed"]
    improved = [case for case in comparison.cases if case.status == "improved"]

    if regressed:
        lines += ["", f"**Regressed cases ({len(regressed)})**", "",
                  "| Case | Baseline passes | Candidate passes |", "|---|---|---|"]
        for case in regressed[:max_listed]:
            lines.append(
                f"| `{case.case_id}` | {case.baseline_passes}/{case.baseline_runs} | "
                f"{case.candidate_passes}/{case.candidate_runs} |"
            )
        if len(regressed) > max_listed:
            lines.append(f"\nand {len(regressed) - max_listed} more")

    if improved:
        names = ", ".join(f"`{case.case_id}`" for case in improved[:max_listed])
        lines += ["", f"**Improved cases ({len(improved)}):** {names}"]

    if comparison.skipped_cases:
        lines += ["", f"Skipped (only in one folder): {', '.join(comparison.skipped_cases)}"]

    return "\n".join(lines) + "\n"