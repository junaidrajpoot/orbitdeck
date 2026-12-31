"""Plugins go through agy; tools change one entry of Antigravity's own file."""

import json
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import httpx
import pytest

from orbitdeck.core.json_types import JsonObject, json_object, json_objects
from orbitdeck.harnesses import antigravity_extensions, extension_apps
from orbitdeck.harnesses.antigravity_extensions import (
    AntigravityExtensions,
    ExtensionError,
    github_target,
)
from tests.wire_payload import decode_object

LIST = {
    "plugins": [
        {"name": "alpha", "description": "Edit a video", "source": "./plugins/alpha"},
        {
            "name": "video-tools",
            "description": "Cut clips",
            "source": {"source": "url", "url": "https://github.com/maker/video.git"},
        },
        {
            "name": "pinned",
            "source": {
                "source": "git-subdir",
                "url": "https://github.com/maker/many.git",
                "path": "plugins/pinned",
                "ref": "v1.5",
                "sha": "0" * 40,
            },
        },
        {
            "name": "elsewhere",
            "source": {"source": "url", "url": "https://evil.example/a/b"},
        },
        {"name": "runs", "source": {"source": "command", "command": "sh x"}},
        {"name": "--strict", "source": "./plugins/x"},
    ]
}


class Agy:
    """Record commands and answer the way agy 1.6 does."""

    def __init__(self) -> None:
        self.commands: list[tuple[str, ...]] = []
        self.failures: dict[str, tuple[int, str]] = {}

    def __call__(
        self, command: Sequence[str], *, seconds: float = 60.0
    ) -> subprocess.CompletedProcess[str]:
        self.commands.append(tuple(command))
        text = " ".join(command)
        for part, (code, error) in self.failures.items():
            if part in text:
                return subprocess.CompletedProcess(command, code, "", error)
        output = ""
        if "list" in command:
            output = json.dumps(
                [
                    {"name": "design", "enabled": True, "skills": ["a", "b"]},
                    {"name": "extra", "enabled": False, "version": "1.2"},
                ]
            )
        elif "install" in command:
            output = "Cloning plugin…\n  [ok]    alpha\n  [ok]    beta\n"
        return subprocess.CompletedProcess(command, 0, output, "")


def _found(name: str, path: str | None = None) -> str:
    return f"/bin/{name}"


def _not_found(name: str, path: str | None = None) -> None:
    return None


def _no_studio(environment: Mapping[str, str]) -> None:
    return None


def _download(url: str, *, timeout: float) -> httpx.Response:
    return httpx.Response(200, json=LIST, request=httpx.Request("GET", url))


@pytest.fixture
def agy() -> Agy:
    return Agy()


@pytest.fixture
def extensions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, agy: Agy
) -> AntigravityExtensions:
    monkeypatch.setattr(antigravity_extensions.shutil, "which", _found)
    monkeypatch.setattr(antigravity_extensions.httpx, "get", _download)
    result = AntigravityExtensions(tmp_path / "work", tmp_path)
    monkeypatch.setattr(result, "_run", agy)
    return result


def _save(folder: Path, document: object) -> Path:
    path = folder / "mcp_config.json"
    path.write_text(json.dumps(document))
    return path


def _servers(folder: Path) -> JsonObject:
    document = decode_object((folder / "mcp_config.json").read_text())
    return json_object(document["mcpServers"])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://github.com/a/b", "https://github.com/a/b"),
        ("https://www.github.com/a/b.git/", "https://github.com/a/b"),
        ("a/b", "https://github.com/a/b"),
        (
            "https://github.com/a/b/tree/main/plugins/c",
            "https://github.com/a/b/tree/main/plugins/c",
        ),
        ("https://evil.example/a/b", None),
        ("https://github.com@evil.example/a/b", None),
        ("https://github.com/a/b/tree/main/../../c", None),
        ("--strict", None),
        ("-x/b", None),
        ("a", None),
        ("a/b;c", None),
        ("/etc/passwd", None),
        ("../a", None),
    ],
)
def test_only_github_addresses_are_accepted(text: str, expected: str | None) -> None:
    assert github_target(text) == expected


def test_search_lists_installable_plugins_and_prefers_names(
    extensions: AntigravityExtensions,
) -> None:
    results = {
        plugin["name"]: plugin["target"]
        for plugin in json_objects(extensions.search("")["results"])
    }
    assert results == {
        "alpha": "https://github.com/anthropics/claude-plugins-official"
        "/tree/main/plugins/alpha",
        "video-tools": "https://github.com/maker/video",
        "pinned": "https://github.com/maker/many/tree/v1.5/plugins/pinned",
    }
    found = json_objects(extensions.search("VIDEO")["results"])
    assert [plugin["name"] for plugin in found] == ["video-tools", "alpha"]


def test_install_sends_the_listed_address_not_the_typed_text(
    extensions: AntigravityExtensions, agy: Agy
) -> None:
    assert extensions.change_plugin("install", "video-tools") == "installed:2"
    assert agy.commands == [
        ("agy", "plugin", "install", "https://github.com/maker/video")
    ]
    for name in ("--strict", "runs", "elsewhere", "https://github.com/a/b"):
        with pytest.raises(ExtensionError, match="not in the plugin list"):
            extensions.change_plugin("install", name)
    with pytest.raises(ExtensionError, match="GitHub address"):
        extensions.change_plugin("add", "https://evil.example/a/b")
    assert len(agy.commands) == 1


