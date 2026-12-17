import hashlib
from typing import Any

from pydantic import BaseModel, Field

DEFAULT_SYSTEM_PROMPT = (
    "You are a customer support agent. Use the tools to look up orders, "
    "customers and help center articles. Answer briefly and only from tool results."
)


class AgentConfig(BaseModel):
    """Everything that defines one version of the agent."""
    model: str = "claude-haiku-5-5"
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    max_tokens: int = 1024
    max_steps: int = 6  # hard cap on model calls so a run can never loop forever

    def version_id(self) -> str:
        # Same config always gives the same id. Comparison (Day 6) uses this
        # to label baseline vs candidate.
        raw = self.model_dump_json()
        return hashlib.sha256(raw.encode()).hexdigest()[:12]


class ToolCallRecord(BaseModel):
    """One tool call made by the model, plus what the tool returned."""
    tool_use_id: str
    name: str
    args: dict[str, Any]
    result: dict[str, Any]
    is_error: bool = False


class StepRecord(BaseModel):
    """One call to the model."""
    step_index: int
    input_tokens: int
    output_tokens: int
    latency_s: float
    stop_reason: str | None
    text: str
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)


class RunTrace(BaseModel):
    """One full run of the agent on one input. This is what we save to disk."""
    run_id: str
    case_id: str
    agent_version: str
    config: AgentConfig
    user_input: str
    messages: list[dict[str, Any]]
    steps: list[StepRecord]
    final_answer: str
    stop_reason: str  # end_turn, max_tokens, max_steps or error
    error: str | None = None
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_s: float

class JudgeVerdict(BaseModel):
    """The saved result of asking the LLM judge about one run."""
    run_id: str
    case_id: str
    judge_model: str
    rubric_hash: str  # which rubric text this verdict was made for
    passed: bool
    reason: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


def rubric_hash(rubric: str) -> str:
    return hashlib.sha256(rubric.encode()).hexdigest()[:12]