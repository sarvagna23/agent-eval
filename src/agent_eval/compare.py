import math

from pydantic import BaseModel

from agent_eval.scorers import RunScore


class CaseComparison(BaseModel):
    case_id: str
    baseline_passes: int
    baseline_runs: int
    candidate_passes: int
    candidate_runs: int
    baseline_pass: bool   # majority of baseline runs passed
    candidate_pass: bool  # majority of candidate runs passed

    @property
    def status(self) -> str:
        if self.baseline_pass and not self.candidate_pass:
            return "regressed"
        if self.candidate_pass and not self.baseline_pass:
            return "improved"
        return "same"


class Comparison(BaseModel):
    baseline_versions: list[str]
    candidate_versions: list[str]
    cases: list[CaseComparison]
    skipped_cases: list[str]   # cases present in only one of the two folders
    regressions: int           # b: pass -> fail
    improvements: int          # c: fail -> pass
    p_value: float
    baseline_pass_rate: float  # share of cases with a majority pass
    candidate_pass_rate: float
    baseline_avg_cost: float   # average cost per run
    candidate_avg_cost: float
    cost_change_pct: float
    baseline_avg_steps: float
    candidate_avg_steps: float


# ---------- Statistics ----------

def majority_pass(passes: int, runs: int) -> bool:
    """Strict majority. A tie (1 of 2) does not count as a pass."""
    return passes * 2 > runs


def mcnemar_exact_p(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value.

    Under "no real difference", each disagreement is a fair coin flip between
    regression and improvement. So we ask how likely a split at least this
    lopsided is among b + c flips.
    """
    disagreements = b + c
    if disagreements == 0:
        return 1.0

    smaller = min(b, c)
    ways = sum(math.comb(disagreements, k) for k in range(smaller + 1))
    one_sided = ways / 2 ** disagreements
    return min(1.0, 2 * one_sided)


# ---------- Comparison ----------

def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def group_by_case(scores: list[RunScore]) -> dict[str, list[RunScore]]:
    grouped: dict[str, list[RunScore]] = {}
    for score in scores:
        grouped.setdefault(score.case_id, []).append(score)
    return grouped


def compare_scores(baseline: list[RunScore], candidate: list[RunScore]) -> Comparison:
    """Compare two sets of scored runs, case by case."""
    baseline_by_case = group_by_case(baseline)
    candidate_by_case = group_by_case(candidate)

    shared_ids = sorted(set(baseline_by_case) & set(candidate_by_case))
    skipped_ids = sorted(set(baseline_by_case) ^ set(candidate_by_case))

    cases = []
    for case_id in shared_ids:
        baseline_runs = baseline_by_case[case_id]
        candidate_runs = candidate_by_case[case_id]
        baseline_passes = sum(1 for run in baseline_runs if run.passed)
        candidate_passes = sum(1 for run in candidate_runs if run.passed)

        cases.append(CaseComparison(
            case_id=case_id,
            baseline_passes=baseline_passes,
            baseline_runs=len(baseline_runs),
            candidate_passes=candidate_passes,
            candidate_runs=len(candidate_runs),
            baseline_pass=majority_pass(baseline_passes, len(baseline_runs)),
            candidate_pass=majority_pass(candidate_passes, len(candidate_runs)),
        ))

    regressions = sum(1 for case in cases if case.status == "regressed")
    improvements = sum(1 for case in cases if case.status == "improved")

    # Cost and steps are averaged over the shared cases only, so both sides are comparable
    baseline_shared = [run for case_id in shared_ids for run in baseline_by_case[case_id]]
    candidate_shared = [run for case_id in shared_ids for run in candidate_by_case[case_id]]
    baseline_avg_cost = mean([run.cost_usd for run in baseline_shared])
    candidate_avg_cost = mean([run.cost_usd for run in candidate_shared])

    if baseline_avg_cost > 0:
        cost_change_pct = (candidate_avg_cost - baseline_avg_cost) / baseline_avg_cost * 100
    else:
        cost_change_pct = 0.0

    case_count = len(cases)
    return Comparison(
        baseline_versions=sorted({run.agent_version for run in baseline}),
        candidate_versions=sorted({run.agent_version for run in candidate}),
        cases=cases,
        skipped_cases=skipped_ids,
        regressions=regressions,
        improvements=improvements,
        p_value=mcnemar_exact_p(regressions, improvements),
        baseline_pass_rate=sum(1 for c in cases if c.baseline_pass) / case_count if case_count else 0.0,
        candidate_pass_rate=sum(1 for c in cases if c.candidate_pass) / case_count if case_count else 0.0,
        baseline_avg_cost=baseline_avg_cost,
        candidate_avg_cost=candidate_avg_cost,
        cost_change_pct=cost_change_pct,
        baseline_avg_steps=mean([run.steps_used for run in baseline_shared]),
        candidate_avg_steps=mean([run.steps_used for run in candidate_shared]),
    )