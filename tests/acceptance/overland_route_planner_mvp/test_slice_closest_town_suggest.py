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

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403

FEATURE = "slice-closest-town-suggest.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@scenario(FEATURE, "Marco is offered the towns near the stop where he cut")
def test_marco_is_offered_the_towns_near_the_stop_where_he_cut() -> None:
    """The three nearest towns a road reaches, each with its name and how far it lies; the trip untouched."""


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


@scenario(FEATURE, "The planner finds no town near the stop where Marco cut")
def test_the_planner_finds_no_town_near_the_stop_where_marco_cut() -> None:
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
