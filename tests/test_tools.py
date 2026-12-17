from agent_eval.tools import (
    TOOL_FUNCTIONS,
    TOOL_SCHEMAS,
    get_customer,
    get_order,
    run_tool,
    search_kb,
)

def test_get_order_found():
    order = get_order("A100")
    assert order["status"] == "shipped"


def test_get_order_not_found():
    assert get_order("ZZZ") == {"error": "order_not_found"}


def test_get_order_is_deterministic():
    assert get_order("A100") == get_order("A100")


def test_get_customer_found():
    assert get_customer("ann@example.com")["name"] == "Ann Lee"


def test_get_customer_not_found():
    assert get_customer("nobody@example.com") == {"error": "customer_not_found"}


def test_customer_with_no_orders():
    assert get_customer("cara@example.com")["order_ids"] == []


def test_search_kb_hit():
    result = search_kb("What is your return policy?")
    assert len(result["results"]) == 1


def test_search_kb_multiple_hits():
    result = search_kb("Do you do international shipping?")
    assert len(result["results"]) == 2


def test_search_kb_no_match():
    assert search_kb("asdf") == {"results": []}

def test_run_tool_known_tool():
    result = run_tool("get_order", {"order_id": "A100"})
    assert result["status"] == "shipped"


def test_run_tool_unknown_tool():
    assert run_tool("nope", {}) == {"error": "unknown_tool"}


def test_run_tool_missing_arguments():
    assert run_tool("get_order", {}) == {"error": "bad_arguments"}


def test_run_tool_extra_arguments():
    assert run_tool("get_order", {"order_id": "A100", "colour": "red"}) == {"error": "bad_arguments"}


def test_every_schema_has_a_function():
    # Catches typos between the schema name and the function registry
    for schema in TOOL_SCHEMAS:
        assert schema["name"] in TOOL_FUNCTIONS