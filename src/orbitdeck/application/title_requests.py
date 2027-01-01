"""Help small models name a conversation instead of answering it.

Antigravity sends the user's bare first message to a background model and asks
for a title in the system prompt. Small free models often reply to the message,
sometimes in another language, and that reply becomes the title.
"""

from orbitdeck.core.chat_completions.request import ChatRequest
from orbitdeck.core.json_types import JsonObject, JsonValue

_TITLE_PROMPT = "You are a conversation title generator."
_BEFORE = (
    "Write a title of 3 to 5 words for the request below, in the language the "
    "request is written in. Do not answer the request. Reply with the title only."
    "\n\n<request>\n"
)
_AFTER = "\n</request>"


def _starts_with_title_prompt(content: JsonValue) -> bool:
    if isinstance(content, list) and content:
        first = content[0]
        content = first.get("text") if isinstance(first, dict) else None
    return isinstance(content, str) and content.lstrip().startswith(_TITLE_PROMPT)


def _wrapped(message: JsonObject) -> JsonObject:
    content = message.get("content")
    if isinstance(content, str):
        return {**message, "content": f"{_BEFORE}{content}{_AFTER}"}
    if isinstance(content, list):
        before: JsonObject = {"type": "text", "text": _BEFORE}
        after: JsonObject = {"type": "text", "text": _AFTER}
        return {**message, "content": [before, *content, after]}
    return message


def clarify_title_request(request: ChatRequest) -> None:
    """Mark the user's text as something to name, for title requests only."""
    messages = request.messages
    if (
        request.tools
        or len(messages) != 2
        or messages[1].get("role") != "user"
        or not _starts_with_title_prompt(messages[0].get("content"))
    ):
        return
    request.messages = [messages[0], _wrapped(messages[1])]
