"""The logo font is added for a connected Mac and removed with the connection."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from orbitdeck.application.ports import ModelCatalogSnapshot
from orbitdeck.config.loader import settings_from_env
from orbitdeck.config.paths import antigravity_connection_path
from orbitdeck.config.settings import Settings
from orbitdeck.harnesses import antigravity_integration as antigravity
from orbitdeck.harnesses import logo_font
from orbitdeck.harnesses.integration_cleanup import disconnect_integrations
from orbitdeck.runtime.integration_service import AntigravityCatalogPublisher

CLAUDE_LOGO = "\U0001cc22 Claude Opus 5.6"
CLAUDE_SYMBOL = "✴️ Claude Opus 5.6"


@pytest.fixture
def target(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    path = tmp_path / "Library/Fonts/OrbitDeckIcons.ttf"
    monkeypatch.setattr(logo_font, "_target", lambda: path)
    return path


def _settings(**values: str) -> Settings:
    return settings_from_env(
        {"MODEL": "nvidia_nim/one", "ANTHROPIC_AUTH_TOKEN": "token", **values}
    )


def _publish(settings: Settings) -> str:
    AntigravityCatalogPublisher().publish(ModelCatalogSnapshot(settings, ()))
    return antigravity.config_path().read_text(encoding="utf-8")


def _connect() -> None:
    antigravity.connect(
        antigravity.config_path(), antigravity_connection_path(), "http://x", "t", {}
    )


def test_font_installs_once_and_removes_itself(target: Path) -> None:
    assert not logo_font.installed()
    assert logo_font.install()
    before = target.stat().st_mtime_ns
    assert logo_font.install()
    assert target.stat().st_mtime_ns == before
    assert list(target.parent.iterdir()) == [target]
    logo_font.remove()
    assert not target.exists()


def test_a_different_font_file_is_never_deleted(target: Path) -> None:
    target.parent.mkdir(parents=True)
    target.write_bytes(b"someone else's")
    logo_font.remove()
    assert target.read_bytes() == b"someone else's"


def test_connected_menu_gets_logos(target: Path) -> None:
    _connect()
    assert CLAUDE_LOGO in _publish(_settings())
    assert target.exists()
    disconnect_integrations()
    assert not target.exists()


def test_nothing_is_added_while_disconnected(target: Path) -> None:
    AntigravityCatalogPublisher().publish(ModelCatalogSnapshot(_settings(), ()))
    assert not target.exists()


def test_plain_names_need_no_font(target: Path) -> None:
    _connect()
    text = _publish(_settings(LINEUP_SYMBOLS="false"))
    assert '"Claude Opus 5.6"' in text
    assert not target.exists()


def test_symbols_stay_when_the_font_cannot_be_added(
    target: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "replace", MagicMock(side_effect=PermissionError))
    assert not logo_font.install()
    assert list(target.parent.iterdir()) == []


def test_other_systems_keep_symbols() -> None:
    _connect()
    assert CLAUDE_SYMBOL in _publish(_settings())
