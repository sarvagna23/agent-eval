from pathlib import Path

import pytest
from pydantic import ValidationError

from agent_eval.cases import load_cases
from agent_eval.tools import TOOL_FUNCTIONS

REAL_FILE = Path(__file__).parent.parent / "cases" / "support.yaml"

VALID = """
cases:
  - id: c1
    category: lookup
    input: hi
    expected_tool_calls:
      - name: get_order
        args: {order_id: A100}
    answer_rule:
      must_contain: [shipped]
"""


def write_yaml(tmp_path, text):
    path = tmp_path / "cases.yaml"
    path.write_text(text)
    return path


def test_loads_valid_file(tmp_path):
    cases = load_cases(write_yaml(tmp_path, VALID))
    assert cases[0].id == "c1"
    assert cases[0].expected_tool_calls[0].args == {"order_id": "A100"}


def test_duplicate_ids_rejected(tmp_path):
    text = VALID + VALID.replace("cases:\n", "")
    with pytest.raises(ValueError, match="duplicate"):
        load_cases(write_yaml(tmp_path, text))


def test_unknown_field_rejected(tmp_path):
    text = VALID.replace("expected_tool_calls", "expected_tool_call")
    with pytest.raises(ValidationError):
        load_cases(write_yaml(tmp_path, text))


def test_missing_required_field_rejected(tmp_path):
    text = VALID.replace("    input: hi\n", "")
    with pytest.raises(ValidationError):
        load_cases(write_yaml(tmp_path, text))


def test_real_cases_file_loads():
    cases = load_cases(REAL_FILE)
    assert len(cases) >= 7


def test_real_cases_only_expect_real_tools():
    # Catches a typo like "get_ordr" in the YAML
    for case in load_cases(REAL_FILE):
        for call in case.expected_tool_calls:
            assert call.name in TOOL_FUNCTIONS