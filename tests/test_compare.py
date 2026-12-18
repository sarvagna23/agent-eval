import pytest

from agent_eval.compare import compare_scores, majority_pass, mcnemar_exact_p
from agent_eval.scorers import RunScore, Score


def make_score(case_id, passed, cost=0.001, steps=2, version="v1") -> RunScore:
    part = Score(name="x", passed=passed)
    return RunScore(
        run_id=f"{case_id}-{passed}-{cost}-{steps}",
        case_id=case_id, agent_version=version,
        tool_calls=part, answer=part, steps=part,
        steps_used=steps, cost_usd=cost, latency_s=0.1, passed=passed,
    )


def runs(case_id, results, **kwargs):
    """One RunScore per True or False in results."""
    return [make_score(case_id, passed, **kwargs) for passed in results]


# ----- statistics -----

def test_majority_pass():
    assert majority_pass(2, 3)
    assert not majority_pass(1, 3)
    assert not majority_pass(1, 2)  # a tie is not a pass
    assert majority_pass(2, 2)


def test_mcnemar_no_disagreements():
    assert mcnemar_exact_p(0, 0) == 1.0


def test_mcnemar_six_regressions_is_significant():
    assert mcnemar_exact_p(6, 0) == pytest.approx(2 / 64)


def test_mcnemar_five_regressions_is_not():
    assert mcnemar_exact_p(5, 0) == pytest.approx(2 / 32)


def test_mcnemar_is_symmetric():
    assert mcnemar_exact_p(1, 3) == mcnemar_exact_p(3, 1)


def test_mcnemar_even_split_is_one():
    assert mcnemar_exact_p(3, 3) == 1.0


def test_mcnemar_known_value():
    # n=10, P(X <= 2) = 56/1024, doubled
    assert mcnemar_exact_p(2, 8) == pytest.approx(2 * 56 / 1024)


# ----- comparison -----

def test_identical_runs_show_no_change():
    scores = runs("a", [True] * 3) + runs("b", [True] * 3)
    result = compare_scores(scores, scores)
    assert result.regressions == 0
    assert result.improvements == 0
    assert result.p_value == 1.0
    assert result.cost_change_pct == 0.0


def test_regression_detected():
    baseline = runs("a", [True] * 3)
    candidate = runs("a", [False] * 3)
    result = compare_scores(baseline, candidate)
    assert result.regressions == 1
    assert result.cases[0].status == "regressed"


def test_improvement_detected():
    baseline = runs("a", [False] * 3)
    candidate = runs("a", [True] * 3)
    result = compare_scores(baseline, candidate)
    assert result.improvements == 1
    assert result.cases[0].status == "improved"


def test_one_flaky_run_does_not_flip_a_case():
    baseline = runs("a", [True, True, True])
    candidate = runs("a", [True, True, False])
    result = compare_scores(baseline, candidate)
    assert result.regressions == 0


def test_cost_change_percent():
    baseline = runs("a", [True] * 3, cost=0.001)
    candidate = runs("a", [True] * 3, cost=0.0015)
    result = compare_scores(baseline, candidate)
    assert result.cost_change_pct == pytest.approx(50.0)


def test_cases_in_only_one_folder_are_skipped():
    baseline = runs("a", [True] * 3) + runs("b", [True] * 3)
    candidate = runs("a", [True] * 3)
    result = compare_scores(baseline, candidate)
    assert result.skipped_cases == ["b"]
    assert len(result.cases) == 1


def test_versions_are_recorded():
    baseline = runs("a", [True] * 3, version="old")
    candidate = runs("a", [True] * 3, version="new")
    result = compare_scores(baseline, candidate)
    assert result.baseline_versions == ["old"]
    assert result.candidate_versions == ["new"]


def test_many_regressions_are_significant():
    baseline = []
    candidate = []
    for index in range(8):
        baseline += runs(f"case{index}", [True] * 3)
        candidate += runs(f"case{index}", [False] * 3)
    result = compare_scores(baseline, candidate)
    assert result.regressions == 8
    assert result.p_value < 0.05