"""Normalized household collections for a single collection zone."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class CollectionType:
    """A household collection type offered in the selected zone."""

    key: str
    label: str


@dataclass(frozen=True, slots=True)
class Collection:
    """A date-only household collection with a stable occurrence identifier."""

    uid: str
    type_key: str
    day: date
    summary: str
    description: str | None = None


@dataclass(frozen=True, slots=True)
class Schedule:
    """A valid snapshot, including supported types with no scheduled dates."""

    collection_types: tuple[CollectionType, ...]
    collections: tuple[Collection, ...]

    def __post_init__(self) -> None:
        """Keep a deterministic order and deduplicate normalized occurrences."""
        types = {item.key: item for item in self.collection_types}
        if len(types) != len(self.collection_types):
            raise ValueError("A collection type key must identify one type")

        by_uid: dict[str, Collection] = {}
        for collection in self.collections:
            if collection.type_key not in types:
                raise ValueError("Collection refers to an unsupported household type")
            if by_uid.setdefault(collection.uid, collection) != collection:
                raise ValueError("Conflicting records for one collection occurrence")

        object.__setattr__(
            self, "collection_types", tuple(types[key] for key in sorted(types))
        )
        object.__setattr__(
            self,
            "collections",
            tuple(sorted(by_uid.values(), key=lambda item: (item.day, item.uid))),
        )

    def next_collection(
        self, today: date, type_key: str | None = None
    ) -> Collection | None:
        """Return today's or the next upcoming collection for the given type."""
        return next(
            (
                item
                for item in self.collections
                if item.day >= today and (type_key is None or item.type_key == type_key)
            ),
            None,
        )
