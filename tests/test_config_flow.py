"""Exercise the native Home Assistant setup flow using a fixture data source."""

import json
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import probatio
import pytest
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigFlowResult,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import (  # type: ignore[import-untyped]
    MockConfigEntry,
    MockModule,
    mock_integration,
    mock_platform,
)

from custom_components.memodechets import config_flow
from custom_components.memodechets.api import ApiError, MemodechetsClient
from custom_components.memodechets.const import (
    CONF_COLLECTION_TYPES,
    CONF_EXCLUDED_TYPE_IDS,
    CONF_MUNICIPALITY,
    CONF_PAPER_ANNOTATIONS,
    CONF_ZONE,
    DOMAIN,
)
from custom_components.memodechets.locations import Municipality, Zone
from custom_components.memodechets.schedule import parse_schedule

ZONE = Zone("Delémont - Zone 1", "Delemont-Zone-1")
OTHER_ZONE = Zone("Givisiez", "Givisiez")
PAPER = "Altpapier + Karton (Haushalte)"
INDUSTRIAL = "Kartonspezialabfuhr (Industrie + Gewerbe)"


@pytest.fixture(autouse=True)
def register_flow(hass: HomeAssistant) -> None:
    """Register the real flow with a mock integration loader."""
    mock_integration(
        hass,
        MockModule(
            DOMAIN,
            partial_manifest={"config_flow": True, "version": "0.1.0"},
            async_setup_entry=AsyncMock(return_value=True),
        ),
        built_in=False,
        top_level_files={"config_flow.py"},
    )
    mock_platform(hass, f"{DOMAIN}.config_flow", config_flow, built_in=False)


