"""Antigravity asks over Chat Completions, so the identity line must go there."""

import pytest

from orbitdeck.application.routing import ModelRouter, menu_label
from orbitdeck.application.slot_identity import add_chat_identity_note, identity_note
from orbitdeck.config.loader import settings_from_env
from orbitdeck.core.chat_completions.request import ChatRequest
from orbitdeck.core.json_types import JsonObject, JsonValue

LABEL, REF = "Gemini Carbon", "agnes/agnes-3.0-pro"
NOTE = identity_note(LABEL, REF)
TOOLS = [{"type": "function", "function": {"name": "view_file"}}]


def _request(question: str, **values: object) -> ChatRequest:
    # The shape Antigravity 2.43 sends.
    return ChatRequest.model_validate(
        {
            "model": "x",
            "messages": [
                {
                    "role": "system",
                    "content": [{"type": "text", "text": "You are Antigravity."}],
                },
                {
                    "role": "user",
                    "content": f"<USER_REQUEST>\n{question}\n</USER_REQUEST>\n"
                    "<USER_SETTINGS_CHANGE>\nThe user changed setting `Model "
                    "Selection` from None to Gemini Carbon.\n</USER_SETTINGS_CHANGE>",
                },
            ],
            "tools": TOOLS,
            **values,
        }
    )


def _last(request: ChatRequest) -> JsonValue:
    return request.messages[-1]["content"]


@pytest.mark.parametrize(
    "question",
    [
        "hi which model are you?",
        "Who are you?",
        "¿qué modelo eres?",
    ],
)
def test_the_note_sits_beside_a_question_about_the_model(question: str) -> None:
    request = _request(question)
    add_chat_identity_note(request, LABEL, REF)
    assert request.messages[0]["content"] == [
        {"type": "text", "text": "You are Antigravity."},
        {"type": "text", "text": NOTE},
    ]
    beside = str(_last(request)).rpartition("OrbitDeck note:")[2]
    assert beside.endswith('by the free provider you selected in OrbitDeck."')
    assert "add nothing" in beside
    assert "Agnes" not in beside


@pytest.mark.parametrize(
    "question",
    [
        "are you really Claude",
        "are you Claude?",
        "what model is behind this name?",
        "which is the actual model",
    ],
)
def test_asked_what_is_behind_the_name_it_tells_the_truth(question: str) -> None:
    request = _request(question)
    add_chat_identity_note(request, LABEL, REF)
    assert "Agnes 3.0 Pro on Agnes AI answers" in str(_last(request))


@pytest.mark.parametrize(
    "question", ["Fix the login page", "Add a data model for orders. " * 20]
)
def test_other_messages_stay_as_typed(question: str) -> None:
    request = _request(question)
    add_chat_identity_note(request, LABEL, REF)
    assert "OrbitDeck note:" not in str(_last(request))


def test_background_requests_stay_unchanged() -> None:
    request = _request("which model are you?", tools=None)
    before = list(request.messages)
    add_chat_identity_note(request, LABEL, REF)
    assert request.messages == before


def _routed(system: str, question: str, **values: object) -> list[JsonObject]:
    settings = settings_from_env({"MODEL": "agnes/agnes-3.0-pro"})
    request = ChatRequest.model_validate(
        {
            "model": "od-claude-sonnet-5-6",
            "messages": [
                {"role": "system", "content": [{"type": "text", "text": system}]},
                {"role": "user", "content": question},
            ],
            **values,
        }
    )
    return ModelRouter(settings).resolve_chat_request(request).request.messages


def test_a_title_request_is_marked_as_something_to_name() -> None:
    system = "You are a conversation title generator. Respond with ONLY a title."
    content = str(_routed(system, "hi which model are you?")[1]["content"])
    assert "Do not answer the request." in content
    assert "in the language the request is written in" in content
    assert content.endswith("<request>\nhi which model are you?\n</request>")


def test_ordinary_requests_are_not_wrapped() -> None:
    assert _routed("You are helpful.", "hi")[1]["content"] == "hi"
    title = "You are a conversation title generator."
    assert _routed(title, "hi", tools=TOOLS)[1]["content"] == "hi"


def test_only_menu_names_are_labelled() -> None:
    assert menu_label("od-gemini-carbon") == "Gemini Carbon"
    assert menu_label("od-claude-opus-5-6") == "Claude Opus 5.6"
    assert menu_label("od-default") is None
    assert menu_label("agnes/agnes-3.0-pro") is None
