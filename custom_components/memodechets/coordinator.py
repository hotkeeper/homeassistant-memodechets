"""Share a live MEMODéchets schedule among a zone's entities."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import UPDATE_INTERVAL, ApiError, get_client, schedule_window
from .const import (
    CONF_COLLECTION_TYPES,
    CONF_EXCLUDED_TYPE_IDS,
    CONF_PAPER_ANNOTATIONS,
    CONF_ZONE,
    DOMAIN,
)
from .locations import LocationFormatError, Zone
from .models import CollectionType, Schedule
from .schedule import DEFAULT_PAPER_ANNOTATIONS, ScheduleFormatError, parse_schedule

_LOGGER = logging.getLogger(__name__)


class MemodechetsCoordinator(DataUpdateCoordinator[Schedule]):
    """Refresh the selected zone and apply its saved collection options."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry[DataUpdateCoordinator[Schedule]]
    ) -> None:
        """Configure one daily refresh for the zone."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} ({entry.title})",
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self._client = get_client(hass)
        self._zone = Zone(entry.title, entry.data[CONF_ZONE])
        self._paper = entry.data.get(CONF_PAPER_ANNOTATIONS, DEFAULT_PAPER_ANNOTATIONS)
        self._excluded = entry.data.get(CONF_EXCLUDED_TYPE_IDS, ())
        saved_types: dict[str, str] = entry.data.get(CONF_COLLECTION_TYPES, {})
        self._types = {
            key: CollectionType(key, label) for key, label in saved_types.items()
        }

    async def _async_update_data(self) -> Schedule:
        """Fetch and normalize the provider's latest schedule."""
        start, end = schedule_window()
        try:
            payload = await self._client.async_schedule(self._zone, start, end)
            schedule = parse_schedule(
                payload,
                start,
                end,
                paper_annotations=self._paper,
                excluded_type_ids=self._excluded,
            )
        except ApiError as err:
            raise UpdateFailed(str(err), retry_after=err.retry_after) from err
        except (LocationFormatError, ScheduleFormatError) as err:
            raise UpdateFailed("MEMODéchets returned an unexpected schedule") from err

        # Continue exposing established collection types during a valid empty period.
        self._types.update({item.key: item for item in schedule.collection_types})
        return Schedule(tuple(self._types.values()), schedule.collections)
