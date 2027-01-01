"""One-click setup picks working models from whichever providers are set up."""

import json
from collections import Counter

from orbitdeck.application.lineup import recommended_lineup
from orbitdeck.application.model_recommendation import (
    Health,
    OfferedModel,
    Role,
    recommend,
    without_paid_extras,
)
from orbitdeck.config.loader import settings_from_env
from tests.wire_payload import decode_object

NIM = [
    OfferedModel("nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b"),
    OfferedModel("nvidia_nim/moonshotai/kimi-k3.1-pro"),
    OfferedModel("nvidia_nim/z-ai/glm-5.3-flash"),
    OfferedModel("nvidia_nim/nvidia/nemotron-3.5-lightning-30b-a3b"),
    OfferedModel("nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"),
    OfferedModel("nvidia_nim/nvidia/nemotron-3.5-embed-8b"),
]
OPENROUTER = [
    OfferedModel("open_router/z-ai/glm-5.3:free", 1_048_576, False, True),
    OfferedModel(
        "open_router/prime-intellect/intellect-4:free", 1_048_576, False, True
    ),
    OfferedModel(
        "open_router/nvidia/nemotron-3.5-lightning:free", 1_000_000, False, True
    ),
    OfferedModel("open_router/google/gemma-4-31b-it:free", 262_144, True, True),
]
GEMINI = [
    OfferedModel("gemini/models/gemini-flash-latest", 1_048_576),
    OfferedModel("gemini/models/gemini-3.5-flash", 1_048_576),
    OfferedModel("gemini/models/gemini-flash-lite-latest", 1_048_576),
    OfferedModel("gemini/models/gemini-3.5-flash-preview-tts", 8_192),
]
CLOUDFLARE = [
    OfferedModel("cloudflare/@cf/zai-org/glm-4.7-flash", 131_072),
    OfferedModel("cloudflare/@cf/openai/gpt-oss-120b", 131_072),
]


def _plan(models: list[OfferedModel], health: dict[str, Health] | None = None):
    rec = recommend(models, health)
    return rec, {plan.slot.label: plan for plan in rec.slots}


def _provider(ref: str) -> str:
    return ref.partition("/")[0]


def test_all_four_providers_spread_every_chain() -> None:
    rec, plans = _plan(NIM + OPENROUTER + GEMINI + CLOUDFLARE)
    assert rec.providers == ("cloudflare", "gemini", "nvidia_nim", "open_router")
    opus = plans["Opus"]
    assert opus.model == "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b"
    providers = [_provider(ref) for ref in opus.fallbacks]
    assert {"open_router", "gemini", "nvidia_nim"} <= set(providers)
    assert providers[-1] == "cloudflare"  # Last resort, always last.
    assert rec.values["REASONING_OPUS"] == "low"
    assert rec.values["REASONING_HAIKU"] == "off"
    assert plans["Haiku"].model is not None and "lightning" in plans["Haiku"].model
    assert plans["Vision"].model is not None and "vl" in plans["Vision"].model


def test_only_openrouter_and_gemini() -> None:
    rec, plans = _plan(OPENROUTER + GEMINI)
    assert rec.providers == ("gemini", "open_router")
    for plan in plans.values():
        refs = [plan.model, *plan.fallbacks]
        assert all(_provider(ref) in {"open_router", "gemini"} for ref in refs if ref)
    assert {_provider(ref) for ref in plans["Sonnet"].fallbacks} == {
        "open_router",
        "gemini",
    }


def test_only_gemini_still_fills_every_text_slot() -> None:
    _rec, plans = _plan(GEMINI)
    for label in ("Default", "Opus", "Sonnet", "Haiku", "GPT-6.3 Astra"):
        model = plans[label].model
        assert model is not None and model.startswith("gemini/")


def test_non_chat_models_are_never_picked() -> None:
    rec, _plans = _plan(NIM + GEMINI)
    assert not any("embed" in ref or "tts" in ref for ref in rec.refs())


