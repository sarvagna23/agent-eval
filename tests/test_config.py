from types import SimpleNamespace as NS

from agent_eval.agent import run_agent
from agent_eval.models import AgentConfig


class RecordingClient:
    """Remembers the arguments of the last API call."""

    def __init__(self):
        self.kwargs = None
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.kwargs = kwargs
        usage = NS(input_tokens=1, output_tokens=1)
        return NS(content=[NS(type="text", text="hi")], stop_reason="end_turn", usage=usage)



def test_disabling_a_tool_changes_the_version_id():
    assert AgentConfig(disabled_tools=["get_customer"]).version_id() != AgentConfig().version_id()


def test_agent_hides_disabled_tools():
    client = RecordingClient()
    run_agent(client, AgentConfig(disabled_tools=["get_customer"]), "c1", "hi")
    names = [tool["name"] for tool in client.kwargs["tools"]]
    assert "get_customer" not in names
    assert "get_order" in names


def test_agent_sends_all_tools_by_default():
    client = RecordingClient()
    run_agent(client, AgentConfig(), "c1", "hi")
    names = [tool["name"] for tool in client.kwargs["tools"]]
    assert sorted(names) == ["get_customer", "get_order", "search_kb"]