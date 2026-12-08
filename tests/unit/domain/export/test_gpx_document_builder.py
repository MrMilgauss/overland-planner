"""The stored itinerary becomes the GPX document's waypoints and tracks (US-02b, D10, ADR-010).

Driving port: `GpxDocumentBuilder.build`, pure. Observable universe: the document's `name`, `description`, `waypoints`
and `tracks`, each as it would be written. Test Budget: 7 behaviors (waypoints are the distinct POI items with only a
round-trip anchor suffixed, each described by its rows; road legs are named tracks, one fewer than the stops, each the
road shape of its row or straight without one; trails keep their points, in itinerary order among the legs; the
document is labelled by its trip and the plan's local date and time, never a run number (D514); a retrace is its own leg
of the track reversed and a leg is marked when it is Unconfirmed; the document's report and its out-of-date marks
(D534); identical places stay two identical points) x 2 = 14; 11 used.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, Literal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.export.gpx_document import GpxDocument
from overland_planner.domain.export.gpx_document_builder import GpxDocumentBuilder
from overland_planner.domain.planning.consideration import ConsideredItem
from overland_planner.domain.planning.plan_run import PlanReport, PlanStop
from overland_planner.domain.planning.stints import Stint, Stints
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {"name", "description", "waypoints", "tracks"}
ROAD_LEGS_UNIVERSE = {"road_legs"}

CASA = Coordinate(45.07, 7.68)
BRIANCON = Coordinate(44.9, 6.64)
ENTRY = TrackPoint.at(45.05, 7.04, 1650.0)
MIDDLE = TrackPoint.at(45.0, 6.95)
EXIT = TrackPoint.at(44.96, 6.88, 1530.0)
TRIP = "Alpi Occidentali giugno 2027"
MADE_AT = datetime(2026, 12, 7, 14, 32, tzinfo=timezone(timedelta(hours=1)))  # the plan's local time (D514)
TRIP_NAME = "Alpi Occidentali giugno 2027, plan of 7 Dec 2026 14:32"
NO_LIST = "This plan stored no list of what it considered."
# fixed English names, whatever the locale
MONTHS = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]  # fixed English names, whatever the locale


def _view(document: GpxDocument) -> dict[str, Any]:
    return {
        "name": document.name,
        "description": document.description,
        "waypoints": tuple((point.name, point.location, point.description) for point in document.waypoints),
        "tracks": tuple(
            (track.name, track.number, track.kind, track.description, track.points) for track in document.tracks
        ),
    }


def _poi(item_id: str, name: str, place: Coordinate, leg_km: float | None = 1.0) -> PlanStop:
    return PlanStop(item_id=item_id, name=name, kind="poi", leg_km=leg_km, location=place)


def _trail(item_id: str, name: str, points: tuple[TrackPoint, ...]) -> PlanStop:
    return PlanStop(
        item_id=item_id,
        name=name,
        kind="track",
        leg_km=1.0,
        entry=points[0].coordinate,
        exit=points[-1].coordinate,
        direction_version=1,
        point_count=len(points),
        canonical_sha256="hash",
    )


@dataclass(frozen=True)
class _Plan:
    number: int
    stops: tuple[PlanStop, ...]
    trail_points: dict[str, tuple[TrackPoint, ...]]
    waypoints: tuple[tuple[str, Coordinate, str], ...]

    def built(self) -> GpxDocument:
        return GpxDocumentBuilder(TRIP, MADE_AT, self.stops, self.trail_points).build()

    def tracks(self) -> tuple[tuple[str, int, str, None, tuple[TrackPoint, ...]], ...]:
        """Every stop but the first is reached by its road leg; a trail follows the leg that reaches it."""
        rows: list[tuple[str, int, str, None, tuple[TrackPoint, ...]]] = []
        for number, stop in enumerate(self.stops, start=1):
            if number > 1:
                previous = self.stops[number - 2]
                ends = (TrackPoint(previous.exit or _at(previous)), TrackPoint(stop.entry or _at(stop)))
                rows.append((f"Leg {number - 1}: {previous.name} -> {stop.name}", number - 1, "road", None, ends))
            if stop.kind == "track":
                rows.append((stop.name, number, "offroad", None, self.trail_points[stop.item_id]))
        return tuple(rows)


def _at(stop: PlanStop) -> Coordinate:
    assert stop.location is not None
    return stop.location


_places = st.builds(Coordinate, st.floats(-90, 90), st.floats(-180, 180))
_names = st.text(alphabet="Ab ,'->", min_size=1, max_size=5)  # few letters, so different items often share a name
_points = st.builds(TrackPoint, _places, st.none() | st.floats(-500, 9000))
_trail_rows = st.tuples(st.just("track"), _names, st.lists(_points, min_size=2, max_size=6).map(tuple))
_poi_rows = st.tuples(st.just("poi"), _names, _places)


def _plan_of(
    number: int, start: tuple[str, Coordinate], end: tuple[str, Coordinate] | None, middle: list[tuple[str, str, Any]]
) -> _Plan:
    stops = [_poi("start", start[0], start[1], None)]
    points: dict[str, tuple[TrackPoint, ...]] = {}
    waypoints = []
    last = len(middle) + 2
    for position, (kind, name, content) in enumerate(middle):
        item_id = f"item-{position}"
        if kind == "track":
            stops.append(_trail(item_id, name, content))
            points[item_id] = content
        else:
            stops.append(_poi(item_id, name, content))
            waypoints.append((name, content, f"Stop {position + 2} - Included"))
    if end is None:
        stops.append(_poi("start", start[0], start[1]))
        anchor = (f"{start[0]} (S/E)", start[1], f"Stops 1 and {last} - Included")
        return _Plan(number, tuple(stops), points, (anchor, *waypoints))
    stops.append(_poi("end", end[0], end[1]))
    ends = ((start[0], start[1], "Stop 1 - Included"), (end[0], end[1], f"Stop {last} - Included"))
    return _Plan(number, tuple(stops), points, (ends[0], *waypoints, ends[1]))


_plans = st.builds(
    _plan_of,
    st.integers(1, 10_000),
    st.tuples(_names, _places),
    st.none() | st.tuples(_names, _places),
    st.lists(_trail_rows | _poi_rows, max_size=5),
)


@given(plan=_plans)
def test_any_plan_becomes_its_waypoints_and_its_legs_and_trails_in_itinerary_order(plan: _Plan) -> None:
    assert_state_delta(
        _view(GpxDocument()),
        _view(plan.built()),
        UNIVERSE,
        {
            "name": set_to(TRIP_NAME),
            "description": set_to(NO_LIST),
            "waypoints": set_to(plan.waypoints),
            "tracks": set_to(plan.tracks()),
        },
        strict=True,
    )


@given(plan=_plans)
def test_road_legs_are_one_fewer_than_the_stops_and_each_a_straight_line(plan: _Plan) -> None:
    def _straight_legs(_old: Any, new: tuple[tuple[TrackPoint, ...], ...]) -> bool:
        return len(new) == len(plan.stops) - 1 and all(len(points) == 2 for points in new)

    road_legs = tuple(track.points for track in plan.built().tracks if track.kind == "road")

    assert_state_delta(
        {"road_legs": ()}, {"road_legs": road_legs}, ROAD_LEGS_UNIVERSE, {"road_legs": _straight_legs}, strict=True
    )


def test_a_round_trip_reads_as_the_plan_marco_sees() -> None:
    # bypass: the literal file of the slice's story, written by hand; the properties above state the rule.
    points = (ENTRY, MIDDLE, EXIT)
    stops = (
        _poi("casa", "Casa Marco, Torino", CASA, None),
        _trail("assietta", "Strada dell'Assietta", points),
        _poi("briancon", "Briancon", BRIANCON),
        _poi("casa", "Casa Marco, Torino", CASA),
    )

    document = GpxDocumentBuilder(TRIP, MADE_AT, stops, {"assietta": points}).build()

    assert_state_delta(
        _view(GpxDocument()),
        _view(document),
        UNIVERSE,
        {
            "name": set_to(TRIP_NAME),
            "description": set_to(NO_LIST),
            "waypoints": set_to(
                (
                    ("Casa Marco, Torino (S/E)", CASA, "Stops 1 and 4 - Included"),
                    ("Briancon", BRIANCON, "Stop 3 - Included"),
                ),
            ),
            "tracks": set_to(
                (
                    (
                        "Leg 1: Casa Marco, Torino -> Strada dell'Assietta",
                        1,
                        "road",
                        None,
                        (TrackPoint(CASA), TrackPoint(ENTRY.coordinate)),
                    ),
                    ("Strada dell'Assietta", 2, "offroad", None, points),
                    (
                        "Leg 2: Strada dell'Assietta -> Briancon",
                        2,
                        "road",
                        None,
                        (TrackPoint(EXIT.coordinate), TrackPoint(BRIANCON)),
                    ),
                    (
                        "Leg 3: Briancon -> Casa Marco, Torino",
                        3,
                        "road",
                        None,
                        (TrackPoint(BRIANCON), TrackPoint(CASA)),
                    ),
                ),
            ),
        },
        strict=True,
    )


def test_a_zero_length_leg_still_appears_as_a_two_point_track() -> None:
    # bypass: one fixed geometry: a trail that starts exactly where the Start place is.
    points = (TrackPoint(CASA), EXIT)
    stops = (
        _poi("casa", "Casa", CASA, None),
        _trail("trail", "Trail", points),
        _poi("casa", "Casa", CASA),
    )

    legs = [
        track
        for track in GpxDocumentBuilder(TRIP, MADE_AT, stops, {"trail": points}).build().tracks
        if track.kind == "road"
    ]

    assert_state_delta(
        {"road_legs": ()},
        {"road_legs": tuple((track.name, track.points) for track in legs)},
        ROAD_LEGS_UNIVERSE,
        {
            "road_legs": set_to(
                (
                    ("Leg 1: Casa -> Trail", (TrackPoint(CASA), TrackPoint(CASA))),
                    ("Leg 2: Trail -> Casa", (TrackPoint(EXIT.coordinate), TrackPoint(CASA))),
                )
            )
        },
        strict=True,
    )


# bypass: the two itineraries too short to be a round trip; they have no content to vary.
@pytest.mark.parametrize(
    ("stops", "waypoints"),
    [((), ()), ((_poi("casa", "Casa", CASA, None),), (("Casa", CASA, "Stop 1 - Included"),))],
)
def test_an_itinerary_too_short_to_return_names_no_anchor_and_no_leg(
    stops: tuple[PlanStop, ...], waypoints: tuple[tuple[str, Coordinate, str], ...]
) -> None:
    assert_state_delta(
        _view(GpxDocument()),
        _view(GpxDocumentBuilder(TRIP, MADE_AT, stops, {}).build()),
        UNIVERSE,
        {"name": set_to(TRIP_NAME), "description": set_to(NO_LIST), "waypoints": set_to(waypoints)},
        strict=True,
    )


_RETRACE_REASON = "retraces the trail backwards; check it is drivable in reverse"
_DRIVEN_BACK = "Drives the trail back the way it came. Check it can be driven in reverse."  # the owner's words, D453
_reasons = st.none() | st.text(alphabet="abc 12.-,", min_size=1, max_size=12)
_levels = st.tuples(st.sampled_from(["confirmed", "unconfirmed"]), _reasons)
_long_points = st.lists(_points, min_size=3, max_size=5).map(tuple).filter(lambda points: points != points[::-1])
_kinds = st.sampled_from(["poi", "track", "retrace"])


@dataclass(frozen=True)
class _Marked:
    """Any itinerary, retraces anywhere (first, last, consecutive) and any legs Unconfirmed; the oracle is the file the
    story states, written leg by leg without the builder."""

    stops: tuple[PlanStop, ...]
    pool: dict[str, tuple[TrackPoint, ...]]
    expected: tuple[tuple[str, int, str, tuple[TrackPoint, ...]], ...]

    def built(self) -> GpxDocument:
        return GpxDocumentBuilder(TRIP, MADE_AT, self.stops, self.pool).build()


def _marked_plan(
    pool_points: list[tuple[TrackPoint, ...]],
    rows: list[tuple[str, int, tuple[Literal["confirmed", "unconfirmed"], str | None]]],
) -> _Marked:
    pool = {f"track-{index}": points for index, points in enumerate(pool_points)}
    stops: list[PlanStop] = []
    for position, (kind, pick, (level, reason)) in enumerate(rows):
        track_id = f"track-{pick % len(pool_points)}"
        points = pool[track_id]
        if kind == "retrace":
            stops.append(
                PlanStop(
                    track_id, f"Retrace {track_id}", "retrace", None,
                    entry=points[-1].coordinate, exit=points[0].coordinate,
                    confidence="unconfirmed", reason=_RETRACE_REASON,
                )
            )  # fmt: skip
            continue
        stop = (
            _poi(f"poi-{position}", f"P{position}", Coordinate(position + 1.0, 2.0))
            if kind == "poi"
            else _trail(track_id, track_id, points)
        )
        stops.append(replace(stop, leg_km=None if position == 0 else 1.0, leg_confidence=level, leg_reason=reason))
    return _Marked(tuple(stops), pool, _file_of(stops, pool))


def _suffix(reason: str | None) -> str:
    return f" [UNCONFIRMED - {reason}]" if reason else " [UNCONFIRMED]"


def _file_of(
    stops: list[PlanStop], pool: dict[str, tuple[TrackPoint, ...]]
) -> tuple[tuple[str, int, str, tuple[TrackPoint, ...]], ...]:
    rows: list[tuple[str, int, str, tuple[TrackPoint, ...]]] = []
    legs = 0
    for number, stop in enumerate(stops, start=1):
        if stop.kind == "retrace":
            name = f"{stop.name}{_suffix(_DRIVEN_BACK)}"  # the sentence, not the stored code (D457, D472)
            rows.append((name, number, "retrace", pool[stop.item_id][::-1]))
            continue
        if number > 1:
            legs += 1
            origin = stops[number - 2]
            left = origin.exit if origin.kind != "poi" else origin.location
            reached = stop.entry if stop.kind == "track" else stop.location
            assert left is not None
            assert reached is not None
            marked = _suffix(stop.leg_reason) if stop.leg_confidence == "unconfirmed" else ""
            ends = (TrackPoint(left), TrackPoint(reached))
            rows.append((f"Leg {legs}: {origin.name} -> {stop.name}{marked}", number - 1, "road", ends))
        if stop.kind == "track":
            rows.append((stop.name, number, "offroad", pool[stop.item_id]))
    return tuple(rows)


_marked_plans = st.builds(
    _marked_plan,
    st.lists(_long_points, min_size=1, max_size=3),
    st.lists(st.tuples(_kinds, st.integers(0, 9), _levels), min_size=1, max_size=7),
)


@given(plan=_marked_plans)
def test_a_retrace_is_its_own_marked_leg_and_every_unconfirmed_leg_is_marked(plan: _Marked) -> None:
    document = plan.built()

    assert_state_delta(
        {"tracks": ()},
        {"tracks": tuple((t.name, t.number, t.kind, t.points) for t in document.tracks)},
        {"tracks"},
        {"tracks": set_to(plan.expected)},
        strict=True,
    )


@given(plan=_marked_plans)
def test_a_trail_is_written_once_forwards_and_its_reverse_only_as_a_retrace(plan: _Marked) -> None:
    stored = [stop.item_id for stop in plan.stops if stop.kind == "track"]
    backwards = {points[::-1] for points in plan.pool.values()}

    document = plan.built()

    written = tuple((track.name, track.points) for track in document.tracks if track.kind == "offroad")
    reversed_as = {track.kind for track in document.tracks if track.points in backwards}
    assert_state_delta(
        {"offroad": (), "reverse_kinds": set()},
        {"offroad": written, "reverse_kinds": reversed_as},
        {"offroad", "reverse_kinds"},
        {
            "offroad": set_to(
                tuple((stop.name, plan.pool[stop.item_id]) for stop in plan.stops if stop.kind == "track")
            ),
            "reverse_kinds": set_to({"retrace"} if any(s.kind == "retrace" for s in plan.stops) else set()),
        },
        strict=True,
    )
    assert len(written) == len(stored)


# bypass: the owner's example (D514) and the edges of the written form (one-digit day, padded hour, a zone far
# from UTC whose wall clock is what is written); the property below states the rest.
@pytest.mark.parametrize(
    ("trip", "made_at", "name"),
    [
        (TRIP, MADE_AT, TRIP_NAME),
        ("Pirenei", datetime(2027, 1, 3, 9, 5, tzinfo=UTC), "Pirenei, plan of 3 Jan 2027 09:05"),
        (
            "Corsica",
            datetime(2026, 5, 31, 23, 59, tzinfo=timezone(timedelta(hours=-7))),
            "Corsica, plan of 31 May 2026 23:59",
        ),
        ("Sud", datetime(2026, 9, 15, 0, 0), "Sud, plan of 15 Sep 2026 00:00"),
    ],
)
def test_the_trip_inside_the_file_is_named_by_the_trip_and_the_plans_local_date_and_time(
    trip: str, made_at: datetime, name: str
) -> None:
    assert GpxDocumentBuilder(trip, made_at, (), {}).build().name == name


@given(
    trip=st.text(min_size=1, max_size=40),
    made_at=st.datetimes(min_value=datetime(2000, 1, 1), max_value=datetime(2099, 12, 31)),
    estimate=st.booleans(),
)
def test_the_trip_is_named_an_estimate_only_for_a_plan_on_the_offline_road_map_and_never_by_a_run_number(
    trip: str, made_at: datetime, estimate: bool
) -> None:
    stops = (_poi("casa", "Casa", CASA),)

    name = GpxDocumentBuilder(trip, made_at, stops, {}, estimate=estimate).build().name or ""

    when = name.removeprefix(f"{trip}, plan of ").removesuffix(" (estimate)" if estimate else "")
    assert name.startswith(f"{trip}, plan of ") and name.endswith(" (estimate)") == estimate
    day, month, year, hour_minute = when.split(" ")
    hour, minute = hour_minute.split(":")
    read_back = datetime(int(year), MONTHS.index(month) + 1, int(day), int(hour), int(minute))
    assert read_back == made_at.replace(second=0, microsecond=0) and len(hour) == len(minute) == 2


def test_a_compromise_road_is_named_with_its_sentence_at_each_end() -> None:
    """D457: "[UNCONFIRMED - <sentence>]" replaces the stored code; the owner's words of the slice 06b scenario."""
    home = _poi("home", "Casa Marco, Torino", Coordinate(45.07, 7.68))
    lake = _poi("lake", "Lago Nero", Coordinate(45.10, 7.70))
    link = {"leg_km": 9.0, "leg_confidence": "unconfirmed", "leg_reason": "off_road_link"}
    stops = (
        home,
        replace(lake, **link, leg_link_to_m=1200),  # type: ignore[arg-type]
        replace(home, **link, leg_link_from_m=1200),  # type: ignore[arg-type]
    )

    names = [track.name for track in GpxDocumentBuilder(TRIP, MADE_AT, stops, {}).build().tracks]

    assert names == [
        "Leg 1: Casa Marco, Torino -> Lago Nero [UNCONFIRMED - Lago Nero is 1.2 km from the nearest road. "
        "The last part is a straight line.]",
        "Leg 2: Lago Nero -> Casa Marco, Torino [UNCONFIRMED - Lago Nero is 1.2 km from the nearest road. "
        "The first part is a straight line.]",
    ]


