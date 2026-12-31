"""Save the usage totals beside the settings, so a restart keeps them."""

import asyncio
import json
import os
from pathlib import Path

from loguru import logger

from orbitdeck.application.usage import UsageLedger
from orbitdeck.config.paths import usage_path
from orbitdeck.core.json_types import load_json_value

SAVE_INTERVAL_SECONDS = 20.0


class UsageStore:
    def __init__(self, ledger: UsageLedger, path: Path | None = None) -> None:
        self._ledger = ledger
        self._path = path
        self._saved_revision = ledger.revision
        self._loaded = False

    @property
    def path(self) -> Path:
        return self._path or usage_path()

    def load(self) -> None:
        """Read earlier totals once; a damaged file only loses its history."""
        if self._loaded:
            return
        self._loaded = True
        try:
            self._ledger.load(load_json_value(self.path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            return
        except (OSError, ValueError) as exc:
            logger.warning("Could not read token usage: {}", type(exc).__name__)

    def save(self) -> None:
        revision = self._ledger.revision
        if not self._loaded or revision == self._saved_revision:
            return
        temporary = self.path.with_suffix(".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(self._ledger.dump()), encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError as exc:
            logger.warning("Could not save token usage: {}", type(exc).__name__)
            return
        self._saved_revision = revision

    async def run(self) -> None:
        await asyncio.to_thread(self.load)
        while True:
            await asyncio.sleep(SAVE_INTERVAL_SECONDS)
            self.save()
