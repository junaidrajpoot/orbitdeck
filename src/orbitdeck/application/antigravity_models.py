"""The model list OrbitDeck gives Antigravity, built from the saved lineup.

Default comes first, then every visible name, then the saved providers' models.
Entry ids stay the same when the model behind a name changes, so the choice made
in Antigravity keeps working.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from orbitdeck.config.lineup import Maker
from orbitdeck.config.model_refs import split_provider_model_ref
from orbitdeck.core.json_types import JsonObject
from orbitdeck.core.model_capabilities import ModelInputModality

from .lineup import DEFAULT_MODEL_ID, LineupChoice, lineup_choices
from .model_catalog import (
    CatalogModel,
    ModelCatalog,
    context_window_for_client,
    read_model_catalog,
)
from .model_recommendation import OfferedModel, Role, is_chat_model, ranked_for
from .slot_identity import model_name, provider_name

if TYPE_CHECKING:
    from orbitdeck.config.settings import Settings

    from .ports import ModelCatalogPort

# Antigravity caps the output of models it does not know unless told otherwise.
_DEFAULT_OUTPUT_TOKENS = 65_536
# Antigravity shows the first 32 added models and silently drops the others.
MENU_LIMIT = 32
# Antigravity uses these tiers for background work such as titles and subagents.
_TIER_ENGINES = {"pro": "opus", "flash": "sonnet", "flashLite": "haiku"}
# Antigravity has no icon setting for added models, so the name carries a symbol.
MAKER_SYMBOLS: dict[Maker, str] = {
    "google": "\N{DIAMOND SHAPE WITH A DOT INSIDE}",
    "anthropic": "\N{EIGHT POINTED BLACK STAR}\N{VARIATION SELECTOR-16}",
    "openai": "\N{SPARKLE}\N{VARIATION SELECTOR-16}",
}
# The same makers' logos in OrbitDeck's own font, where that font is installed.
MAKER_LOGOS: dict[Maker, str] = {
    "google": "\U0001cc21",
    "anthropic": "\U0001cc22",
    "openai": "\U0001cc23",
}


@dataclass(frozen=True, slots=True)
class AntigravityModel:
    model_id: str
    display_name: str
    context_tokens: int
    output_tokens: int
    supports_images: bool
    supports_thinking: bool
    engine: str = ""

    def as_dict(self) -> JsonObject:
        return {
            "modelId": self.model_id,
            "displayName": self.display_name,
            "maxTokens": self.context_tokens,
            "maxOutputTokens": self.output_tokens,
            "supportsImages": self.supports_images,
            "supportsThinking": self.supports_thinking,
        }


def served_ref(settings: Settings, choice: LineupChoice) -> str:
    """The provider model that answers first for one lineup name."""
    return choice.model_ref or settings.model


def antigravity_models(
    settings: Settings, runtime: ModelCatalogPort, *, logos: bool = False
) -> tuple[AntigravityModel, ...]:
    """Return each visible lineup name and, if asked, every provider model."""
    marks = MAKER_LOGOS if logos else MAKER_SYMBOLS
    catalog = read_model_catalog(runtime, settings)
    by_ref = {model.provider_model_ref: model for model in catalog.models}

    def entry(
        model_id: str, label: str, model: CatalogModel, engine: str = ""
    ) -> AntigravityModel:
        context = min(
            context_window_for_client(model), settings.antigravity_context_window
        )
        modalities = model.input_modalities or frozenset()
        return AntigravityModel(
            model_id=model_id,
            display_name=label,
            context_tokens=context,
            # Leave at least half of the window for the conversation itself.
            output_tokens=min(
                model.max_output_tokens or _DEFAULT_OUTPUT_TOKENS, context // 2
            ),
            # Images go to the Vision model whenever one is set.
            supports_images=settings.model_vision is not None
            or ModelInputModality.IMAGE in modalities,
            supports_thinking=model.supports_reasoning is not False,
            engine=engine,
        )

    models = [entry(DEFAULT_MODEL_ID, "Default", by_ref[settings.model])]
    for choice in lineup_choices(settings):
        if not choice.visible:
            continue
        ref = served_ref(settings, choice)
        label = choice.name.label
        if settings.lineup_show_served:
            label = f"{label} ({model_name(ref)})"
        if settings.lineup_symbols:
            label = f"{marks[choice.name.maker]} {label}"
        models.append(
            entry(choice.name.public_id, label, by_ref[ref], choice.engine.key)
        )
    offered = listed_provider_models(settings, catalog)
    turns = fair_turns(offered)
    room = MENU_LIMIT - len(models)
    models.extend(
        entry(model.wire_slug, provider_model_label(settings, model), model)
        for model in offered
        if turns[model.provider_model_ref] < room
    )
    return tuple(models)


def fair_turns(models: Sequence[CatalogModel]) -> dict[str, int]:
    """Number the models so every provider gets a place before any gets two.

    Each provider puts its strongest free models forward first. Another variant
    of a model it already listed, such as ``:auto``, waits until the end.
    """
    by_provider: dict[str, list[OfferedModel]] = {}
    for model in models:
        offered = OfferedModel(
            model.provider_model_ref, model.context_window_tokens, free=model.free
        )
        by_provider.setdefault(offered.provider, []).append(offered)
    queue: list[tuple[int, int, str]] = []
    for position, offers in enumerate(by_provider.values()):
        ranked = ranked_for(Role.CODER, offers, {})
        ranked += [model for model in offers if model not in ranked]
        seen: set[str] = set()
        variants: set[str] = set()
        for model in ranked:
            base = model.name.partition(":")[0]
            if base in seen:
                variants.add(model.ref)
            seen.add(base)
        ranked.sort(key=lambda model: (model.free is False, model.ref in variants))
        queue += [(turn, position, model.ref) for turn, model in enumerate(ranked)]
    return {ref: index for index, (_, _, ref) in enumerate(sorted(queue))}


def listed_provider_models(
    settings: Settings, catalog: ModelCatalog
) -> tuple[CatalogModel, ...]:
    """Provider models worth a menu entry: chat models no visible name repeats."""
    if not settings.antigravity_all_models:
        return ()
    named = {
        choice.name.genuine for choice in lineup_choices(settings) if choice.visible
    }
    return tuple(
        model
        for model in catalog.models
        if model.provider_model_ref not in named
        and is_chat_model(model.provider_model_ref)
    )


def models_to_test(
    settings: Settings, runtime: ModelCatalogPort, per_provider: int
) -> dict[str, list[str]]:
    """Each provider's strongest models, without any known to cost money."""
    offered = [
        model
        for model in read_model_catalog(runtime, settings).models
        if is_chat_model(model.provider_model_ref)
        and runtime.cached_model_info(
            *split_provider_model_ref(model.provider_model_ref)
        )
    ]
    picked = {
        split_provider_model_ref(model.provider_model_ref)[0]: list[str]()
        for model in offered
    }
    for ref in fair_turns([model for model in offered if model.free is not False]):
        refs = picked[split_provider_model_ref(ref)[0]]
        if len(refs) < per_provider:
            refs.append(ref)
    return picked


