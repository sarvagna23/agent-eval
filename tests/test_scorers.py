import pytest

from agent_eval.cases import AnswerRule, EvalCase, ExpectedToolCall
from agent_eval.scorers import (
    score_answer,
    score_run,
    score_steps,
    score_tool_calls,
    score_traces,
)
from helpers import make_run


def make_case(calls=(), rule=None):
    expected = [ExpectedToolCall(name=name, args=args) for name, args in calls]
    return EvalCase(
        id="c1", category="lookup", input="hi",
        expected_tool_calls=expected, answer_rule=rule or AnswerRule(),
    )


# ----- tool calls -----

def test_tools_exact_match_passes():
    case = make_case([("get_order", {"order_id": "A100"})])
    trace = make_run(tool_calls=[("get_order", {"order_id": "A100"})])
    assert score_tool_calls(case, trace).passed


def test_tools_missing_call_fails():
    case = make_case([("get_order", {"order_id": "A100"})])
    assert not score_tool_calls(case, make_run()).passed


def test_tools_extra_call_fails():
    case = make_case([("get_order", {"order_id": "A100"})])
    trace = make_run(tool_calls=[
        ("get_order", {"order_id": "A100"}),
        ("search_kb", {"query": "x"}),
    ])
    score = score_tool_calls(case, trace)
    assert not score.passed
    assert "unexpected" in score.detail


def test_tools_wrong_argument_fails():
    case = make_case([("get_order", {"order_id": "A100"})])
    trace = make_run(tool_calls=[("get_order", {"order_id": "A999"})])
    assert not score_tool_calls(case, trace).passed


def test_tools_empty_expected_args_match_any_args():
    case = make_case([("search_kb", {})])
    trace = make_run(tool_calls=[("search_kb", {"query": "returns"})])
    assert score_tool_calls(case, trace).passed


def test_tools_args_ignore_case_and_spaces():
    case = make_case([("get_customer", {"email": "ann@example.com"})])
    trace = make_run(tool_calls=[("get_customer", {"email": " ANN@example.com "})])
    assert score_tool_calls(case, trace).passed


def test_tools_duplicate_expectation_needs_two_calls():
    case = make_case([
        ("get_order", {"order_id": "A100"}),
        ("get_order", {"order_id": "A100"}),
    ])
    trace = make_run(tool_calls=[("get_order", {"order_id": "A100"})])
    assert not score_tool_calls(case, trace).passed


def test_tools_no_tool_case():
    case = make_case([])
    assert score_tool_calls(case, make_run()).passed
    assert not score_tool_calls(case, make_run(tool_calls=[("search_kb", {})])).passed


# ----- answer -----

def test_answer_all_phrases_pass_ignoring_case():
    case = make_case(rule=AnswerRule(must_contain=["shipped", "A100"]))
    assert score_answer(case, make_run(final_answer="Order a100 has SHIPPED.")).passed


def test_answer_missing_phrase_fails():
    case = make_case(rule=AnswerRule(must_contain=["shipped"]))
    assert not score_answer(case, make_run(final_answer="It is processing.")).passed


def test_answer_any_of():
    case = make_case(rule=AnswerRule(must_contain_any=["not found", "no order"]))
    assert score_answer(case, make_run(final_answer="Order not found.")).passed
    assert not score_answer(case, make_run(final_answer="It shipped.")).passed


def test_answer_forbidden_phrase_fails():
    case = make_case(rule=AnswerRule(must_not_contain=["delivered"]))
    assert not score_answer(case, make_run(final_answer="It was delivered.")).passed


def test_answer_truncated_run_fails():
    case = make_case(rule=AnswerRule(must_contain=["shipped"]))
    trace = make_run(final_answer="shipped", stop_reason="max_tokens")
    score = score_answer(case, trace)
    assert not score.passed
    assert "max_tokens" in score.detail

def test_answer_ignores_dash_and_apostrophe_style():
    case = make_case(rule=AnswerRule(
        must_contain=["5-7 business days"],
        must_contain_any=["couldn't find"],
    ))
    answer = "Shipping takes 5\u20137 business days. We couldn\u2019t find it."
    assert score_answer(case, make_run(final_answer=answer)).passed


# ----- steps -----

def test_steps_within_budget():
    case = make_case([("get_order", {"order_id": "A100"})])  # budget = 1 + 2 = 3
    assert score_steps(case, make_run(num_steps=3)).passed


def test_steps_over_budget():
    case = make_case([("get_order", {"order_id": "A100"})])
    assert not score_steps(case, make_run(num_steps=4)).passed


# ----- whole run -----

def test_run_passes_only_if_tools_and_answer_pass():
    case = make_case(
        [("get_order", {"order_id": "A100"})],
        AnswerRule(must_contain=["shipped"]),
    )
    calls = [("get_order", {"order_id": "A100"})]

    good = make_run(tool_calls=calls, final_answer="It shipped.")
    bad_answer = make_run(tool_calls=calls, final_answer="No idea.")
    bad_tools = make_run(final_answer="It shipped.")

    assert score_run(case, good).passed
    assert not score_run(case, bad_answer).passed
    assert not score_run(case, bad_tools).passed


def test_run_score_carries_cost():
    trace = make_run()
    assert score_run(make_case(), trace).cost_usd == trace.cost_usd


def test_score_traces_unknown_case_raises():
    trace = make_run().model_copy(update={"case_id": "ghost"})
    with pytest.raises(KeyError):
        score_traces([make_case()], [trace])