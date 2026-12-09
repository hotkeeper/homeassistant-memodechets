"""Read public MEMODéchets schedules through Home Assistant's HTTP session."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from http import HTTPStatus
from time import monotonic

from aiohttp import ClientError, ClientResponse, ClientSession, ClientTimeout
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN, SWISS_TIME_ZONE
from .locations import (
    Municipality,
    Zone,
    parse_locations,
    parse_municipality_zones,
    parse_schedule_id,
)

_BASE_URL = "https://www.memodechets.ch"
_TIMEOUT = ClientTimeout(total=15)
UPDATE_INTERVAL = timedelta(days=1)


class ApiError(Exception):
    """The provider request failed."""

    def __init__(self, message: str, *, retry_after: float | None = None) -> None:
        """Remember the provider's requested cooldown, if any."""
        super().__init__(message)
        self.retry_after = retry_after


class MemodechetsClient:
    """Fetch public locations and zone schedules."""

    def __init__(self, session: ClientSession) -> None:
        """Use the shared Home Assistant session."""
        self._session = session
        self._retry_at = 0.0

    async def async_locations(self) -> tuple[Municipality, ...]:
        """Fetch the provider's public municipality and zone index."""
        async with self._request("/FR/Cities.json", "application/json") as response:
            payload: object = await response.json()
        return parse_locations(payload)

    async def async_zones(self, page_path: str) -> tuple[Zone, ...]:
        """Fetch the zones linked from the selected municipality page."""
        async with self._request(page_path, "text/html") as response:
            return parse_municipality_zones(await response.text())

    async def async_schedule_preview(self, zone: Zone) -> object:
        """Fetch the zone's currently published schedule for the setup form."""
        start, end = schedule_window()
        return await self.async_schedule(zone, start, end)

    async def async_schedule(self, zone: Zone, start: date, end: date) -> object:
        """Resolve the published schedule ID and fetch collections for the range."""
        async with self._request(zone.calendar_path, "text/html") as response:
            page = await response.text()
        schedule_id = parse_schedule_id(page)
        params = {
            "__Language__": "DE",
            "start": start.isoformat(),
            "end": end.isoformat(),
        }
        async with self._request(
            f"/Main/Tournees/{schedule_id}", "application/json", params=params
        ) as response:
            payload: object = await response.json()
            return payload

    @asynccontextmanager
    async def _request(
        self, path: str, accept: str, *, params: dict[str, str] | None = None
    ) -> AsyncIterator[ClientResponse]:
        if (remaining := self._retry_at - monotonic()) > 0:
            raise ApiError(
                "MEMODéchets is rate limiting requests", retry_after=remaining
            )
        try:
            async with self._session.get(
                _BASE_URL + path,
                params=params,
                headers={"Accept": accept},
                timeout=_TIMEOUT,
                allow_redirects=False,
            ) as response:
                if response.status == HTTPStatus.TOO_MANY_REQUESTS:
                    delay = _retry_delay(response.headers.get("Retry-After"))
                    self._retry_at = max(self._retry_at, monotonic() + delay)
                    raise ApiError(
                        "MEMODéchets is rate limiting requests", retry_after=delay
                    )
                if response.status != HTTPStatus.OK:
                    raise ApiError(f"MEMODéchets returned HTTP {response.status}")
                yield response
        except (ClientError, TimeoutError) as err:
            raise ApiError("Could not reach MEMODéchets or read its response") from err
        except ValueError as err:
            raise ApiError("MEMODéchets returned an unreadable response") from err


def _retry_delay(header: str | None) -> float:
    """Honor Retry-After with a one-day default when the header is missing."""
    if header is not None:
        try:
            if header.isdecimal():
                return max(1.0, float(header))
            retry_at = parsedate_to_datetime(header)
            if retry_at.tzinfo is not None:
                return max(1.0, (retry_at - datetime.now(UTC)).total_seconds())
        except ValueError, OverflowError:
            pass
    return UPDATE_INTERVAL.total_seconds()


def schedule_window() -> tuple[date, date]:
    """Include recent history and up to a year of upcoming collection dates."""
    today = dt_util.now(SWISS_TIME_ZONE).date()
    return today - timedelta(days=30), today + timedelta(days=366)


_CLIENT: HassKey[MemodechetsClient] = HassKey(DOMAIN)


@callback
def get_client(hass: HomeAssistant) -> MemodechetsClient:
    """Share the client and its rate-limit state across all zone entries."""
    if (client := hass.data.get(_CLIENT)) is None:
        client = hass.data[_CLIENT] = MemodechetsClient(async_get_clientsession(hass))
    return client
