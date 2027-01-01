"""Names shared by the native launcher, its build and the package must agree."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_build_defines_every_setting_the_launcher_requires() -> None:
    source = (ROOT / "scripts/macos/launcher.m").read_text("utf-8")
    builder = (ROOT / "scripts/build_macos_launcher.py").read_text("utf-8")
    required = set(re.findall(r"^#ifndef (\w+)", source, re.MULTILINE))
    assert required
    assert required == set(re.findall(r"-D(\w+)=", builder))


def test_packaged_update_commands_exist() -> None:
    project = (ROOT / "pyproject.toml").read_text("utf-8")
    scripts: list[str] = re.findall(r'^"(scripts/[^"]+)" = ', project, re.MULTILINE)
    assert scripts
    for source in scripts:
        assert (ROOT / source).is_file(), source
