import pytest

from agent_eval.cases import EvalCase
from agent_eval.models import AgentConfig
from agent_eval.runner import run_suite
from helpers import make_trace


def make_case(case_id):
    return EvalCase(id=case_id, category="lookup", input="hi")


@pytest.fixture
def fake_agent(monkeypatch):
    """Replace run_agent with a stub so no API calls are made."""
    counter = {"runs": 0}

    def fake_run_agent(client, config, case_id, user_input):
        counter["runs"] += 1
        return make_trace(case_id, f"run{counter['runs']}")

    monkeypatch.setattr("agent_eval.runner.run_agent", fake_run_agent)


def test_runs_every_case_n_times(fake_agent, tmp_path):
    cases = [make_case("a"), make_case("b")]
    traces = run_suite(None, AgentConfig(), cases, 3, tmp_path)

    assert len(traces) == 6
    assert [trace.case_id for trace in traces].count("a") == 3


def test_traces_are_saved_to_disk(fake_agent, tmp_path):
    run_suite(None, AgentConfig(), [make_case("a"), make_case("b")], 3, tmp_path)
    assert len(list(tmp_path.glob("*.json"))) == 6


def test_on_trace_called_for_each_run(fake_agent, tmp_path):
    seen = []
    run_suite(None, AgentConfig(), [make_case("a")], 2, tmp_path, on_trace=seen.append)
    assert len(seen) == 2