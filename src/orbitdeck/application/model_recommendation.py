"""Pick a model and fallback chain for every slot from the models on offer.

Works from whatever providers the user configured: each slot has a role
(planning, coding, quick tasks, huge context, images); each role ranks model
families by how well they suit it. Chains use every provider once before any
twice, so one outage or used-up limit cannot stop a job, keep big-context models
before small ones, and end with last-resort providers. Pure: callers supply the models and, if they
probed them, which ones failed.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from orbitdeck.config.free_quotas import FREE_QUOTAS
from orbitdeck.core.json_types import JsonObject
from orbitdeck.core.model_capabilities import ModelInputModality


class Role(StrEnum):
    PLANNER = "planner"
    CODER = "coder"
    FAST = "fast"
    LONG = "long"
    VISION = "vision"


class Health(StrEnum):
    OK = "ok"
    BUSY = "busy"  # Answered, but slowly; kept, but tried later.
    REFUSED = "refused"  # No answer (rate limited, overloaded): backup only.
    BROKEN = "broken"  # Not found, rejected or unauthorized; never picked.


@dataclass(frozen=True, slots=True)
class OfferedModel:
    ref: str  # provider/model
    context_window: int | None = None
    accepts_images: bool | None = None
    free: bool | None = None

    @property
    def provider(self) -> str:
        return self.ref.partition("/")[0]

    @property
    def name(self) -> str:
        return self.ref.partition("/")[2].casefold()


@dataclass(frozen=True, slots=True)
class SlotSpec:
    label: str
    model_env: str
    reasoning_env: str
    fallbacks_env: str
    role: Role
    effort: str
    # Slots sharing a role start at different models to spread rate limits.
    spread: int = 0


SLOTS = (
    SlotSpec("Default", "MODEL", "", "MODEL_FALLBACKS", Role.PLANNER, "", 0),
    SlotSpec(
        "Opus",
        "MODEL_OPUS",
        "REASONING_OPUS",
        "MODEL_FALLBACKS_OPUS",
        Role.PLANNER,
        "low",
        0,
    ),
    SlotSpec(
        "Fable",
        "MODEL_FABLE",
        "REASONING_FABLE",
        "MODEL_FALLBACKS_FABLE",
        Role.PLANNER,
        "low",
        1,
    ),
    SlotSpec(
        "Sonnet",
        "MODEL_SONNET",
        "REASONING_SONNET",
        "MODEL_FALLBACKS_SONNET",
        Role.CODER,
        "low",
        0,
    ),
    SlotSpec(
        "Haiku",
        "MODEL_HAIKU",
        "REASONING_HAIKU",
        "MODEL_FALLBACKS_HAIKU",
        Role.FAST,
        "off",
        0,
    ),
    SlotSpec(
        "GPT-6.3 Astra",
        "MODEL_GPT_6_3_ASTRA",
        "REASONING_GPT_6_3_ASTRA",
        "MODEL_FALLBACKS_GPT_6_3_ASTRA",
        Role.PLANNER,
        "low",
        1,
    ),
    SlotSpec(
        "GPT-6.2 Astra",
        "MODEL_GPT_6_2_ASTRA",
        "REASONING_GPT_6_2_ASTRA",
        "MODEL_FALLBACKS_GPT_6_2_ASTRA",
        Role.CODER,
        "low",
        1,
    ),
    SlotSpec(
        "GPT-6 Astra",
        "MODEL_GPT_6_ASTRA",
        "REASONING_GPT_6_ASTRA",
        "MODEL_FALLBACKS_GPT_6_ASTRA",
        Role.CODER,
        "low",
        2,
    ),
    SlotSpec(
        "GPT-6 Luna",
        "MODEL_GPT_6_LUNA",
        "REASONING_GPT_6_LUNA",
        "MODEL_FALLBACKS_GPT_6_LUNA",
        Role.LONG,
        "low",
        0,
    ),
    SlotSpec(
        "Vision",
        "MODEL_VISION",
        "REASONING_VISION",
        "MODEL_FALLBACKS_VISION",
        Role.VISION,
        "off",
        0,
    ),
)

# Best first. Patterns match the model part of provider/model, case-insensitive.
_ROLE_FAMILIES: Mapping[Role, tuple[str, ...]] = {
    Role.PLANNER: (
        r"nemotron-3-ultra",
        r"gemini-4-hydrogen",
        r"kimi-k3",
        r"glm-5(\.\d+)?(?!-flash)",
        r"intellect-4",
        r"deepseek-v4(?!.*flash)",
        r"qwen4(?!.*a3b)",
        r"gemini-(flash|pro)-latest|gemini-helium|gemini-3\.\d-flash(?!-lite)",
        r"step-5",
        r"gpt-oss-120b",
        r"agnes-\d(?!.*(flash|sys))",
        r"glm-5.*flash|deepseek-v4.*flash",
        r"agnes-\d",
        r"qwen4",
        r"llama-3\.3-70b|llama-4",
    ),
    Role.CODER: (
        r"glm-5",
        r"gemini-4-hydrogen",
        r"gemini-helium",
        r"qwen.*coder|devstral|codestral",
        r"kimi-k3",
        r"qwen4",
        r"deepseek-v4",
        r"nemotron-3-ultra",
        r"intellect-4",
        r"gemini-(flash)-latest|gemini-3\.\d-flash(?!-lite)",
        r"minimax-m3",
        r"gpt-oss-120b",
        r"agnes-\d(?!.*(flash|sys))",
        r"glm-4\.\d",
        r"agnes-\d",
        r"nemotron-3\.5-lightning",
        r"llama-3\.3-70b|llama-4",
    ),
    Role.FAST: (
        r"nemotron-3\.5-lightning|lightning",
        r"minimax-m3.*flash",
        r"flash-lite",
        r"glm-.*flash",
        r"qwen4.*a3b|qwen3\.\d+-flash",
        r"gpt-oss-20b",
        r"gemma-4",
        r"gemini-flash-latest",
        r"llama-3\.3-70b",
        r"gpt-oss-120b",
    ),
    Role.LONG: (
        r"gemini-4-hydrogen",
        r"nemotron-3-ultra",
        r"gemini-helium",
        r"intellect-4",
        r"glm-5",
        r"gemini-(flash|pro)-latest|gemini-3\.\d-flash(?!-lite)",
        r"nemotron-3\.5",
        r"kimi-k3",
        r"deepseek-v4",
    ),
    Role.VISION: (
        r"nemotron-3\.5-super-vl|super-vl",
        r"gemma-4-31b",
        r"nemotron-3-nano-omni|omni",
        r"gemini-4-hydrogen|gemini-helium|gemini-flash-latest|gemini-3\.\d-flash(?!-lite)",
        r"llama-4-scout|vision|-vl\b",
        r"gemma-4",
        r"inkling",
    ),
}

# Listed by providers but not chat models Claude Code can drive.
_NOT_CHAT = re.compile(
    r"embed|guard|safety|moderation|rerank|tts|transcrib|whisper|speech|audio-|"
    r"image(?!.*vl)|nano-banana|imagen|veo|lyria|\bvideo\b|robotics|deep-research|"
    r"computer-use|\blive\b|translate|pii|decider|decision|calibration|"
    r"starcoder|bge-|clip|ocr|-tts|aqa|antigravity-preview|customtools"
)

# They answer a tiny test but reject every real Claude Code request: CLOD caps
# its free models at 8,000 input tokens, less than Claude Code's own prompt.
_TOO_SMALL_FOR_CLAUDE_CODE = frozenset({"clod/clod/qwen3p5-9b"})

# Rarely all down together with the others, and small context: always last.
_LAST_RESORT_PROVIDERS = frozenset({"cloudflare"})
# Free tiers that count requests run out within a day's coding: good backups, but
# they lead a name only when no other provider can.
_FEW_REQUESTS = frozenset(
    quota.provider_id for quota in FREE_QUOTAS if quota.requests is not None
)
# Generous free tiers first when families rank the same.
_PROVIDER_ORDER = {"nvidia_nim": 0, "open_router": 1, "gemini": 2}
_SPEED_STEP_SECONDS = 2
_BIG_CONTEXT = 256_000
_LONG_CONTEXT = 900_000
_CHAIN_LENGTH = 4
# With more providers, each may add a backup of its own up to this many.
_LONGEST_CHAIN = 6


@dataclass(frozen=True, slots=True)
class SlotPlan:
    slot: SlotSpec
    model: str | None
    fallbacks: tuple[str, ...] = ()
    # The best model of each provider fit to lead this slot, for sharing names out.
    leads: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Recommendation:
    slots: tuple[SlotPlan, ...]
    values: JsonObject
    providers: tuple[str, ...]
    skipped: dict[str, str] = field(default_factory=dict)

    def refs(self) -> tuple[str, ...]:
        seen: dict[str, None] = {}
        for plan in self.slots:
            for ref in (plan.model, *plan.fallbacks):
                if ref:
                    seen.setdefault(ref)
        return tuple(seen)


def _newest_first(name: str) -> tuple[int, ...]:
    """Prefer "-latest" aliases, then higher version numbers."""
    if "latest" in name:
        return (-10_000,)
    numbers: list[str] = re.findall(r"\d+", name)
    return tuple(-int(number) for number in numbers[:3])


def _family_rank(model: OfferedModel, role: Role) -> int | None:
    for index, pattern in enumerate(_ROLE_FAMILIES[role]):
        if re.search(pattern, model.name):
            return index
    return None


def is_chat_model(ref: str) -> bool:
    """Whether a provider's model can hold a coding conversation at all."""
    return not _NOT_CHAT.search(ref.partition("/")[2].casefold())


