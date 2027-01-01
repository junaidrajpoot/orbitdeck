"""Company logos for Antigravity's model menu, delivered as a small font.

Antigravity shows a model's name as plain text and draws no icon for added
models. A name that starts with one of this font's characters shows the logo.
The characters belong to no other font, so no other text changes.
"""

import os
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

from loguru import logger

_FILE_NAME = "OrbitDeckIcons.ttf"


def _target() -> Path | None:
    """The user's own font folder, on systems where the logos are known to show."""
    if sys.platform != "darwin":
        return None
    return Path.home() / "Library/Fonts" / _FILE_NAME


def _font() -> bytes:
    return files("orbitdeck").joinpath("assets", _FILE_NAME).read_bytes()


def installed() -> bool:
    target = _target()
    try:
        return target is not None and target.read_bytes() == _font()
    except OSError:
        return False


def install() -> bool:
    """Whether the logos can be used. Without them, names keep plain symbols."""
    target = _target()
    if target is None:
        return False
    if installed():
        return True
    temporary: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=target.parent, prefix=f".{_FILE_NAME}.", delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(_font())
        os.chmod(temporary, 0o644)
        temporary.replace(target)
    except OSError as exc:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        logger.warning("Could not install the logo font: {}", type(exc).__name__)
        return False
    return True


def remove() -> None:
    """Delete only the exact file OrbitDeck ships."""
    target = _target()
    if target is None or not installed():
        return
    try:
        target.unlink()
    except OSError as exc:
        logger.warning("Could not remove the logo font: {}", type(exc).__name__)
