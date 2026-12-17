from types import SimpleNamespace as NS

import anthropic
import httpx

from agent_eval.agent import run_agent
from agent_eval.models import AgentConfig, RunTrace


def make_response(blocks, stop_reason, input_tokens=10, output_tokens=5):
    usage = NS(input_tokens=input_tokens, output_tokens=output_tokens)
    return NS(content=blocks, stop_reason=stop_reason, usage=usage)


def tool_use_block(order_id="A100"):
    return NS(type="tool_use", id="tu_1", name="get_order", input={"order_id": order_id})


def text_block(text):
    return NS(type="text", text=text)


class FakeClient:
    """Returns pre-made responses in order. Stands in for anthropic.Anthropic()."""

    def __init__(self, responses=None, error=None):
        self._responses = list(responses or [])
        self._error = error
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        if self._error is not None:
            raise self._error
        return self._responses.pop(0)


def test_tool_call_then_answer():
    client = FakeClient([
        make_response([tool_use_block()], "tool_use"),
        make_response([text_block("Your order has shipped.")], "end_turn"),
    ])
    trace = run_agent(client, AgentConfig(), "case-1", "Where is A100?")

    assert len(trace.steps) == 2
    assert trace.steps[0].tool_calls[0].name == "get_order"
    assert trace.steps[0].tool_calls[0].result["status"] == "shipped"
    assert trace.final_answer == "Your order has shipped."
    assert trace.stop_reason == "end_turn"


def test_totals_match_steps():
    client = FakeClient([
        make_response([tool_use_block()], "tool_use", 10, 5),
        make_response([text_block("Done.")], "end_turn", 20, 7),
    ])
    trace = run_agent(client, AgentConfig(), "case-1", "Where is A100?")

    assert trace.input_tokens == 30
    assert trace.output_tokens == 12
    assert trace.cost_usd > 0


def test_max_steps_stops_the_loop():
    client = FakeClient([
        make_response([tool_use_block()], "tool_use"),
        make_response([tool_use_block()], "tool_use"),
    ])
    config = AgentConfig(max_steps=2)
    trace = run_agent(client, config, "case-1", "Where is A100?")

    assert trace.stop_reason == "max_steps"
    assert len(trace.steps) == 2
    assert trace.final_answer == ""


def test_api_error_returns_a_trace():
    request = httpx.Request("POST", "https://api.anthropic.com")
    error = anthropic.APIConnectionError(request=request)
    trace = run_agent(FakeClient(error=error), AgentConfig(), "case-1", "hi")

    assert trace.stop_reason == "error"
    assert trace.error is not None
    assert trace.steps == []


def test_trace_json_round_trip():
    client = FakeClient([
        make_response([tool_use_block()], "tool_use"),
        make_response([text_block("Shipped.")], "end_turn"),
    ])
    trace = run_agent(client, AgentConfig(), "case-1", "Where is A100?")

    raw = trace.model_dump_json()
    loaded = RunTrace.model_validate_json(raw)
    assert loaded == trace
    