def test_newest_version_and_one_per_family() -> None:
    _rec, plans = _plan(GEMINI)
    chain = [plans["Opus"].model, *plans["Opus"].fallbacks]
    assert chain[0] == "gemini/models/gemini-flash-latest"
    assert "gemini/models/gemini-3.5-flash" not in chain[:2]


def test_failed_models_are_dropped_and_slow_ones_move_back() -> None:
    health = {
        "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b": Health.BROKEN,
        "nvidia_nim/moonshotai/kimi-k3.1-pro": Health.BUSY,
    }
    rec, plans = _plan(NIM + OPENROUTER + GEMINI, health)
    assert "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b" not in rec.refs()
    assert plans["Opus"].model != "nvidia_nim/moonshotai/kimi-k3.1-pro"
    assert rec.skipped == {
        "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b": "broken",
        "nvidia_nim/moonshotai/kimi-k3.1-pro": "busy",
    }


def test_long_context_slot_only_uses_known_huge_windows() -> None:
    _rec, plans = _plan(NIM + OPENROUTER + GEMINI + CLOUDFLARE)
    luna = plans["GPT-6 Luna"]
    assert luna.model is not None
    assert not any(_provider(ref) == "cloudflare" for ref in luna.fallbacks)
    assert not any(
        ref.startswith("nvidia_nim/") for ref in [luna.model, *luna.fallbacks]
    )


def test_no_providers_means_nothing_to_apply() -> None:
    rec, plans = _plan([])
    assert rec.values == {}
    assert all(plan.model is None for plan in plans.values())


def test_recommended_values_load_as_settings() -> None:
    rec, _plans = _plan(NIM + OPENROUTER + GEMINI + CLOUDFLARE)
    env = {
        key: value if isinstance(value, str | int) else json.dumps(value)
        for key, value in rec.values.items()
    }
    settings = settings_from_env({key: str(value) for key, value in env.items()})
    assert settings.model_opus == "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b"
    assert settings.model_fallbacks_opus
    assert settings.model_fallback_retry_rounds == 3


def test_screenshot_case_quick_models_lead_every_slot_and_chain() -> None:
    models = [
        OfferedModel("nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b"),
        OfferedModel("nvidia_nim/moonshotai/kimi-k3.1-pro"),
        OfferedModel("nvidia_nim/z-ai/glm-5.3-flash"),
        OfferedModel("nvidia_nim/nvidia/nemotron-3.5-lightning-30b-a3b"),
        OfferedModel(
            "open_router/prime-intellect/intellect-4:free", 1_048_576, False, True
        ),
        OfferedModel("open_router/z-ai/glm-5.3:free", 1_048_576, False, True),
        OfferedModel(
            "open_router/nvidia/nemotron-3.5-lightning:free", 1_000_000, False, True
        ),
        OfferedModel("cloudflare/@cf/openai/gpt-oss-120b", 131_072),
    ]
    slow = {
        "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
        "nvidia_nim/moonshotai/kimi-k3.1-pro",
        "nvidia_nim/z-ai/glm-5.3-flash",
        "open_router/z-ai/glm-5.3:free",
    }
    health = dict.fromkeys(slow, Health.BUSY)
    _rec, plans = _plan(models, health)
    for label in (
        "Default",
        "Opus",
        "Fable",
        "Sonnet",
        "GPT-6.3 Astra",
        "GPT-6.2 Astra",
    ):
        plan = plans[label]
        assert plan.model not in slow, label
        chain = list(plan.fallbacks)
        quick_positions = [i for i, ref in enumerate(chain) if ref not in slow]
        slow_positions = [i for i, ref in enumerate(chain) if ref in slow]
        # Every working model comes before every slow one (Cloudflare is the
        # last-resort exception and always sits at the very end).
        non_last = [
            i for i in quick_positions if not chain[i].startswith("cloudflare/")
        ]
        if slow_positions and non_last:
            assert max(non_last) < min(slow_positions), (label, chain)


