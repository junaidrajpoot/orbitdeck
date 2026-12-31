"""Install and remove Antigravity plugins and app tools for the current user.

Tools are entries in Antigravity's own ``mcp_config.json``, which every Antigravity
surface reads. Plugins go through Google's ``agy`` command, which fetches them from
GitHub and converts the ones written for Claude Code.
"""

import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx

from orbitdeck.core.json_types import JsonObject, JsonValue, load_json_value

from . import mcp_probe
from .config_file import atomic_write_text, decode_json
from .extension_apps import APPS_BY_ID, EXTENSION_APPS, ExtensionApp, roblox_command

CATALOG_REPOSITORY = "anthropics/claude-plugins-official"
CATALOG_URL = (
    f"https://raw.githubusercontent.com/{CATALOG_REPOSITORY}"
    "/main/.claude-plugin/marketplace.json"
)
CATALOG_SECONDS = 1800.0
SEARCH_LIMIT = 40
_CATALOG_BYTES = 8_000_000
# Names reach a command line, so an option such as "--strict" must never match.
_NAME = re.compile(r"[A-Za-z0-9][\w.-]*(@[A-Za-z0-9][\w.-]*)?", re.ASCII)
_TOOL_NAME = re.compile(r"\w[\w-]*", re.ASCII)
_GITHUB_PATH = re.compile(
    r"(?P<owner>[A-Za-z0-9][\w-]*)/(?P<repo>[\w.-]+?)(\.git)?"
    r"(?P<folder>/tree/[\w.-]+(/[\w.-]+)+)?/?",
    re.ASCII,
)
INSTALL_AGY = (
    "irm https://antigravity.google/cli/install.ps1 | iex"
    if os.name == "nt"
    else "curl -fsSL https://antigravity.google/cli/install.sh | bash"
)

type PluginAction = Literal["install", "add", "enable", "disable", "uninstall"]


class ExtensionError(Exception):
    """A failure whose message tells the user what to do."""


