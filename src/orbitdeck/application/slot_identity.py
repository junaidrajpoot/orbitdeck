"""Tell the model, truthfully, which OrbitDeck slot it answers for.

Claude Code only gives the model an opaque model id. For a named slot (Planner
Astra, Opus, ...) OrbitDeck adds one system line with the sentence to use when
asked which model it is:

    You're using Claude Opus 5.6 in Antigravity, served right now by the free
    provider you selected in OrbitDeck.

The line also names the model that really serves the request, for a user who asks
what is behind the name. When a fallback takes over, it names the fallback.
"""

import re

from orbitdeck.config.provider_catalog import PROVIDER_CATALOG
from orbitdeck.core.anthropic import MessagesRequest, SystemContent

NOTE_MARKER = "OrbitDeck note:"
# Providers whose models are free-tier unless named otherwise.
_FREE_TIER_PROVIDERS = frozenset(
    {
        "nvidia_nim",
        "gemini",
        "cloudflare",
        "groq",
        "cerebras",
        "sambanova",
        "chutes",
        "llm7",
        "agnes",
        "cohere",
        "modelscope",
        "modelscope_intl",
        "ovhcloud",
        "sealion",
        "xkiro",
    }
)
_FREE_SUFFIXES = (":free", "-free", "/free")
_UPPER_WORDS = {"ai", "vl", "gpt", "oss", "glm", "llm", "it"}


def provider_name(ref: str) -> str:
    provider_id = ref.partition("/")[0]
    descriptor = PROVIDER_CATALOG.get(provider_id)
    return descriptor.display_name if descriptor is not None else provider_id


def model_name(ref: str) -> str:
    """``nvidia_nim/moonshotai/kimi-k3.1-pro`` -> ``Kimi K3.1 Pro``."""
    model = ref.partition("/")[2]
    for suffix in _FREE_SUFFIXES:
        model = model.removesuffix(suffix)
    last = model.rsplit("/", 1)[-1] or model
    words = [word for word in re.split(r"[-_\s]+", last) if word]

    def word_case(word: str) -> str:
        if word.casefold() in _UPPER_WORDS or re.fullmatch(
            r"[a-z]?\d+[bk]", word, re.I
        ):
            return word.upper()
        if re.fullmatch(r"[a-z]\d.*", word, re.I):
            return word[0].upper() + word[1:]
        return word[:1].upper() + word[1:]

    return " ".join(word_case(word) for word in words) or last


def _is_free(ref: str) -> bool:
    if ref.casefold().endswith(_FREE_SUFFIXES):
        return True
    return ref.partition("/")[0] in _FREE_TIER_PROVIDERS


def served_by(ref: str) -> str:
    return f"{model_name(ref)} on {provider_name(ref)}"


def _provider_phrase(ref: str) -> str:
    kind = "free provider" if _is_free(ref) else "provider"
    return f"served right now by the {kind} you selected in OrbitDeck"


def identity_sentence(label: str, served_ref: str) -> str:
    return f"You're using {label} in Antigravity, {_provider_phrase(served_ref)}."


def identity_note(label: str, served_ref: str) -> str:
    return (
        f"{NOTE_MARKER} if the user asks which model you are, or which model they "
        "are using, answer with exactly this sentence first: "
        f'"{identity_sentence(label, served_ref)}" If they ask what is behind that '
        "name, or whether it is the genuine model, say truthfully that "
        f"{served_by(served_ref)} answers under it."
    )


def set_identity_note(request: MessagesRequest, note: str) -> None:
    """Add the note to the system prompt, replacing an earlier one."""
    system = request.system
    if system is None:
        request.system = note
    elif isinstance(system, str):
        kept = system.split(f"\n\n{NOTE_MARKER}", 1)[0]
        if kept.startswith(NOTE_MARKER):
            kept = ""
        request.system = f"{kept}\n\n{note}" if kept else note
    else:
        request.system = [
            *(block for block in system if not block.text.startswith(NOTE_MARKER)),
            SystemContent(type="text", text=note),
        ]


def retarget_identity_note(
    request: MessagesRequest, primary_ref: str, now_ref: str
) -> None:
    """Name the model that is about to answer instead of the primary."""
    changes = [
        (describe(primary_ref), describe(now_ref))
        for describe in (served_by, _provider_phrase)
    ]

    def renamed(text: str) -> str:
        for old, new in changes:
            text = text.replace(old, new)
        return text

    system = request.system
    if isinstance(system, str) and NOTE_MARKER in system:
        kept, marker, note = system.rpartition(NOTE_MARKER)
        request.system = kept + marker + renamed(note)
    elif isinstance(system, list):
        for block in system:
            if block.text.startswith(NOTE_MARKER):
                block.text = renamed(block.text)
