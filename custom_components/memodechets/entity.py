"""Common identity and coordinator lifecycle for MEMODéchets entities."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from . import DOMAIN, MemodechetsConfigEntry
from .models import Schedule


class MemodechetsEntity(CoordinatorEntity[DataUpdateCoordinator[Schedule]]):
    """An entity backed by the collection zone's shared schedule."""

    _attr_has_entity_name = True

    def __init__(self, entry: MemodechetsConfigEntry, key: str) -> None:
        """Give each entity a stable identity within its zone."""
        super().__init__(entry.runtime_data)
        zone_key = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{zone_key}:{key}"
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, zone_key)},
            name=entry.title,
        )