def test_small_quick_models_never_lead_planning_or_coding_slots() -> None:
    """A tiny model answered "hi" fast, then reasoned for 8 minutes on real work."""
    nano = "nvidia_nim/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"
    lightning = "nvidia_nim/nvidia/nemotron-3.5-lightning-30b-a3b"
    capable = [
        "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
        "nvidia_nim/moonshotai/kimi-k3.1-pro",
        "gemini/models/gemini-3.6-flash",
    ]
    models = [OfferedModel(ref, 1_048_576) for ref in [nano, lightning, *capable]]
    health = dict.fromkeys(capable, Health.BUSY)
    _rec, plans = _plan(models, health)
    for label in ("Default", "Opus", "Fable", "Sonnet", "GPT-6.3 Astra"):
        assert plans[label].model in capable, (label, plans[label].model)
    # Small models still help: they stay in the chains as fallbacks.
    assert nano in plans["GPT-6.3 Astra"].fallbacks + plans["Vision"].fallbacks + (
        plans["Vision"].model,
    )


def test_model_that_did_not_answer_never_leads_while_another_answered() -> None:
    """Seen live: GLM-5.3 led six slots although it refused every request."""
    refused = ["zai/glm-5.3", "gemini/models/gemini-3.6-flash"]
    small = "nvidia_nim/qwen/qwen4-35b-a3b"
    slow = "open_router/nvidia/nemotron-3-ultra-550b-a55b:free"
    models = [OfferedModel(ref, 1_048_576) for ref in [*refused, small, slow]]
    health = dict.fromkeys(refused, Health.REFUSED) | {slow: Health.BUSY}
    _rec, plans = _plan(models, health)
    for label in ("Default", "Opus", "Fable", "Sonnet", "GPT-6.3 Astra"):
        chain = [plans[label].model, *plans[label].fallbacks]
        assert chain[0] == slow, (label, chain)
        assert chain[1] == small, (label, chain)
    # Only the small model answered: it leads instead of a refusing big one.
    _rec, plans = _plan(models[:3], dict.fromkeys(refused, Health.REFUSED))
    assert plans["GPT-6.3 Astra"].model == small


def test_model_that_rejects_claude_code_sized_prompts_is_never_suggested() -> None:
    models = [*GEMINI, OfferedModel("clod/clod/qwen3p5-9b", 262_144, True, True)]
    rec, _plans = _plan(models)
    assert "clod/clod/qwen3p5-9b" not in rec.refs()


# One provider with many strong families, and several with one or two each.
MANY = [
    OfferedModel(f"xkiro/{name}", 1_000_000)
    for name in (
        "z-ai/glm-5.3",
        "qwen/qwen3-coder-plus:free",
        "qwen/qwen4-max",
        "qwen/qwen3-vl-plus:free",
        "moonshotai/kimi-k3",
        "deepseek/deepseek-v4-pro",
        "minimax/minimax-m3",
        "openai/gpt-oss-120b",
        "sensenova/sensenova-6.8-flash-lite",
    )
]
OTHERS = [
    OfferedModel("opencode_zen/glm-5.3-free", free=True),
    OfferedModel("orcarouter/z-ai/glm-5.3"),
    OfferedModel("sealion/z-ai/glm-5.3"),
    OfferedModel("modelscope/deepseek-ai/deepseek-v4-pro"),
    OfferedModel("agnes/agnes-3.0-pro"),
]


def test_a_provider_with_many_models_does_not_crowd_out_the_others() -> None:
    _rec, plans = _plan(MANY + OTHERS)
    for label in ("Default", "Opus", "Sonnet"):
        chain = [plans[label].model or "", *plans[label].fallbacks]
        assert len({_provider(ref) for ref in chain}) == len(chain) == 6, chain


def test_a_slow_provider_comes_before_a_second_model_of_the_same_one() -> None:
    slow = {"sealion/z-ai/glm-5.3": Health.BUSY}
    _rec, plans = _plan([*MANY, OTHERS[2]], slow)
    assert _provider(plans["Default"].model or "") == "xkiro"
    assert plans["Default"].fallbacks[0] == "sealion/z-ai/glm-5.3"
    assert len(plans["Default"].fallbacks) == 4


