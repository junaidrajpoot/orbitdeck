import pytest

from smoke.lib.child_process import (
    cmd_od_server,
)
from smoke.lib.config import SmokeConfig
from smoke.lib.server import start_server

pytestmark = [pytest.mark.live, pytest.mark.smoke_target("cli")]


def test_od_server_entrypoint_starts_server(smoke_config: SmokeConfig) -> None:
    with start_server(
        smoke_config,
        command=cmd_od_server(),
        env_overrides={},
        name="entrypoint",
    ) as server:
        assert server.process.poll() is None
