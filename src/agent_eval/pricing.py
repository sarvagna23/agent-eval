# Price in USD per 1 million tokens. PLACEHOLDER numbers: check the current
# Haiku price on Anthropic's pricing page and edit these two values.
PRICE_PER_MILLION = {
    "claude-haiku-5-5": {"input": 1.00, "output": 5.00},
}


def compute_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Cost of one call in USD. Kept separate so replay can recompute it later."""
    prices = PRICE_PER_MILLION[model]
    input_cost = input_tokens / 1_000_000 * prices["input"]
    output_cost = output_tokens / 1_000_000 * prices["output"]
    return input_cost + output_cost