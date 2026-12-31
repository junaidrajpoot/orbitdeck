"""What each picker name does under the current settings."""

import json
from dataclasses import dataclass

from orbitdeck.config.lineup import (
    ENGINES,
    LINEUP,
    OFF,
    LineupName,
    chosen_targets,
)
from orbitdeck.config.model_slots import ModelSlot
from orbitdeck.config.settings import Settings
from orbitdeck.core.json_types import JsonObject

from .model_recommendation import Recommendation

# Matches no name or slot and therefore uses the Default model.
DEFAULT_MODEL_ID = "od-default"


@dataclass(frozen=True, slots=True)
class LineupChoice:
    """What one name does right now."""

    name: LineupName
    visible: bool
    # The kind of work the name suits, for automatic setup and background jobs.
    engine: ModelSlot
    # The exact model behind it; None uses the Default model.
    model_ref: str | None = None


def lineup_choice(settings: Settings, name: LineupName) -> LineupChoice:
    target = chosen_targets(settings.lineup).get(name.name_id)
    engine = ENGINES[name.engine]
    if target == OFF:
        return LineupChoice(name, False, engine)
    if target is None:
        gemini = settings.providers.get("gemini")
        has_key = gemini is not None and bool(gemini.api_keys)
        return LineupChoice(name, True, engine, name.genuine if has_key else None)
    return LineupChoice(name, True, engine, target)


def lineup_choices(settings: Settings) -> tuple[LineupChoice, ...]:
    return tuple(lineup_choice(settings, name) for name in LINEUP)


def lineup_refs(settings: Settings) -> tuple[str, ...]:
    """Every exact model the visible names use, chosen or genuine."""
    return tuple(
        choice.model_ref
        for choice in lineup_choices(settings)
        if choice.visible and choice.model_ref is not None
    )


# The suggested settings that every name shares.
_SHARED_SETTINGS = (
    "MODEL",
    "MODEL_FALLBACKS",
    "MODEL_VISION",
    "MODEL_FALLBACKS_VISION",
    "REASONING_VISION",
)


def recommended_lineup(
    settings: Settings, plan: Recommendation
) -> tuple[JsonObject, list[JsonObject]]:
    """Turn a plan per kind of work into settings, and rows to review them.

    Names people hid stay hidden, and Gemini names keep Google's own model.
    """
    by_env = {item.slot.model_env: item for item in plan.slots}
    default = by_env["MODEL"]
    rows: list[JsonObject] = [
        {
            "label": "Default",
            "model": default.model,
            "fallbacks": list(default.fallbacks),
        }
    ]
    targets: dict[str, str] = {}
    for choice in lineup_choices(settings):
        if not choice.visible:
            targets[choice.name.name_id] = OFF
            continue
        current = chosen_targets(settings.lineup).get(choice.name.name_id)
        if current is None and choice.model_ref is not None:
            continue
        model = by_env[choice.engine.model_env].model
        if model is None:
            continue
        targets[choice.name.name_id] = model
        rows.append({"label": choice.name.label, "model": model, "fallbacks": []})
    vision = by_env["MODEL_VISION"]
    if vision.model is not None:
        rows.append(
            {
                "label": "Images",
                "model": vision.model,
                "fallbacks": list(vision.fallbacks),
            }
        )
    values: JsonObject = {
        key: plan.values[key] for key in _SHARED_SETTINGS if key in plan.values
    }
    values["LINEUP"] = json.dumps(targets, separators=(",", ":"))
    return values, rows
