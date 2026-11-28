"""Tier B (D114): the plan-iteration journey of slices 04/05 as a Hypothesis state machine, in memory.

Marco iterates on one generated trip (`generated_projects`, the Alpine box of the slice 02 properties): he excludes and
includes items one at a time or several at once, removes items, chooses Start and End, and plans, in any order. The
driving port is `PlanIteration` (steps/in_memory_planning.py): the catalog's use cases on `InMemoryCatalog` and
Calculate through `InMemoryComposition`; its methods are the in-memory twins of the Tier A step-methods of the same
names (`set_included`, `set_included_many`, `remove_item`, `set_anchors`, `calculate_a_plan`), and the invariants call
the A-3 checks of steps/consideration_steps.py.

The model is the test's own: each item's flag, the anchors, the revision, and which run is the latest with the trip
as it was then. Rules (slice 04 DESIGN, D330-D336): a refused change (an anchor excluded, an unknown id) changes
nothing; a repeat of the current flags changes nothing; any other change raises the revision once; an anchor chosen is
brought into the plan; removing an anchor clears it.

Invariants: the latest run's report lists every item of the trip at that run once, with the status of its flag then;
the plan reads Stale after any change and never after a refused one or a repeat; no change creates a run.

Time: each plan is a real OR-Tools solve in-process with `solution_limit` 100 (D215); 12 steps per journey.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    precondition,
    rule,
    run_state_machine_as_test,
)

from overland_planner.domain.catalog.item import CatalogItem
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from tests.acceptance.overland_route_planner_mvp.steps.consideration_steps import (
    assert_lists_every_item_once,
    assert_status_matches_flag_then,
)
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import PROPERTY_BUDGET
from tests.acceptance.overland_route_planner_mvp.steps.in_memory_planning import (
    PROJECT,
    TRIP_VIEW,
    GeneratedPlan,
    GeneratedProject,
    PlanIteration,
    generated_projects,
)
from tests.common.state_delta import assert_state_delta

GONE = "gone-item"  # an id no trip holds: an item removed in another window
TRIP_LOW, TRIP_HIGH = 3, 6  # included items per generated trip, anchors counted (0-2 Excluded besides)
STEPS = 12  # changes and plans per journey


class PlanIterationJourney(RuleBasedStateMachine):
    """Any sequence of Marco's changes and plans on one trip, with the model of what each run must have considered."""

    trip: PlanIteration
    project: GeneratedProject
    originals: dict[str, CatalogItem]
    flags: dict[str, bool]  # each item of the trip now, in list order: in the plan or not
    start: str | None
    end: str | None
    revision: int
    runs: int
    latest: tuple[str, GeneratedProject, int] | None  # the latest run: id, the trip as it was then, its revision

    @initialize(project=generated_projects(TRIP_LOW, TRIP_HIGH))
    def open_the_trip(self, project: GeneratedProject) -> None:
        self.trip = PlanIteration(project, PROPERTY_BUDGET)
        self.project = project
        self.originals = {item.id: item for item in project.snapshot.items}
        self.flags = {item.id: item.included for item in project.snapshot.items}
        self.start, self.end = project.snapshot.start_item_id, project.snapshot.end_item_id
        self.revision, self.runs, self.latest = 1, 0, None

    # ------------------------------------------------------------------------------------------------- rules
    @rule(data=st.data())
    def exclude(self, data: st.DataObject) -> None:
        item_id = data.draw(st.sampled_from([*self.flags, GONE]), label="exclude")
        self._change(lambda: self.trip.set_included(item_id, False), [item_id], included=False)

    @rule(data=st.data())
    def include(self, data: st.DataObject) -> None:
        item_id = data.draw(st.sampled_from([*self.flags, GONE]), label="include")
        self._change(lambda: self.trip.set_included(item_id, True), [item_id], included=True)

    @rule(data=st.data(), included=st.booleans())
    def bulk_change(self, data: st.DataObject, included: bool) -> None:
        ticked = data.draw(st.lists(st.sampled_from([*self.flags, GONE]), min_size=1, max_size=4), label="ticked")
        self._change(lambda: self.trip.set_included_many(ticked, included), ticked, included=included)

    @rule(data=st.data())
    def remove(self, data: st.DataObject) -> None:
        item_id = data.draw(st.sampled_from([*self.flags, GONE]), label="remove")
        before = self.trip.trip_view()
        refusal = self.trip.remove_item(item_id)
        if item_id == GONE:
            assert refusal == "not_found", f"removing an unknown item answered {refusal!r}"
        else:
            assert refusal is None, f"removing {item_id} was refused: {refusal}"
            del self.flags[item_id]
            self.start = None if self.start == item_id else self.start
            self.end = None if self.end == item_id else self.end
        self._expect(before, changed=refusal is None)

    @precondition(lambda self: any(isinstance(self.originals[item_id], PoiItem) for item_id in self.flags))
    @rule(data=st.data())
    def choose_anchors(self, data: st.DataObject) -> None:
        places = [item_id for item_id in self.flags if isinstance(self.originals[item_id], PoiItem)]
        start = data.draw(st.sampled_from(places), label="Start")
        end = data.draw(st.sampled_from(places), label="End")
        before = self.trip.trip_view()
        refusal = self.trip.set_anchors(start, end)
        assert refusal is None, f"choosing {start} -> {end} was refused: {refusal}"
        self.start, self.end = start, end
        self.flags[start] = self.flags[end] = True  # an Excluded place chosen is brought into the plan (D336)
        self._expect(before, changed=True)  # every choice of anchors is one more revision

    @precondition(lambda self: self.start is not None and self.end is not None)
    @rule()
    def plan(self) -> None:
        detail = self.trip.calculate_a_plan()  # asserts one more run, stored ready, and the guard finds nothing
        self.runs += 1
        self.latest = (detail.id, self._trip_now(), self.revision)

    # -------------------------------------------------------------------------------------------- invariants
    @invariant()
    def the_latest_report_lists_every_item_then_once_with_its_flag_then(self) -> None:
        if self.latest is None:
            return
        run_id, trip_then, _ = self.latest
        detail = self.trip.planner.runs.get(run_id)  # read again: a later change never rewrites a past report
        assert detail is not None, "the latest run cannot be opened"
        plan = GeneratedPlan(trip_then, detail)
        assert_lists_every_item_once(plan)
        assert_status_matches_flag_then(plan)

    @invariant()
    def the_plan_reads_stale_exactly_after_a_change(self) -> None:
        if self.latest is None:
            return
        listed = self.trip.planner.runs.list(PROJECT)
        latest, computed_at = listed[-1], self.latest[2]
        assert latest.stale is (computed_at != self.revision), (
            f"run #{latest.number} reads stale={latest.stale} at revision {self.revision}, computed at {computed_at}"
        )

    @invariant()
    def no_change_creates_a_run(self) -> None:
        listed = self.trip.planner.runs.list(PROJECT)
        assert [run.number for run in listed] == list(range(1, self.runs + 1)), f"runs {listed} after {self.runs} plans"

    # ------------------------------------------------------------------------------------------------- model
    def _change(self, change: Any, item_ids: list[str], *, included: bool) -> None:
        """One choice of flags: refused whole on an unknown id (first) or an anchor excluded; otherwise the flags
        that differ change, and the revision rises once when any did."""
        before = self.trip.trip_view()
        refusal = change()
        if GONE in item_ids:
            expected = "not_found"
        elif not included and {self.start, self.end} & set(item_ids):
            expected = "anchor_always_included"
        else:
            expected = None
        assert refusal == expected, f"choosing {item_ids} included={included} answered {refusal!r}, not {expected!r}"
        differing = [] if expected else [item_id for item_id in item_ids if self.flags[item_id] != included]
        for item_id in differing:
            self.flags[item_id] = included
        self._expect(before, changed=bool(differing))

    def _expect(self, before: dict[str, Any], *, changed: bool) -> None:
        """What Marco reads after one change: his items as the model has them; one more revision and every run Stale
        after a change; nothing moved after a refusal or a repeat; never a new run."""
        after = self.trip.trip_view()
        if not changed:
            assert_state_delta(before, after, TRIP_VIEW, {})
            return
        self.revision += 1
        rows = self._rows_now()
        assert_state_delta(
            before,
            after,
            TRIP_VIEW,
            {
                "project.items": lambda old, new: new == rows,
                "project.revision": lambda old, new: new == old + 1 == self.revision,
                "project.stale_runs": lambda old, new: new == tuple((number, True) for number, _ in old),
            },
        )

    def _rows_now(self) -> tuple[tuple[str, str, bool, str | None], ...]:
        def anchor(item_id: str) -> str | None:
            roles = (item_id == self.start, item_id == self.end)
            return {(True, True): "start_end", (True, False): "start", (False, True): "end"}.get(roles)

        return tuple(sorted((self.originals[i].type, i, flag, anchor(i)) for i, flag in self.flags.items()))

    def _trip_now(self) -> GeneratedProject:
        items = tuple(replace(self.originals[item_id], included=flag) for item_id, flag in self.flags.items())
        return replace(self.project, snapshot=ProjectSnapshot(self.start, self.end, items))


JOURNEY_SETTINGS = settings(
    settings.default,
    stateful_step_count=STEPS,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


# 1.4 s at profile dev (default suite, pre-push), 11.6 s at profile ci on the Mac: over D221's 3 s, so CI runs it in
# the slow-properties job (10), not in job 2.
@pytest.mark.heavy_property
def test_marco_iterates_on_his_plan_in_any_order() -> None:
    run_state_machine_as_test(PlanIterationJourney, settings=JOURNEY_SETTINGS)
