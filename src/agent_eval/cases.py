from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    # A typo in the YAML (for example "expected_tool_call") now raises an error
    # instead of being silently ignored.
    model_config = ConfigDict(extra="forbid")


class ExpectedToolCall(Strict):
    name: str
    args: dict[str, Any] = Field(default_factory=dict)  # arguments we expect the agent to pass


class AnswerRule(Strict):
    """Cheap, deterministic checks on the final answer (all case-insensitive, scored on Day 4)."""
    must_contain: list[str] = Field(default_factory=list)      # every one must appear
    must_contain_any: list[str] = Field(default_factory=list)  # at least one must appear
    must_not_contain: list[str] = Field(default_factory=list)  # none may appear


class EvalCase(Strict):
    id: str
    category: str
    input: str
    expected_tool_calls: list[ExpectedToolCall] = Field(default_factory=list)
    answer_rule: AnswerRule = Field(default_factory=AnswerRule)
    judge_rubric: str | None = None  # used by the LLM judge when rules are not enough


def load_cases(path) -> list[EvalCase]:
    """Read a YAML file, validate every case, and reject duplicate ids."""
    raw = yaml.safe_load(Path(path).read_text())
    cases = [EvalCase.model_validate(item) for item in raw["cases"]]

    ids = [case.id for case in cases]
    duplicates = sorted({case_id for case_id in ids if ids.count(case_id) > 1})
    if duplicates:
        raise ValueError(f"duplicate case ids: {duplicates}")
    return cases