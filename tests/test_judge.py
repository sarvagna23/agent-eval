from types import SimpleNamespace as NS

from agent_eval.cases import AnswerRule, EvalCase
from agent_eval.judge import build_judge_prompt, judge_run, judge_traces
from agent_eval.models import JudgeVerdict, rubric_hash
from agent_eval.scorers import score_answer
from agent_eval.trace_io import load_verdicts, save_verdict
from helpers import make_run

RUBRIC = "The answer must say the order was not found."


def make_case(rubric=RUBRIC, rule=None):
    return EvalCase(
        id="c1", category="edge_case", input="Where is Z999?",
        answer_rule=rule or AnswerRule(), judge_rubric=rubric,
    )


def run_for_case(final_answer="Order not found."):
    """A run whose case_id matches make_case()."""
    return make_run(final_answer=final_answer).model_copy(update={"case_id": "c1"})


def make_verdict(trace, passed=True, rubric=RUBRIC):
    return JudgeVerdict(
        run_id=trace.run_id, case_id=trace.case_id, judge_model="m",
        rubric_hash=rubric_hash(rubric), passed=passed, reason="because",
        input_tokens=1, output_tokens=1, cost_usd=0.0,
    )


class FakeJudgeClient:
    """Stands in for the API. Counts calls so tests can check when the judge was used."""

    def __init__(self, passed=True, reason="ok", no_verdict=False):
        self.calls = 0
        self._passed = passed
        self._reason = reason
        self._no_verdict = no_verdict
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.calls += 1
        if self._no_verdict:
            blocks = [NS(type="text", text="hmm")]
        else:
            verdict_input = {"passed": self._passed, "reason": self._reason}
            blocks = [NS(type="tool_use", id="tu", name="submit_verdict", input=verdict_input)]
        usage = NS(input_tokens=100, output_tokens=20)
        return NS(content=blocks, stop_reason="tool_use", usage=usage)


# ----- judge_run -----

def test_judge_run_parses_verdict():
    trace = run_for_case()
    verdict = judge_run(FakeJudgeClient(passed=True, reason="ok"), make_case(), trace)
    assert verdict.passed
    assert verdict.reason == "ok"
    assert verdict.run_id == trace.run_id
    assert verdict.rubric_hash == rubric_hash(RUBRIC)
    assert verdict.cost_usd > 0


def test_judge_run_without_verdict_fails():
    verdict = judge_run(FakeJudgeClient(no_verdict=True), make_case(), run_for_case())
    assert not verdict.passed


def test_prompt_contains_everything_the_judge_needs():
    trace = make_run(tool_calls=[("get_order", {"order_id": "Z999"})], final_answer="Not found.")
    prompt = build_judge_prompt(make_case(), trace)
    assert RUBRIC in prompt
    assert "Where is Z999?" in prompt
    assert "get_order" in prompt
    assert "Not found." in prompt


# ----- judge_traces -----

def test_judge_skips_runs_that_failed_the_rules(tmp_path):
    case = make_case(rule=AnswerRule(must_contain=["not found"]))
    client = FakeJudgeClient()
    judge_traces(client, [case], [run_for_case("It shipped.")], tmp_path)
    assert client.calls == 0


def test_judge_skips_cases_without_rubric(tmp_path):
    client = FakeJudgeClient()
    judge_traces(client, [make_case(rubric=None)], [run_for_case()], tmp_path)
    assert client.calls == 0


def test_judge_saves_verdict_and_reuses_it(tmp_path):
    case = make_case()
    trace = run_for_case()
    client = FakeJudgeClient()

    first = judge_traces(client, [case], [trace], tmp_path)
    assert len(first) == 1
    assert client.calls == 1

    existing = load_verdicts(tmp_path)
    second = judge_traces(client, [case], [trace], tmp_path, existing=existing)
    assert second == []
    assert client.calls == 1  # no new API call


def test_judge_runs_again_when_rubric_changed(tmp_path):
    trace = run_for_case()
    stale = make_verdict(trace, rubric="an older rubric")
    client = FakeJudgeClient()
    judge_traces(client, [make_case()], [trace], tmp_path, existing={trace.run_id: stale})
    assert client.calls == 1


# ----- scoring with verdicts -----

def test_answer_passes_when_judge_passes():
    trace = run_for_case()
    assert score_answer(make_case(), trace, make_verdict(trace, passed=True)).passed


def test_answer_fails_when_judge_fails():
    trace = run_for_case()
    score = score_answer(make_case(), trace, make_verdict(trace, passed=False))
    assert not score.passed
    assert "judge:" in score.detail


def test_answer_fails_when_verdict_missing():
    score = score_answer(make_case(), run_for_case(), None)
    assert not score.passed
    assert "missing" in score.detail


def test_answer_fails_when_verdict_is_stale():
    trace = run_for_case()
    stale = make_verdict(trace, rubric="an older rubric")
    assert not score_answer(make_case(), trace, stale).passed


def test_failed_rules_beat_a_passing_verdict():
    case = make_case(rule=AnswerRule(must_contain=["not found"]))
    trace = run_for_case("It shipped.")
    assert not score_answer(case, trace, make_verdict(trace, passed=True)).passed


# ----- storage -----

def test_verdict_save_and_load(tmp_path):
    trace = run_for_case()
    verdict = make_verdict(trace)
    save_verdict(verdict, tmp_path)
    assert load_verdicts(tmp_path)[trace.run_id] == verdict