"""The run detail and run list as served (slice 10, D498, D499): what a stored run and its comparison read as JSON.

Driving port: the HTTP resources' `of` mapping from the planning facade's read models (`PlanRunDetail`, `HistoryRow`),
dumped as the routes serve them. Single examples per rule; the comparison's own rules live in the domain tests.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from overland_planner.adapters.http.schemas import PlanRunDetailResource, PlanRunResource
from overland_planner.application.planning.facade import HistoryRow
from overland_planner.application.ports.plan_run_repository import PlanRunDetail, RunChanges
from overland_planner.domain.planning.consideration import ConsideredItem
from overland_planner.domain.planning.plan_run import PlanReport, PlanStop, Totals
from overland_planner.domain.planning.run_comparison import ChangedStop

MADE = datetime(2026, 12, 7, 13, 32, 5, tzinfo=UTC)
BEFORE = datetime(2026, 12, 6, 9, 15, tzinfo=UTC)
OLD_LIST_KEYS = {"id", "number", "status", "stale", "reproducible", "not_fully_optimised"}
CASA = PlanStop("casa", "Casa", "poi", None)
TOTALS = Totals(road_km=170.0, road_s=10200, offroad_km=0.0, offroad_s=0.0, total_km=170.0, total_s=10200.0)


def run(**fields: Any) -> PlanRunDetail:
    base: dict[str, Any] = {"id": "r2", "project_id": "p", "number": 2, "status": "ready", "failure_reason": None}
    return PlanRunDetail(**{"stops": (CASA, CASA), "created_at": MADE, **base, **fields})


def changes(**fields: Any) -> RunChanges:
    removed = ChangedStop("sale", "Via del Sale", "track", "removed", None, 2)
    moved = ChangedStop("lago", "Lago del Moncenisio", "poi", "moved", 2, 1)
    figures: dict[str, Any] = {
        "stops": (moved, removed),
        "stop_count": 4,
        "previous_stop_count": 5,
        "total_km": -29.8,
        "total_s": -5340.0,
        "road_km": -10.0,
        "road_s": -600,
        "offroad_km": -19.8,
        "offroad_s": -4740.0,
        "to_check_before": 0,
        "to_check_after": 0,
        "previous_run_id": "r1",
        "since": BEFORE,
    }
    return RunChanges(**{**figures, **fields})


def served_detail(detail: PlanRunDetail) -> dict[str, Any]:
    served: dict[str, Any] = PlanRunDetailResource.of(detail).model_dump(mode="json")
    return served


def served_row(row: HistoryRow) -> dict[str, Any]:
    served: dict[str, Any] = PlanRunResource.of(row).model_dump(mode="json")
    return served


@pytest.mark.parametrize(("made", "served"), [(MADE, "2026-12-07T13:32:05+00:00"), (None, None)])
def test_the_detail_says_when_the_run_was_made_in_utc_with_its_offset(made: datetime | None, served: Any) -> None:
    assert served_detail(run(created_at=made))["created_at"] == served


def test_the_detail_serves_what_changed_since_the_ready_run_before_signed_and_null_when_nothing_to_compare() -> None:
    assert served_detail(run(changes=None))["changes"] is None

    served = served_detail(run(changes=changes()))["changes"]

    assert served == {
        "since": "2026-12-06T09:15:00+00:00",
        "previous_run_id": "r1",
        "unchanged": False,
        "stops": [
            {
                "item_id": "lago",
                "name": "Lago del Moncenisio",
                "type": "poi",
                "change": "moved",
                "row": 2,
                "was_row": 1,
            },
            {
                "item_id": "sale",
                "name": "Via del Sale",
                "type": "track",
                "change": "removed",
                "row": None,
                "was_row": 2,
            },
        ],
        "stop_count": 4,
        "previous_stop_count": 5,
        "total_km": -29.8,
        "total_s": -5340.0,
        "road_km": -10.0,
        "road_s": -600,
        "offroad_km": -19.8,
        "offroad_s": -4740.0,
        "to_check_before": 0,
        "to_check_after": 0,
    }


def test_the_detail_leaves_the_roads_to_check_out_and_reads_unchanged_when_nothing_shows() -> None:
    nothing = changes(stops=(), total_km=0.0, total_s=0.0, road_km=0.0, road_s=0, offroad_km=0.0, offroad_s=0.0)
    served = served_detail(run(changes=replace(nothing, to_check_before=None, to_check_after=None)))["changes"]

    assert (served["unchanged"], served["to_check_before"], served["to_check_after"]) == (True, None, None)


def test_a_ready_run_of_the_list_keeps_its_keys_and_adds_when_its_km_time_and_roads_to_check() -> None:
    row = HistoryRow(run(totals=TOTALS, reproducible=False, not_fully_optimised="time_limit"), True, 2)

    served = served_row(row)

    assert {key: served[key] for key in OLD_LIST_KEYS} == {
        "id": "r2",
        "number": 2,
        "status": "ready",
        "stale": True,
        "reproducible": False,
        "not_fully_optimised": "time_limit",
    }
    assert (served["created_at"], served["total_km"], served["total_s"]) == (
        "2026-12-07T13:32:05+00:00",
        170.0,
        10200.0,
    )
    assert (served["to_check"], served["failure"]) == (2, None)


def test_a_ready_run_stored_before_totals_lists_no_km_nor_time() -> None:
    served = served_row(HistoryRow(run(totals=None, created_at=None), False, 0))

    assert (served["created_at"], served["total_km"], served["total_s"], served["failure"]) == (None, None, None, None)


def test_a_failed_run_of_the_list_says_why_with_what_it_could_not_reach_and_no_figures() -> None:
    island = ConsideredItem("isola", "Isola del Giglio", "poi", "failed", (), "unreachable", 0)
    lago = ConsideredItem("lago", "Lago del Moncenisio", "poi", "included", ())
    report = PlanReport(reason="No road reaches it", considered=(lago, island), bridge_m=300, search_m=1500)
    failed = run(status="failed", failure_reason="unreachable", stops=(), report=report, messages=("It failed.",))

    served = served_row(HistoryRow(failed, False, None))

    assert (served["total_km"], served["total_s"], served["to_check"]) == (None, None, None)
    assert served["failure"] == {
        "reason": "unreachable",
        "messages": ["It failed."],
        "report_reason": "No road reaches it",
        "failed": [
            {
                "item_id": "isola",
                "name": "Isola del Giglio",
                "off_road_m": 0,
                "type": "poi",
                "reason": "unreachable",
                "surface": None,
            }
        ],
        "bridge_m": 300,
        "search_m": 1500,
    }


def test_a_failed_run_stored_without_a_report_still_says_its_reason() -> None:
    failed = run(status="failed", failure_reason="optimizer_failed", stops=(), report=None)

    failure = served_row(HistoryRow(failed, False, None))["failure"]

    assert failure == {
        "reason": "optimizer_failed",
        "messages": [],
        "report_reason": None,
        "failed": [],
        "bridge_m": None,
        "search_m": None,
    }
