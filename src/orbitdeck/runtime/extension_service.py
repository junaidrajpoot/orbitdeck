"""Serve plugin and tool actions to the Plugins page."""

import asyncio
from collections.abc import Callable
from functools import partial

from orbitdeck.application.errors import (
    ApplicationUnavailableError,
    InvalidRequestError,
)
from orbitdeck.config.paths import config_dir_path
from orbitdeck.core.async_tasks import run_sync_owned
from orbitdeck.core.json_types import JsonObject
from orbitdeck.harnesses.antigravity_extensions import (
    AntigravityExtensions,
    ExtensionError,
    PluginAction,
)


class ExtensionService:
    """Run one change at a time: each one rewrites a whole settings file."""

    def __init__(self) -> None:
        self._extensions = AntigravityExtensions(config_dir_path())
        self._changes = asyncio.Lock()

    async def overview(self) -> JsonObject:
        return await self._read(self._extensions.overview)

    async def search(self, query: str) -> JsonObject:
        return await self._read(partial(self._extensions.search, query))

    async def change_plugin(self, action: PluginAction, name: str) -> JsonObject:
        return await self._change(partial(self._extensions.change_plugin, action, name))

    async def import_claude(self) -> JsonObject:
        return await self._change(self._extensions.import_claude)

    async def connect_app(self, app_id: str) -> JsonObject:
        return await self._change(partial(self._extensions.connect_app, app_id))

    async def check_tool(self, name: str) -> JsonObject:
        return await self._change(partial(self._extensions.check_tool, name))

    async def set_tool(self, name: str, *, enabled: bool) -> JsonObject:
        return await self._change(
            partial(self._extensions.set_tool, name, enabled=enabled)
        )

    async def remove_tool(self, name: str) -> JsonObject:
        return await self._change(partial(self._extensions.remove_tool, name))

    async def _change(self, operation: Callable[[], str | None]) -> JsonObject:
        def operate() -> JsonObject:
            return {"status": operation() or "done"}

        async with self._changes:
            return await self._read(operate)

    async def _read(self, operation: Callable[[], JsonObject]) -> JsonObject:
        try:
            return await run_sync_owned(operation)
        except ExtensionError as error:
            raise InvalidRequestError(str(error)) from None
        except OSError:
            raise ApplicationUnavailableError(
                "Could not change Antigravity's files on this computer. Try again."
            ) from None
