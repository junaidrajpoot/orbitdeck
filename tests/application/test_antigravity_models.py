"""The model list Antigravity receives follows the saved mapping."""

import json
from collections import Counter
from typing import cast

from orbitdeck.application.antigravity_models import (
    MENU_LIMIT,
    AntigravityModel,
    antigravity_model_config,
    antigravity_models,
    describe_provider_models,
)
from orbitdeck.application.lineup import recommended_lineup
from orbitdeck.application.model_metadata import ProviderModelInfo
from orbitdeck.application.model_recommendation import OfferedModel, recommend
from orbitdeck.application.ports import ModelCatalogSnapshot
from orbitdeck.application.routing import ModelRouter
from orbitdeck.config.loader import settings_from_env
from orbitdeck.config.settings import Settings
from orbitdeck.core.json_types import json_object
from orbitdeck.core.model_capabilities import ModelInputModality
from tests.wire_payload import decode_object


def _settings(**values: str) -> Settings:
    return settings_from_env(
        {
            "MODEL": "nvidia_nim/moonshotai/kimi-k3.1-pro",
            "LINEUP_SYMBOLS": "false",
            **values,
        }
    )


def _models(settings: Settings, *infos: ProviderModelInfo):
    return antigravity_models(settings, ModelCatalogSnapshot(settings, infos))


def _labels(settings: Settings, *infos: ProviderModelInfo) -> list[str]:
    return [model.display_name for model in _models(settings, *infos)]


def test_menu_order_is_default_then_names_then_provider_models() -> None:
    labels = _labels(_settings(), ProviderModelInfo("open_router/z-ai/glm-5.3:free"))
    assert labels == [
        "Default",
        "Gemini Hydrogen",
        "Gemini Helium",
        "Gemini Carbon",
        "Gemini Neon",
        "Gemini 3.8 Flash",
        "Gemini 3.6 Flash",
        "Gemini 3.5 Flash-Lite",
        "Claude Opus 5.6",
        "Claude Opus 5.5",
        "Claude Sonnet 5.6",
        "Claude Sonnet 5.5",
        "Claude Fable 5.2",
        "Claude Fable 5.1",
        "GPT-6.3 Astra",
        "GPT-6.2 Astra",
        "GPT-6 Astra",
        "Kimi K3.1 Pro (NVIDIA NIM)",
        "GLM 5.3 (OpenRouter)",
    ]


def test_each_company_has_a_symbol_in_antigravity() -> None:
    labels = _labels(_settings(LINEUP_SYMBOLS="true"))
    assert labels[0] == "Default"
    assert "💠 Gemini Hydrogen" in labels
    assert "✴️ Claude Opus 5.6" in labels
    assert "❇️ GPT-6.3 Astra" in labels
    assert labels[-1] == "Kimi K3.1 Pro (NVIDIA NIM)"


def test_models_that_only_make_video_are_not_listed() -> None:
    labels = _labels(
        _settings(),
        ProviderModelInfo("agnes/agnes-video-2.5-flash"),
        ProviderModelInfo("agnes/agnes-3.0-flash"),
    )
    assert "Agnes 3.0 Flash (Agnes AI)" in labels
    assert not any("Video" in label for label in labels)


def test_every_listed_id_routes_to_the_model_it_names() -> None:
    chosen = {
        "claude-opus-5-6": "open_router/a/one",
        "gpt-6-astra": "groq/b/two",
        "gemini-carbon": "off",
    }
    # A model saved for a kind of work must not change what a name runs on.
    settings = _settings(LINEUP=json.dumps(chosen), MODEL_SONNET="groq/hidden")
    router = ModelRouter(settings)
    routed = {
        model.model_id: router.resolve(model.model_id).primary.provider_model_ref
        for model in _models(settings)
    }
    assert routed["od-claude-opus-5-6"] == "open_router/a/one"
    assert routed["od-gpt-6-astra"] == "groq/b/two"
    assert routed["od-claude-sonnet-5-6"] == settings.model
    assert routed["od-default"] == settings.model
    assert "od-gemini-carbon" not in routed
    assert routed["open_router/a/one"] == "open_router/a/one"


