"""Read-only calendars backed by the zone's schedule snapshot."""

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import MemodechetsConfigEntry
from .entity import MemodechetsEntity
from .models import Collection, CollectionType


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MemodechetsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the combined calendar and one for each household collection type."""
    async_add_entities(
        [
            MemodechetsCalendar(entry),
            *(
                MemodechetsCalendar(entry, collection_type)
                for collection_type in entry.runtime_data.data.collection_types
            ),
        ]
    )


def _calendar_event(collection: Collection) -> CalendarEvent:
    return CalendarEvent(
        start=collection.day,
        end=collection.day + timedelta(days=1),
        summary=collection.summary,
        description=collection.description,
        uid=collection.uid,
    )


class MemodechetsCalendar(MemodechetsEntity, CalendarEntity):
    """A combined or per-type calendar."""

    def __init__(
        self,
        entry: MemodechetsConfigEntry,
        collection_type: CollectionType | None = None,
    ) -> None:
        """Set up the calendar's identity and collection filter."""
        if collection_type is None:
            super().__init__(entry, "calendar:all")
            self._type_key = None
            self._attr_translation_key = "all_collections"
        else:
            super().__init__(entry, f"calendar:type:{collection_type.key}")
            self._type_key = collection_type.key
            self._attr_translation_key = "collection_type"
            self._attr_translation_placeholders = {"collection": collection_type.label}

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next all-day event in Home Assistant's timezone."""
        if not self.available:
            return None
        collection = self.coordinator.data.next_collection(
            dt_util.now().date(), self._type_key
        )
        return _calendar_event(collection) if collection is not None else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return events overlapping the requested range in chronological order."""
        start = dt_util.as_utc(start_date)
        end = dt_util.as_utc(end_date)
        if not self.available or end <= start:
            return []

        events = []
        for collection in self.coordinator.data.collections:
            if self._type_key is not None and collection.type_key != self._type_key:
                continue
            event = _calendar_event(collection)
            event_start = dt_util.as_utc(event.start_datetime_local)
            event_end = dt_util.as_utc(event.end_datetime_local)
            if event_start < end and start < event_end:
                events.append(event)
        return events
