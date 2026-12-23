"""Light level and tint as lists of the values the hood really has."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FaberConfigEntry, FaberCoordinator
from .entity import FaberEntity
from .light import (
    BRIGHTNESS_CHANNEL,
    MAX_LISTED_STEPS,
    TINT_CHANNEL,
    has_tint,
    light_channels,
    light_steps,
)

LEVEL_NAMES = {2: ["medium", "high"], 3: ["low", "medium", "high"]}
TINT_NAMES = {
    2: ["cold", "warm"],
    3: ["cold", "neutral", "warm"],
    4: ["very_cold", "cold", "warm", "very_warm"],
    5: ["very_cold", "cold", "neutral", "warm", "very_warm"],
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FaberConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the lists each hood needs."""
    coordinator = entry.runtime_data
    entities: list[FaberSelect] = []
    for hood_id, hood in coordinator.data.items():
        entities += [
            FaberLightLevel(coordinator, hood_id, channel)
            for channel in light_channels(hood)
            if 1 < len(light_steps(hood, channel)) <= MAX_LISTED_STEPS
        ]
        if has_tint(hood):
            entities.append(FaberLightTint(coordinator, hood_id))
    async_add_entities(entities)


class FaberSelect(FaberEntity, SelectEntity):
    """A light channel shown as a list."""

    _channel: str
    _values: dict[str, int]

    @property
    def options(self) -> list[str]:
        """Names of the values."""
        return list(self._values)

    @property
    def current_option(self) -> str | None:
        """Name of the current value."""
        level = self.hood.light_level(self._channel)
        return next((name for name, step in self._values.items() if step == level), None)

    async def async_select_option(self, option: str) -> None:
        """Send the chosen value."""
        await self.coordinator.async_set_light(
            self._hood_id, self._channel, self._values[option]
        )


class FaberLightLevel(FaberSelect):
    """Off and the few levels the light has."""

    def __init__(
        self, coordinator: FaberCoordinator, hood_id: str, channel: str
    ) -> None:
        super().__init__(coordinator, hood_id, f"light_{channel}_level")
        self._channel = channel
        steps = list(light_steps(self.hood, channel))
        self._values = {"off": 0, **dict(zip(LEVEL_NAMES[len(steps)], steps))}
        numbered = len(light_channels(self.hood)) > 1
        self._attr_translation_key = "light_channel_level" if numbered else "light_level"
        self._attr_translation_placeholders = {"channel": channel} if numbered else {}


class FaberLightTint(FaberSelect):
    """Tint from the coldest (0) to the warmest."""

    _attr_translation_key = "light_tint"
    _channel = TINT_CHANNEL

    def __init__(self, coordinator: FaberCoordinator, hood_id: str) -> None:
        super().__init__(coordinator, hood_id, "light_tint")
        channel = self.hood.features["lights"]["channels"][TINT_CHANNEL]
        count = int(channel["maxIntensity"]) + 1
        names = TINT_NAMES.get(count) or [str(step + 1) for step in range(count)]
        self._values = {name: step for step, name in enumerate(names)}

    @property
    def available(self) -> bool:
        """Like in the Faber app, the tint can be set only while the light is on."""
        return super().available and self.hood.light_level(BRIGHTNESS_CHANNEL) > 0
