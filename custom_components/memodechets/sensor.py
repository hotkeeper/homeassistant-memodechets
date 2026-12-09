"""Next collection dates and whole-day countdowns for each household type."""

from datetime import date, datetime, time, timedelta

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import UnitOfTime
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from . import MemodechetsConfigEntry
from .const import SWISS_TIME_ZONE
from .entity import MemodechetsEntity, async_add_collection_entities
from .models import CollectionType

SENSOR_DESCRIPTIONS = (
    SensorEntityDescription(
        key="next_collection",
        translation_key="next_collection",
        device_class=SensorDeviceClass.DATE,
    ),
    SensorEntityDescription(
        key="days_until_collection",
        translation_key="days_until_collection",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.DAYS,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MemodechetsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a date and countdown sensor for each household collection type."""
    async_add_collection_entities(
        entry,
        async_add_entities,
        lambda collection_type: (
            MemodechetsSensor(entry, collection_type, description)
            for description in SENSOR_DESCRIPTIONS
        ),
    )


class MemodechetsSensor(MemodechetsEntity, SensorEntity):
    """A next-date or countdown sensor using the Swiss collection day."""

    def __init__(
        self,
        entry: MemodechetsConfigEntry,
        collection_type: CollectionType,
        description: SensorEntityDescription,
    ) -> None:
        """Initialize the sensor for its collection type."""
        super().__init__(entry, f"sensor:{description.key}:{collection_type.key}")
        self.entity_description = description
        self._type_key = collection_type.key
        self._attr_translation_placeholders = {"collection": collection_type.label}
        self._cancel_rollover: CALLBACK_TYPE | None = None

    @property
    def native_value(self) -> date | int | None:
        """Return the next date or its distance from the current Swiss date."""
        today = dt_util.now(SWISS_TIME_ZONE).date()
        collection = self.coordinator.data.next_collection(today, self._type_key)
        if collection is None:
            return None
        if self.entity_description.device_class == SensorDeviceClass.DATE:
            return collection.day
        return (collection.day - today).days

    async def async_added_to_hass(self) -> None:
        """Start recalculating at Swiss midnight."""
        await super().async_added_to_hass()
        self._async_schedule_rollover()

    async def async_will_remove_from_hass(self) -> None:
        """Cancel the pending midnight update."""
        if self._cancel_rollover is not None:
            self._cancel_rollover()
        await super().async_will_remove_from_hass()

    @callback
    def _async_schedule_rollover(self) -> None:
        tomorrow = dt_util.now(SWISS_TIME_ZONE).date() + timedelta(days=1)
        midnight = datetime.combine(tomorrow, time.min, tzinfo=SWISS_TIME_ZONE)
        self._cancel_rollover = async_track_point_in_utc_time(
            self.hass, self._async_rollover, midnight
        )

    @callback
    def _async_rollover(self, _: datetime) -> None:
        self._async_schedule_rollover()
        self.async_write_ha_state()
