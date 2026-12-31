"""Tokens used per day and provider, read from the usage each response reports.

Only totals are kept: no prompts, replies, keys or request ids.
"""

from collections.abc import AsyncIterator
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from orbitdeck.config.free_quotas import FREE_QUOTAS, QUOTAS_CHECKED, TOKENS_PER_REQUEST
from orbitdeck.config.provider_catalog import PROVIDER_CATALOG
from orbitdeck.config.settings import Settings
from orbitdeck.core.anthropic.streaming.decoder import AnthropicSSEDecoder
from orbitdeck.core.json_types import JsonObject
from orbitdeck.core.stream_output import StreamOutput
from orbitdeck.core.trace import close_stream_input

KEEP_DAYS = 92


def _count(*values: object) -> int:
    return sum(
        value
        for value in values
        if isinstance(value, int) and not isinstance(value, bool) and value > 0
    )


@dataclass(slots=True)
class ResponseUsage:
    """The largest token counts one response reported, on any client protocol."""

    input_tokens: int = 0
    output_tokens: int = 0
    _decoder: AnthropicSSEDecoder = field(default_factory=AnthropicSSEDecoder)

    def feed(self, frame: str) -> None:
        # Text frames vastly outnumber usage frames, so skip parsing them.
        if "sage" not in frame:
            return
        with suppress(ValueError, TypeError, KeyError):
            for event in self._decoder.feed(frame):
                self._read(event.data)

    def _read(self, data: object) -> None:
        if not isinstance(data, dict):
            return
        for holder in (data, data.get("message"), data.get("response")):
            if not isinstance(holder, dict):
                continue
            usage = holder.get("usage")
            if isinstance(usage, dict):
                self._keep(
                    _count(
                        usage.get("input_tokens"),
                        usage.get("prompt_tokens"),
                        # Only Messages reports cached input apart from the total.
                        usage.get("cache_read_input_tokens"),
                        usage.get("cache_creation_input_tokens"),
                    ),
                    _count(usage.get("output_tokens"), usage.get("completion_tokens")),
                )
            gemini = holder.get("usageMetadata")
            if isinstance(gemini, dict):
                self._keep(
                    _count(gemini.get("promptTokenCount")),
                    _count(
                        gemini.get("candidatesTokenCount"),
                        gemini.get("thoughtsTokenCount"),
                    ),
                )

    def _keep(self, input_tokens: int, output_tokens: int) -> None:
        # Streams repeat growing totals, so the largest is the final one.
        self.input_tokens = max(self.input_tokens, input_tokens)
        self.output_tokens = max(self.output_tokens, output_tokens)


@dataclass(slots=True)
class _Totals:
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def add(self, other: _Totals) -> None:
        self.requests += other.requests
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens


class UsageLedger:
    """In-memory totals per UTC day and provider; the runtime saves them."""

    def __init__(self) -> None:
        self._days: dict[str, dict[str, _Totals]] = {}
        self.revision = 0

    def record(
        self,
        provider_id: str,
        input_tokens: int,
        output_tokens: int,
        *,
        on: date | None = None,
    ) -> None:
        day = (on or datetime.now(UTC).date()).isoformat()
        providers = self._days.setdefault(day, {})
        providers.setdefault(provider_id, _Totals()).add(
            _Totals(1, input_tokens, output_tokens)
        )
        self.revision += 1

    def dump(self) -> JsonObject:
        oldest = (datetime.now(UTC).date() - timedelta(days=KEEP_DAYS)).isoformat()
        self._days = {day: value for day, value in self._days.items() if day >= oldest}
        return {
            "version": 1,
            "days": {
                day: {
                    provider: [item.requests, item.input_tokens, item.output_tokens]
                    for provider, item in providers.items()
                }
                for day, providers in sorted(self._days.items())
            },
        }

    def load(self, data: object) -> None:
        """Add saved totals; entries that do not look right are skipped."""
        days = data.get("days") if isinstance(data, dict) else None
        if not isinstance(days, dict):
            return
        for day, providers in days.items():
            try:
                date.fromisoformat(day)
            except TypeError, ValueError:
                continue
            if not isinstance(providers, dict):
                continue
            for provider, values in providers.items():
                if (
                    isinstance(provider, str)
                    and isinstance(values, list)
                    and len(values) == 3
                    and all(type(value) is int and value >= 0 for value in values)
                ):
                    self._days.setdefault(day, {}).setdefault(provider, _Totals()).add(
                        _Totals(*values)
                    )

    def _sum(self, since: date) -> dict[str, _Totals]:
        result: dict[str, _Totals] = {}
        for day, providers in self._days.items():
            if day >= since.isoformat():
                for provider, item in providers.items():
                    result.setdefault(provider, _Totals()).add(item)
        return result

    def report(self, settings: Settings, *, today: date | None = None) -> JsonObject:
        """Used tokens this month against the free allowance of the saved keys."""
        today = today or datetime.now(UTC).date()
        month = self._sum(today.replace(day=1))
        quotas = {quota.provider_id: quota for quota in FREE_QUOTAS}
        providers: list[JsonObject] = []
        for provider_id in dict.fromkeys([*quotas, *month]):
            quota = quotas.get(provider_id)
            used = month.get(provider_id, _Totals())
            config = settings.providers.get(provider_id)
            custom = settings.custom_provider(provider_id)
            descriptor = PROVIDER_CATALOG.get(provider_id)
            providers.append(
                {
                    "id": provider_id,
                    "name": custom.display_name
                    if custom
                    else descriptor.display_name
                    if descriptor
                    else provider_id,
                    "ready": custom is not None
                    or (config is not None and bool(config.api_keys)),
                    "used": used.tokens,
                    "input": used.input_tokens,
                    "output": used.output_tokens,
                    "requests": used.requests,
                    "limit": quota.limit if quota else None,
                    "basis": quota.basis if quota else None,
                    "allowance": quota.monthly_tokens if quota else None,
                    "nonstop": quota.nonstop_tokens if quota else None,
                }
            )

        def total(key: str, *, ready: bool) -> int:
            return sum(
                value
                for row in providers
                if (row["ready"] or not ready) and isinstance(value := row[key], int)
            )

        days = [today - timedelta(days=offset) for offset in range(29, -1, -1)]
        return {
            "month": today.strftime("%Y-%m"),
            "used": sum(item.tokens for item in month.values()),
            "requests": sum(item.requests for item in month.values()),
            # Only use that draws on a counted allowance belongs on the meter.
            "used_of_allowance": sum(
                item.tokens
                for provider_id, item in month.items()
                if provider_id in quotas
                and quotas[provider_id].monthly_tokens is not None
            ),
            "allowance": total("allowance", ready=True),
            "allowance_all": total("allowance", ready=False),
            "nonstop": total("nonstop", ready=True),
            "nonstop_all": total("nonstop", ready=False),
            "tokens_per_request": TOKENS_PER_REQUEST,
            "checked_on": QUOTAS_CHECKED,
            "days": [
                {
                    "date": day.isoformat(),
                    "tokens": sum(
                        item.tokens
                        for item in self._days.get(day.isoformat(), {}).values()
                    ),
                }
                for day in days
            ],
            "providers": providers,
        }


# One server process owns one ledger, like the shared candidate health.
USAGE = UsageLedger()


async def record_usage(
    stream: AsyncIterator[StreamOutput],
    provider_id: str,
    input_estimate: int,
    *,
    ledger: UsageLedger = USAGE,
) -> AsyncIterator[StreamOutput]:
    """Pass one candidate's stream through and book the tokens it reports."""
    usage = ResponseUsage()
    answered = False
    error: BaseException | None = None
    try:
        async for output in stream:
            answered = True
            for frame in output.frames:
                usage.feed(frame)
            yield output
    except BaseException as exc:
        error = exc
        raise
    finally:
        # A failed cleanup must not hide why the provider failed.
        await close_stream_input(
            stream,
            owner="model_fallback",
            source="application",
            preserved_error=error,
        )
        if answered:
            ledger.record(
                provider_id, usage.input_tokens or input_estimate, usage.output_tokens
            )
