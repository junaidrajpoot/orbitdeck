"""The token meter counts reported tokens and only stated free limits."""

import json
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime

import pytest

from orbitdeck.application.usage import ResponseUsage, UsageLedger, record_usage
from orbitdeck.config.free_providers import FREE_PROVIDERS
from orbitdeck.config.free_quotas import FREE_QUOTAS, FreeQuota
from orbitdeck.config.loader import settings_from_env
from orbitdeck.config.provider_catalog import PROVIDER_CATALOG
from orbitdeck.core.json_types import (
    JsonObject,
    json_object,
    json_objects,
    load_json_value,
)
from orbitdeck.core.stream_output import StreamOutput

TODAY = date(2026, 12, 31)


def _frame(data: JsonObject) -> str:
    return f"event: {data.get('type', 'message')}\ndata: {json.dumps(data)}\n\n"


def _tokens(*frames: JsonObject) -> tuple[int, int]:
    usage = ResponseUsage()
    for data in frames:
        usage.feed(_frame(data))
    return usage.input_tokens, usage.output_tokens


def test_growing_totals_are_not_added_up() -> None:
    assert _tokens(
        {
            "type": "message_start",
            "message": {
                "usage": {
                    "input_tokens": 10,
                    "cache_read_input_tokens": 90,
                    "output_tokens": 1,
                }
            },
        },
        {"type": "message_delta", "usage": {"output_tokens": 20}},
        {"type": "message_delta", "usage": {"output_tokens": 50}},
    ) == (100, 50)


def test_other_client_formats_are_read_too() -> None:
    assert _tokens({"usage": {"prompt_tokens": 7, "completion_tokens": 3}}) == (7, 3)
    assert _tokens(
        {
            "type": "response.completed",
            "response": {"usage": {"input_tokens": 5, "output_tokens": 6}},
        }
    ) == (5, 6)
    assert _tokens(
        {
            "usageMetadata": {
                "promptTokenCount": 4,
                "candidatesTokenCount": 2,
                "thoughtsTokenCount": 8,
            }
        }
    ) == (4, 10)


def test_odd_usage_values_are_ignored() -> None:
    assert _tokens({"usage": {"input_tokens": "9", "output_tokens": -5}}) == (0, 0)
    assert _tokens({"usage": None}, {"usage": {"input_tokens": True}}) == (0, 0)


async def _stream(*frames: str, fail: bool = False) -> AsyncIterator[StreamOutput]:
    for frame in frames:
        yield StreamOutput((frame,))
    if fail:
        raise RuntimeError("provider stopped")


def _used(ledger: UsageLedger) -> object:
    today = datetime.now(UTC).date().isoformat()
    return json_object(ledger.dump()["days"]).get(today)


@pytest.mark.asyncio
async def test_a_stream_passes_through_and_is_booked_once() -> None:
    ledger = UsageLedger()
    frame = _frame({"usage": {"prompt_tokens": 7, "completion_tokens": 3}})
    stream = record_usage(_stream("data: hi\n\n", frame), "groq", 99, ledger=ledger)
    assert [output.frames async for output in stream] == [
        ("data: hi\n\n",),
        (frame,),
    ]
    assert _used(ledger) == {"groq": [1, 7, 3]}


@pytest.mark.asyncio
async def test_a_broken_stream_books_the_estimate_and_keeps_its_error() -> None:
    ledger = UsageLedger()
    stream = record_usage(_stream("data: hi\n\n", fail=True), "groq", 99, ledger=ledger)
    with pytest.raises(RuntimeError, match="provider stopped"):
        [output async for output in stream]
    assert _used(ledger) == {"groq": [1, 99, 0]}


@pytest.mark.asyncio
async def test_a_provider_that_never_answered_costs_nothing() -> None:
    ledger = UsageLedger()
    with pytest.raises(RuntimeError):
        [
            output
            async for output in record_usage(
                _stream(fail=True), "groq", 99, ledger=ledger
            )
        ]
    assert _used(ledger) is None


def test_saved_totals_are_restored_and_damaged_ones_skipped() -> None:
    ledger = UsageLedger()
    ledger.record("groq", 5, 6)
    copy = UsageLedger()
    copy.load(load_json_value(json.dumps(ledger.dump())))
    assert copy.dump() == ledger.dump()
    copy.load({"days": {"not a day": {"groq": [1, 1, 1]}, "2026-12-01": {"x": [1]}}})
    copy.load(["wrong"])
    assert copy.dump() == ledger.dump()


def test_meter_uses_this_month_and_only_the_saved_keys() -> None:
    ledger = UsageLedger()
    ledger.record("groq", 1_000, 500, on=TODAY)
    ledger.record("groq", 9_000, 0, on=date(2026, 11, 30))
    ledger.record("nvidia_nim", 200, 0, on=TODAY)
    report = ledger.report(
        settings_from_env({"GROQ_API_KEY": "k", "NVIDIA_NIM_API_KEY": "n"}),
        today=TODAY,
    )
    assert report["used"] == 1_700
    # NVIDIA states no total, so its tokens are not set against the allowance.
    assert report["used_of_allowance"] == 1_500
    assert report["allowance"] == 12_000_000
    assert isinstance(everything := report["allowance_all"], int)
    assert everything > 12_000_000
    assert isinstance(report["nonstop"], int) and report["nonstop"] > 0
    days = list(json_objects(report["days"]))
    assert (len(days), days[-1]["tokens"]) == (30, 1_700)


def test_speed_limits_never_count_as_an_allowance() -> None:
    speed = FreeQuota("x", "1 request an hour", requests_per_hour=1)
    assert speed.monthly_tokens is None
    assert (speed.basis, speed.nonstop_tokens) == ("speed_only", 24 * 30 * 4_000)
    assert FreeQuota("x", "10 requests", requests=10).basis == "estimated"


def test_every_quota_and_free_provider_is_in_the_catalog() -> None:
    quotas = [quota.provider_id for quota in FREE_QUOTAS]
    assert len(quotas) == len(set(quotas))
    assert set(quotas) <= set(PROVIDER_CATALOG)
    for provider in FREE_PROVIDERS:
        assert provider.provider_id in quotas
        assert provider.base_url.startswith("https://")