def test_an_exact_model_falls_back_to_default_first() -> None:
    settings = _settings(
        LINEUP='{"claude-opus-5-6": "open_router/a/one"}',
        MODEL_FALLBACKS="groq/b/two",
    )
    route = ModelRouter(settings).resolve("od-claude-opus-5-6")
    assert [item.target.provider_model_ref for item in route.fallbacks] == [
        settings.model,
        "groq/b/two",
    ]


def test_gemini_names_run_on_the_real_model_with_a_key() -> None:
    settings = _settings(GEMINI_API_KEY="k")
    genuine = "gemini/models/gemini-helium"
    router = ModelRouter(settings)
    assert router.resolve("od-gemini-helium").primary.provider_model_ref == genuine
    # The same model is not repeated among the provider models.
    assert genuine not in [model.model_id for model in _models(settings)]
    without = ModelRouter(_settings()).resolve("od-gemini-helium")
    assert without.primary.provider_model_ref == settings.model


def test_the_real_model_can_be_shown_beside_each_name() -> None:
    labels = _labels(_settings(LINEUP_SHOW_SERVED="true"))
    assert any(
        label.startswith("Claude Opus 5.6") and "Kimi K3.1 Pro" in label
        for label in labels
    )


def test_limits_follow_the_provider_and_the_chosen_maximum() -> None:
    settings = _settings(
        LINEUP=json.dumps(
            {
                "claude-opus-5-6": "open_router/a/big",
                "claude-opus-5-5": "open_router/a/small",
            }
        ),
        ANTIGRAVITY_CONTEXT_WINDOW="400000",
    )
    by_id = {
        model.model_id: model
        for model in _models(
            settings,
            ProviderModelInfo("open_router/a/big", context_window_tokens=2_000_000),
            ProviderModelInfo(
                "open_router/a/small",
                context_window_tokens=32_000,
                max_output_tokens=64_000,
                supports_thinking=False,
            ),
        )
    }
    default = by_id["od-default"]
    big = by_id["od-claude-opus-5-6"]
    small = by_id["od-claude-opus-5-5"]
    assert (default.context_tokens, default.output_tokens) == (200_000, 65_536)
    assert big.context_tokens == 400_000
    assert (small.context_tokens, small.output_tokens) == (32_000, 16_000)
    assert big.supports_thinking and not small.supports_thinking


def test_images_need_a_vision_model_or_an_image_capable_one() -> None:
    plain = _settings()
    assert not _models(plain)[0].supports_images
    info = ProviderModelInfo(
        plain.model, input_modalities=frozenset({ModelInputModality.IMAGE})
    )
    assert _models(plain, info)[0].supports_images
    assert _models(_settings(MODEL_VISION="gemini/vision"))[0].supports_images


def test_provider_models_can_be_left_out_and_must_be_chat_models() -> None:
    chat = ProviderModelInfo("nvidia_nim/other/model")
    speech = ProviderModelInfo("nvidia_nim/other/whisper-large")
    ids = [model.model_id for model in _models(_settings(), chat, speech)]
    assert "nvidia_nim/other/model" in ids
    assert "nvidia_nim/other/whisper-large" not in ids
    assert len(set(ids)) == len(ids)
    off = _models(_settings(ANTIGRAVITY_ALL_MODELS="false"), chat)
    assert "nvidia_nim/other/model" not in [model.model_id for model in off]


def test_background_tiers_use_visible_names_or_the_default() -> None:
    config = antigravity_model_config(_models(_settings()))
    assert config["defaultModelId"] == "od-default"
    assert config["tiers"] == {
        "pro": ["od-gemini-hydrogen"],
        "flash": ["od-gemini-helium"],
        "flashLite": ["od-gemini-3-5-flash-lite"],
    }
    hidden = json.dumps({"gemini-3-5-flash-lite": "off"})
    config = antigravity_model_config(_models(_settings(LINEUP=hidden)))
    assert json_object(config["tiers"])["flashLite"] == ["od-default"]


