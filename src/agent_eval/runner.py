from collections.abc import Callable

from agent_eval.agent import run_agent
from agent_eval.cases import EvalCase
from agent_eval.models import AgentConfig, RunTrace
from agent_eval.trace_io import save_trace


def run_suite(
    client,
    config: AgentConfig,
    cases: list[EvalCase],
    runs_per_case: int,
    out_dir,
    on_trace: Callable[[RunTrace], None] | None = None,
) -> list[RunTrace]:
    """Run every case runs_per_case times and save one trace file per run."""
    traces: list[RunTrace] = []

    for case in cases:
        for _ in range(runs_per_case):
            trace = run_agent(client, config, case.id, case.input)

            # Save immediately: if the suite crashes halfway, finished runs are kept.
            save_trace(trace, out_dir)
            traces.append(trace)

            if on_trace is not None:
                on_trace(trace)

    return traces