def _bend(leg: tuple[TrackPoint, ...], bends: int) -> tuple[Coordinate, ...]:
    """A road of `bends` points between a leg's two ends, as a routing engine could answer it."""
    first, last = leg[0].coordinate, leg[-1].coordinate
    centre = (first.longitude + last.longitude) / 2
    toward_zero = -1 if centre > 0 else 1  # never past longitude 180
    middle = tuple(Coordinate(first.latitude, centre + toward_zero * i / 1000) for i in range(bends))
    return (first, *middle, last)


@given(plan=_plans, chosen=st.sets(st.integers(2, 8)), bends=st.integers(1, 4))
def test_each_road_leg_is_the_shape_of_its_row_and_straight_without_one(
    plan: _Plan, chosen: set[int], bends: int
) -> None:
    straight = plan.tracks()
    rows = {number + 1: track for track in straight if track[2] == "road" for number in [track[1]]}
    shapes = {row: _bend(rows[row][4], bends) for row in chosen if row in rows}

    built = GpxDocumentBuilder(TRIP, MADE_AT, plan.stops, plan.trail_points, road_shapes=shapes).build()

    expected = tuple(
        (*track[:4], tuple(TrackPoint(point) for point in shapes[track[1] + 1]))
        if track[2] == "road" and track[1] + 1 in shapes
        else track
        for track in straight
    )
    assert_state_delta(
        {"tracks": ()},
        {"tracks": _view(built)["tracks"]},
        {"tracks"},
        {"tracks": set_to(expected)},
        strict=True,
    )


