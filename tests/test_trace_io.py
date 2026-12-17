from agent_eval.models import AgentConfig, RunTrace
from agent_eval.trace_io import load_trace, load_traces, save_trace


def make_trace(case_id="case-1", run_id="run1") -> RunTrace:
    config = AgentConfig()
    return RunTrace(
        run_id=run_id,
        case_id=case_id,
        agent_version=config.version_id(),
        config=config,
        user_input="hello",
        messages=[{"role": "user", "content": "hello"}],
        steps=[],
        final_answer="hi",
        stop_reason="end_turn",
        input_tokens=10,
        output_tokens=5,
        cost_usd=0.0001,
        latency_s=0.5,
    )


def test_save_then_load_round_trip(tmp_path):
    trace = make_trace()
    path = save_trace(trace, tmp_path)
    assert load_trace(path) == trace


def test_filename_has_case_and_run_id(tmp_path):
    path = save_trace(make_trace("refund-01", "abc123"), tmp_path)
    assert path.name == "refund-01__abc123.json"


def test_save_creates_missing_folder(tmp_path):
    nested = tmp_path / "traces" / "baseline"
    path = save_trace(make_trace(), nested)
    assert path.exists()


def test_load_traces_returns_all_in_order(tmp_path):
    save_trace(make_trace("b-case", "r1"), tmp_path)
    save_trace(make_trace("a-case", "r2"), tmp_path)
    traces = load_traces(tmp_path)
    assert [trace.case_id for trace in traces] == ["a-case", "b-case"]