"""Hood motor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.percentage import (
    ordered_list_item_to_percentage,
    percentage_to_ordered_list_item,
)

from .const import (
    MODE_24H,
    MODE_AUTO,
    MODE_DELAY,
    MODE_INTENSIVE_1,
    MODE_INTENSIVE_2,
    MODE_NORMAL,
    MODE_STANDBY,
)
from .coordinator import FaberConfigEntry, FaberCoordinator, Hood
from .entity import FaberEntity

DEFAULT_MAX_SPEED = 3


def normal_speeds(hood: Hood) -> list[int]:
    """Speeds the app offers on its slider: all but the intensive ones."""
    maximum = int(hood.motor.get("maxFanSpeed") or DEFAULT_MAX_SPEED)
    intensive = {
        item.get("speed") for item in (hood.motor.get("intensive") or {}).values()
    }
    speeds = [speed for speed in range(1, maximum + 1) if speed not in intensive]
    return speeds or [1]


def supported_modes(hood: Hood) -> list[str]:
    """Special modes this hood reports."""
    modes = []
    intensive = hood.motor.get("intensive") or {}
    if "1" in intensive:
        modes.append(MODE_INTENSIVE_1)
    if "2" in intensive:
        modes.append(MODE_INTENSIVE_2)
    if hood.motor.get("mode24h"):
        modes.append(MODE_24H)
    if (hood.features.get("auxiliary") or {}).get("autoAQSSupport"):
        modes.append(MODE_AUTO)
    if hood.motor.get("delay"):
        modes.append(MODE_DELAY)
    return modes


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FaberConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one fan per hood."""
    coordinator = entry.runtime_data
    async_add_entities(FaberFan(coordinator, hood_id) for hood_id in coordinator.data)


class FaberFan(FaberEntity, FanEntity):
    """The extractor motor."""

    _attr_name = None
    _attr_translation_key = "hood"

    def __init__(self, coordinator: FaberCoordinator, hood_id: str) -> None:
        super().__init__(coordinator, hood_id, "fan")
        self._speeds = normal_speeds(self.hood)
        self._attr_speed_count = len(self._speeds)
        self._attr_preset_modes = supported_modes(self.hood)
        self._attr_supported_features = (
            FanEntityFeature.SET_SPEED
            | FanEntityFeature.TURN_ON
            | FanEntityFeature.TURN_OFF
        )
        if self._attr_preset_modes:
            self._attr_supported_features |= FanEntityFeature.PRESET_MODE

    @property
    def is_on(self) -> bool:
        """Running, or in a mode that runs the motor by itself."""
        return self.hood.speed > 0 or self.hood.mode not in (
            None,
            MODE_NORMAL,
            MODE_STANDBY,
        )

    @property
    def percentage(self) -> int:
        """Speed as a percentage of the normal range."""
        speed = self.hood.speed
        if speed == 0:
            return 0
        if speed not in self._speeds:
            return 100
        return ordered_list_item_to_percentage(self._speeds, speed)

    @property
    def preset_mode(self) -> str | None:
        """Active special mode."""
        mode = self.hood.mode
        return mode if mode in (self.preset_modes or []) else None

    async def _set_speed(self, speed: int) -> None:
        hood = self.hood
        client = self.coordinator.client
        commands = []
        if hood.mode not in (None, MODE_NORMAL):
            commands.append(client.set_mode(hood.id, MODE_NORMAL))
        commands.append(client.set_fan_speed(hood.id, speed))
        await self.coordinator.async_command(*commands)
        hood.status["operatingStatus"] = MODE_NORMAL
        hood.status["fan"] = {"speed": speed}
        self.coordinator.publish()

    async def async_set_percentage(self, percentage: int) -> None:
        """Set the speed; 0 stops the motor."""
        await self._set_speed(
            percentage_to_ordered_list_item(self._speeds, percentage)
            if percentage
            else 0
        )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Start a special mode."""
        hood = self.hood
        await self.coordinator.async_command(
            self.coordinator.client.set_mode(hood.id, preset_mode)
        )
        hood.status["operatingStatus"] = preset_mode
        self.coordinator.publish()

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Start the motor, at the lowest speed unless told otherwise."""
        if preset_mode:
            await self.async_set_preset_mode(preset_mode)
        elif percentage is not None:
            await self.async_set_percentage(percentage)
        else:
            await self._set_speed(self._speeds[0])

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop the motor."""
        await self._set_speed(0)
