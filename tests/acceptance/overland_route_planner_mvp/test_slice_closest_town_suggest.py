"""pytest-bdd binding: the towns offered where Marco cut his route, checked at the planner's own HTTP API.

The scenarios drive the real app from the composition root in-process (`@driving_port`), with the towns service
faked at the network edge by a loopback server that records every request, and the offline road map behind the
counting spy saying which towns no road comes near. Nothing here reaches the public towns service or a real road
map.

Every scenario plans the owner's route first, so each spawns the OR-Tools child (`solver_child`) and pre-push
leaves it to CI, as the stints scenarios do. The question itself ("Add the closest town?", answered yes or no),
the list Marco then reads and the stint that gets no question at all are what the dialog shows: they are checked
in web/src/lib/StintsDialog.test.ts. The cap and the order over every answer the service can give are checked in
tests/property/test_town_suggestions.py.
"""

import math
from collections.abc import Iterator

import pytest
from hypothesis import HealthCheck, assume, example, settings
from hypothesis import given as for_any
from hypothesis import strategies as st
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import (
    RADIUS_KM,
    ask_for_the_towns,
    cut_after,
    known_towns,
    offered,
    point_at,
    stop_point,
    towns_answer,
)
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import (
    MONCENISIO,
    STINTS_UNIVERSE,
    plan_the_owners_trip,
)
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.fakes import FakeClock, FakeMountTable
from tests.common.state_delta import assert_state_delta
from tests.common.workspace import workspace_data_dir

FEATURE = "slice-closest-town-suggest.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@pytest.fixture(autouse=True)
def the_planner_log_is_listened_to(world: PlannerWorld, capsys: pytest.CaptureFixture[str]) -> None:
    """The planner writes its log lines to standard output: they are captured from before it starts."""
    world.scratch["capsys"] = capsys


@scenario(FEATURE, "Marco is offered the towns near the stop where he cut")
def test_marco_is_offered_the_towns_near_the_stop_where_he_cut() -> None:
    """The three nearest towns a road reaches, each with its name and how far it lies; the trip untouched."""


@scenario(FEATURE, "No town is offered when a road comes near none of the towns around the stop")
def test_no_town_is_offered_when_a_road_comes_near_none_of_them() -> None:
    """The second cause of the same refusal: every settlement named was dropped as one no road reaches."""


@scenario(FEATURE, "Only the three nearest towns are offered when more lie near the stop")
def test_only_the_three_nearest_towns_are_offered_when_more_lie_near_the_stop() -> None:
    """L1: at most three towns are offered and no town is nearer than the one before it."""


@scenario(FEATURE, "The towns are offered for a stint that ends on a trail")
def test_the_towns_are_offered_for_a_stint_that_ends_on_a_trail() -> None:
    """L5: a cut whose last stop is a trail is offered its towns and changes nothing of the trip."""


@scenario(FEATURE, "No town is offered for the last stint, which ends at the End Marco chose")
def test_no_town_is_offered_for_the_last_stint() -> None:
    """L7: the stint that ends at the End is never asked about, and nothing leaves the house for it."""


@scenario(FEATURE, "No town is offered at the Start of the trip")
def test_no_town_is_offered_at_the_start_of_the_trip() -> None:
    """L7: the Start is never asked about, and nothing leaves the house for it."""


@scenario(FEATURE, "The planner finds no town near the last stop of the stint Marco cut")
def test_the_planner_finds_no_town_near_the_last_stop_of_the_stint() -> None:
    """L8: no settlement near the stop is an empty offer, told apart from a service that cannot answer."""


@scenario(FEATURE, "The towns lookup is switched off")
def test_the_towns_lookup_is_switched_off() -> None:
    """L8: the switch alone turns the lookup off, and nothing is asked of the service."""


@scenario(FEATURE, "The towns service does not answer")
def test_the_towns_service_does_not_answer() -> None:
    """L8: a service nobody answers at cannot look towns up now; the stint stays as it was cut."""


@scenario(FEATURE, "The towns service answers something that is not towns")
def test_the_towns_service_answers_something_that_is_not_towns() -> None:
    """L8: an answer that does not read as towns is the same plain sentence, never an invented town."""


@scenario(FEATURE, "Marco asks again after the towns service turned him away as busy")
def test_marco_asks_again_after_the_towns_service_turned_him_away_as_busy() -> None:
    """L8: a busy answer backs off, so the next ask is refused without a second call."""


# ---------------------------------------------------------------------------------------------------------------
# L5: offering towns at a cut changes no stop, no stint, no place, no revision and no plan. The route is planned
# once for every case (the real optimizer costs about a second a plan), and what the towns service answers is
# generated: any number of settlements it knows around the stop, none at all, or a service that cannot answer.
@pytest.fixture(scope="module")
def route_cut_once() -> Iterator[PlannerWorld]:
    """The owner's route, planned once for every generated answer; its own planner, kept for the whole module."""
    with workspace_data_dir("closest-town-offer") as data_dir:
        world = PlannerWorld(
            tmp_path=data_dir / "scratch",
            data_dir=data_dir,
            environ={
                "DATA_DIR": str(data_dir),
                "ROUTING_PROVIDER": "mock",
                "LOG_LEVEL": "WARNING",
                "SOLVER_BUDGET": "500",
            },
            clock=FakeClock(),
            mount_table=FakeMountTable(),
        )
        world.tmp_path.mkdir(parents=True, exist_ok=True)
        try:
            plan_the_owners_trip(world)
            known_towns(world, MONCENISIO)
            yield world
        finally:
            service = world.scratch.get("towns_service")
            if service is not None:
                service.stop()
            world.shutdown()


answers = st.one_of(
    st.just("unavailable"),
    st.lists(
        st.tuples(
            st.text(alphabet="abcdefghijklmnopqrstuvwxyz ", min_size=1, max_size=20),
            st.floats(min_value=0.0, max_value=RADIUS_KM, allow_nan=False),
            st.floats(min_value=0.0, max_value=360.0, allow_nan=False),
        ),
        max_size=10,
    ),
)


@settings(max_examples=50, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@for_any(answer=answers)
@example(answer=[])
@example(answer="unavailable")
def test_offering_towns_at_a_cut_leaves_the_trip_exactly_as_it_was(
    route_cut_once: PlannerWorld, answer: object
) -> None:
    """L5: whatever the towns service answers, the whole public reading of the trip is the same afterwards."""
    world = route_cut_once
    origin = stop_point(world, MONCENISIO)
    service = towns_answer(world)
    if answer == "unavailable":
        service.mode, service.towns = "down", ()
    else:
        named = list(answer)  # type: ignore[arg-type]
        assume(len({name for name, _, _ in named}) == len(named))
        service.mode = "healthy"
        service.towns = tuple(
            (name, *point_at(origin, km * math.cos(math.radians(bearing)), km * math.sin(math.radians(bearing))))
            for name, km, bearing in named
        )

    ask_for_the_towns(world, cut_after(world, MONCENISIO))

    answered = world.response
    assert answered is not None and answered.status_code in (200, 503), (
        f"WHAT: the cut was answered {answered.status_code if answered else 'not at all'} "
        f"({answered.text[:200] if answered else ''}). WHY: a cut Marco made is answered, with its towns or with "
        "the sentence that they cannot be looked up now. HOW: answer the offer of that cut."
    )
    if answered.status_code == 200:
        assert len(offered(world)) <= 3, "never more than three towns are offered at a cut"
    assert_state_delta(world.before, world.after, STINTS_UNIVERSE, {})
