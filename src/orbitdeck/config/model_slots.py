"""Kinds of work that requests are sorted into by model name or content.

Every menu name belongs to one slot (``claude-opus-5-6`` to ``opus``), and older
model names reach the same slots. A slot may own three optional settings, mostly
for people who edit the settings file: a provider/model, its reasoning preference
and a fallback chain. Without them, it uses the Default model and backups.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelSlot:
    key: str
    label: str
    # Substring of the requested model name (lowercase, dots as dashes).
    match: str
    # Model id advertised to Anthropic-style clients.
    client_id: str | None = None
    # Slots chosen by request content (images) rather than by model name.
    by_name: bool = True

    @property
    def public_id(self) -> str:
        """An id for exactly this slot, apart from the menu names' own ids."""
        return f"od-slot-{self.key.replace('_', '-')}"

    @property
    def model_field(self) -> str:
        return f"model_{self.key}"

    @property
    def reasoning_field(self) -> str:
        return f"reasoning_{self.key}"

    @property
    def fallbacks_field(self) -> str:
        return f"model_fallbacks_{self.key}"

    @property
    def model_env(self) -> str:
        return self.model_field.upper()

    @property
    def reasoning_env(self) -> str:
        return self.reasoning_field.upper()

    @property
    def fallbacks_env(self) -> str:
        return self.fallbacks_field.upper()


# Order is matching order: the first slot whose ``match`` occurs wins. The keys
# are saved setting names (MODEL_OPUS, ...), so they stay as they are.
CLAUDE_SLOTS = (
    ModelSlot("fable", "Fable", "fable"),
    ModelSlot("opus", "Opus", "opus"),
    ModelSlot("haiku", "Haiku", "haiku"),
    ModelSlot("sonnet", "Sonnet", "sonnet"),
)
GPT_SLOTS = (
    ModelSlot("gpt_6_3_astra", "GPT-6.3 Astra", "gpt-6-3-astra", "gpt-6.3-astra"),
    ModelSlot("gpt_6_2_astra", "GPT-6.2 Astra", "gpt-6-2-astra", "gpt-6.2-astra"),
    ModelSlot("gpt_6_astra", "GPT-6 Astra", "gpt-6-astra", "gpt-6-astra"),
    ModelSlot("gpt_6_luna", "GPT-6 Luna", "gpt-6-luna", "gpt-6-luna"),
)
# Requests whose newest message carries an image go here when it is set.
VISION_SLOT = ModelSlot("vision", "Vision", "", by_name=False)
MODEL_SLOTS = (*CLAUDE_SLOTS, *GPT_SLOTS, VISION_SLOT)
SLOT_MODEL_ENVS = tuple(slot.model_env for slot in MODEL_SLOTS)
SLOT_FALLBACK_ENVS = tuple(slot.fallbacks_env for slot in MODEL_SLOTS)


def normalize_requested_model(model_name: str) -> str:
    return model_name.lower().replace(".", "-").replace("_", "-")


def match_model_slot(model_name: str) -> ModelSlot | None:
    normalized = normalize_requested_model(model_name)
    for slot in MODEL_SLOTS:
        if slot.by_name and slot.public_id == normalized:
            return slot
    return next(
        (slot for slot in MODEL_SLOTS if slot.by_name and slot.match in normalized),
        None,
    )