def test_providers_with_few_requests_are_backups_only() -> None:
    _rec, plans = _plan(MANY + OTHERS)
    leads = {_provider(ref) for ref in plans["Sonnet"].leads}
    assert leads == {"xkiro", "opencode_zen", "orcarouter", "sealion", "agnes"}
    _rec, plans = _plan([OTHERS[3]])
    assert plans["Sonnet"].leads == (OTHERS[3].ref,)


def test_paid_models_are_left_out_where_a_provider_has_others() -> None:
    paid = OfferedModel("xkiro/anthropic/big", free=False)
    only_paid = OfferedModel("deepseek/deepseek-v4-pro", free=False)
    kept = without_paid_extras([*MANY, paid, only_paid])
    assert paid not in kept
    assert only_paid in kept
    assert len(kept) == len(MANY) + 1


def test_names_are_shared_out_over_the_providers() -> None:
    settings = settings_from_env({"MODEL": "xkiro/z-ai/glm-5.3"})
    plan = recommend(MANY + OTHERS)
    values, rows = recommended_lineup(settings, plan)
    targets = decode_object(str(values["LINEUP"]))
    uses = Counter(_provider(str(ref)) for ref in targets.values())
    assert set(uses) == {"xkiro", "opencode_zen", "orcarouter", "sealion", "agnes"}
    newest = ("claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-6")
    assert len({_provider(str(targets[name])) for name in newest}) == 3
    assert [row["label"] for row in rows][:2] == ["Default", "Gemini Hydrogen"]


def test_models_marked_free_lead_over_unmarked_ones_of_that_provider() -> None:
    models = [
        OfferedModel("opencode_zen/glm-5.3", 1_000_000),
        OfferedModel("opencode_zen/qwen3-coder-free", 1_000_000, free=True),
        OTHERS[2],
    ]
    _rec, plans = _plan(models)
    chain = [plans["Sonnet"].model, *plans["Sonnet"].fallbacks]
    assert chain.index("opencode_zen/qwen3-coder-free") < chain.index(
        "opencode_zen/glm-5.3"
    )
    assert "opencode_zen/glm-5.3" not in plans["Sonnet"].leads


OPENROUTER_GLM = OfferedModel("open_router/z-ai/glm-5.3:free", 1_000_000, free=True)


def test_the_provider_that_answers_fastest_leads() -> None:
    seconds = {model.ref: 7.0 for model in OTHERS} | {"sealion/z-ai/glm-5.3": 1.1}
    sonnet = next(
        plan
        for plan in recommend(OTHERS, {}, seconds).slots
        if plan.slot.label == "Sonnet"
    )
    assert sonnet.model == sonnet.leads[0] == "sealion/z-ai/glm-5.3"


def test_openrouter_is_a_backup_even_when_it_is_fastest() -> None:
    models = [OPENROUTER_GLM, *OTHERS]
    seconds = {model.ref: 5.0 for model in OTHERS} | {OPENROUTER_GLM.ref: 0.5}
    for plan in recommend(models, {}, seconds).slots:
        if plan.slot.role in {Role.PLANNER, Role.CODER}:
            assert _provider(plan.model or "") != "open_router"
            assert "open_router" not in {_provider(ref) for ref in plan.leads}
            assert plan.fallbacks[0] == OPENROUTER_GLM.ref
    _rec, plans = _plan([OPENROUTER_GLM])
    assert plans["Default"].model == OPENROUTER_GLM.ref


def test_an_image_model_never_stands_behind_a_coding_name() -> None:
    omni = OfferedModel("xkiro/qwen/qwen3-omni-flash:free", 1_000_000, free=True)
    coder = OfferedModel("xkiro/qwen/qwen3-coder-plus:free", 1_000_000, free=True)
    _rec, plans = _plan([omni, coder])
    for label in ("Default", "Opus", "Fable", "Sonnet", "GPT-6.3 Astra"):
        assert plans[label].leads == (coder.ref,)
        assert plans[label].model == coder.ref