def test_identical_places_stay_two_identical_points_beside_a_shaped_road() -> None:
    # bypass: one fixed geometry (D544 8): the road shapes answer nothing for a leg between identical places.
    points = (TrackPoint(CASA), EXIT)
    stops = (_poi("casa", "Casa", CASA, None), _trail("trail", "Trail", points), _poi("casa", "Casa", CASA))
    road = (EXIT.coordinate, Coordinate(45.0, 7.3), CASA)

    legs = [
        (track.name, track.number, track.points)
        for track in GpxDocumentBuilder(TRIP, MADE_AT, stops, {"trail": points}, road_shapes={3: road}).build().tracks
        if track.kind == "road"
    ]

    assert legs == [
        ("Leg 1: Casa -> Trail", 1, (TrackPoint(CASA), TrackPoint(CASA))),
        ("Leg 2: Trail -> Casa", 2, tuple(TrackPoint(point) for point in road)),
    ]


def test_a_compromise_road_keeps_its_straight_links_and_the_file_counts_its_roads_to_check() -> None:
    # bypass: the slice 06b compromise trip (D453, D462, D550): the road shape with its straight link, and the retrace.
    points = (ENTRY, MIDDLE, EXIT)
    home = _poi("home", "Casa Marco, Torino", CASA, None)
    trail = replace(_trail("sommeiller", "Colle del Sommeiller", points), leg_link_to_m=600)
    trail = replace(trail, leg_confidence="unconfirmed", leg_reason="off_road_link")
    back = PlanStop(
        "sommeiller", "Colle del Sommeiller", "retrace", None, entry=EXIT.coordinate, exit=ENTRY.coordinate,
        confidence="unconfirmed", reason=_RETRACE_REASON,
    )  # fmt: skip
    home_again = replace(home, leg_km=1.0, leg_confidence="unconfirmed", leg_reason="off_road_link")
    home_again = replace(home_again, leg_link_from_m=600)
    linked = (ENTRY.coordinate, Coordinate(45.05, 7.05), Coordinate(45.06, 7.5), CASA)  # the link, then the road
    report = PlanReport(considered=(ConsideredItem("home", "Casa Marco, Torino", "poi", "included", (1, 4)),))

    document = GpxDocumentBuilder(
        TRIP, MADE_AT, (home, trail, back, home_again), {"sommeiller": points}, road_shapes={4: linked}, report=report
    ).build()

    road_back = [track for track in document.tracks if track.kind == "road"][-1]
    assert (road_back.name.split(" [")[0], road_back.number, road_back.points) == (
        "Leg 2: Colle del Sommeiller -> Casa Marco, Torino",
        3,
        tuple(TrackPoint(point) for point in linked),
    )
    assert [track.kind for track in document.tracks] == ["road", "offroad", "retrace", "road"]
    assert document.description == (
        "What this plan considered (1):\nCasa Marco, Torino - Included - stops 1 and 4\nRoads to check on the ground: 3"
    )


