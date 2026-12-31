"""What each free tier allows in a month, as far as its provider says.

Kept by hand. A tier is counted in tokens only when its provider publishes a token
or request limit. A tier with nothing but a speed limit has no honest monthly
total, so its nonstop ceiling is reported apart and never added to the allowance.
"""

from dataclasses import dataclass

QUOTAS_CHECKED = "2026-12-31"
# A coding request often carries more; this keeps request-based tiers modest.
TOKENS_PER_REQUEST = 4_000
_DAYS = 30


@dataclass(frozen=True, slots=True)
class FreeQuota:
    provider_id: str
    limit: str
    # Published tokens for a whole month.
    tokens: int | None = None
    # Published requests for a whole month, turned into tokens as an estimate.
    requests: int | None = None
    # A speed limit with no stated total.
    requests_per_hour: int | None = None

    @property
    def basis(self) -> str:
        if self.tokens is not None:
            return "published"
        if self.requests is not None:
            return "estimated"
        return "speed_only" if self.requests_per_hour is not None else "unpublished"

    @property
    def monthly_tokens(self) -> int | None:
        if self.tokens is not None:
            return self.tokens
        return None if self.requests is None else self.requests * TOKENS_PER_REQUEST

    @property
    def nonstop_tokens(self) -> int | None:
        """Tokens if every request the speed limit allows were sent all month."""
        if self.requests_per_hour is None:
            return None
        return self.requests_per_hour * 24 * _DAYS * TOKENS_PER_REQUEST


FREE_QUOTAS = (
    FreeQuota("xkiro", "5M tokens a day", tokens=5_000_000 * _DAYS),
    FreeQuota(
        "volcengine",
        "2M tokens a day for each model, counted for one model",
        tokens=2_000_000 * _DAYS,
    ),
    FreeQuota(
        "groq",
        "200K tokens a day for each GPT-OSS model, counted for two",
        tokens=2 * 200_000 * _DAYS,
    ),
    FreeQuota("anyapi", "100K tokens a day", tokens=100_000 * _DAYS),
    FreeQuota("requesty", "200 requests a day", requests=200 * _DAYS),
    FreeQuota("modelscope", "About 125 requests a day", requests=125 * _DAYS),
    FreeQuota("modelscope_intl", "About 125 requests a day", requests=125 * _DAYS),
    FreeQuota(
        "open_router",
        "50 requests a day, or 1,000 after buying $10 of credit once",
        requests=50 * _DAYS,
    ),
    FreeQuota("cohere", "1,000 requests a month", requests=1_000),
    FreeQuota("nvidia_nim", "40 requests a minute", requests_per_hour=40 * 60),
    FreeQuota("agnes", "About 30 requests a minute", requests_per_hour=30 * 60),
    FreeQuota("sealion", "10 requests a minute", requests_per_hour=10 * 60),
    FreeQuota("kilo", "200 requests an hour", requests_per_hour=200),
    FreeQuota("ovhcloud", "2 requests a minute", requests_per_hour=2 * 60),
    FreeQuota("llm7", "100 requests an hour", requests_per_hour=100),
    FreeQuota("gemini", "Set per model; see your limits in Google AI Studio"),
    FreeQuota("cloudflare", "10,000 neurons a day"),
    FreeQuota("zai_api", "GLM Flash models, one request at a time"),
    FreeQuota("zhipu", "GLM Flash models, one request at a time"),
    FreeQuota("radeon", "Daily credits; the token total is not published"),
    FreeQuota("longcat", "A daily quota; the total is shown in its console"),
    FreeQuota("pollinations", "Refills every hour; the total is not published"),
    FreeQuota("ollama_cloud", "Measured in compute time"),
    FreeQuota("typhoon", "Rate limited; the total is not published"),
    FreeQuota("bazaarlink", "The auto:free route; no total published"),
    FreeQuota("unorouter", "About one request a minute for each model"),
    FreeQuota("powertokens", "GLM-4.7-Flash; no total published"),
    FreeQuota("orcarouter", "Free routes; limits are not published"),
)
