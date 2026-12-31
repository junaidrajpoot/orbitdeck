"""The model names Antigravity shows, and what answers for each of them.

A name such as "Claude Opus 5.6" is only a label. Behind it stands the provider
model chosen for it, or else the Default model. OrbitDeck's own pages always show
the model that really answers; Antigravity's picker shows just the name unless
``LINEUP_SHOW_SERVED`` is on. The names appear in this order, after Default.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import BeforeValidator

from .model_slots import MODEL_SLOTS, normalize_requested_model

LINEUP_ENV = "LINEUP"
OFF = "off"

type Maker = Literal["anthropic", "openai", "google"]


@dataclass(frozen=True, slots=True)
class LineupName:
    name_id: str
    label: str
    maker: Maker
    # The model slot whose kind of work it suits. This guides automatic setup and
    # background jobs only; it never decides what answers.
    engine: str
    # The model of this very name on a free Gemini key, where Google offers it.
    genuine: str | None = None

    @property
    def public_id(self) -> str:
        """The id Antigravity sends back, such as ``od-claude-opus-5-6``."""
        return f"od-{self.name_id}"


def _gemini(name_id: str, label: str, engine: str, model: str | None) -> LineupName:
    genuine = f"gemini/models/{model}" if model else None
    return LineupName(name_id, label, "google", engine, genuine)


LINEUP = (
    _gemini("gemini-hydrogen", "Gemini Hydrogen", "opus", "gemini-4-hydrogen"),
    _gemini("gemini-helium", "Gemini Helium", "sonnet", "gemini-helium"),
    _gemini("gemini-carbon", "Gemini Carbon", "fable", None),
    _gemini("gemini-neon", "Gemini Neon", "gpt_6_luna", None),
    _gemini("gemini-3-8-flash", "Gemini 3.8 Flash", "gpt_6_astra", "gemini-3.8-flash"),
    _gemini("gemini-3-6-flash", "Gemini 3.6 Flash", "sonnet", "gemini-3.6-flash"),
    _gemini(
        "gemini-3-5-flash-lite",
        "Gemini 3.5 Flash-Lite",
        "haiku",
        "gemini-3.5-flash-lite",
    ),
    LineupName("claude-opus-5-6", "Claude Opus 5.6", "anthropic", "opus"),
    LineupName("claude-opus-5-5", "Claude Opus 5.5", "anthropic", "opus"),
    LineupName("claude-sonnet-5-6", "Claude Sonnet 5.6", "anthropic", "sonnet"),
    LineupName("claude-sonnet-5-5", "Claude Sonnet 5.5", "anthropic", "sonnet"),
    LineupName("claude-fable-5-2", "Claude Fable 5.2", "anthropic", "fable"),
    LineupName("claude-fable-5-1", "Claude Fable 5.1", "anthropic", "fable"),
    LineupName("gpt-6-3-astra", "GPT-6.3 Astra", "openai", "gpt_6_3_astra"),
    LineupName("gpt-6-2-astra", "GPT-6.2 Astra", "openai", "gpt_6_2_astra"),
    LineupName("gpt-6-astra", "GPT-6 Astra", "openai", "gpt_6_astra"),
)
_BY_ID = {name.name_id: name for name in LINEUP}
_BY_PUBLIC_ID = {name.public_id: name for name in LINEUP}
ENGINES = {slot.key: slot for slot in MODEL_SLOTS if slot.by_name}


def parse_lineup(value: object) -> object:
    """Accept a JSON object of ``name id -> off | provider/model``."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        choices = json.loads(value) if isinstance(value, str) else value
    except ValueError:
        raise ValueError("LINEUP must contain a valid JSON object.") from None
    if not isinstance(choices, dict):
        raise ValueError("LINEUP must contain a valid JSON object.")
    kept: dict[str, str] = {}
    # Names a later release drops are ignored, so old settings keep loading.
    for name in LINEUP:
        target = choices.get(name.name_id)
        if target is None:
            continue
        if not isinstance(target, str) or not _valid_target(target):
            raise ValueError(f"LINEUP: {name.label} has an invalid choice.")
        kept[name.name_id] = target
    if not kept:
        return None
    return json.dumps(kept, separators=(",", ":"))


def _valid_target(target: str) -> bool:
    if target == OFF:
        return True
    provider, _, model = target.partition("/")
    return bool(provider and model)


type LineupSetting = Annotated[str | None, BeforeValidator(parse_lineup)]


@lru_cache(maxsize=8)
def chosen_targets(setting: str | None) -> dict[str, str]:
    return json.loads(setting) if setting else {}


def lineup_model_refs(setting: str | None) -> tuple[str, ...]:
    """The exact provider models people put behind a name."""
    return tuple(target for target in chosen_targets(setting).values() if target != OFF)


def match_lineup_name(requested: str) -> LineupName | None:
    return _BY_PUBLIC_ID.get(normalize_requested_model(requested))