@given(estimate=st.booleans(), stale=st.booleans())
def test_an_out_of_date_plan_is_marked_last_in_its_name_and_first_in_its_description(
    estimate: bool, stale: bool
) -> None:
    stops = (_poi("casa", "Casa", CASA, None), _poi("casa", "Casa", CASA))
    report = PlanReport(considered=(ConsideredItem("casa", "Casa", "poi", "included", (1, 2)),))

    document = GpxDocumentBuilder(TRIP, MADE_AT, stops, {}, estimate=estimate, stale=stale, report=report).build()

    marks = (" (estimate)" if estimate else "") + (" (out of date)" if stale else "")
    first = ["The trip changed since this plan."] if stale else []
    assert document.name == f"{TRIP_NAME}{marks}"
    assert (document.description or "").split("\n") == [
        *first,
        "What this plan considered (1):",
        "Casa - Included - stops 1 and 2",
    ]


# ------------------------------------------------------------------------------------------- stint files (D535, D544 5)
LAGO = Coordinate(45.25, 6.9)
_SALE = (ENTRY, MIDDLE, EXIT)
_STINT_TRIP = (  # rows 0-5: Start, a place, a trail, its retrace, a place, End (the round-trip anchor)
    _poi("casa", "Casa Marco, Torino", CASA, None),
    _poi("briancon", "Briancon", BRIANCON),
    _trail("sale", "Via del Sale", _SALE),
    PlanStop(
        item_id="sale", name="Retrace Via del Sale", kind="retrace", leg_km=None, entry=EXIT.coordinate,
        exit=ENTRY.coordinate, confidence="unconfirmed", reason=_RETRACE_REASON,
    ),
    _poi("lago", "Lago del Moncenisio", LAGO),
    _poi("casa", "Casa Marco, Torino", CASA),
)  # fmt: skip


