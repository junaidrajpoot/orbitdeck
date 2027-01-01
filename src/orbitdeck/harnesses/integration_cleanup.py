"""Disconnect Antigravity before removing OrbitDeck's installed commands."""

from orbitdeck.config.paths import antigravity_connection_path

from . import antigravity_integration, logo_font


class IntegrationCleanupError(RuntimeError):
    """The connection cannot safely be removed before uninstalling."""


def disconnect_integrations() -> None:
    """Restore Antigravity's config without starting a server.

    A failure leaves the installed tool and its record in place, so uninstall
    can be retried.
    """
    record = antigravity_connection_path()
    try:
        if record.exists():
            antigravity_integration.disconnect(
                antigravity_integration.config_path(), record
            )
        logo_font.remove()
    except OSError, ValueError:
        raise IntegrationCleanupError(
            "Could not disconnect Antigravity. Check ~/.gemini/config/config.json "
            "and its permissions, quit Antigravity, then retry. OrbitDeck and its "
            "record of your earlier settings were not removed."
        ) from None
