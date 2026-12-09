"""Normalize MEMODéchets calendar JSON without making network requests."""

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime

from .const import SWISS_TIME_ZONE
from .models import Collection, CollectionType, Schedule

PAPER_AND_CARDBOARD = 11
DEFAULT_PAPER_ANNOTATIONS = (
    "Altpapier + Karton (Haushalte)",
    "Altpapier und Karton (Haushalte)",
)
_UNSELECTABLE_PAPER = frozenset({"", "kartonspezialabfuhr (industrie + gewerbe)"})


def _annotation_key(annotation: str) -> str:
    """Compare whole annotations without regard to case or extra whitespace."""
    return " ".join(annotation.casefold().split())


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


def _events(payload: object) -> Iterator[_Event]:
    if not isinstance(payload, list):
        raise ScheduleFormatError("Calendar response must be a JSON array")
    for row in payload:
        yield _Event.from_json(row)


def collection_filter_choices(
    payload: object,
) -> tuple[dict[int, str], tuple[str, ...]]:
    """Return the provider's collection labels and selectable paper annotations."""
    types: dict[int, str] = {}
    annotations: dict[str, str] = {}
    for event in _events(payload):
        if event.type_id == 0:
            continue
        types.setdefault(event.type_id, event.title)
        if event.type_id == PAPER_AND_CARDBOARD:
            key = _annotation_key(event.annotation)
            if key not in _UNSELECTABLE_PAPER:
                annotations.setdefault(key, event.annotation)
    return dict(sorted(types.items())), tuple(
        sorted(annotations.values(), key=str.casefold)
    )


def default_paper_selection(choices: tuple[str, ...]) -> list[str]:
    """Preselect verified household annotations using the labels from this zone."""
    defaults = {_annotation_key(annotation) for annotation in DEFAULT_PAPER_ANNOTATIONS}
    return [choice for choice in choices if _annotation_key(choice) in defaults]


def parse_schedule(
    payload: object,
    start: date,
    end: date,
    *,
    paper_annotations: tuple[str, ...] | list[str] = DEFAULT_PAPER_ANNOTATIONS,
    excluded_type_ids: tuple[int, ...] | list[int] = (),
) -> Schedule:
    """Parse German calendar JSON using the zone's collection filters."""
    if end <= start:
        raise ValueError("The schedule end date must follow the start date")

    accepted_paper = {_annotation_key(annotation) for annotation in paper_annotations}
    accepted_paper.difference_update(_UNSELECTABLE_PAPER)
    excluded_types = {0, *excluded_type_ids}
    types: dict[str, CollectionType] = {}
    collections = []
    for event in _events(payload):
        if event.type_id in excluded_types:
            continue
        if (
            event.type_id == PAPER_AND_CARDBOARD
            and _annotation_key(event.annotation) not in accepted_paper
        ):
            continue
        day = event.start.astimezone(SWISS_TIME_ZONE).date()
        if start <= day < end:
            type_key = str(event.type_id)
            if type_key not in types:
                types[type_key] = CollectionType(type_key, event.title)
            collections.append(event.as_collection(type_key, day))
    return Schedule(tuple(types.values()), tuple(collections))
