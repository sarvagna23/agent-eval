import anthropic

from agent_eval.agent import run_agent
from agent_eval.models import AgentConfig
from agent_eval.trace_io import save_trace

client = anthropic.Anthropic()
trace = run_agent(client, AgentConfig(), "smoke-1", "Where is order A100, and what is your return policy?")

path = save_trace(trace, "traces/smoke")
print(f"saved: {path}")
print(f"steps={len(trace.steps)} tokens={trace.input_tokens}+{trace.output_tokens} cost=${trace.cost_usd:.5f}")