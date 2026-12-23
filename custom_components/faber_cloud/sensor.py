"""Filter life."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FaberConfigEntry, FaberCoordinator
from .entity import FaberEntity

FILTERS = {"fg": "grease_filter", "fc": "carbon_filter"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FaberConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the filters that the hood reports."""
    coordinator = entry.runtime_data
    async_add_entities(
        FaberFilterSensor(coordinator, hood_id, filter_type)
        for hood_id, hood in coordinator.data.items()
        for filter_type in FILTERS
        if filter_type in (hood.status.get("filters") or {})
    )


class FaberFilterSensor(FaberEntity, SensorEntity):
    """Hours until a filter needs care."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self, coordinator: FaberCoordinator, hood_id: str, filter_type: str
    ) -> None:
        super().__init__(coordinator, hood_id, f"filter_{filter_type}")
        self._filter_type = filter_type
        self._attr_translation_key = FILTERS[filter_type]

    @property
    def native_value(self) -> int | None:
        """Remaining hours."""
        filters = self.hood.status.get("filters") or {}
        return (filters.get(self._filter_type) or {}).get("hoursUntilReplacement")