def _stints(*starts: int, names: tuple[str | None, ...] = ()) -> Stints:
    rows = [Stint(start, names[i] if i < len(names) else None) for i, start in enumerate(starts)]
    stints = Stints.for_itinerary(rows, len(_STINT_TRIP))
    assert isinstance(stints, Stints)
    return stints


def _stint_file(stints: Stints, k: int, **marks: bool) -> GpxDocument:
    return GpxDocumentBuilder(TRIP, MADE_AT, _STINT_TRIP, {"sale": _SALE}, stints=stints, stint=k, **marks).build()


@given(later=st.lists(st.sampled_from([2, 3, 4, 5]), unique=True, min_size=1).map(sorted))
def test_the_stint_files_hold_every_track_of_the_whole_trip_once_with_its_leg_number(later: list[int]) -> None:
    stints = _stints(0, *later)
    whole = GpxDocumentBuilder(TRIP, MADE_AT, _STINT_TRIP, {"sale": _SALE}).build()

    parts = tuple(track for k in range(1, len(later) + 2) for track in _stint_file(stints, k).tracks)

    assert_state_delta({"tracks": ()}, {"tracks": parts}, {"tracks"}, {"tracks": set_to(whole.tracks)}, strict=True)


_START_OF_STINT_2 = "Start of this stint - end of Stint 1"


