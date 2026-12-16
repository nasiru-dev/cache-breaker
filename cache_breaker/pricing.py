"""Token prices used for cost estimates (USD per 1M tokens).

OpenAI (Standard tier):
  Source:  https://developers.openai.com/api/docs/pricing
  Fetched: 2026-12-16

Google Gemini (Gemini Developer API, paid tier = equivalent cost; the Free tier
bills nothing but reports the same token usage):
  Sources: https://ai.google.dev/gemini-api/docs/pricing
           https://ai.google.dev/gemini-api/docs/caching   (implicit caching minimums/discounts)
           https://ai.google.dev/gemini-api/docs/rate-limits
  Fetched: 2026-12-16
  Notes:   Gemini 3.8 Flash has promotional prices through 2026-12-31 that double on
           2027-01-01 (input 0.75 -> 1.50, output 3.75 -> 7.50, cached 0.075 -> 0.15).
           Gemini 4 Carbon and Gemini 4 Neon are not available on the Free tier;
           Gemini 4 Hydrogen is (pricing page lists "Free of charge" for Free tier).
           Thinking tokens are billed as output tokens.
           From 2027-01-12 cache writes on Gemini 4 models cost 1.25x base input.
"""

PRICING_SOURCE_URL = "https://developers.openai.com/api/docs/pricing"
GEMINI_PRICING_SOURCE_URL = "https://ai.google.dev/gemini-api/docs/pricing"
GEMINI_CACHING_SOURCE_URL = "https://ai.google.dev/gemini-api/docs/caching"
GEMINI_RATE_LIMITS_SOURCE_URL = "https://ai.google.dev/gemini-api/docs/rate-limits"
FETCHED_ON = "2026-12-16"

PRICES_PER_1M: dict[str, dict[str, float]] = {
    "gpt-4.1-mini": {"input": 0.40, "cached_input": 0.10, "output": 1.60},
    "gpt-4o-mini": {"input": 0.15, "cached_input": 0.075, "output": 0.60},
    "gemini-4-hydrogen": {"input": 1.50, "cached_input": 0.075, "output": 7.50},
    "gemini-3.8-flash": {"input": 0.75, "cached_input": 0.075, "output": 3.75},
    "gemini-3.5-flash-lite": {"input": 0.30, "cached_input": 0.03, "output": 2.50},
}

# Minimum prompt tokens before implicit caching applies.
IMPLICIT_CACHE_MIN_TOKENS = {
    "gemini-4-hydrogen": 4096,
    "gemini-3.8-flash": 4096,
    "gemini-3.5-flash-lite": 4096,  # "Gemini 3 ... models" floor per the caching docs
}


def price_for(model: str) -> dict[str, float]:
    model = model.removeprefix("mock/").removeprefix("models/")
    # Accept dated snapshots like gpt-4.1-mini-2025-04-14.
    for name in sorted(PRICES_PER_1M, key=len, reverse=True):
        if model == name or model.startswith(name + "-"):
            return PRICES_PER_1M[name]
    raise KeyError(f"No price for model {model!r}; add it to PRICES_PER_1M")


def cost_usd(model: str, input_tokens: int, cached_tokens: int, output_tokens: int) -> float:
    """Providers report cached tokens as a SUBSET of input tokens, so only the
    uncached remainder is billed at the full input price."""
    p = price_for(model)
    uncached = max(input_tokens - cached_tokens, 0)
    return (uncached * p["input"] + cached_tokens * p["cached_input"] + output_tokens * p["output"]) / 1_000_000
