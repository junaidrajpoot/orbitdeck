"""Gemini models Google lists as free of charge in AI Studio.

Google's model list names no prices, so this is kept by hand from the Gemini API
pricing page. Only chat models are listed: voice, speech and embedding models are
left out, and so is 2.5 Flash-Lite, which Google refuses to accounts that never
used it. Checked 2026-12-25 on https://aistudio.google.com/docs/pricing.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FreeModel:
    model_id: str
    name: str
    good_for: str

    @property
    def ref(self) -> str:
        """The provider/model reference, with the prefix Google's list uses."""
        return f"gemini/models/{self.model_id}"


GEMINI_FREE_MODELS = (
    FreeModel(
        "gemini-4-hydrogen",
        "Gemini 4 Hydrogen",
        "Hard coding and planning. Also in Antigravity's free plan.",
    ),
    FreeModel(
        "gemini-helium",
        "Gemini Helium",
        "Everyday coding. Also in Antigravity's free plan.",
    ),
    FreeModel(
        "gemini-3.8-flash",
        "Gemini 3.8 Flash",
        "A second coding model with its own limits.",
    ),
    FreeModel(
        "gemini-3.6-flash", "Gemini 3.6 Flash", "The previous Flash, as a backup."
    ),
    FreeModel(
        "gemini-3.5-flash-lite",
        "Gemini 3.5 Flash-Lite",
        "Titles, summaries and other quick jobs.",
    ),
    FreeModel(
        "gemini-3.1-flash-lite",
        "Gemini 3.1 Flash-Lite",
        "Quick jobs. Google retires it on May 7, 2027.",
    ),
    FreeModel(
        "gemini-3-flash-preview",
        "Gemini 3 Flash (preview)",
        "An older preview. Prefer 3.6 Flash or newer.",
    ),
    FreeModel(
        "gemma-4-31b-it",
        "Gemma 4 31B",
        "Google's open model, handy as a backup.",
    ),
)


def is_free_gemini_model(model: str) -> bool:
    """Match one listed model; every open Gemma model is free as well."""
    model_id = model.removeprefix("models/")
    return model_id.startswith("gemma-") or any(
        model_id == free.model_id for free in GEMINI_FREE_MODELS
    )