def _tool_environment() -> dict[str, str]:
    """An app may start this server with a short PATH, so add the usual folders."""
    environment = dict(os.environ)
    home = Path.home()
    folders = [home / ".local/bin", home / ".cargo/bin"]
    if os.name == "nt":
        if roaming := environment.get("APPDATA"):
            folders.append(Path(roaming) / "npm")
        if local := environment.get("LOCALAPPDATA"):
            folders.append(Path(local) / "agy/bin")
        if programs := environment.get("PROGRAMFILES"):
            folders += [Path(programs) / "nodejs", Path(programs) / "Git/cmd"]
    else:
        folders += [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
        folders += sorted(home.glob(".nvm/versions/node/*/bin"), reverse=True)[:1]
    current = environment.get("PATH", "")
    known = current.split(os.pathsep)
    extra = [
        str(folder)
        for folder in folders
        if str(folder) not in known and folder.is_dir()
    ]
    environment["PATH"] = os.pathsep.join([*known, *extra] if current else extra)
    return environment


def github_target(text: str) -> str | None:
    """A GitHub repository or folder address that ``agy`` can install, else None."""
    text = text.strip()
    if text.startswith("https://"):
        parts = urlsplit(text)
        if parts.netloc.lower() not in {"github.com", "www.github.com"}:
            return None
        text = parts.path.strip("/")
    match = _GITHUB_PATH.fullmatch(text)
    if match is None or ".." in text.split("/"):
        return None
    return f"https://github.com/{match['owner']}/{match['repo']}{match['folder'] or ''}"


class AntigravityExtensions:
    """Change the plugins and tools of the user who runs OrbitDeck."""

    def __init__(self, work_dir: Path, config_dir: Path | None = None) -> None:
        self._work_dir = work_dir
        self._config_dir = config_dir
        self._catalog: list[JsonObject] = []
        self._catalog_read_at: float | None = None

    @property
    def _tools_path(self) -> Path:
        folder = self._config_dir or Path.home() / ".gemini" / "config"
        return folder / "mcp_config.json"

    # ---- commands ----

    def _run(
        self, command: Sequence[str], *, seconds: float = 60.0
    ) -> subprocess.CompletedProcess[str]:
        environment = _tool_environment()
        # Git must fail rather than wait for a password nobody can type.
        environment["GIT_TERMINAL_PROMPT"] = "0"
        program = shutil.which(command[0], path=environment["PATH"])
        if program is None:
            raise ExtensionError(
                "Plugins need Google's agy command, which was not found. Install it, "
                "then reload this page."
                if command[0] == "agy"
                else f"{command[0]} was not found on this computer."
            )
        self._work_dir.mkdir(parents=True, exist_ok=True)
        try:
            return subprocess.run(
                [program, *command[1:]],
                cwd=self._work_dir,
                env=environment,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=seconds,
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired:
            raise ExtensionError(
                "This took too long and was stopped. Check your internet connection "
                "and try again."
            ) from None

    def _plugin_command(self, *arguments: str, seconds: float = 60.0) -> str:
        result = self._run(("agy", "plugin", *arguments), seconds=seconds)
        # Some agy failures still exit with 0, so read the text as well.
        errors = [
            line.strip().removeprefix("Error:").strip()
            for line in f"{result.stdout}\n{result.stderr}".splitlines()
            if line.strip().startswith("Error:")
        ]
        if result.returncode != 0 or errors:
            raise ExtensionError(_explain(errors[0] if errors else ""))
        return result.stdout

    # ---- overview ----

    def overview(self) -> JsonObject:
        """What is installed, and what this computer still needs."""
        path = _tool_environment()["PATH"]
        has_agy = shutil.which("agy", path=path) is not None
        tools = self._tools()
        plugins: list[JsonObject] = []
        problem = ""
        if has_agy:
            try:
                plugins = self._installed_plugins()
            except ExtensionError as error:
                # One broken command must not hide the apps and tools.
                problem = str(error)
        return {
            "agy": has_agy,
            "agy_install": INSTALL_AGY,
            "git": shutil.which("git", path=path) is not None,
            "plugins_problem": problem,
            "plugins": list(plugins),
            "tools": [
                {
                    "name": name,
                    "kind": _tool_kind(entry),
                    "enabled": entry.get("disabled") is not True,
                }
                for name, entry in sorted(tools.items())
            ],
            "apps": [
                {
                    "id": app.app_id,
                    "title": app.title,
                    "description": app.description,
                    "publisher": app.publisher,
                    "homepage": app.homepage,
                    "steps": list(app.steps),
                    "tool": app.server_name,
                    "installed": app.server_name in tools,
                    "problem": _missing(app, path),
                }
                for app in EXTENSION_APPS
            ],
        }

    # ---- plugins ----

    def _installed_plugins(self) -> list[JsonObject]:
        try:
            listed = load_json_value(self._plugin_command("list", "--json"))
        except ValueError:
            raise ExtensionError(
                "agy gave an answer OrbitDeck does not understand. Update it with: "
                "agy update"
            ) from None
        return [
            {
                "id": str(plugin["name"]),
                "version": str(plugin.get("version") or ""),
                "enabled": plugin.get("enabled") is True,
                "skills": _length(plugin.get("skills")),
                "tools": _length(plugin.get("mcpServers")),
            }
            for plugin in (listed if isinstance(listed, list) else [])
            if isinstance(plugin, dict) and plugin.get("name")
        ]

    def search(self, query: str) -> JsonObject:
        """Match every typed word against the public plugin list on GitHub."""
        terms = query.lower().split()
        matches = [
            plugin
            for plugin in self._available()
            if all(
                term in f"{plugin['name']} {plugin['description']}".lower()
                for term in terms
            )
        ]
        joined = "-".join(terms)
        matches.sort(
            key=lambda plugin: (
                (name := str(plugin["name"]).lower()) != joined,
                not all(term in name for term in terms),
            )
        )
        return {
            "total": len(matches),
            "results": list(matches[:SEARCH_LIMIT]),
            "list": f"https://github.com/{CATALOG_REPOSITORY}",
        }

    def _available(self) -> list[JsonObject]:
        now = time.monotonic()
        if (
            self._catalog_read_at is not None
            and now - self._catalog_read_at < CATALOG_SECONDS
        ):
            return self._catalog
        try:
            response = httpx.get(CATALOG_URL, timeout=20.0)
            response.raise_for_status()
            if len(response.content) > _CATALOG_BYTES:
                raise ValueError("Plugin list is too large")
            document = load_json_value(response.text)
        except httpx.HTTPError, ValueError:
            raise ExtensionError(
                "Could not download the plugin list from GitHub. Check your internet "
                "connection and try again."
            ) from None
        entries = document.get("plugins") if isinstance(document, dict) else None
        self._catalog = [
            plugin
            for entry in (entries if isinstance(entries, list) else [])
            if isinstance(entry, dict) and (plugin := _catalog_entry(entry)) is not None
        ]
        self._catalog_read_at = now
        return self._catalog

    def change_plugin(self, action: PluginAction, name: str) -> str:
        if action in {"install", "add"}:
            return self._install(action, name)
        if not _NAME.fullmatch(name) or name not in {
            plugin["id"] for plugin in self._installed_plugins()
        }:
            raise ExtensionError("That plugin is not installed.")
        self._plugin_command(action, name)
        return "done"

    def _install(self, action: PluginAction, name: str) -> str:
        """Install from the list by name, or from a GitHub address."""
        if action == "add":
            target = github_target(name)
            if target is None:
                raise ExtensionError(
                    "Enter a GitHub address such as https://github.com/owner/repository."
                )
        else:
            target = next(
                (
                    str(plugin["target"])
                    for plugin in self._available()
                    if plugin["name"] == name
                ),
                None,
            )
            if target is None:
                raise ExtensionError("That plugin is not in the plugin list.")
        if shutil.which("git", path=_tool_environment()["PATH"]) is None:
            raise ExtensionError(
                "Plugins need Git. Install it from https://git-scm.com, restart "
                "OrbitDeck, then try again."
            )
        output = self._plugin_command("install", target, seconds=240.0)
        count = len(re.findall(r"^\s*\[ok\]", output, re.MULTILINE))
        return f"installed:{count}" if count else "done"

    def import_claude(self) -> str:
        """Let agy copy the plugins this user already has in Claude Code."""
        output = self._plugin_command("import", "claude", seconds=240.0)
        count = len(re.findall(r"^\s*\[ok\]", output, re.MULTILINE))
        return f"installed:{count}"

    # ---- tools ----

    def _read_tools(self) -> JsonObject:
        path = self._tools_path
        try:
            text = path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            return {}
        except OSError, ValueError:
            raise ExtensionError(f"Could not read {path}.") from None
        if not text.strip():
            return {}
        try:
            document = decode_json(text)
        except ValueError:
            document = None
        if not isinstance(document, dict) or not isinstance(
            document.get("mcpServers", {}), dict
        ):
            raise ExtensionError(
                f"Antigravity's tool list in {path} is not valid. Correct it there "
                "first; OrbitDeck will not overwrite it."
            )
        return document

    def _tools(self) -> dict[str, JsonObject]:
        servers = self._read_tools().get("mcpServers", {})
        assert isinstance(servers, dict)
        return {
            name: entry for name, entry in servers.items() if isinstance(entry, dict)
        }

    def _write_tool(self, name: str, entry: JsonObject | None) -> None:
        """Change one entry and keep everything else in the file as it is."""
        document = self._read_tools()
        servers = document.get("mcpServers", {})
        assert isinstance(servers, dict)
        servers = {key: value for key, value in servers.items() if key != name}
        if entry is not None:
            servers[name] = entry
        # Tool entries can hold keys, so only this user may read the file.
        atomic_write_text(
            self._tools_path,
            json.dumps({**document, "mcpServers": servers}, indent=2) + "\n",
            private=True,
        )

    def connect_app(self, app_id: str) -> str:
        """Add one app's tool and report whether it answers."""
        app = APPS_BY_ID.get(app_id)
        if app is None:
            raise ExtensionError("That app is not in the list.")
        environment = _tool_environment()
        if problem := _missing(app, environment["PATH"]):
            raise ExtensionError(problem)
        if app.server_name in self._tools():
            raise ExtensionError(f"{app.title} is already connected.")
        folder = self._work_dir / "tools" / app.app_id
        if app.runner == "npm":
            self._install_npm(app, folder)
        if app.prepare:
            prepared = self._run((app.runner, *app.prepare), seconds=180.0)
            if prepared.returncode != 0:
                raise ExtensionError(app.prepare_hint)
        self._write_tool(app.server_name, _tool_entry(app, environment, folder))
        return self.check_tool(app.server_name)

    def _install_npm(self, app: ExtensionApp, folder: Path) -> None:
        """Install once: npx would ask the registry again on every start."""
        folder.mkdir(parents=True, exist_ok=True)
        package, script = app.arguments
        command = ("npm", "install", "--no-fund", "--no-audit", "--prefix")
        result = self._run((*command, str(folder), package), seconds=300.0)
        if result.returncode != 0 or not (folder / script).is_file():
            raise ExtensionError(
                f"Could not download {app.title}. Check your internet connection "
                "and try again."
            )

    def check_tool(self, name: str) -> str:
        """Reach one tool now; the first start may download it."""
        entry = self._require_tool(name)
        environment = _tool_environment()
        url = entry.get("serverUrl") or entry.get("url")
        if url:
            headers = entry.get("headers")
            return mcp_probe.website_status(
                str(url),
                {key: str(value) for key, value in headers.items()}
                if isinstance(headers, dict)
                else {},
            )
        arguments = entry.get("args")
        variables = entry.get("env")
        command = [
            str(entry.get("command") or ""),
            *(map(str, arguments) if isinstance(arguments, list) else ()),
        ]
        added = {
            key: mcp_probe.expand(str(value), environment)
            for key, value in (variables.items() if isinstance(variables, dict) else ())
        }
        self._work_dir.mkdir(parents=True, exist_ok=True)
        answered = mcp_probe.answers(
            [mcp_probe.expand(part, environment) for part in command],
            {**environment, **added},
            folder=self._work_dir,
        )
        return "connected" if answered else "failed"

    def set_tool(self, name: str, *, enabled: bool) -> None:
        entry = self._require_tool(name)
        self._write_tool(name, {**entry, "disabled": not enabled})

    def remove_tool(self, name: str) -> None:
        self._require_tool(name)
        self._write_tool(name, None)

    def _require_tool(self, name: str) -> JsonObject:
        entry = self._tools().get(name) if _TOOL_NAME.fullmatch(name) else None
        if entry is None:
            raise ExtensionError("That tool is not in Antigravity's list.")
        return entry


def _length(value: JsonValue) -> int:
    return len(value) if isinstance(value, list) else 0


def _catalog_entry(entry: JsonObject) -> JsonObject | None:
    name = str(entry.get("name") or "")
    source = entry.get("source")
    folder: str | None = None
    ref = "main"
    if isinstance(source, str) and source.startswith("./"):
        repository, folder = f"https://github.com/{CATALOG_REPOSITORY}", source[2:]
    elif isinstance(source, dict) and source.get("source") in {"url", "git-subdir"}:
        repository = str(source.get("url") or "")
        folder = str(source["path"]).strip("/") if source.get("path") else None
        ref = str(source.get("ref") or "main")
    else:
        # A "command" source runs a program just to install; it is left out.
        return None
    repository = repository.removesuffix(".git").rstrip("/")
    target = github_target(
        f"{repository}/tree/{ref}/{folder}" if folder else repository
    )
    if not repository.startswith("https://") or target is None:
        return None
    if not _NAME.fullmatch(name):
        return None
    return {
        "name": name,
        "description": str(entry.get("description") or ""),
        "category": str(entry.get("category") or ""),
        "repository": "/".join(target.split("/")[3:5]),
        "target": target,
    }


def _tool_kind(entry: JsonObject) -> str:
    # Commands, addresses and headers can hold keys, so only the kind is shown.
    return "website" if entry.get("serverUrl") or entry.get("url") else "computer"


def _missing(app: ExtensionApp, path: str) -> str:
    if app.runner == "app" and roblox_command(os.environ) is None:
        return "Install Roblox Studio and open it once, then reload this page."
    if app.runner == "uvx" and shutil.which("uvx", path=path) is None:
        return "Run the OrbitDeck install command again: the uv program is missing."
    if app.runner == "npm" and None in (
        shutil.which("node", path=path),
        shutil.which("npm", path=path),
    ):
        return "Install Node.js from https://nodejs.org, then restart OrbitDeck."
    return ""


def _tool_entry(
    app: ExtensionApp, environment: Mapping[str, str], npm_folder: Path
) -> JsonObject:
    if app.runner == "url":
        return {"serverUrl": app.arguments[0]}
    if app.runner == "app":
        command = roblox_command(environment) or ()
    else:
        # Antigravity may not see the terminal's PATH, so store the full path.
        name = "node" if app.runner == "npm" else app.runner
        program = shutil.which(name, path=environment["PATH"]) or name
        arguments = app.arguments
        if app.runner == "npm":
            arguments = (str(npm_folder / app.arguments[1]),)
        command = (program, *arguments)
    entry: JsonObject = {"command": command[0], "args": list(command[1:])}
    if app.environment:
        entry["env"] = dict(app.environment)
    return entry


def _explain(error: str) -> str:
    if "could not read Username" in error or "not found" in error.lower():
        return "GitHub has no public repository at that address."
    if "Remote branch" in error or "could not detect plugin structure" in error:
        return "No Antigravity or Claude Code plugin was found at that address."
    if "git clone failed" in error:
        return "Could not download it. Check your internet connection and try again."
    return error[:400] or "agy could not finish this."
