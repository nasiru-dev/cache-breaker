"""OpenAI token prices used for cost estimates (USD per 1M tokens, Standard tier).

Source:  https://developers.openai.com/api/docs/pricing  (Standard tier text-token table;
         platform.openai.com/docs/pricing serves the same table)
Fetched: 2026-12-16
Note:    both models are listed as "deprecated" on that page but are still priced at
         the time of fetch. Re-check before publishing and update FETCHED_ON.
"""

PRICING_SOURCE_URL = "https://developers.openai.com/api/docs/pricing"
FETCHED_ON = "2026-12-16"

PRICES_PER_1M: dict[str, dict[str, float]] = {
    "gpt-4.1-mini": {"input": 0.40, "cached_input": 0.10, "output": 1.60},
    "gpt-4o-mini": {"input": 0.15, "cached_input": 0.075, "output": 0.60},
}


def price_for(model: str) -> dict[str, float]:
    # Accept dated snapshots like gpt-4.1-mini-2025-04-14.
    for name in sorted(PRICES_PER_1M, key=len, reverse=True):
        if model == name or model.startswith(name + "-"):
            return PRICES_PER_1M[name]
    raise KeyError(f"No price for model {model!r}; add it to PRICES_PER_1M")


def cost_usd(model: str, input_tokens: int, cached_tokens: int, output_tokens: int) -> float:
    """OpenAI reports cached tokens as a SUBSET of input tokens, so only the
    uncached remainder is billed at the full input price."""
    p = price_for(model)
    uncached = max(input_tokens - cached_tokens, 0)
    return (uncached * p["input"] + cached_tokens * p["cached_input"] + output_tokens * p["output"]) / 1_000_000
