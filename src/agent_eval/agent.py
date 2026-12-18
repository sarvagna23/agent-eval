import json
import time
import uuid

import anthropic

from agent_eval.models import AgentConfig, RunTrace, StepRecord, ToolCallRecord
from agent_eval.pricing import compute_cost
from agent_eval.tools import TOOL_SCHEMAS, run_tool


def run_agent(client, config: AgentConfig, case_id: str, user_input: str) -> RunTrace:
    """Run the tool-calling loop once and return a full trace. Never raises on API errors."""
    messages = [{"role": "user", "content": user_input}]
    steps: list[StepRecord] = []
    final_answer = ""
    stop_reason = "max_steps"  # stays this value if the loop runs out of steps
    error = None
    run_start = time.perf_counter()
    # Hide any disabled tools from the model
    tools = [schema for schema in TOOL_SCHEMAS if schema["name"] not in config.disabled_tools]

    for step_index in range(config.max_steps):
        # --- 1. Call the model, timing only the API call ---
        call_start = time.perf_counter()
        try:
            response = client.messages.create(
                model=config.model,
                max_tokens=config.max_tokens,
                system=config.system_prompt,
                tools=tools,
                messages=messages,
            )
        except anthropic.APIError as exc:
            error = str(exc)
            stop_reason = "error"
            break
        latency = time.perf_counter() - call_start

        # --- 2. Turn the response into plain dicts (JSON safe, no SDK objects) ---
        text_parts = []
        assistant_content = []
        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
                assistant_content.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })
        text = "".join(text_parts)
        messages.append({"role": "assistant", "content": assistant_content})

        # --- 3. Run every tool the model asked for ---
        tool_calls: list[ToolCallRecord] = []
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            result = run_tool(block.name, block.input)
            tool_calls.append(ToolCallRecord(
                tool_use_id=block.id,
                name=block.name,
                args=block.input,
                result=result,
                is_error="error" in result,
            ))
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": json.dumps(result),
            })

        # --- 4. Record the step ---
        steps.append(StepRecord(
            step_index=step_index,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            latency_s=latency,
            stop_reason=response.stop_reason,
            text=text,
            tool_calls=tool_calls,
        ))

        # --- 5. Done, or feed tool results back and loop ---
        if response.stop_reason != "tool_use":
            final_answer = text
            stop_reason = response.stop_reason
            break
        messages.append({"role": "user", "content": tool_results})

    # --- Totals are always computed from the steps, so they can never disagree ---
    total_input = sum(step.input_tokens for step in steps)
    total_output = sum(step.output_tokens for step in steps)

    return RunTrace(
        run_id=uuid.uuid4().hex,
        case_id=case_id,
        agent_version=config.version_id(),
        config=config,
        user_input=user_input,
        messages=messages,
        steps=steps,
        final_answer=final_answer,
        stop_reason=stop_reason,
        error=error,
        input_tokens=total_input,
        output_tokens=total_output,
        cost_usd=compute_cost(config.model, total_input, total_output),
        latency_s=time.perf_counter() - run_start,
    )