"""Read the locations and calendar references exposed by the public site."""

import re
from dataclasses import dataclass

_ZONE_PAGE = re.compile(r"/MemoDechets/([A-Za-z0-9-]+)")
_SCHEDULE_REFERENCE = re.compile(
    r"""\bevents:\s*["']/Main/Tournees/([0-9]+)\?__Language__=FR["']"""
)


class LocationFormatError(ValueError):
    """The provider's location data has an unexpected format."""


@dataclass(frozen=True, slots=True)
class Zone:
    """A collection zone advertised in the French autocomplete index."""

    name: str
    slug: str

    @property
    def calendar_path(self) -> str:
        """Return the calendar path for the observed French URL layout."""
        return f"/MemoDechets/Calendrier/{self.slug}"


@dataclass(frozen=True, slots=True)
class Municipality:
    """A display group for related zones in the public location index."""

    name: str
    zones: tuple[Zone, ...]


def parse_locations(payload: object) -> tuple[Municipality, ...]:
    """Group zone pages that share a municipality label and search metadata."""
    if not isinstance(payload, list):
        raise LocationFormatError("Municipality response must be a JSON array")
    groups: dict[tuple[str, str], dict[str, Zone]] = {}
    for row in payload:
        if not isinstance(row, dict):
            raise LocationFormatError("Municipality entries must be objects")
        name, url, metadata = row.get("Name"), row.get("Url"), row.get("MetaDatas")
        if not isinstance(name, str) or not name.strip():
            raise LocationFormatError("Municipality entry has an invalid name")
        if not isinstance(url, str) or not isinstance(metadata, str):
            raise LocationFormatError("Municipality entry has invalid lookup fields")
        if (match := _ZONE_PAGE.fullmatch(url)) is None:
            continue

        zone = Zone(name.strip(), match[1])
        prefix = zone.name.split(" - ", 1)[0]
        group = groups.setdefault((prefix, metadata.strip()), {})
        if group.setdefault(zone.slug, zone) != zone:
            raise LocationFormatError("Collection zone has conflicting names")

    locations = []
    for zones in groups.values():
        ordered_zones = tuple(sorted(zones.values(), key=lambda zone: zone.name))
        # The site may show compound municipality names before the zone suffix.
        common_parts = []
        for parts in zip(
            *(zone.name.split(" - ") for zone in ordered_zones), strict=False
        ):
            if len(set(parts)) != 1:
                break
            common_parts.append(parts[0])
        locations.append(Municipality(" - ".join(common_parts), ordered_zones))
    return tuple(sorted(locations, key=lambda location: location.name.casefold()))


def parse_schedule_id(page: str) -> str:
    """Extract the schedule identifier published in a French calendar page."""
    references = {match.group(1) for match in _SCHEDULE_REFERENCE.finditer(page)}
    if len(references) != 1:
        raise LocationFormatError("Calendar page must reference one schedule")
    return references.pop()
