"""Tests for the public municipality index and calendar references."""

import pytest

from custom_components.memodechets.locations import (
    LocationFormatError,
    parse_locations,
    parse_municipality_zones,
    parse_schedule_id,
)


def test_group_zones_and_keep_provider_names() -> None:
    """Keep two Delémont zones under their shared municipality label."""
    municipalities = parse_locations(
        [
            {
                "Name": "Givisiez",
                "Url": "/MemoDechets/Givisiez",
                "MetaDatas": "Givisiez 1762 Givisiez",
            },
            {
                "Name": "Delémont - Zone 2 - Gare",
                "Url": "/MemoDechets/Delemont-Zone-2-Gare",
                "MetaDatas": "Delemont 2800 Delemont",
            },
            {
                "Name": "Delémont - Zone 1 - Ville et Bellerive",
                "Url": "/MemoDechets/Delemont-Zone-1-Ville-et-Bellerive",
                "MetaDatas": "Delemont 2800 Delemont",
            },
            {
                "Name": "Düdingen",
                "Url": "/Commune/Dudingen",
                "MetaDatas": "Dudingen 3186 Dudingen",
            },
        ]
    )
    assert [municipality.name for municipality in municipalities] == [
        "Delémont",
        "Düdingen",
        "Givisiez",
    ]
    assert municipalities[1].page_path == "/Commune/Dudingen"
    assert [zone.name for zone in municipalities[0].zones] == [
        "Delémont - Zone 1 - Ville et Bellerive",
        "Delémont - Zone 2 - Gare",
    ]
    assert (
        municipalities[0].zones[1].calendar_path
        == "/MemoDechets/Calendrier/Delemont-Zone-2-Gare"
    )


def test_municipality_without_zone_links() -> None:
    """Do not treat unrelated navigation links as collection zones."""
    with pytest.raises(LocationFormatError):
        parse_municipality_zones('<a href="/MemoDechets/Givisiez">Givisiez</a>')


@pytest.mark.parametrize("payload", [{}, [None], [{"Name": "Delémont"}]])
def test_invalid_location_payload(payload: object) -> None:
    """Report malformed location data."""
    with pytest.raises(LocationFormatError):
        parse_locations(payload)


def test_schedule_reference() -> None:
    """Use the schedule ID found in the selected zone page."""
    page = (
        '<script>$("#calendar").fullCalendar({'
        'events: "/Main/Tournees/4300?__Language__=FR",});</script>'
    )
    assert parse_schedule_id(page) == "4300"


@pytest.mark.parametrize(
    "page",
    [
        '<a href="/Main/Tournees/4300?__Language__=FR">Old reference</a>',
        (
            'events: "/Main/Tournees/4299?__Language__=FR", '
            'events: "/Main/Tournees/4300?__Language__=FR",'
        ),
    ],
)
def test_missing_or_ambiguous_schedule_reference(page: str) -> None:
    """Reject pages that do not uniquely identify a schedule."""
    with pytest.raises(LocationFormatError):
        parse_schedule_id(page)
