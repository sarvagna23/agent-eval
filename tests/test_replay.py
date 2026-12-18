import anthropic

from agent_eval.cases import AnswerRule, EvalCase, ExpectedToolCall
from agent_eval.pricing import PRICE_PER_MILLION, compute_cost
from agent_eval.replay import replay
from agent_eval.scorers import score_traces
from agent_eval.trace_io import load_traces, save_trace
from helpers import make_run


def make_case():
    return EvalCase(
        id="c1", category="lookup", input="hi",
        expected_tool_calls=[ExpectedToolCall(name="get_order", args={"order_id": "A100"})],
        answer_rule=AnswerRule(must_contain=["shipped"]),
    )


def make_saved_runs():
    good = make_run(tool_calls=[("get_order", {"order_id": "A100"})], final_answer="It shipped.")
    bad = make_run(final_answer="No idea.")
    runs = []
    for index, run in enumerate([good, bad]):
        runs.append(run.model_copy(update={"case_id": "c1", "run_id": f"run{index}"}))
    return runs


def test_replay_from_disk_matches_scoring_the_originals(tmp_path):
    originals = make_saved_runs()
    for trace in originals:
        save_trace(trace, tmp_path)

    loaded = load_traces(tmp_path)
    replayed = replay([make_case()], loaded)
    direct = score_traces([make_case()], originals)

    assert [score.passed for score in replayed] == [score.passed for score in direct]


def test_replay_recomputes_cost_from_tokens():
    trace = make_saved_runs()[0]  # stored cost_usd is 0.0001, which is not the real price
    score = replay([make_case()], [trace])[0]
    assert score.cost_usd == compute_cost(trace.config.model, trace.input_tokens, trace.output_tokens)


def test_replay_uses_current_prices(monkeypatch):
    trace = make_saved_runs()[0]
    before = replay([make_case()], [trace])[0].cost_usd

    monkeypatch.setitem(PRICE_PER_MILLION[trace.config.model], "input", 100.0)
    after = replay([make_case()], [trace])[0].cost_usd

    assert after > before


def test_replay_makes_no_api_calls(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("replay must not create an API client")

    monkeypatch.setattr(anthropic, "Anthropic", forbidden)
    replay([make_case()], make_saved_runs())