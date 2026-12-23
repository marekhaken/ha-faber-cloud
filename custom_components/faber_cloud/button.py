"""Filter countdown reset."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FaberConfigEntry, FaberCoordinator
from .entity import FaberEntity
from .sensor import FILTERS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FaberConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a reset button for each reported filter."""
    coordinator = entry.runtime_data
    async_add_entities(
        FaberFilterReset(coordinator, hood_id, filter_type)
        for hood_id, hood in coordinator.data.items()
        for filter_type in FILTERS
        if filter_type in (hood.status.get("filters") or {})
    )


class FaberFilterReset(FaberEntity, ButtonEntity):
    """Press after cleaning or replacing a filter."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, coordinator: FaberCoordinator, hood_id: str, filter_type: str
    ) -> None:
        super().__init__(coordinator, hood_id, f"reset_{filter_type}")
        self._filter_type = filter_type
        self._attr_translation_key = f"reset_{FILTERS[filter_type]}"

    async def async_press(self) -> None:
        """Restart the countdown."""
        await self.coordinator.async_command(
            self.coordinator.client.reset_filter(self._hood_id, self._filter_type)
        )
