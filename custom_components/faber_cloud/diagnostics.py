"""Downloadable diagnostics without tokens or device IDs."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import FaberConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FaberConfigEntry
) -> dict[str, Any]:
    """Return what the hoods report."""
    return {
        "token_lifetimes_seconds": entry.runtime_data.client.token_lifetimes,
        "hoods": [
            {
                "model": hood.model,
                "connected": hood.connected,
                "status": hood.status,
                "features": hood.features,
                "motor": hood.motor,
            }
            for hood in entry.runtime_data.data.values()
        ]
    }
