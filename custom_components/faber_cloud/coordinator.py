"""Polling of the Faber cloud."""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    IF_DETAILS,
    IF_FEATURES,
    IF_MOTOR,
    IF_STATUS,
    FaberAuthError,
    FaberClient,
    FaberError,
)
from .const import (
    COMMAND_SETTLE_SECONDS,
    DOMAIN,
    LOGIN_RENEW_SECONDS,
    LOGIN_RETRY_SECONDS,
    SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type FaberConfigEntry = ConfigEntry[FaberCoordinator]


@dataclass
class Hood:
    """Everything known about one hood."""

    id: str
    name: str
    connected: bool
    model: str | None = None
    status: dict[str, Any] = field(default_factory=dict)
    features: dict[str, Any] = field(default_factory=dict)
    motor: dict[str, Any] = field(default_factory=dict)

    @property
    def speed(self) -> int:
        """Current motor speed."""
        return int((self.status.get("fan") or {}).get("speed") or 0)

    @property
    def mode(self) -> str | None:
        """Current operating mode."""
        return self.status.get("operatingStatus")

    def light_level(self, channel: str) -> int:
        """Current step of a light channel."""
        channels = (self.status.get("lights") or {}).get("channels") or {}
        return int((channels.get(channel) or {}).get("intensity") or 0)


class FaberCoordinator(DataUpdateCoordinator[dict[str, Hood]]):
    """Keeps the state of all hoods of one account."""

    config_entry: FaberConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: FaberConfigEntry, client: FaberClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
            # The cloud confirms a command only after the hood reports back.
            request_refresh_debouncer=Debouncer(
                hass, _LOGGER, cooldown=COMMAND_SETTLE_SECONDS, immediate=False
            ),
        )
        self.client = client
        self._static: dict[str, dict[str, Any]] = {}
        # Loading the hoods for the first time renews the login as well.
        self._renew_at = time.monotonic() + LOGIN_RENEW_SECONDS

    async def _async_renew_login(self) -> None:
        """Renew the login twice a day; a failure must not stop the hood."""
        if time.monotonic() < self._renew_at:
            return
        self._renew_at = time.monotonic() + LOGIN_RENEW_SECONDS
        try:
            await self.client.renew_login()
        except FaberAuthError:
            # Ask for a new sign-in while the control token may still work.
            self.config_entry.async_start_reauth(self.hass)
        except FaberError as err:
            _LOGGER.debug("Login renewal failed, trying again later: %s", err)
            self._renew_at = time.monotonic() + LOGIN_RETRY_SECONDS

    async def _async_update_data(self) -> dict[str, Hood]:
        await self._async_renew_login()
        try:
            if not self._static:
                for device_id in await self.client.get_device_ids():
                    self._static[device_id] = {
                        "features": await self.client.get_interface(
                            device_id, IF_FEATURES
                        ),
                        "motor": await self.client.get_interface(device_id, IF_MOTOR),
                        "model": (
                            await self.client.get_interface(device_id, IF_DETAILS)
                        ).get("modelLine"),
                    }
            hoods = {}
            for device_id, static in self._static.items():
                info = await self.client.get_device(device_id)
                hoods[device_id] = Hood(
                    id=device_id,
                    name=(info.get("aliases") or {}).get("name") or "Faber",
                    connected=bool(info.get("connected")),
                    status=await self.client.get_interface(device_id, IF_STATUS),
                    **static,
                )
            return hoods
        except FaberAuthError as err:
            self._static = {}
            raise ConfigEntryAuthFailed(str(err)) from err
        except FaberError as err:
            if self.data is None:
                self._static = {}
            raise UpdateFailed(str(err)) from err

    async def async_command(self, *commands: Any) -> None:
        """Run commands in order, then read the real state back."""
        try:
            for command in commands:
                await command
        except FaberError as err:
            raise HomeAssistantError(f"Faber Cloud: {err}") from err
        finally:
            for command in commands:
                command.close()
            await self.async_request_refresh()

    async def async_set_light(self, hood_id: str, channel: str, level: int) -> None:
        """Set a light channel and show the expected state."""
        await self.async_command(self.client.set_light(hood_id, channel, level))
        lights = self.data[hood_id].status.setdefault("lights", {})
        lights.setdefault("channels", {})[channel] = {"intensity": level}
        self.publish()

    @callback
    def publish(self) -> None:
        """Show the expected state until the next refresh."""
        self.async_update_listeners()