@pytest.fixture
def source(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Supply the observed schedule format without doing any network I/O."""
    fixture = Path(__file__).parent / "fixtures" / "tournees_de.json"
    rows = json.loads(fixture.read_text(encoding="utf-8"))
    rows.append(
        {"title": "Hauskehricht", "TypeDechetId": 98, "start": "2026-12-14 08:00Z"}
    )
    data_source = Mock(spec=MemodechetsClient)
    data_source.async_locations.return_value = (
        Municipality("Delémont", (ZONE, Zone("Delémont - Zone 2", "Delemont-Zone-2"))),
        Municipality("Givisiez", (OTHER_ZONE,)),
    )
    data_source.async_schedule_preview.return_value = rows
    monkeypatch.setattr(config_flow, "get_client", lambda hass: data_source)
    return data_source


async def _select_municipality(hass: HomeAssistant) -> ConfigFlowResult:
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    result = await flow.async_configure(result["flow_id"], {CONF_MUNICIPALITY: "0"})
    assert result["step_id"] == "zone"
    return result


async def test_setup_saves_zone_and_filters(hass: HomeAssistant, source: Mock) -> None:
    """Save numeric type exclusions and use the selected paper annotations."""
    zone_step = await _select_municipality(hass)
    schema = zone_step["data_schema"]
    assert schema is not None
    with pytest.raises(probatio.Invalid):
        schema({CONF_ZONE: OTHER_ZONE.slug})
    flow = hass.config_entries.flow
    filters = await flow.async_configure(zone_step["flow_id"], {CONF_ZONE: ZONE.slug})
    assert filters["step_id"] == "filters"
    source.async_schedule_preview.assert_awaited_once_with(ZONE)

    schema = filters["data_schema"]
    assert schema is not None
    assert schema({}) == {CONF_EXCLUDED_TYPE_IDS: [], CONF_PAPER_ANNOTATIONS: [PAPER]}
    with pytest.raises(probatio.Invalid):
        schema({CONF_PAPER_ANNOTATIONS: [INDUSTRIAL]})
    result = await flow.async_configure(
        filters["flow_id"], {CONF_EXCLUDED_TYPE_IDS: ["98"]}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.unique_id == ZONE.slug
    assert entry.data == {
        CONF_MUNICIPALITY: "Delémont",
        CONF_ZONE: ZONE.slug,
        CONF_EXCLUDED_TYPE_IDS: [98],
        CONF_PAPER_ANNOTATIONS: [PAPER],
        CONF_COLLECTION_TYPES: {
            "11": "Papier und Karton",
            "36": "Grün- und kompostierbare Abfälle aus Haushalten",
        },
    }
    schedule = parse_schedule(
        source.async_schedule_preview.return_value,
        date(2026, 11, 30),
        date(2027, 1, 11),
        excluded_type_ids=entry.data[CONF_EXCLUDED_TYPE_IDS],
        paper_annotations=entry.data[CONF_PAPER_ANNOTATIONS],
    )
    assert {item.type_key for item in schedule.collections} == {"11", "36"}


async def test_already_configured(hass: HomeAssistant, source: Mock) -> None:
    """Reject another setup for the same zone before loading its schedule."""
    MockConfigEntry(domain=DOMAIN, unique_id=ZONE.slug).add_to_hass(hass)
    zone_step = await _select_municipality(hass)
    result = await hass.config_entries.flow.async_configure(
        zone_step["flow_id"], {CONF_ZONE: ZONE.slug}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    source.async_schedule_preview.assert_not_called()


@pytest.mark.parametrize("target", [ZONE, OTHER_ZONE])
async def test_reconfigure(hass: HomeAssistant, source: Mock, target: Zone) -> None:
    """Update the existing entry for either the current zone or a new municipality."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ZONE.slug,
        data={
            CONF_MUNICIPALITY: "Delémont",
            CONF_ZONE: ZONE.slug,
            CONF_EXCLUDED_TYPE_IDS: [98],
            CONF_PAPER_ANNOTATIONS: [],
        },
    )
    entry.add_to_hass(hass)
    flow = hass.config_entries.flow
    step = await flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert step["step_id"] == "reconfigure"
    step = await flow.async_configure(
        step["flow_id"], {CONF_MUNICIPALITY: "0" if target == ZONE else "1"}
    )
    assert step["step_id"] == "zone"
    step = await flow.async_configure(step["flow_id"], {CONF_ZONE: target.slug})
    assert step["step_id"] == "filters"
    schema = step["data_schema"]
    assert schema is not None
    assert schema({}) == {
        CONF_EXCLUDED_TYPE_IDS: ["98"] if target == ZONE else [],
        CONF_PAPER_ANNOTATIONS: [] if target == ZONE else [PAPER],
    }
    result = await flow.async_configure(
        step["flow_id"],
        {CONF_EXCLUDED_TYPE_IDS: ["36"], CONF_PAPER_ANNOTATIONS: [PAPER]},
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert hass.config_entries.async_entries(DOMAIN) == [entry]
    assert entry.unique_id == entry.data[CONF_ZONE] == target.slug
    assert entry.title == target.name
    assert entry.data[CONF_EXCLUDED_TYPE_IDS] == [36]
    source.async_schedule_preview.assert_awaited_once_with(target)


async def test_reconfigure_rejects_another_entry(
    hass: HomeAssistant, source: Mock
) -> None:
    """Keep both entries intact when the new zone is already configured."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ZONE.slug)
    entry.add_to_hass(hass)
    MockConfigEntry(domain=DOMAIN, unique_id=OTHER_ZONE.slug).add_to_hass(hass)
    flow = hass.config_entries.flow
    step = await flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    step = await flow.async_configure(step["flow_id"], {CONF_MUNICIPALITY: "1"})
    result = await flow.async_configure(step["flow_id"], {CONF_ZONE: OTHER_ZONE.slug})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.unique_id == ZONE.slug
    source.async_schedule_preview.assert_not_called()


@pytest.mark.parametrize("hidden", [[], ["11"]])
async def test_can_disable_paper(
    hass: HomeAssistant, source: Mock, hidden: list[str]
) -> None:
    """Allow either an empty paper selection or hiding the entire type."""
    zone_step = await _select_municipality(hass)
    flow = hass.config_entries.flow
    filters = await flow.async_configure(zone_step["flow_id"], {CONF_ZONE: ZONE.slug})
    result = await flow.async_configure(
        filters["flow_id"],
        {
            CONF_EXCLUDED_TYPE_IDS: hidden,
            CONF_PAPER_ANNOTATIONS: [PAPER] if hidden else [],
        },
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_PAPER_ANNOTATIONS] == []
    assert result["result"].data[CONF_EXCLUDED_TYPE_IDS] == list(map(int, hidden))


async def test_retry_municipality_and_schedule_lookup(
    hass: HomeAssistant, source: Mock
) -> None:
    """Allow the user to retry either a failed lookup or a malformed schedule."""
    locations = source.async_locations.return_value
    source.async_locations.side_effect = [ApiError("unreachable"), locations]
    source.async_schedule_preview.side_effect = [{}, []]
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["errors"] == {"base": "cannot_load_municipalities"}
    result = await flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "user"
    result = await flow.async_configure(result["flow_id"], {CONF_MUNICIPALITY: "0"})
    result = await flow.async_configure(result["flow_id"], {CONF_ZONE: ZONE.slug})
    assert result["errors"] == {"base": "cannot_load_schedule"}
    result = await flow.async_configure(result["flow_id"], {CONF_ZONE: ZONE.slug})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_EXCLUDED_TYPE_IDS] == []


async def test_no_municipalities(hass: HomeAssistant, source: Mock) -> None:
    """Abort cleanly when the provider lists no usable municipalities."""
    source.async_locations.return_value = ()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_municipalities"
