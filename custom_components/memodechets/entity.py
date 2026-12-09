"""Common identity and coordinator lifecycle for MEMODéchets entities."""

from collections.abc import Callable, Iterable

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from . import MemodechetsConfigEntry
from .const import DOMAIN
from .models import CollectionType, Schedule


@callback
def async_add_collection_entities(
    entry: MemodechetsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    build_entities: Callable[[CollectionType], Iterable[Entity]],
    *,
    initial: tuple[Entity, ...] = (),
) -> None:
    """Add collection types as they appear, including after initial setup."""
    seen: set[str] = set()

    @callback
    def async_update_types() -> None:
        nonlocal initial
        entities = list(initial)
        initial = ()
        for collection_type in entry.runtime_data.data.collection_types:
            if collection_type.key not in seen:
                seen.add(collection_type.key)
                entities.extend(build_entities(collection_type))
        if entities:
            async_add_entities(entities)

    async_update_types()
    entry.async_on_unload(entry.runtime_data.async_add_listener(async_update_types))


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
