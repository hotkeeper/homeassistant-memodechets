"""Home Assistant setup for a municipality, zone, and its collection filters."""

from typing import Any

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import ApiError, get_client
from .const import (
    CONF_COLLECTION_TYPES,
    CONF_EXCLUDED_TYPE_IDS,
    CONF_MUNICIPALITY,
    CONF_PAPER_ANNOTATIONS,
    CONF_ZONE,
    DOMAIN,
)
from .locations import LocationFormatError, Municipality, Zone
from .schedule import (
    PAPER_AND_CARDBOARD,
    ScheduleFormatError,
    collection_filter_choices,
    default_paper_selection,
)


def _selector(choices: dict[str, str], *, multiple: bool = False) -> SelectSelector:
    options = [
        SelectOptionDict(value=value, label=label) for value, label in choices.items()
    ]
    return SelectSelector(
        SelectSelectorConfig(
            options=options, multiple=multiple, mode=SelectSelectorMode.DROPDOWN
        )
    )


class MemodechetsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configure which household collections Home Assistant shows for a zone."""

    def __init__(self) -> None:
        """Keep each setup attempt's selections isolated."""
        self._municipalities: dict[str, Municipality] = {}
        self._municipality: Municipality | None = None
        self._zone: Zone | None = None
        self._types: dict[int, str] = {}
        self._paper_choices: tuple[str, ...] = ()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the municipality selector."""
        errors: dict[str, str] = {}
        if not self._municipalities:
            try:
                locations = await get_client(self.hass).async_locations()
            except ApiError, LocationFormatError:
                errors["base"] = "cannot_load_municipalities"
            else:
                self._municipalities = {
                    str(index): location
                    for index, location in enumerate(locations)
                    if location.zones
                }
                if not self._municipalities:
                    return self.async_abort(reason="no_municipalities")

        schema: dict[Any, Any] = {}
        if self._municipalities:
            if user_input:
                self._municipality = self._municipalities[user_input[CONF_MUNICIPALITY]]
                return await self.async_step_zone()
            schema[probatio.Required(CONF_MUNICIPALITY)] = _selector(
                {key: location.name for key, location in self._municipalities.items()}
            )
        return self.async_show_form(
            step_id="user", data_schema=probatio.Schema(schema), errors=errors
        )

    async def async_step_zone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show only zones listed for the selected municipality."""
        assert self._municipality is not None
        zones = {zone.slug: zone for zone in self._municipality.zones}
        errors: dict[str, str] = {}
        if user_input is not None:
            zone = zones[user_input[CONF_ZONE]]
            await self.async_set_unique_id(zone.slug)
            self._abort_if_unique_id_configured()
            try:
                preview = await get_client(self.hass).async_schedule_preview(zone)
                self._types, self._paper_choices = collection_filter_choices(preview)
            except ApiError, LocationFormatError, ScheduleFormatError:
                errors["base"] = "cannot_load_schedule"
            else:
                self._zone = zone
                if not self._types:
                    return self._async_create_zone([], [])
                return await self.async_step_filters()
        return self.async_show_form(
            step_id="zone",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_ZONE): _selector(
                        {key: zone.name for key, zone in zones.items()}
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_filters(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select entire types to hide and paper annotations to keep."""
        if user_input is not None:
            hidden = [
                int(value) for value in user_input.get(CONF_EXCLUDED_TYPE_IDS, [])
            ]
            annotations: list[str] = user_input.get(CONF_PAPER_ANNOTATIONS, [])
            if PAPER_AND_CARDBOARD in hidden:
                annotations = []
            return self._async_create_zone(hidden, annotations)

        schema = {
            probatio.Optional(CONF_EXCLUDED_TYPE_IDS, default=list): _selector(
                {str(key): label for key, label in self._types.items()}, multiple=True
            )
        }
        if self._paper_choices:
            schema[
                probatio.Optional(
                    CONF_PAPER_ANNOTATIONS,
                    default=default_paper_selection(self._paper_choices),
                )
            ] = _selector(
                {annotation: annotation for annotation in self._paper_choices},
                multiple=True,
            )
        return self.async_show_form(
            step_id="filters", data_schema=probatio.Schema(schema)
        )

    def _async_create_zone(
        self, hidden: list[int], annotations: list[str]
    ) -> ConfigFlowResult:
        assert self._municipality is not None
        assert self._zone is not None
        self._abort_if_unique_id_configured()
        types = {
            str(type_id): label
            for type_id, label in self._types.items()
            if type_id not in hidden and (type_id != PAPER_AND_CARDBOARD or annotations)
        }
        return self.async_create_entry(
            title=self._zone.name,
            data={
                CONF_MUNICIPALITY: self._municipality.name,
                CONF_ZONE: self._zone.slug,
                CONF_EXCLUDED_TYPE_IDS: hidden,
                CONF_PAPER_ANNOTATIONS: annotations,
                CONF_COLLECTION_TYPES: types,
            },
        )
