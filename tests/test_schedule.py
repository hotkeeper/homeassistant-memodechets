"""Tests for the observed MEMODéchets calendar response."""

import json
from datetime import date
from pathlib import Path

import pytest

from custom_components.memodechets.schedule import ScheduleFormatError, parse_schedule

START = date(2026, 11, 30)
END = date(2027, 1, 11)


def test_observed_schedule_fixture() -> None:
    """Keep household collections and filter industrial cardboard and holidays."""
    fixture = Path(__file__).parent / "fixtures" / "tournees_de.json"
    rows = json.loads(fixture.read_text(encoding="utf-8"))
    schedule = parse_schedule(rows, START, END)

    assert {item.key for item in schedule.collection_types} == {"11", "36"}
    assert len(schedule.collections) == 2
    assert {item.type_key for item in schedule.collections} == {"11", "36"}
    assert {item.day for item in schedule.collections} == {date(2026, 12, 14)}


def test_missing_annotation_keeps_ambiguous_paper_out() -> None:
    """Only the recognized household annotation confirms paper and cardboard."""
    item = {
        "title": "Papier und Karton",
        "start": "2026-12-14 07:00:00Z",
        "TypeDechetId": 11,
    }
    schedule = parse_schedule(
        [item, {**item, "annotation": None}, {**item, "annotation": "unknown"}],
        START,
        END,
    )
    assert schedule.collections == ()


def test_swiss_date_range_and_occurrence_identity() -> None:
    """Keep distinct same-day events and deduplicate equivalent timestamps."""
    item = {"title": "Waste", "TypeDechetId": 98, "start": "2026-11-29 23:00:00Z"}
    schedule = parse_schedule(
        [
            item,
            {**item, "start": "2026-11-30 00:00:00+01:00"},
            {**item, "start": "2026-11-30 11:00:00Z"},
            {**item, "start": "2027-01-10 23:00:00Z"},
        ],
        START,
        END,
    )
    assert len(schedule.collections) == 2
    assert {item.day for item in schedule.collections} == {START}


@pytest.mark.parametrize(
    "payload",
    [
        {},
        [None],
        [{"title": "Waste", "TypeDechetId": True, "start": "2026-12-09 07:00:00Z"}],
        [{"title": "Waste", "TypeDechetId": 98, "start": "2026-12-09"}],
    ],
)
def test_invalid_payload_is_not_an_empty_schedule(payload: object) -> None:
    """Malformed data must reach the failure path rather than clear the data."""
    with pytest.raises(ScheduleFormatError):
        parse_schedule(payload, START, END)


def test_empty_json_array_is_valid() -> None:
    """The provider may return a valid schedule with zero collections."""
    assert parse_schedule([], START, END).collections == ()
