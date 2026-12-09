"""Set up and unload the MEMODéchets Home Assistant integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .coordinator import MemodechetsCoordinator
from .models import Schedule

PLATFORMS = (Platform.CALENDAR, Platform.SENSOR)

type MemodechetsConfigEntry = ConfigEntry[DataUpdateCoordinator[Schedule]]


async def async_setup_entry(hass: HomeAssistant, entry: MemodechetsConfigEntry) -> bool:
    """Fetch a first schedule before loading the calendar and sensor platforms."""
    coordinator = MemodechetsCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: MemodechetsConfigEntry
) -> bool:
    """Unload the entities and release their scheduled work."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
