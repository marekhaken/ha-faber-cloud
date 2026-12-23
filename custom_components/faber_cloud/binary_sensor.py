"""Hood connection."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FaberConfigEntry
from .entity import FaberEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FaberConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one connection sensor per hood."""
    coordinator = entry.runtime_data
    async_add_entities(
        FaberConnection(coordinator, hood_id, "connected")
        for hood_id in coordinator.data
    )


class FaberConnection(FaberEntity, BinarySensorEntity):
    """Whether the hood is connected to the cloud."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        """Known even when the hood is offline."""
        return self.coordinator.last_update_success

    @property
    def is_on(self) -> bool:
        """Online state."""
        return self.hood.connected
