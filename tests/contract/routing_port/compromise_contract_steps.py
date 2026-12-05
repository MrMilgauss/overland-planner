"""Step definitions of the slice 06b routing-port contract (DISTILL D468): the adapter's look-up of the nearest road and
its questions with access ignored (DESIGN D455), on the recorded Valhalla 3.9.1 answers of SPIKE-2R. Nothing is made
up: each answer is a recording, or the first entry of one (the far-point recording looked up two places; the scenario
needs the far one only), and each check names the file it reads.

PINs (DISTILL's spelling of DESIGN D455; DELIVER owns them and may rename one with its code, saying so):
`RoutingProvider.locate(points, access, observer=None)` answers, per point in order, None (no road within the search)
or a value with `point` (the nearest road point, a `Coordinate`) and `distance_m` (whole metres, rounded);
`access` is "legal" or "permissive"; `matrix(..., access=...)` and `route_shape(..., access=...)` take the keyword.
The permissive questions carry the four `ignore_*` options of the recordings.

Until step 18-03 the adapter has neither `locate` nor the keyword: each When then fails with an AssertionError that
says so (RED, not broken).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx
from pytest_bdd import given, then, when

from overland_planner.adapters.routing.valhalla_routing_provider import ValhallaRoutingProvider
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.road_leg import RoadMeasure
from tests.contract.routing_port.recordings import REPLAY_URL, recording

SNAP_M = 250
PERMISSIVE_OPTIONS = ("ignore_access", "ignore_closures", "ignore_restrictions", "ignore_non_vehicular_restrictions")
NEAR = "locate_verbose_near_point_1500"
RESTRICTED = "locate_permissive_access_restricted_point"
FAR = "locate_far_point_empty_edges_cutoff250"
BRIANCON_AS_ENTERED = "route_442_permissive_footway_snap_destination"
BRIANCON_AT_ITS_ROAD = "route_U1_permissive_ok_access_restricted_exit"
PERMISSIVE_MATRIX = "matrix_U1_permissive_access_restricted_source"


def _provider() -> Any:
    """The adapter, typed loosely: `locate` and the `access` keyword arrive with step 18-03 (DESIGN D455)."""
    return ValhallaRoutingProvider(
        REPLAY_URL,
        expected_version="3.9.1",
        max_matrix_pairs=2500,
        concurrency=2,
        snap_m=SNAP_M,
        sleep=lambda seconds: None,
        jitter=lambda: 0.0,
    )


def _first_location(name: str) -> Coordinate:
    request = recording(name)["request"]
    first = (request.get("locations") or request["sources"])[0]
    return Coordinate(first["lat"], first["lon"])


def _ignores_access(body: dict[str, Any]) -> bool:
    options = body.get("costing_options", {}).get("auto", {})
    return all(options.get(option) is True for option in PERMISSIVE_OPTIONS)


def _asked(router: respx.MockRouter, path: str) -> list[dict[str, Any]]:
    return [json.loads(call.request.content) for call in router.calls if call.request.url.path == path]


def _needs(provider: Any, call: Callable[[], Any], what: str) -> Any:
    try:
        return call()
    except (AttributeError, TypeError, NotImplementedError) as missing:
        raise AssertionError(f"the routing adapter cannot {what} yet (DESIGN D455, step 18-03): {missing}") from None


@pytest.fixture
def compromise() -> dict[str, Any]:
    return {}


# Scenario: The engine's look-ups are read as the nearest road point and how far it is, or as no road
@given("the routing engine answers with its recorded look-ups of the nearest road")
def _engine_with_recorded_look_ups(router: respx.MockRouter) -> None:
    by_place = {
        (location.latitude, location.longitude): name
        for name, location in ((n, _first_location(n)) for n in (NEAR, RESTRICTED, FAR))
    }

    def _answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        answers = []
        for location in body["locations"]:
            name = by_place[(location["lat"], location["lon"])]
            answers.append(recording(name)["response"][0])
        return httpx.Response(200, json=answers)

    router.post("/locate").mock(side_effect=_answer)


@when(
    "the planner looks up a place near a road open to traffic, a place next to a restricted road with access ignored, "
    "and a place with no road in reach"
)
def _look_up_three_places(compromise: dict[str, Any]) -> None:
    provider = _provider()
    near, restricted, far = (_first_location(name) for name in (NEAR, RESTRICTED, FAR))
    compromise["near"], compromise["far"] = _needs(provider, lambda: provider.locate([near, far], "legal"), "locate")
    (compromise["restricted"],) = _needs(provider, lambda: provider.locate([restricted], "permissive"), "locate")


def _assert_nearest(found: Any, metres: int, lat: float, lon: float, what: str) -> None:
    assert found is not None, f"{what}: no road read"
    assert found.distance_m == metres, f"{what}: {found.distance_m!r} m, not {metres} m"
    assert (found.point.latitude, found.point.longitude) == (lat, lon), f"{what}: road point {found.point}"


@then("the first is 1221 m from its nearest road point at 44.828314, 6.677251")
def _the_first_is_near(compromise: dict[str, Any]) -> None:
    _assert_nearest(compromise["near"], 1221, 44.828314, 6.677251, NEAR)  # recorded 1,221.1 m


@then("the second is 9 m from its nearest road point at 44.648615, 7.047506 when access is ignored")
def _the_second_is_next_to_a_restricted_road(compromise: dict[str, Any]) -> None:
    _assert_nearest(compromise["restricted"], 9, 44.648615, 7.047506, RESTRICTED)  # recorded 9.1 m


@then("the third has no road within the search")
def _the_third_has_no_road(compromise: dict[str, Any]) -> None:
    assert compromise["far"] is None, f"{FAR}: read as {compromise['far']!r}, not as no road"


@then("only the second look-up asked the engine to ignore access, closures and restrictions")
def _only_the_second_ignored_access(router: respx.MockRouter) -> None:
    asked = _asked(router, "/locate")
    assert [_ignores_access(body) for body in asked] == [False, True], f"the look-ups asked: {asked}"
    assert all(body.get("verbose") is True for body in asked), "a look-up without its distances (verbose)"


# Scenario: A question with access ignored finds Briancon at its road point, not where it was entered
@given(
    "the routing engine answers with its recorded roads with access ignored from a trail exit next to a restricted "
    "road to Briancon"
)
def _engine_with_recorded_permissive_roads(router: respx.MockRouter) -> None:
    by_destination = {}
    for name in (BRIANCON_AS_ENTERED, BRIANCON_AT_ITS_ROAD):
        recorded = recording(name)
        destination = recorded["request"]["locations"][1]
        by_destination[(destination["lat"], destination["lon"])] = recorded

    def _answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        destination = body["locations"][1]
        recorded = by_destination[(destination["lat"], destination["lon"])]
        return httpx.Response(recorded["status"], json=recorded["response"])

    router.post("/route").mock(side_effect=_answer)


@when(
    "the planner asks with access ignored for the road from that exit to Briancon's road point, 52 m from where "
    "Briancon was entered"
)
def _ask_to_briancons_road_point(compromise: dict[str, Any]) -> None:
    provider = _provider()
    request = recording(BRIANCON_AT_ITS_ROAD)["request"]
    exit_, road_point = (Coordinate(p["lat"], p["lon"]) for p in request["locations"])
    entered = recording(BRIANCON_AS_ENTERED)["request"]["locations"][1]
    compromise["at_its_road"] = _needs(
        provider, lambda: provider.route_shape(exit_, road_point, access="permissive"), "ask with access ignored"
    )
    compromise["as_entered"] = provider.route_shape(
        exit_, Coordinate(entered["lat"], entered["lon"]), access="permissive"
    )


@then("the road is found, along the recorded shape")
def _the_road_is_found(router: respx.MockRouter, compromise: dict[str, Any]) -> None:
    shape = compromise["at_its_road"]
    assert shape.available and len(shape.points) > 2, f"{BRIANCON_AT_ITS_ROAD}: read as {shape!r}"
    assert all(_ignores_access(body) for body in _asked(router, "/route")), "a road was asked without access ignored"


@then("asked the same way with Briancon where it was entered, the planner reads no road, not a failure of the engine")
def _as_entered_there_is_no_road(compromise: dict[str, Any]) -> None:
    shape = compromise["as_entered"]
    assert not shape.available, f"{BRIANCON_AS_ENTERED} (error 442): read as a road {shape!r}"


# Scenario: A matrix asked with access ignored is read like a legal one
@given(
    "the routing engine answers with its recorded matrix with access ignored from a trail exit next to a restricted "
    "road"
)
def _engine_with_recorded_permissive_matrix(router: respx.MockRouter) -> None:
    recorded = recording(PERMISSIVE_MATRIX)
    router.post("/sources_to_targets").respond(recorded["status"], json=recorded["response"])


@when("the planner asks with access ignored for the legs of that matrix")
def _ask_the_permissive_matrix(compromise: dict[str, Any]) -> None:
    provider = _provider()
    request = recording(PERMISSIVE_MATRIX)["request"]
    sources = [Coordinate(p["lat"], p["lon"]) for p in request["sources"]]
    targets = [Coordinate(p["lat"], p["lon"]) for p in request["targets"]]
    compromise["matrix"] = _needs(
        provider, lambda: provider.matrix(sources, targets, access="permissive"), "ask with access ignored"
    )


@then("every leg the recording answers is read with its recorded distance and time")
def _every_leg_is_read(compromise: dict[str, Any]) -> None:
    rows = recording(PERMISSIVE_MATRIX)["response"]["sources_to_targets"]
    expected = [
        [RoadMeasure(distance_m=round(cell["distance"] * 1000), duration_s=round(cell["time"])) for cell in row]
        for row in rows
    ]
    assert [list(row) for row in compromise["matrix"]] == expected, f"read as {compromise['matrix']!r}"


@then("the question asked the engine to ignore access, closures and restrictions")
def _the_matrix_ignored_access(router: respx.MockRouter) -> None:
    asked = _asked(router, "/sources_to_targets")
    assert asked and all(_ignores_access(body) for body in asked), f"the matrix questions: {asked}"