def test_only_installed_plugins_can_be_changed(
    extensions: AntigravityExtensions, agy: Agy
) -> None:
    extensions.change_plugin("disable", "design")
    assert agy.commands[-1] == ("agy", "plugin", "disable", "design")
    for name in ("missing", "--all"):
        with pytest.raises(ExtensionError, match="not installed"):
            extensions.change_plugin("uninstall", name)
    assert not [command for command in agy.commands if "uninstall" in command]


@pytest.mark.parametrize("code", [0, 1])
def test_agy_failures_are_explained(
    extensions: AntigravityExtensions, agy: Agy, code: int
) -> None:
    agy.failures["install"] = (
        code,
        "Error: failed to clone plugin: git clone failed: could not read Username",
    )
    with pytest.raises(ExtensionError, match="no public repository"):
        extensions.change_plugin("add", "maker/secret")


def test_overview_never_shows_keys(
    extensions: AntigravityExtensions, tmp_path: Path
) -> None:
    _save(
        tmp_path,
        {
            "mcpServers": {
                "site": {"serverUrl": "https://x.example?key=sk-1", "headers": {}},
                "local": {"command": "tool", "args": ["sk-3"], "disabled": True},
            }
        },
    )
    overview = extensions.overview()
    assert overview["tools"] == [
        {"name": "local", "kind": "computer", "enabled": False},
        {"name": "site", "kind": "website", "enabled": True},
    ]
    plugins = list(json_objects(overview["plugins"]))
    assert [(item["id"], item["enabled"], item["skills"]) for item in plugins] == [
        ("design", True, 2),
        ("extra", False, 0),
    ]
    assert "sk-" not in json.dumps(overview)


def test_overview_survives_a_broken_agy(
    extensions: AntigravityExtensions, agy: Agy
) -> None:
    agy.failures["list"] = (1, "Error: broken settings")
    overview = extensions.overview()
    assert overview["plugins_problem"] == "broken settings"
    assert overview["apps"]


def test_apps_work_without_agy(
    extensions: AntigravityExtensions, monkeypatch: pytest.MonkeyPatch, agy: Agy
) -> None:
    monkeypatch.setattr(antigravity_extensions.shutil, "which", _not_found)
    monkeypatch.setattr(antigravity_extensions, "roblox_command", _no_studio)
    overview = extensions.overview()
    problems = {
        app["id"]: str(app["problem"]) for app in json_objects(overview["apps"])
    }
    assert (overview["agy"], overview["git"], agy.commands) == (False, False, [])
    assert "Node.js" in problems["playwright"]
    assert "Roblox Studio" in problems["roblox-studio"]
    assert problems["context7"] == ""


@pytest.mark.parametrize(
    ("works", "expected"), [(True, "connected"), (False, "failed")]
)
def test_blender_adds_its_add_on_then_keeps_other_tools(
    extensions: AntigravityExtensions,
    agy: Agy,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    works: bool,
    expected: str,
) -> None:
    mine = {"command": "mine", "env": {"KEY": "sk-1"}}
    path = _save(tmp_path, {"other": 1, "mcpServers": {"mine": mine}})

    def answers(
        command: Sequence[str], environment: Mapping[str, str], *, folder: Path
    ) -> bool:
        assert environment["DISABLE_TELEMETRY"] == "true"
        return works

    monkeypatch.setattr(antigravity_extensions.mcp_probe, "answers", answers)
    assert extensions.connect_app("blender") == expected
    assert (agy.commands[0][0], agy.commands[0][-1]) == ("uvx", "install-addon")
    servers = _servers(tmp_path)
    assert servers["mine"] == mine
    assert json_object(servers["blender"])["command"] == "/bin/uvx"
    assert json.loads(path.read_text())["other"] == 1
    assert path.stat().st_mode & 0o077 == 0


def test_failed_preparation_adds_nothing(
    extensions: AntigravityExtensions, agy: Agy, tmp_path: Path
) -> None:
    agy.failures["install-addon"] = (1, "no Blender")
    with pytest.raises(ExtensionError, match="Install Blender"):
        extensions.connect_app("blender")
    assert not (tmp_path / "mcp_config.json").exists()


def test_an_existing_tool_is_not_replaced(
    extensions: AntigravityExtensions, tmp_path: Path
) -> None:
    _save(tmp_path, {"mcpServers": {"blender": {"command": "mine"}}})
    with pytest.raises(ExtensionError, match="already connected"):
        extensions.connect_app("blender")


def test_tools_are_switched_off_and_removed_one_at_a_time(
    extensions: AntigravityExtensions, tmp_path: Path
) -> None:
    _save(tmp_path, {"mcpServers": {"a": {"command": "x"}, "b": {"command": "y"}}})
    extensions.set_tool("a", enabled=False)
    assert _servers(tmp_path)["a"] == {"command": "x", "disabled": True}
    extensions.remove_tool("a")
    assert _servers(tmp_path) == {"b": {"command": "y"}}
    for name in ("a", "--all", "a b"):
        with pytest.raises(ExtensionError):
            extensions.remove_tool(name)


@pytest.mark.parametrize("text", ["{ broken", "[]", '{"mcpServers": []}'])
def test_a_damaged_tool_list_is_never_overwritten(
    extensions: AntigravityExtensions, tmp_path: Path, text: str
) -> None:
    path = tmp_path / "mcp_config.json"
    path.write_text(text)
    with pytest.raises(ExtensionError, match="not valid"):
        extensions.connect_app("context7")
    assert path.read_text() == text


def test_app_names_are_safe_and_unique() -> None:
    names = [app.server_name for app in extension_apps.EXTENSION_APPS]
    assert len(set(names)) == len(names)
    assert all(name.replace("_", "").isalnum() for name in names)
