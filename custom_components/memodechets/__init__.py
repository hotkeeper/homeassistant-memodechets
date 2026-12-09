"""Shared types for the MEMODéchets Home Assistant integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .models import Schedule

DOMAIN = "memodechets"

type MemodechetsConfigEntry = ConfigEntry[DataUpdateCoordinator[Schedule]]