def test_automatic_setup_fills_names_and_keeps_hidden_ones() -> None:
    settings = _settings(LINEUP='{"gpt-6-astra": "off"}', GEMINI_API_KEY="k")
    plan = recommend(
        [
            OfferedModel("open_router/z-ai/glm-5.3:free", 1_000_000),
            OfferedModel("nvidia_nim/nvidia/nemotron-3-ultra", 1_000_000),
        ]
    )
    values, rows = recommended_lineup(settings, plan)
    targets = decode_object(str(values["LINEUP"]))
    assert targets["gpt-6-astra"] == "off"
    assert "gemini-helium" not in targets  # Google's own model stays.
    assert str(targets["claude-opus-5-6"]).partition("/")[0] in {
        "open_router",
        "nvidia_nim",
    }
    assert rows[0]["label"] == "Default"
    # Nothing is saved under a setting the pages do not show.
    assert set(values) <= {
        "MODEL",
        "MODEL_FALLBACKS",
        "MODEL_VISION",
        "MODEL_FALLBACKS_VISION",
        "REASONING_VISION",
        "LINEUP",
    }
    assert settings_from_env(
        {
            key: value if isinstance(value, str) else json.dumps(value)
            for key, value in values.items()
        }
    )


def _many(**counts: int) -> list[ProviderModelInfo]:
    return [
        ProviderModelInfo(f"{provider}/vendor/model-{index:03}")
        for provider, count in counts.items()
        for index in range(count)
    ]


def _providers(models: tuple[AntigravityModel, ...]) -> Counter[str]:
    return Counter(
        model.model_id.partition("/")[0] for model in models if "/" in model.model_id
    )


def test_every_provider_gets_a_place_in_antigravitys_short_menu() -> None:
    infos = _many(agnes=5, modelscope=112, orcarouter=183, sealion=1, xkiro=148)
    models = _models(_settings(MODEL="agnes/vendor/model-000"), *infos)
    assert len(models) == MENU_LIMIT == 32
    # 15 places are left after Default and 16 names.
    assert _providers(models) == {
        "agnes": 4,
        "modelscope": 4,
        "orcarouter": 3,
        "sealion": 1,
        "xkiro": 3,
    }


def test_hiding_names_makes_room_for_more_models() -> None:
    infos = _many(agnes=40, xkiro=40)
    hidden = json.dumps({"gpt-6-astra": "off", "claude-opus-5-5": "off"})
    settings = _settings(MODEL="agnes/vendor/model-000", LINEUP=hidden)
    models = _models(settings, *infos)
    assert len(models) == MENU_LIMIT
    assert sum(_providers(models).values()) == 17
    rows = describe_provider_models(settings, ModelCatalogSnapshot(settings, (*infos,)))
    assert len(rows) == 80
    shown = {row["ref"] for row in rows if cast(int, row["turn"]) < 17}
    assert shown == {model.model_id for model in models if "/" in model.model_id}


def test_strong_free_models_go_before_paid_ones_and_repeats() -> None:
    infos = [
        ProviderModelInfo("xkiro/moonshotai/kimi-k3.1-pro", free=False),
        ProviderModelInfo("xkiro/qwen/qwen3-coder", free=True),
        ProviderModelInfo("xkiro/qwen/qwen3-coder:auto", free=True),
        ProviderModelInfo("xkiro/a/unknown", free=True),
    ]
    settings = _settings(MODEL="agnes/agnes-3.0-pro")
    rows = describe_provider_models(settings, ModelCatalogSnapshot(settings, (*infos,)))
    turns = {str(row["ref"]): cast(int, row["turn"]) for row in rows}
    assert sorted(turns, key=turns.__getitem__) == [
        "agnes/agnes-3.0-pro",
        "xkiro/qwen/qwen3-coder",
        "xkiro/a/unknown",
        "xkiro/qwen/qwen3-coder:auto",
        "xkiro/moonshotai/kimi-k3.1-pro",
    ]
