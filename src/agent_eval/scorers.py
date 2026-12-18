from pydantic import BaseModel

from agent_eval.cases import EvalCase
from agent_eval.models import JudgeVerdict, RunTrace, rubric_hash


class Score(BaseModel):
    name: str
    passed: bool
    detail: str = ""  # why it failed, empty when it passed


class RunScore(BaseModel):
    """Everything we know about how one run did."""
    run_id: str
    case_id: str
    agent_version: str
    tool_calls: Score
    answer: Score
    steps: Score          # informational, does not decide pass or fail
    steps_used: int
    cost_usd: float
    latency_s: float
    passed: bool          # tool calls AND answer both correct


# ---------- Helpers ----------

def normalize(value):
    """Strings are compared ignoring case and surrounding spaces."""
    if isinstance(value, str):
        return value.strip().lower()
    return value


def args_match(expected_args: dict, actual_args: dict) -> bool:
    """Every expected argument must be present and equal. Extra actual arguments are fine."""
    for key, expected_value in expected_args.items():
        if key not in actual_args:
            return False
        if normalize(actual_args[key]) != normalize(expected_value):
            return False
    return True


# ---------- Scorer 1: tool calls ----------

def score_tool_calls(case: EvalCase, trace: RunTrace) -> Score:
    """Every expected call must happen, and no other call may happen."""
    # Flatten all tool calls from all steps into one list
    unused_calls = []
    for step in trace.steps:
        unused_calls.extend(step.tool_calls)

    # Match each expected call to one actual call. A matched call is removed
    # so the same call cannot satisfy two expectations.
    missing = []
    for expected in case.expected_tool_calls:
        matched_index = None
        for index, actual in enumerate(unused_calls):
            if actual.name == expected.name and args_match(expected.args, actual.args):
                matched_index = index
                break

        if matched_index is None:
            missing.append(f"{expected.name}{expected.args}")
        else:
            del unused_calls[matched_index]

    # Whatever is left over was never expected
    unexpected = [f"{call.name}{call.args}" for call in unused_calls]

    problems = []
    if missing:
        problems.append(f"missing calls: {missing}")
    if unexpected:
        problems.append(f"unexpected calls: {unexpected}")

    return Score(name="tool_calls", passed=not problems, detail="; ".join(problems))


# ---------- Scorer 2: final answer (rules only for now) ----------
def normalize_text(text: str) -> str:
    """Lowercase, and treat en/em dashes and curly apostrophes like their plain versions."""
    text = text.lower()
    for dash in ("\u2013", "\u2014"):
        text = text.replace(dash, "-")
    return text.replace("\u2019", "'")

def score_answer_rules(case: EvalCase, trace: RunTrace) -> Score:
    """Check the final answer against the case's rules. Matching ignores case, dash style and apostrophe style."""
    # A run that was cut off or crashed has no trustworthy answer
    if trace.stop_reason != "end_turn":
        return Score(name="answer", passed=False, detail=f"run ended with {trace.stop_reason}")

    answer = normalize_text(trace.final_answer)
    rule = case.answer_rule
    problems = []

    for phrase in rule.must_contain:
        if normalize_text(phrase) not in answer:
            problems.append(f"missing '{phrase}'")

    if rule.must_contain_any:
        found_any = any(normalize_text(phrase) in answer for phrase in rule.must_contain_any)
        if not found_any:
            problems.append(f"none of {rule.must_contain_any} found")

    for phrase in rule.must_not_contain:
        if normalize_text(phrase) in answer:
            problems.append(f"contains forbidden '{phrase}'")

    return Score(name="answer", passed=not problems, detail="; ".join(problems))

def score_answer(case: EvalCase, trace: RunTrace, verdict: JudgeVerdict | None = None) -> Score:
    """Rules first. If they pass and the case has a rubric, the saved judge verdict decides."""
    rules_score = score_answer_rules(case, trace)
    if not rules_score.passed or case.judge_rubric is None:
        return rules_score

    # The verdict must exist and must be for the current rubric text
    verdict_is_usable = verdict is not None and verdict.rubric_hash == rubric_hash(case.judge_rubric)
    if not verdict_is_usable:
        return Score(name="answer", passed=False,
                     detail="judge verdict missing or stale (run: agent-eval judge)")

    if verdict.passed:
        return Score(name="answer", passed=True)
    return Score(name="answer", passed=False, detail=f"judge: {verdict.reason}")


# ---------- Scorer 3: step count ----------

def score_steps(case: EvalCase, trace: RunTrace) -> Score:
    """Budget is one model call per expected tool call, plus 2 spare."""
    budget = len(case.expected_tool_calls) + 2
    used = len(trace.steps)
    return Score(
        name="steps",
        passed=used <= budget,
        detail=f"used {used}, budget {budget}",
    )


# ---------- Put it together ----------

def score_run(case: EvalCase, trace: RunTrace, verdict: JudgeVerdict | None = None) -> RunScore:
    tool_score = score_tool_calls(case, trace)
    answer_score = score_answer(case, trace, verdict)
    step_score = score_steps(case, trace)

    return RunScore(
        run_id=trace.run_id,
        case_id=trace.case_id,
        agent_version=trace.agent_version,
        tool_calls=tool_score,
        answer=answer_score,
        steps=step_score,
        steps_used=len(trace.steps),
        cost_usd=trace.cost_usd,
        latency_s=trace.latency_s,
        passed=tool_score.passed and answer_score.passed,
    )


def score_traces(
    cases: list[EvalCase],
    traces: list[RunTrace],
    verdicts: dict[str, JudgeVerdict] | None = None,
) -> list[RunScore]:
    """Score many traces. No API calls: judge verdicts are read from the saved ones."""
    cases_by_id = {case.id: case for case in cases}
    verdicts = verdicts or {}

    scores = []
    for trace in traces:
        case = cases_by_id.get(trace.case_id)
        if case is None:
            raise KeyError(f"trace {trace.run_id} has unknown case id {trace.case_id!r}")
        scores.append(score_run(case, trace, verdicts.get(trace.run_id)))
    return scores