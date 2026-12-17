from agent_eval.models import AgentConfig, RunTrace, StepRecord, ToolCallRecord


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


def make_run(tool_calls=(), final_answer="ok", stop_reason="end_turn", num_steps=1) -> RunTrace:
    """A trace with exactly the tool calls, answer and step count you ask for.
    tool_calls is a list of (name, args) pairs."""
    records = []
    for index, (name, args) in enumerate(tool_calls):
        records.append(ToolCallRecord(tool_use_id=f"t{index}", name=name, args=args, result={}))

    steps = []
    for index in range(num_steps):
        steps.append(StepRecord(
            step_index=index, input_tokens=10, output_tokens=5,
            latency_s=0.1, stop_reason="end_turn", text="",
        ))
    steps[0].tool_calls = records  # put all calls in the first step

    return make_trace().model_copy(update={
        "steps": steps,
        "final_answer": final_answer,
        "stop_reason": stop_reason,
    })