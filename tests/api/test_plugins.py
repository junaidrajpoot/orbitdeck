"""Only the Admin page itself may change plugins and tools."""

import pytest
from fastapi.testclient import TestClient

from orbitdeck.harnesses.antigravity_extensions import (
    AntigravityExtensions,
    ExtensionError,
)
from tests.api.support import create_test_app

HOST = "127.0.0.1:8917"
CHANGES = (
    "import",
    "apps/connect",
    "tools/check",
    "tools/enable",
    "tools/remove",
    "install",
    "add",
    "uninstall",
)


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []

    def record(name: str):
        def operation(
            self: AntigravityExtensions, *arguments: str, enabled: bool = False
        ) -> None:
            seen.append(" ".join((name, *arguments)))

        return operation

    for name in (
        "import_claude",
        "connect_app",
        "check_tool",
        "set_tool",
        "remove_tool",
        "change_plugin",
    ):
        monkeypatch.setattr(AntigravityExtensions, name, record(name))
    return seen


def _client() -> TestClient:
    return TestClient(
        create_test_app(), base_url=f"http://{HOST}", client=("127.0.0.1", 50000)
    )


@pytest.mark.parametrize("path", CHANGES)
@pytest.mark.parametrize(
    "origin", [None, "null", "http://localhost:3000", "https://evil.example"]
)
def test_other_websites_cannot_change_plugins(
    calls: list[str], path: str, origin: str | None
) -> None:
    headers = {"Origin": origin} if origin else {}
    response = _client().post(
        f"/admin/api/plugins/{path}", json={"id": "x"}, headers=headers
    )
    assert response.status_code == 403
    assert calls == []


@pytest.mark.parametrize("path", CHANGES)
def test_admin_page_can_change_plugins(calls: list[str], path: str) -> None:
    response = _client().post(
        f"/admin/api/plugins/{path}",
        json={"id": "x"},
        headers={"Origin": f"http://{HOST}"},
    )
    assert response.status_code == 200, response.text
    assert len(calls) == 1


def test_unknown_actions_are_refused(calls: list[str]) -> None:
    for path in ("validate", "tools/link"):
        response = _client().post(
            f"/admin/api/plugins/{path}",
            json={"id": "x"},
            headers={"Origin": f"http://{HOST}"},
        )
        assert response.status_code == 422
    assert calls == []


def test_errors_reach_the_page_as_plain_text(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(self: AntigravityExtensions) -> None:
        raise ExtensionError("Install Git first.")

    monkeypatch.setattr(AntigravityExtensions, "overview", fail)
    response = _client().get("/admin/api/plugins")
    assert (response.status_code, response.json()) == (
        400,
        {"detail": "Install Git first."},
    )


def test_every_page_and_its_files_are_served() -> None:
    client = _client()
    for page in ("", "/lineup", "/backups", "/keys", "/plugins", "/settings"):
        assert client.get(f"/admin{page}").status_code == 200
    text = client.get("/admin").text
    version = text[text.index("/admin/assets/") :].split("/")[3]
    for name in (
        "lineup.js",
        "dashboard.js",
        "plugins.js",
        "providers/claude-color.svg",
        "providers/gateway.svg",
    ):
        assert client.get(f"/admin/assets/{version}/{name}").status_code == 200
