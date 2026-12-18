from agent_eval.cases import EvalCase
from agent_eval.models import JudgeVerdict, RunTrace
from agent_eval.pricing import compute_cost
from agent_eval.scorers import RunScore, score_traces


def replay(
    cases: list[EvalCase],
    traces: list[RunTrace],
    verdicts: dict[str, JudgeVerdict] | None = None,
) -> list[RunScore]:
    """Re-score saved traces with no API calls.

    Cost is recomputed from the saved token counts at today's prices, so a
    price table fix applies to old traces too.
    """
    repriced_traces = []
    for trace in traces:
        cost = compute_cost(trace.config.model, trace.input_tokens, trace.output_tokens)
        repriced_traces.append(trace.model_copy(update={"cost_usd": cost}))

    return score_traces(cases, repriced_traces, verdicts)