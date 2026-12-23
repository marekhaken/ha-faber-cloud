"""Common parts of Faber entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import FaberCoordinator, Hood


class FaberEntity(CoordinatorEntity[FaberCoordinator]):
    """An entity that belongs to a hood."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FaberCoordinator, hood_id: str, key: str) -> None:
        super().__init__(coordinator)
        self._hood_id = hood_id
        self._attr_unique_id = f"{hood_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, hood_id)},
            manufacturer="Faber",
            name=self.hood.name,
            model=self.hood.model,
        )

    @property
    def hood(self) -> Hood:
        """The hood's latest state."""
        return self.coordinator.data[self._hood_id]

    @property
    def available(self) -> bool:
        """The cloud works and the hood is online."""
        return super().available and self.hood.connected
