"""The towns service contract (T2): a recorded answer of the public service is still read into towns.

The service changes on its own schedule, so the planner must not break when it does: the real adapter is run against
the answers the Overpass API gives, replayed over HTTP (`respx`), never against the service itself. Nothing in this
file reaches the network, and the adapter's own clock and waiting are the test's, so no case waits a second.

The answers below are kept verbatim as the shapes the service answers with: a settlement as a node with its own
point, as a way or a relation with the centre Overpass adds for `out center`, a settlement whose name or point
cannot be read, and the answers that cannot be read as settlements at all. They are recordings of the shape, not of
one live call: the suite may make no outbound call, so no answer here was captured in this environment.

Observable: the towns the adapter answers, in order, with their names and their points, and the unavailable outcome
for each answer it cannot read.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
import respx

from overland_planner.adapters.geocoding.overpass_nearby_towns import MAX_NAME_LENGTH, OverpassNearbyTowns
from overland_planner.application.ports.nearby_towns import NearbyTownsUnavailableError
from overland_planner.domain.catalog.coordinate import Coordinate

URL = "https://overpass.example.org/api/interpreter"
STOP = Coordinate(43.1549, -4.6300)  # the last stop of a stint, the only point that is ever sent

# One recorded answer: a town as a node, a village as a way with its centre, a city as a relation with its centre.
THREE_SETTLEMENTS: dict[str, Any] = {
    "version": 0.6,
    "generator": "Overpass API 0.7.62",
    "elements": [
        {
            "type": "node",
            "id": 240109189,
            "lat": 43.1527778,
            "lon": -4.6294444,
            "tags": {"name": "Potes", "place": "town"},
        },
        {
            "type": "way",
            "id": 123456,
            "center": {"lat": 43.1100000, "lon": -4.7600000},
            "tags": {"name": "Espinama", "place": "village"},
        },
        {
            "type": "relation",
            "id": 345678,
            "center": {"lat": 43.3620000, "lon": -4.3980000},
            "tags": {"name": "Cabezon de Liebana", "place": "city"},
        },
    ],
}
# The same answer with rows the planner cannot read: no name, a blank name, a name longer than the planner keeps, a
# name that is not printable, and a settlement with no point at all.
UNREADABLE_ROWS: dict[str, Any] = {
    "elements": [
        {"type": "node", "id": 1, "lat": 43.15, "lon": -4.63, "tags": {"place": "town"}},
        {"type": "node", "id": 2, "lat": 43.16, "lon": -4.64, "tags": {"name": "   ", "place": "town"}},
        {"type": "node", "id": 3, "lat": 43.17, "lon": -4.65, "tags": {"name": "x" * (MAX_NAME_LENGTH + 1)}},
        {"type": "node", "id": 4, "lat": 43.18, "lon": -4.66, "tags": {"name": "Pot\u0007es", "place": "town"}},
        {"type": "way", "id": 5, "tags": {"name": "Tama", "place": "village"}},
        {"type": "node", "id": 6, "lat": 43.19, "lon": -4.67, "tags": {"name": "Tama", "place": "village"}},
    ]
}


def _adapter() -> OverpassNearbyTowns:
    """The real adapter on its own clock: it never waits and never rests on the test's account."""
    return OverpassNearbyTowns(
        URL, radius_km=30.0, user_agent="overland-planner-tests", monotonic=lambda: 0.0, sleep=lambda _: None
    )


def _answering(status: int, body: str) -> respx.Router:
    router = respx.mock(assert_all_called=True)
    router.post(URL).mock(return_value=httpx.Response(status, text=body))
    return router


def test_a_recorded_answer_is_read_into_the_towns_it_names_with_their_points() -> None:
    with _answering(200, json.dumps(THREE_SETTLEMENTS)):
        towns = _adapter().towns_near(STOP)

    assert [town.name for town in towns] == ["Potes", "Espinama", "Cabezon de Liebana"], (
        "every settlement the service named is read, a node by its own point and a way or relation by its centre"
    )
    assert [town.point for town in towns] == [
        Coordinate(43.1527778, -4.6294444),
        Coordinate(43.11, -4.76),
        Coordinate(43.362, -4.398),
    ], "each town is read where the service says it lies"


def test_a_row_whose_name_or_point_cannot_be_read_is_left_out_and_the_rest_are_kept() -> None:
    with _answering(200, json.dumps(UNREADABLE_ROWS)):
        towns = _adapter().towns_near(STOP)

    assert [(town.name, town.point) for town in towns] == [("Tama", Coordinate(43.19, -4.67))], (
        "a settlement with no readable name or no point is left out; the readable ones are still answered"
    )


def test_an_answer_with_no_settlement_in_it_is_no_town_and_not_a_failure() -> None:
    with _answering(200, json.dumps({"elements": []})):
        assert _adapter().towns_near(STOP) == (), "nothing found is an empty answer, never an error"


@pytest.mark.parametrize(
    ("what", "status", "body"),
    [
        ("an answer that is not JSON at all", 200, "<html>Overpass is up</html>"),
        ("an answer that is not a list of settlements", 200, json.dumps({"elements": {"node": 1}})),
        ("an answer with no settlements in it at all", 200, json.dumps({"remark": "query timed out"})),
        ("a service that is busy", 429, "slow down"),
        ("a service that is down", 503, "overloaded"),
        ("a service that refuses the question", 400, "bad request"),
    ],
)
def test_an_answer_the_planner_cannot_read_as_towns_is_the_unavailable_outcome(
    what: str, status: int, body: str
) -> None:
    with _answering(status, body), pytest.raises(NearbyTownsUnavailableError):
        _adapter().towns_near(STOP)


def test_only_the_point_of_the_stop_and_the_radius_are_sent() -> None:
    router = _answering(200, json.dumps({"elements": []}))
    with router:
        _adapter().towns_near(STOP)
        sent = router.calls[0].request.content.decode("utf-8")

    assert "43.154900" in sent and "-4.630000" in sent and "30000" in sent, (
        "the question carries the point of the stint's last stop and how far around it to look"
    )
    assert "Potes" not in sent and "name=" not in sent, "no place name and nothing of the trip is sent with it"