# bypass: one row per kind of stop the previous stint can end on (D544 5), and stint 1 from its Start.
@pytest.mark.parametrize(
    ("cut", "k", "first_waypoint", "first_track"),
    [
        ((0, 3), 1, ("Casa Marco, Torino (S/E)", CASA, "Stops 1 and 6 - Included"), ("road", 1)),
        ((0, 2), 2, ("Briancon", BRIANCON, _START_OF_STINT_2), ("road", 2)),
        ((0, 3), 2, ("Via del Sale", EXIT.coordinate, _START_OF_STINT_2), ("retrace", 4)),
        ((0, 4), 2, ("Retrace Via del Sale", ENTRY.coordinate, _START_OF_STINT_2), ("road", 4)),
    ],
    ids=["stint 1 from the Start", "after a place", "at a retrace, after its trail's exit", "after a retrace"],
)
def test_a_stint_file_starts_where_the_previous_stint_ended(
    cut: tuple[int, ...], k: int, first_waypoint: tuple[str, Coordinate, str], first_track: tuple[str, int]
) -> None:
    document = _stint_file(_stints(*cut), k)

    assert (document.waypoints[0].name, document.waypoints[0].location, document.waypoints[0].description) == (
        first_waypoint
    )
    assert (document.tracks[0].kind, document.tracks[0].number) == first_track


def test_a_stint_file_says_which_stint_it_is_and_lists_its_stops() -> None:
    # bypass: the stint of the retrace onwards, named, on an estimate the trip moved past: every mark in its place.
    document = _stint_file(_stints(0, 3, names=(None, "Sale")), 2, estimate=True, stale=True)

    assert document.name == f"{TRIP_NAME}, Sale (stint 2 of 2) (estimate) (out of date)"
    assert (document.description or "").split("\n") == [
        "The trip changed since this plan.",
        "Stint 2 of 2: stops 4 to 6 of 6",
        "Stop 4 - Retrace Via del Sale - Included - check on the ground",
        "Stop 5 - Lago del Moncenisio - Included",
        "Stop 6 - Casa Marco, Torino - Included",
    ]
    assert [(w.name, w.description) for w in document.waypoints] == [
        ("Via del Sale", _START_OF_STINT_2),
        ("Lago del Moncenisio", "Stop 5 - Included"),
        ("Casa Marco, Torino (S/E)", "Stops 1 and 6 - Included"),
    ]