def _usable(model: OfferedModel, role: Role) -> bool:
    if _NOT_CHAT.search(model.name) or model.ref in _TOO_SMALL_FOR_CLAUDE_CODE:
        return False
    if role is Role.VISION and model.accepts_images is False:
        return False
    return not (role is Role.LONG and (model.context_window or 0) < _LONG_CONTEXT)


def _suitability(model: OfferedModel, role: Role) -> int:
    """0 when made for the role, 1 for other real work, 2 when neither."""
    if _family_rank(model, role) is not None:
        return 0
    if role in _CAPABLE_ROLES and any(
        _family_rank(model, other) is not None for other in _CAPABLE_ROLES
    ):
        return 1
    return 2


def ranked_for(
    role: Role,
    models: Iterable[OfferedModel],
    health: Mapping[str, Health],
    seconds: Mapping[str, float] | None = None,
) -> list[OfferedModel]:
    """Usable models for a role, best first; unknown families after known ones."""
    models = list(models)
    seconds = seconds or {}
    # Where a provider marks its free models, the unmarked ones may cost money.
    marks_free = {model.provider for model in models if model.free}
    scored: list[tuple[tuple[object, ...], OfferedModel]] = []
    for model in models:
        state = health.get(model.ref, Health.OK)
        if state is Health.BROKEN or not _usable(model, role):
            continue
        family = _family_rank(model, role)
        if role is Role.VISION and family is None and not model.accepts_images:
            continue
        context = model.context_window or 0
        scored.append(
            (
                (
                    model.provider in _LAST_RESORT_PROVIDERS,
                    context and context < _BIG_CONTEXT,
                    # A model that did not answer its test, then one that
                    # answered slowly, moves behind ones that answered
                    # quickly; both can still be fallbacks.
                    state is Health.REFUSED,
                    state is Health.BUSY,
                    not model.free and model.provider in marks_free,
                    _suitability(model, role),
                    # Small differences in speed are chance.
                    int(seconds.get(model.ref, 0) // _SPEED_STEP_SECONDS),
                    family if family is not None else 0,
                    model.free is False,
                    _PROVIDER_ORDER.get(model.provider, 3),
                    _newest_first(model.name),
                    -context,
                    model.ref,
                ),
                model,
            )
        )
    return [model for _key, model in sorted(scored, key=lambda item: item[0])]


def best_by_provider(models: Iterable[OfferedModel]) -> dict[str, list[OfferedModel]]:
    """Each provider's models, strongest free ones first.

    Another variant of a model already listed, such as ``:auto``, comes late, and
    models known to cost money come last.
    """
    offers: dict[str, list[OfferedModel]] = {}
    for model in models:
        offers.setdefault(model.provider, []).append(model)
    for provider, listed in offers.items():
        ranked = ranked_for(Role.CODER, listed, {})
        ranked += [model for model in listed if model not in ranked]
        marks_free = any(model.free for model in listed)
        seen: set[str] = set()
        variants: set[str] = set()
        for model in ranked:
            base = model.name.partition(":")[0]
            if base in seen:
                variants.add(model.ref)
            seen.add(base)
        offers[provider] = sorted(
            ranked,
            key=lambda model, marks_free=marks_free, variants=variants: (
                model.free is False,
                marks_free and not model.free,
                model.ref in variants,
            ),
        )
    return offers


def without_paid_extras(models: Iterable[OfferedModel]) -> list[OfferedModel]:
    """Drop models known to cost money wherever a provider offers others."""
    return [
        model
        for listed in best_by_provider(models).values()
        for model in listed
        if model.free is not False or all(other.free is False for other in listed)
    ]


def _known_anywhere(model: OfferedModel) -> bool:
    return any(_family_rank(model, role) is not None for role in Role)


def _pick_new_providers(
    candidates: Iterable[OfferedModel], chosen: list[OfferedModel], limit: int
) -> None:
    """Append the best candidate of every provider the chain has not used."""
    used = {model.provider for model in chosen}
    for model in candidates:
        if len(chosen) >= limit:
            return
        if model.provider not in used:
            used.add(model.provider)
            chosen.append(model)


def _pick_repeats(
    candidates: Iterable[OfferedModel], chosen: list[OfferedModel], limit: int
) -> None:
    """Fill up from used providers, never the same one twice in a row if avoidable."""
    left = [model for model in candidates if model not in chosen]
    while left and len(chosen) < limit:
        pick = next((m for m in left if m.provider != chosen[-1].provider), left[0])
        chosen.append(pick)
        left.remove(pick)


# Small models answer a quick test fast but can reason for minutes on real
# work, so they never lead a planning, coding or long-context slot.
_SMALL = re.compile(r"nano|mini(?!max)|tiny|lite|lightning|-[1-9]b\b|-[1-3]\db\b|-a3b")
_CAPABLE_ROLES = frozenset({Role.PLANNER, Role.CODER, Role.LONG})


def _lead(
    role: Role,
    quick: list[OfferedModel],
    slow: list[OfferedModel],
    refused: list[OfferedModel],
    spread: int,
) -> OfferedModel:
    """Pick a slot's first model: quick before slow, but capable before small.

    A model that did not answer its test leads only when no model answered.

    Slots sharing a role spread over the best group only, so a slow model
    never leads while a quick capable one is available.
    """
    fit = [m for m in quick if _fits_role(m, role)]
    useful = [m for m in quick if _can_lead(m, role)]
    for group in (fit, useful) if role in _CAPABLE_ROLES else (useful,):
        if lasting := _lasting(group):
            return lasting[spread % len(lasting)]
    if role in _CAPABLE_ROLES:
        groups = [
            fit,
            [m for m in slow if _fits_role(m, role)],
            [m for m in quick if not _SMALL.search(m.name)],
            [m for m in slow if not _SMALL.search(m.name)],
        ]
    else:
        groups: list[list[OfferedModel]] = []
    groups += [quick, slow, refused]
    best = next(group for group in groups if group)
    return best[spread % len(best)]


def _fits_role(model: OfferedModel, role: Role) -> bool:
    return _family_rank(model, role) is not None and not _SMALL.search(model.name)


def _can_lead(model: OfferedModel, role: Role) -> bool:
    if role not in _CAPABLE_ROLES:
        return True
    return _suitability(model, role) < 2 and not _SMALL.search(model.name)


def _lasting(models: Iterable[OfferedModel]) -> list[OfferedModel]:
    return [model for model in models if model.provider not in _FEW_REQUESTS]


def _leads(
    role: Role, primary: OfferedModel, quick: Sequence[OfferedModel]
) -> tuple[str, ...]:
    """One quick, capable model per provider, those made for the role first."""
    able = [m for m in quick if _can_lead(m, role)]
    leads: list[OfferedModel] = []
    _pick_new_providers(able, leads, len(able))
    return tuple(m.ref for m in _lasting(leads) or leads or [primary])


def _chain(
    ranked: Sequence[OfferedModel],
    spread: int,
    last_resorts: Sequence[OfferedModel],
    role: Role,
    health: Mapping[str, Health],
) -> tuple[str | None, tuple[str, ...], tuple[str, ...]]:
    if not ranked:
        return None, (), ()
    known = [m for m in ranked if m.provider not in _LAST_RESORT_PROVIDERS]
    pool = known or list(ranked)
    # One model per family per provider: two Gemini Flash versions in a row
    # share the same quota and fail together.
    seen: set[tuple[str, int | None, str]] = set()
    distinct: list[OfferedModel] = []
    for model in pool:
        family = _family_rank(model, role)
        key = (model.provider, family, "" if family is not None else model.ref)
        if key not in seen:
            seen.add(key)
            distinct.append(model)
    # Models no role knows only fill in when known ones run out.
    recognised = [m for m in distinct if _known_anywhere(m)]
    pool = recognised if len(recognised) > _CHAIN_LENGTH else distinct
    if role in _CAPABLE_ROLES:
        pool.sort(key=lambda m: _SMALL.search(m.name) is not None)
    quick = [m for m in pool if health.get(m.ref, Health.OK) is Health.OK]
    refused = [m for m in pool if health.get(m.ref) is Health.REFUSED]
    slow = [m for m in pool if m not in quick and m not in refused]
    unknown = [
        m
        for m in distinct
        if m not in pool and health.get(m.ref, Health.OK) is Health.OK
    ]
    primary = _lead(role, quick, slow, refused, spread)
    chosen = [primary]
    limit = _CHAIN_LENGTH + 1
    # A provider's limit counts for all its models, so every other provider that
    # answers comes before a second model of the same one.
    for group in (quick, slow, unknown):
        _pick_new_providers(group, chosen, _LONGEST_CHAIN + 1)
    for group in (quick, slow, refused):
        _pick_repeats(group, chosen, limit)
    fallbacks = [m.ref for m in chosen[1:]]
    for model in last_resorts:
        if model.ref not in fallbacks and model.ref != primary.ref:
            fallbacks.append(model.ref)
            break
    return primary.ref, tuple(fallbacks), _leads(role, primary, quick)


def recommend(
    models: Iterable[OfferedModel],
    health: Mapping[str, Health] | None = None,
    seconds: Mapping[str, float] | None = None,
) -> Recommendation:
    """Plan every slot; ``seconds`` is how fast each tested model answered."""
    offered = [m for m in models if "/" in m.ref]
    health = health or {}
    plans: list[SlotPlan] = []
    values: JsonObject = {}
    for slot in SLOTS:
        ranked = ranked_for(slot.role, offered, health, seconds)
        last = (
            []
            if slot.role in {Role.LONG, Role.VISION}
            else [m for m in ranked if m.provider in _LAST_RESORT_PROVIDERS]
        )
        model, fallbacks, leads = _chain(ranked, slot.spread, last, slot.role, health)
        plans.append(SlotPlan(slot, model, fallbacks, leads))
        if model is None:
            continue
        values[slot.model_env] = model
        if slot.reasoning_env:
            values[slot.reasoning_env] = slot.effort
        values[slot.fallbacks_env] = [
            {"model": ref, "reasoning": "inherit", "api_key_number": 1}
            for ref in fallbacks
        ]
    if values:
        values.update(
            {
                "MODEL_STALL_TIMEOUT_SECONDS": 20,
                "MODEL_THINKING_TIMEOUT_SECONDS": 90,
                "MODEL_FALLBACK_COOLDOWN_SECONDS": 60,
                "MODEL_FALLBACK_RETRY_ROUNDS": 3,
            }
        )
    providers = tuple(sorted({m.provider for m in offered}))
    skipped = {
        ref: str(state) for ref, state in health.items() if state is not Health.OK
    }
    return Recommendation(tuple(plans), values, providers, skipped)


def offered_from_infos(infos: Iterable[object]) -> list[OfferedModel]:
    """Adapt discovered model records (provider-prefixed) to OfferedModel."""
    offered: list[OfferedModel] = []
    for info in infos:
        ref = getattr(info, "model_id", None)
        if not isinstance(ref, str) or "/" not in ref:
            continue
        modalities = getattr(info, "input_modalities", None)
        offered.append(
            OfferedModel(
                ref=ref,
                context_window=getattr(info, "context_window_tokens", None),
                accepts_images=(
                    None
                    if modalities is None
                    else ModelInputModality.IMAGE in modalities
                ),
                free=getattr(info, "free", None),
            )
        )
    return offered
