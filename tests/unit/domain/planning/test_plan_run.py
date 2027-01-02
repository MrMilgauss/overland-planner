"""The totals of a plan (FR-6.2, ADR-017 section 3) and the failed items of its report.

Driving ports: `Totals.of(stops)` and `PlanReport.failed_items()`, pure. A retrace is the track driven back, so its km
and time are off-road at the track's length; no stop kind adds a key or a penalty. A place's visit (`visit_s`, D392) is
stop time: `stop_s`, and `total_s` is road + off-road + stop; each stop's `cumulative_s` (`ending`) counts the visits up
to it, so the last one is the total. Oracles are sums worked out here from the stops' own fields.
A failed item carries the reason of its own row (acceptance 5); a row kept with no reason of its own keeps the reason of
the run, which is how a report stored before those reasons reads.
Test Budget: 2 behaviors (the totals and cumulative values of any stops, whatever their order; a failed item carries the
reason of its row, or the name alone when its row kept none) x 2 = 4.
"""

from __future__ import annotations

import math
from typing import Any

from hypothesis import example, given
from hypothesis import strategies as st

from overland_planner.domain.planning.consideration import ConsideredItem
from overland_planner.domain.planning.plan_run import FailedItem, PlanReport, PlanStop, Totals
from tests.common.state_delta import assert_state_delta, set_to

km = st.floats(min_value=0.0, max_value=500.0, allow_nan=False, allow_infinity=False)
seconds = st.floats(min_value=0.0, max_value=100_000.0, allow_nan=False, allow_infinity=False)


@st.composite
def stops_of_any_kind(draw: st.DrawFn) -> PlanStop:
    kind = draw(st.sampled_from(("poi", "track", "retrace")))
    has_leg = draw(st.booleans()) and kind != "retrace"  # a retrace is not a road leg
    return PlanStop(
        item_id="i",
        name="n",
        kind=kind,
        leg_km=draw(km) if has_leg else None,
        leg_s=draw(st.integers(0, 100_000)) if has_leg else None,
        track_km=draw(km) if kind != "poi" else None,
        offroad_s=draw(seconds) if kind != "poi" else None,
        visit_s=draw(st.integers(0, 86_400)) if kind == "poi" else None,
    )


@given(stops=st.lists(stops_of_any_kind(), min_size=1, max_size=12), data=st.data())
def test_totals_count_road_legs_as_road_and_tracks_and_retraces_as_offroad_whatever_the_order(
    stops: list[PlanStop], data: st.DataObject
) -> None:
    shuffled = data.draw(st.permutations(stops))
    universe = {"stops.read", "totals"}
    before: dict[str, Any] = {"stops.read": tuple(stops), "totals": None}

    totals = Totals.of(shuffled)

    road_km = math.fsum(s.leg_km or 0.0 for s in stops)
    road_s = sum(s.leg_s or 0 for s in stops)
    offroad_km = math.fsum(s.track_km or 0.0 for s in stops if s.kind != "poi")
    offroad_s = math.fsum(s.offroad_s or 0.0 for s in stops if s.kind != "poi")
    total_km = math.fsum([s.leg_km or 0.0 for s in stops] + [s.track_km or 0.0 for s in stops])
    stop_s = math.fsum(s.visit_s or 0 for s in stops)
    total_s = math.fsum([s.leg_s or 0 for s in stops] + [s.offroad_s or 0.0 for s in stops] + [stop_s])
    expected = Totals(road_km, road_s, offroad_km, offroad_s, total_km, total_s, stop_s=stop_s)
    after = {"stops.read": tuple(stops), "totals": totals}
    assert_state_delta(before, after, universe, {"totals": set_to(expected)}, strict=True)
    ended: list[PlanStop] = []
    for stop in shuffled:
        ended.append(stop.ending(ended))
    assert ended[-1].cumulative_s == total_s, "the last stop ends at the total"


rows_of_a_failed_report = st.lists(
    st.tuples(
        st.sampled_from(["Assietta", "Colle delle Finestre", "Lago Nero", "Firenze"]),
        st.sampled_from(["included", "excluded", "failed"]),
        st.sampled_from([None, "unreachable", "no_paved_road"]),
    ),
    min_size=1,
    max_size=6,
)


@given(rows=rows_of_a_failed_report)
@example(rows=[("Assietta", "failed", None)])  # a row stored before the reasons of its own
@example(rows=[("Assietta", "failed", None), ("Lago Nero", "failed", "no_paved_road")])
def test_a_failed_item_carries_the_reason_of_its_row_and_a_row_without_one_carries_its_name(
    rows: list[tuple[str, str, str | None]],
) -> None:
    """Acceptance 5: the report answers the failed items with the reason each row kept, so a place whose row kept none
    is named alone and reads the reason of the run, as a report stored before those reasons does."""
    considered = tuple(
        ConsideredItem(f"i{number}", name, "poi", status, reason=reason)  # type: ignore[arg-type]
        for number, (name, status, reason) in enumerate(rows)
    )
    report = PlanReport(reason="no_paved_road", items=("never read",), considered=considered)

    failed = report.failed_items()

    expected = tuple(
        name if reason is None else FailedItem(name, reason) for name, status, reason in rows if status == "failed"
    )
    assert failed == expected, "every failed row, in order, with the reason of its own row or its name alone"
