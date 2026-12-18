from agent_eval.compare import CaseComparison, Comparison
from agent_eval.gate import REPORT_MARKER, evaluate_gate, format_p, render_markdown


def make_comparison(regressions=0, improvements=0, p_value=1.0, cost_change_pct=0.0, case_count=10):
    cases = []
    for index in range(case_count):
        cases.append(CaseComparison(
            case_id=f"c{index}",
            baseline_passes=3, baseline_runs=3, candidate_passes=3, candidate_runs=3,
            baseline_pass=True, candidate_pass=True,
        ))
    return Comparison(
        baseline_versions=["base"], candidate_versions=["cand"],
        cases=cases, skipped_cases=[],
        regressions=regressions, improvements=improvements, p_value=p_value,
        baseline_pass_rate=1.0, candidate_pass_rate=1.0,
        baseline_avg_cost=0.001, candidate_avg_cost=0.001, cost_change_pct=cost_change_pct,
        baseline_avg_steps=2.0, candidate_avg_steps=2.0,
    )


def test_clean_comparison_passes():
    assert evaluate_gate(make_comparison()).passed


def test_significant_drop_fails():
    result = evaluate_gate(make_comparison(regressions=8, p_value=0.0078))
    assert not result.passed
    assert "Pass rate" in result.reasons[0]


def test_drop_that_is_not_significant_passes():
    assert evaluate_gate(make_comparison(regressions=3, p_value=0.25)).passed


def test_significant_improvement_passes():
    assert evaluate_gate(make_comparison(improvements=8, p_value=0.0078)).passed


def test_cost_increase_over_limit_fails():
    result = evaluate_gate(make_comparison(cost_change_pct=35.0))
    assert not result.passed
    assert "cost" in result.reasons[0].lower()


def test_cost_increase_within_limit_passes():
    assert evaluate_gate(make_comparison(cost_change_pct=10.0)).passed


def test_cost_decrease_passes():
    assert evaluate_gate(make_comparison(cost_change_pct=-60.0)).passed


def test_both_problems_give_two_reasons():
    comparison = make_comparison(regressions=8, p_value=0.0078, cost_change_pct=35.0)
    assert len(evaluate_gate(comparison).reasons) == 2


def test_no_cases_fails_closed():
    assert not evaluate_gate(make_comparison(case_count=0)).passed


def test_custom_thresholds():
    comparison = make_comparison(regressions=5, p_value=0.03, cost_change_pct=35.0)
    assert evaluate_gate(comparison, alpha=0.01, max_cost_increase_pct=50.0).passed


def test_markdown_has_marker_and_status():
    comparison = make_comparison()
    markdown = render_markdown(comparison, evaluate_gate(comparison))
    assert markdown.startswith(REPORT_MARKER)
    assert "PASSED" in markdown


def test_markdown_lists_regressed_cases():
    comparison = make_comparison(regressions=1)
    comparison.cases[0] = comparison.cases[0].model_copy(
        update={"candidate_passes": 0, "candidate_pass": False}
    )
    markdown = render_markdown(comparison, evaluate_gate(comparison))
    assert "`c0`" in markdown
    assert "Regressed cases" in markdown


def test_format_p_small_values():
    assert format_p(0.00001) == "<0.0001"
    assert format_p(0.0312) == "0.0312"