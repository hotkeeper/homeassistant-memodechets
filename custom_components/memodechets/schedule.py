"""Normalize MEMODéchets calendar JSON without making network requests."""

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from .models import Collection, CollectionType, Schedule

SWISS_TIME_ZONE = ZoneInfo("Europe/Zurich")
_PAPER_AND_CARDBOARD = 11
_HOUSEHOLD_PAPER_ANNOTATION = "altpapier + karton (haushalte)"


class ScheduleFormatError(ValueError):
    """The provider did not return a valid calendar response."""


@dataclass(frozen=True, slots=True)
class _Event:
    """A row in a German-language schedule response."""

    type_id: int
    title: str
    start: datetime
    annotation: str

    @classmethod
    def from_json(cls, row: object) -> _Event:
        if not isinstance(row, dict):
            raise ScheduleFormatError("Calendar entries must be objects")
        type_id = row.get("TypeDechetId")
        title = row.get("title")
        start = row.get("start")
        annotation = row.get("annotation")
        if type(type_id) is not int or type_id < 0:
            raise ScheduleFormatError("Calendar entry has an invalid waste type")
        if not isinstance(title, str) or not title.strip():
            raise ScheduleFormatError("Calendar entry has an invalid title")
        if not isinstance(start, str):
            raise ScheduleFormatError("Calendar entry has no start timestamp")
        if annotation is not None and not isinstance(annotation, str):
            raise ScheduleFormatError("Calendar entry has an invalid annotation")
        try:
            timestamp = datetime.fromisoformat(start)
        except ValueError as err:
            raise ScheduleFormatError(
                "Calendar entry has an invalid timestamp"
            ) from err
        if timestamp.tzinfo is None:
            raise ScheduleFormatError("Calendar entry timestamp has no offset")
        return cls(type_id, title.strip(), timestamp, (annotation or "").strip())

    @property
    def household_type(self) -> CollectionType | None:
        """Exclude holidays and unconfirmed paper or cardboard occurrences."""
        if self.type_id == 0:
            return None
        if self.type_id == _PAPER_AND_CARDBOARD:
            annotation = " ".join(self.annotation.casefold().split())
            if annotation != _HOUSEHOLD_PAPER_ANNOTATION:
                return None
        return CollectionType(str(self.type_id), self.title)

    def as_collection(self, type_key: str, day: date) -> Collection:
        """Identify an occurrence using the fields available in the response."""
        identity = json.dumps(
            (self.type_id, self.start.timestamp(), self.title, self.annotation),
            ensure_ascii=False,
        )
        return Collection(
            uid=hashlib.sha256(identity.encode()).hexdigest(),
            type_key=type_key,
            day=day,
            summary=self.title,
            description=self.annotation or None,
        )


def parse_schedule(payload: object, start: date, end: date) -> Schedule:
    """Parse the calendar JSON for `__Language__=DE` and a half-open date range."""
    if not isinstance(payload, list):
        raise ScheduleFormatError("Calendar response must be a JSON array")
    if end <= start:
        raise ValueError("The schedule end date must follow the start date")

    types: dict[str, CollectionType] = {}
    collections = []
    for row in payload:
        event = _Event.from_json(row)
        collection_type = event.household_type
        if collection_type is None:
            continue
        day = event.start.astimezone(SWISS_TIME_ZONE).date()
        if start <= day < end:
            types.setdefault(collection_type.key, collection_type)
            collections.append(event.as_collection(collection_type.key, day))
    return Schedule(tuple(types.values()), tuple(collections))
