"""Unit tests for normalized schedules."""

from datetime import date

import pytest

from custom_components.memodechets.models import Collection, CollectionType, Schedule

PAPER = CollectionType("paper", "Paper")
GLASS = CollectionType("glass", "Glass")
TODAY = date(2026, 12, 9)
LATER = date(2026, 12, 11)


def test_schedule_orders_and_deduplicates_occurrences() -> None:
    """Keep separate same-day collections and discard repeated records."""
    first = Collection("paper-1", PAPER.key, TODAY, "Paper, east")
    second = Collection("paper-2", PAPER.key, TODAY, "Paper, west")
    later = Collection("glass-1", GLASS.key, LATER, "Glass")
    schedule = Schedule((PAPER, GLASS), (later, second, first, second))

    assert schedule.collection_types == (GLASS, PAPER)
    assert schedule.collections == (first, second, later)
    assert schedule.next_collection(TODAY) == first
    assert schedule.next_collection(TODAY, GLASS.key) == later
    assert schedule.next_collection(LATER, PAPER.key) is None
    assert Schedule((PAPER,), ()).next_collection(TODAY, PAPER.key) is None


def test_schedule_rejects_conflicting_occurrence_ids() -> None:
    """An adapter must supply IDs that distinguish different occurrences."""
    first = Collection("paper", PAPER.key, TODAY, "Paper")
    second = Collection("paper", PAPER.key, LATER, "Paper")

    with pytest.raises(ValueError, match="Conflicting records"):
        Schedule((PAPER,), (first, second))


def test_schedule_rejects_unsupported_types() -> None:
    """A normalized collection must be one of the zone's household types."""
    collection = Collection("glass", GLASS.key, TODAY, "Glass")

    with pytest.raises(ValueError, match="unsupported household type"):
        Schedule((PAPER,), (collection,))
