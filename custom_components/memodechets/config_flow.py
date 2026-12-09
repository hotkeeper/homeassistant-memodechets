"""Home Assistant setup for a municipality, zone, and its collection filters."""

from typing import Any

import probatio
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.data_entry_flow import AbortFlow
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
    DEFAULT_PAPER_ANNOTATIONS,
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
        self._zones: tuple[Zone, ...] = ()
        self._zone: Zone | None = None
        self._types: dict[int, str] = {}
        self._paper_choices: tuple[str, ...] = ()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the municipality selector."""
        return await self._async_municipality_form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow an existing entry to select another municipality or zone."""
        return await self._async_municipality_form("reconfigure", user_input)

    async def _async_municipality_form(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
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
                    if location.zones or location.page_path
                }
                if not self._municipalities:
                    return self.async_abort(reason="no_municipalities")

        schema: dict[Any, Any] = {}
        if self._municipalities:
            if user_input:
                municipality = self._municipalities[user_input[CONF_MUNICIPALITY]]
                try:
                    self._zones = (
                        await get_client(self.hass).async_zones(municipality.page_path)
                        if municipality.page_path
                        else municipality.zones
                    )
                except ApiError, LocationFormatError:
                    errors["base"] = "cannot_load_zones"
                else:
                    self._municipality = municipality
                    return await self.async_step_zone()
            schema[probatio.Required(CONF_MUNICIPALITY)] = _selector(
                {key: location.name for key, location in self._municipalities.items()}
            )
        form_schema = probatio.Schema(schema)
        if self._municipalities and self.source == SOURCE_RECONFIGURE:
            current = self._get_reconfigure_entry().data.get(CONF_MUNICIPALITY)
            current_key = next(
                (
                    key
                    for key, location in self._municipalities.items()
                    if location.name == current
                ),
                None,
            )
            if current_key is not None:
                form_schema = self.add_suggested_values_to_schema(
                    form_schema, {CONF_MUNICIPALITY: current_key}
                )
        return self.async_show_form(
            step_id=step_id, data_schema=form_schema, errors=errors
        )

    async def async_step_zone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show only zones listed for the selected municipality."""
        zones = {zone.slug: zone for zone in self._zones}
        errors: dict[str, str] = {}
        if user_input is not None:
            zone = zones[user_input[CONF_ZONE]]
            await self.async_set_unique_id(zone.slug)
            self._abort_if_zone_configured(zone.slug)
            try:
                preview = await get_client(self.hass).async_schedule_preview(zone)
                self._types, self._paper_choices = collection_filter_choices(preview)
            except ApiError, LocationFormatError, ScheduleFormatError:
                errors["base"] = "cannot_load_schedule"
            else:
                self._zone = zone
                if not self._types:
                    return self._async_save_zone([], [])
                return await self.async_step_filters()
        schema = probatio.Schema(
            {
                probatio.Required(CONF_ZONE): _selector(
                    {key: zone.name for key, zone in zones.items()}
                )
            }
        )
        if self.source == SOURCE_RECONFIGURE:
            current = self._get_reconfigure_entry().data.get(CONF_ZONE)
            if current in zones:
                schema = self.add_suggested_values_to_schema(
                    schema, {CONF_ZONE: current}
                )
        return self.async_show_form(step_id="zone", data_schema=schema, errors=errors)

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
            return self._async_save_zone(hidden, annotations)

        defaults = default_paper_selection(self._paper_choices)
        hidden_defaults: list[str] = []
        if self.source == SOURCE_RECONFIGURE and self._zone is not None:
            entry = self._get_reconfigure_entry()
            if entry.data.get(CONF_ZONE) == self._zone.slug:
                hidden_defaults = [
                    str(type_id)
                    for type_id in entry.data.get(CONF_EXCLUDED_TYPE_IDS, ())
                    if type_id in self._types
                ]
                saved = entry.data.get(
                    CONF_PAPER_ANNOTATIONS, DEFAULT_PAPER_ANNOTATIONS
                )
                defaults = [choice for choice in self._paper_choices if choice in saved]
        schema = {
            probatio.Optional(
                CONF_EXCLUDED_TYPE_IDS, default=hidden_defaults
            ): _selector(
                {str(key): label for key, label in self._types.items()}, multiple=True
            )
        }
        if self._paper_choices:
            schema[
                probatio.Optional(
                    CONF_PAPER_ANNOTATIONS,
                    default=defaults,
                )
            ] = _selector(
                {annotation: annotation for annotation in self._paper_choices},
                multiple=True,
            )
        return self.async_show_form(
            step_id="filters", data_schema=probatio.Schema(schema)
        )

    def _abort_if_zone_configured(self, slug: str) -> None:
        if self.source == SOURCE_RECONFIGURE:
            existing = self.hass.config_entries.async_entry_for_domain_unique_id(
                DOMAIN, slug
            )
            if existing and existing is not self._get_reconfigure_entry():
                raise AbortFlow("already_configured")
        else:
            self._abort_if_unique_id_configured()

    def _async_save_zone(
        self, hidden: list[int], annotations: list[str]
    ) -> ConfigFlowResult:
        assert self._municipality is not None
        assert self._zone is not None
        self._abort_if_zone_configured(self._zone.slug)
        types = {
            str(type_id): label
            for type_id, label in self._types.items()
            if type_id not in hidden and (type_id != PAPER_AND_CARDBOARD or annotations)
        }
        data = {
            CONF_MUNICIPALITY: self._municipality.name,
            CONF_ZONE: self._zone.slug,
            CONF_EXCLUDED_TYPE_IDS: hidden,
            CONF_PAPER_ANNOTATIONS: annotations,
            CONF_COLLECTION_TYPES: types,
        }
        if self.source == SOURCE_RECONFIGURE:
            entry = self._get_reconfigure_entry()
            if not self._types and entry.data.get(CONF_ZONE) == self._zone.slug:
                # An empty preview cannot tell us whether the saved filters are stale.
                data = {CONF_MUNICIPALITY: self._municipality.name}
            return self.async_update_reload_and_abort(
                entry,
                unique_id=self._zone.slug,
                title=self._zone.name,
                data_updates=data,
            )
        return self.async_create_entry(title=self._zone.name, data=data)
