"""Exercise the entity platforms against Home Assistant with synthetic data."""

import logging
from datetime import UTC, date, datetime
from typing import cast
from unittest.mock import AsyncMock, Mock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (  # type: ignore[import-untyped]
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.memodechets import MemodechetsConfigEntry
from custom_components.memodechets.calendar import (
    MemodechetsCalendar,
)
from custom_components.memodechets.calendar import async_setup_entry as setup_calendars
from custom_components.memodechets.const import DOMAIN
from custom_components.memodechets.models import Collection, CollectionType, Schedule
from custom_components.memodechets.sensor import (
    SENSOR_DESCRIPTIONS,
    MemodechetsSensor,
)
from custom_components.memodechets.sensor import async_setup_entry as setup_sensors

PAPER = CollectionType("paper", "Paper")
GLASS = CollectionType("glass", "Glass")
TODAY = date(2026, 3, 29)
LATER = date(2026, 4, 2)
SCHEDULE = Schedule(
    (PAPER, GLASS),
    (
        Collection("paper-1", PAPER.key, TODAY, "Paper"),
        Collection("glass-1", GLASS.key, TODAY, "Glass"),
        Collection("paper-2", PAPER.key, LATER, "Paper"),
    ),
)


@pytest.fixture
async def entry(hass: HomeAssistant) -> MemodechetsConfigEntry:
    """Create an entry backed by a real coordinator with a mocked fetch."""
    config_entry = MockConfigEntry(domain=DOMAIN, title="Example zone", unique_id="m:z")
    config_entry.add_to_hass(hass)
    coordinator = DataUpdateCoordinator[Schedule](
        hass,
        logging.getLogger(__name__),
        config_entry=config_entry,
        name=DOMAIN,
        update_method=AsyncMock(return_value=SCHEDULE),
    )
    config_entry.runtime_data = coordinator
    await coordinator.async_refresh()
    return cast(MemodechetsConfigEntry, config_entry)


async def test_calendar_range(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    entry: MemodechetsConfigEntry,
) -> None:
    """Combine collection types, retain same-day events, and use exclusive bounds."""
    local_zone = dt_util.DEFAULT_TIME_ZONE
    freezer.move_to(datetime(2026, 3, 29, 8, tzinfo=local_zone))
    add_entities = Mock()
    await setup_calendars(hass, entry, add_entities)
    combined, glass, paper = add_entities.call_args.args[0]

    assert not combined.supported_features
    assert combined.event.uid == "glass-1"
    assert paper.event.uid == "paper-1"
    assert glass.event.uid == "glass-1"
    start = datetime(2026, 3, 29, 12, tzinfo=local_zone).astimezone(UTC)
    end = datetime(2026, 4, 2, tzinfo=local_zone)
    events = await combined.async_get_events(hass, start, end)

    assert [event.uid for event in events] == ["glass-1", "paper-1"]
    assert all(
        event.start == TODAY and event.end == date(2026, 3, 30) for event in events
    )
    assert [event.uid for event in await paper.async_get_events(hass, start, end)] == [
        "paper-1"
    ]
    assert await combined.async_get_events(hass, start, start) == []
    assert (
        await combined.async_get_events(
            hass,
            datetime(2026, 3, 28, tzinfo=local_zone),
            datetime(2026, 3, 29, tzinfo=local_zone),
        )
        == []
    )


async def test_sensors_follow_swiss_midnight(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, entry: MemodechetsConfigEntry
) -> None:
    """Roll over on the Swiss DST change and clean up the pending timer."""
    add_entities = Mock()
    await setup_sensors(hass, entry, add_entities)
    sensors = list(add_entities.call_args.args[0])
    assert len({sensor.unique_id for sensor in sensors}) == 4
    glass_date, _, paper_date, paper_countdown = sensors
    freezer.move_to(datetime(2026, 3, 29, 21, 59, tzinfo=UTC))
    assert paper_date.native_value == TODAY
    assert paper_countdown.native_value == 0
    assert glass_date.native_value == TODAY
    update = entry.runtime_data.update_method
    assert isinstance(update, AsyncMock)

    paper_countdown.hass = hass
    with patch.object(paper_countdown, "async_write_ha_state") as write_state:
        await paper_countdown.async_added_to_hass()
        pre_midnight = datetime(2026, 3, 29, 21, 59, 59, tzinfo=UTC)
        freezer.move_to(pre_midnight)
        async_fire_time_changed(hass, pre_midnight)
        await hass.async_block_till_done()
        write_state.assert_not_called()

        midnight = datetime(2026, 3, 29, 22, tzinfo=UTC)
        freezer.move_to(midnight)
        async_fire_time_changed(hass, midnight)
        await hass.async_block_till_done()
        write_state.assert_called_once()
        update.assert_awaited_once()
        assert paper_date.native_value == LATER
        assert paper_countdown.native_value == 3
        assert glass_date.native_value is None

        await paper_countdown.async_will_remove_from_hass()
        following_midnight = datetime(2026, 3, 30, 22, tzinfo=UTC)
        freezer.move_to(following_midnight)
        async_fire_time_changed(hass, following_midnight)
        await hass.async_block_till_done()
        write_state.assert_called_once()


async def test_platforms_recover_after_failed_refresh(
    freezer: FrozenDateTimeFactory, entry: MemodechetsConfigEntry
) -> None:
    """A failure makes both platforms unavailable and an empty schedule recovers."""
    freezer.move_to(datetime(2026, 3, 29, 8, tzinfo=UTC))
    calendar = MemodechetsCalendar(entry)
    sensor = MemodechetsSensor(entry, PAPER, SENSOR_DESCRIPTIONS[0])
    coordinator = entry.runtime_data
    coordinator.update_method = AsyncMock(
        side_effect=[UpdateFailed("temporary failure"), Schedule((PAPER, GLASS), ())]
    )

    assert calendar.available and sensor.available
    assert calendar.event is not None
    assert sensor.native_value == TODAY
    await coordinator.async_refresh()
    assert not calendar.available and not sensor.available
    await coordinator.async_refresh()
    assert calendar.available and sensor.available
    assert calendar.event is None
    assert sensor.native_value is None
