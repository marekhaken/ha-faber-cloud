"""Hood lights."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import FaberConfigEntry, FaberCoordinator, Hood
from .entity import FaberEntity


BRIGHTNESS_CHANNEL = "1"
TINT_CHANNEL = "2"
# With this many steps or fewer, a list of levels replaces the slider.
MAX_LISTED_STEPS = 3


def has_tint(hood: Hood) -> bool:
    """Whether the hood has one light whose second channel sets the tint."""
    lights = hood.features.get("lights") or {}
    if not (lights.get("tunableWhite") or {}).get("enabled"):
        return False
    tint = (lights.get("channels") or {}).get(TINT_CHANNEL) or {}
    return int(tint.get("maxIntensity") or 0) > 0


def light_channels(hood: Hood) -> dict[str, dict[str, Any]]:
    """Channels that are lights of their own."""
    channels = (hood.features.get("lights") or {}).get("channels") or {}
    return {
        channel: info
        for channel, info in channels.items()
        if int(info.get("maxIntensity") or 0) > 0
        and not (channel == TINT_CHANNEL and has_tint(hood))
    }


def light_steps(hood: Hood, channel: str) -> dict[int, int]:
    """Map each step that gives light to its percentage."""
    info = light_channels(hood)[channel]
    maximum = int(info["maxIntensity"])
    even = {step: round(step * 100 / maximum) for step in range(1, maximum + 1)}
    if has_tint(hood):
        # Here the percentages describe the cold and warm LEDs, not the steps.
        return even
    intensities = info.get("intensities") or {}
    if not info.get("dimmerable"):
        return {maximum: 100}
    steps = {
        step: int((intensities.get(str(step)) or {}).get("percentage") or 0)
        for step in range(1, maximum + 1)
    }
    steps = {step: percent for step, percent in steps.items() if percent > 0}
    return steps or even


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FaberConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one light per channel, or one light in all if the other is its tint."""
    coordinator = entry.runtime_data
    registry = er.async_get(hass)
    entities = []
    for hood_id, hood in coordinator.data.items():
        if has_tint(hood) and (
            old := registry.async_get_entity_id(
                "light", DOMAIN, f"{hood_id}_light_{TINT_CHANNEL}"
            )
        ):
            registry.async_remove(old)  # version 0.1.0 showed the tint as a light
        entities += [
            FaberLight(coordinator, hood_id, channel) for channel in light_channels(hood)
        ]
    async_add_entities(entities)


class FaberLight(FaberEntity, LightEntity):
    """One light."""

    def __init__(
        self, coordinator: FaberCoordinator, hood_id: str, channel: str
    ) -> None:
        super().__init__(coordinator, hood_id, f"light_{channel}")
        self._channel = channel
        self._steps = light_steps(self.hood, channel)
        numbered = len(light_channels(self.hood)) > 1
        self._attr_translation_key = "light_channel" if numbered else "light"
        self._attr_translation_placeholders = {"channel": channel} if numbered else {}
        slider = len(self._steps) > MAX_LISTED_STEPS
        mode = ColorMode.BRIGHTNESS if slider else ColorMode.ONOFF
        self._attr_color_mode = mode
        self._attr_supported_color_modes = {mode}
        self._last_level = self.hood.light_level(channel) or max(self._steps)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._last_level = self.hood.light_level(self._channel) or self._last_level
        super()._handle_coordinator_update()

    @property
    def is_on(self) -> bool:
        """Whether the channel gives light."""
        return self.hood.light_level(self._channel) > 0

    @property
    def brightness(self) -> int | None:
        """Brightness of the current step."""
        level = self.hood.light_level(self._channel)
        if not level:
            return None
        return max(1, round(self._steps.get(level, 100) * 255 / 100))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Use the step nearest to the requested brightness, or the last one."""
        if ATTR_BRIGHTNESS in kwargs:
            wanted = kwargs[ATTR_BRIGHTNESS] * 100 / 255
            level = min(self._steps, key=lambda step: abs(self._steps[step] - wanted))
        elif self.is_on:
            return
        else:
            level = self._last_level
        await self.coordinator.async_set_light(self._hood_id, self._channel, level)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the channel off."""
        await self.coordinator.async_set_light(self._hood_id, self._channel, 0)
