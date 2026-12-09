"""Exercise the live HTTP connector with mocked provider responses."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import SelectSelector
from pytest_homeassistant.test_util.aiohttp import (  # type: ignore[import-untyped]
    AiohttpClientMocker,
)
from yarl import URL

from custom_components.memodechets.api import ApiError, get_client, schedule_window
from custom_components.memodechets.const import (
    CONF_EXCLUDED_TYPE_IDS,
    CONF_MUNICIPALITY,
    CONF_PAPER_ANNOTATIONS,
    CONF_ZONE,
    DOMAIN,
)
from custom_components.memodechets.locations import Zone

BASE = "https://www.memodechets.ch"
ZONE = Zone("Givisiez", "Givisiez")
PAGE = BASE + ZONE.calendar_path
CALENDAR_HTML = 'events: "/Main/Tournees/4178?__Language__=FR",'


def _schedule_url(start: date, end: date, schedule_id: str = "4178") -> URL:
    return URL(f"{BASE}/Main/Tournees/{schedule_id}").with_query(
        {"__Language__": "DE", "start": start.isoformat(), "end": end.isoformat()}
    )


async def test_live_setup_refresh_and_unload(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Run setup, entity creation, failure, recovery, and unload via Home Assistant."""
    freezer.move_to(datetime(2026, 12, 9, 12, tzinfo=UTC))
    start, end = schedule_window()
    endpoint = _schedule_url(start, end)
    fixture = Path(__file__).parent / "fixtures" / "tournees_de.json"
    rows = json.loads(fixture.read_text(encoding="utf-8"))
    rows.append(
        {"title": "Hauskehricht", "TypeDechetId": 98, "start": "2026-12-14 08:00Z"}
    )
    aioclient_mock.get(
        BASE + "/FR/Cities.json",
        json=[
            {"Name": ZONE.name, "Url": "/MemoDechets/Givisiez", "MetaDatas": "Givisiez"}
        ],
    )
    aioclient_mock.get(PAGE, text=CALENDAR_HTML)
    aioclient_mock.get(endpoint, json=rows)

    flow = hass.config_entries.flow
    step = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert step["step_id"] == "user"
    step = await flow.async_configure(step["flow_id"], {CONF_MUNICIPALITY: "0"})
    step = await flow.async_configure(step["flow_id"], {CONF_ZONE: ZONE.slug})
    assert step["step_id"] == "filters"
    result = await flow.async_configure(
        step["flow_id"], {CONF_EXCLUDED_TYPE_IDS: ["98"]}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.state is ConfigEntryState.LOADED

    registry = er.async_get(hass)
    date_entity = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{ZONE.slug}:sensor:next_collection:11"
    )
    assert date_entity is not None
    assert (state := hass.states.get(date_entity)) is not None
    assert state.state == "2026-12-14"
    assert len(hass.states.async_all("calendar")) == 3
    assert (
        registry.async_get_entity_id(
            "sensor", DOMAIN, f"{ZONE.slug}:sensor:next_collection:98"
        )
        is None
    )

    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE, text=CALENDAR_HTML)
    aioclient_mock.get(endpoint, status=503)
    await entry.runtime_data.async_refresh()
    assert (state := hass.states.get(date_entity)) is not None
    assert state.state == "unavailable"

    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE, text=CALENDAR_HTML)
    aioclient_mock.get(endpoint, json=[])
    await entry.runtime_data.async_refresh()
    assert (state := hass.states.get(date_entity)) is not None
    assert state.state == "unknown"

    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE, text=CALENDAR_HTML.replace("4178", "5001"))
    aioclient_mock.get(
        _schedule_url(start, end, "5001"),
        json=[{"title": "Glas", "TypeDechetId": 123, "start": "2026-12-17 07:00Z"}],
    )
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    glass_entity = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{ZONE.slug}:sensor:next_collection:123"
    )
    assert glass_entity is not None
    assert (state := hass.states.get(glass_entity)) is not None
    assert state.state == "2026-12-17"

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.config_entries.async_get_entry(entry.entry_id) is entry
    assert (restored := hass.states.get(date_entity)) is not None
    assert restored.state == "unavailable"
    assert restored.attributes["restored"] is True

    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE, text=CALENDAR_HTML)
    aioclient_mock.get(endpoint, json=[])
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert (state := hass.states.get(date_entity)) is not None
    assert state.state == "unknown"
    assert not state.attributes.get("restored", False)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_setup_dudingen(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Follow the Düdingen landing page and set up a published zone."""
    freezer.move_to(datetime(2026, 12, 9, 12, tzinfo=UTC))
    fixtures = Path(__file__).parent / "fixtures"
    aioclient_mock.get(
        BASE + "/FR/Cities.json",
        json=[
            {
                "Name": "Düdingen",
                "Url": "/Commune/Dudingen",
                "MetaDatas": "Dudingen 3186 Dudingen",
            }
        ],
    )
    municipality_url = BASE + "/Commune/Dudingen"
    aioclient_mock.get(municipality_url, status=503)
    flow = hass.config_entries.flow
    step = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert len(aioclient_mock.mock_calls) == 1
    step = await flow.async_configure(step["flow_id"], {CONF_MUNICIPALITY: "0"})
    assert step["errors"] == {"base": "cannot_load_zones"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        municipality_url, text=(fixtures / "commune_dudingen.html").read_text()
    )
    aioclient_mock.get(
        BASE + "/MemoDechets/Calendrier/Dudingen-Zone-3",
        text=CALENDAR_HTML.replace("4178", "4164"),
    )
    aioclient_mock.get(
        _schedule_url(*schedule_window(), schedule_id="4164"),
        json=json.loads((fixtures / "tournees_dudingen_zone_3_de.json").read_text()),
    )
    step = await flow.async_configure(step["flow_id"], {CONF_MUNICIPALITY: "0"})
    assert step["step_id"] == "zone"
    schema = step["data_schema"]
    assert schema is not None
    selector = next(iter(schema.schema.values()))
    assert isinstance(selector, SelectSelector)
    assert selector.config["options"] == [
        {"value": "Dudingen-Zone-2", "label": "Düdingen - Zone 2"},
        {"value": "Dudingen-Zone-3", "label": "Düdingen - Zone 3"},
        {"value": "Dudingen-Zone-4", "label": "Düdingen - Zone 4"},
        {"value": "Dudingen-Zonen-1-4", "label": "Düdingen - Zonen 1 - 4"},
    ]
    step = await flow.async_configure(step["flow_id"], {CONF_ZONE: "Dudingen-Zone-3"})
    assert step["step_id"] == "filters"
    result = await flow.async_configure(step["flow_id"], {})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data[CONF_MUNICIPALITY] == "Düdingen"
    assert entry.data[CONF_PAPER_ANNOTATIONS] == ["Altpapier und Karton (Haushalte)"]
    assert [event.day for event in entry.runtime_data.data.collections] == [
        date(2026, 12, 14)
    ]
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("response", ["timeout", "malformed", "rate_limited"])
async def test_http_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, response: str
) -> None:
    """Translate transport errors and enforce server rate limits across requests."""
    url = BASE + "/FR/Cities.json"
    client = get_client(hass)
    if response == "timeout":
        aioclient_mock.get(url, exc=TimeoutError())
    elif response == "malformed":
        aioclient_mock.get(url, text="{", headers={"Content-Type": "application/json"})
    else:
        aioclient_mock.get(url, status=429, headers={"Retry-After": "120"})

    with pytest.raises(ApiError) as failure:
        await client.async_locations()
    if response == "rate_limited":
        assert failure.value.retry_after == 120
        with pytest.raises(ApiError) as blocked:
            await client.async_locations()
        assert blocked.value.retry_after is not None
        assert 0 < blocked.value.retry_after <= 120
        assert len(aioclient_mock.mock_calls) == 1


async def test_scheduled_window_is_relative_to_switzerland(
    freezer: FrozenDateTimeFactory,
) -> None:
    """Choose the next Swiss date even when the UTC date has not advanced."""
    freezer.move_to(datetime(2026, 12, 9, 23, 5, tzinfo=UTC))
    assert schedule_window() == (date(2026, 11, 10), date(2027, 12, 11))