def provider_model_label(settings: Settings, model: CatalogModel) -> str:
    """``Qwen3 Coder (OpenRouter)``: many providers offer the same model."""
    provider_id, model_id = split_provider_model_ref(model.provider_model_ref)
    custom = settings.custom_provider(provider_id)
    if custom is not None:
        return f"{model_id} ({custom.display_name})"
    ref = model.provider_model_ref
    return f"{model_name(ref)} ({provider_name(ref)})"


def antigravity_model_config(models: tuple[AntigravityModel, ...]) -> JsonObject:
    """Return the ``models`` section of Antigravity's shared config file."""
    first = models[0].model_id

    def tier(engine: str) -> str:
        return next(
            (model.model_id for model in models if model.engine == engine), first
        )

    return {
        "defaultModelId": first,
        "list": [model.as_dict() for model in models],
        "tiers": {name: [tier(key)] for name, key in _TIER_ENGINES.items()},
    }


def describe_provider_models(
    settings: Settings, runtime: ModelCatalogPort
) -> list[JsonObject]:
    """The rest of the menu, for the preview on OrbitDeck's Lineup page.

    ``turn`` tells which ones fit: hiding a name makes room for the next turn.
    """
    offered = listed_provider_models(settings, read_model_catalog(runtime, settings))
    turns = fair_turns(offered)
    return [
        {
            "ref": model.provider_model_ref,
            "label": provider_model_label(settings, model),
            "provider": split_provider_model_ref(model.provider_model_ref)[0],
            "turn": turns[model.provider_model_ref],
        }
        for model in offered
    ]


def describe_lineup(settings: Settings, runtime: ModelCatalogPort) -> list[JsonObject]:
    """Every name with the model that really answers, for OrbitDeck's own pages."""
    known = {
        model.provider_model_ref
        for model in read_model_catalog(runtime, settings).models
    }
    rows: list[JsonObject] = []
    for choice in lineup_choices(settings):
        ref = served_ref(settings, choice)
        provider_id, model_id = split_provider_model_ref(ref)
        custom = settings.custom_provider(provider_id)
        rows.append(
            {
                "id": choice.name.name_id,
                "label": choice.name.label,
                "maker": choice.name.maker,
                "visible": choice.visible,
                "genuine": choice.name.genuine
                if choice.name.genuine in known
                else None,
                "served_ref": ref,
                "served_model": model_id if custom else model_name(ref),
                "served_provider": custom.display_name
                if custom
                else provider_name(ref),
            }
        )
    return rows
