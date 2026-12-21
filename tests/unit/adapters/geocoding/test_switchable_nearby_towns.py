"""The towns adapter that asks the service only while the owner's lookup is on (law L13).

Driving port: the towns adapter the planner registers as its towns service, called the two ways anything reaches
that service - the offer at a cut (`towns_near`) and the start-up probe (`probe`). Driven ports: the real towns
adapter it wraps (a double that records every call it is given) and the switch it reads the owner's choice from (a
double the test changes between two calls, as the owner does from the Road map screen while the planner runs).

Observable: whether the wrapped towns adapter was called at all and with what point, the towns that come back, and
the outcome of the probe. The law is that while the lookup is off no call whatever reaches the service, on either
way to it, including a lookup switched off after the planner started.

The names of the adapter and of the method it reads the choice with are DISTILL's spelling of what the design names
in words (a decorator holding the real towns port and the switch, the only thing registered as the towns service);
DELIVER owns them and may rename one with its code in the same commit, saying so.
"""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from overland_planner.application.ports.nearby_towns import NearbyTownsUnavailableError, TownHit
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.coordinate import Coordinate

MONCENISIO = Coordinate(45.2187, 6.9034)
SUSA = TownHit(name="Susa", point=Coordinate(45.1374, 7.0524))


def switchable_towns() -> Any:
    """The adapter this law is about, or the assertion that says it is still missing."""
    module = "overland_planner.adapters.geocoding.switchable_nearby_towns"
    try:
        found = getattr(importlib.import_module(module), "SwitchableNearbyTowns", None)
    except ModuleNotFoundError:
        found = None
    assert found is not None, (
        "WHAT: the planner has no towns adapter that reads the owner's switch per call "
        f"({module}.SwitchableNearbyTowns). WHY: the owner switches the lookup off while the planner runs, so the "
        "decision cannot be made once at start-up. HOW: wrap the real towns adapter in one that reads the switch on "
        "every call and register that."
    )
    return found


class RecordingTowns:
    """The real towns adapter as the switchable one holds it; it records every call it is given.

    It refuses what the real adapter refuses: a point that is not a coordinate never reaches the service.
    """

    def __init__(self, hits: tuple[TownHit, ...] = (SUSA,)) -> None:
        self.hits = hits
        self.asked: list[Coordinate] = []
        self.probes = 0

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        assert isinstance(point, Coordinate), f"the towns service is asked about a point, not {point!r}"
        self.asked.append(point)
        return self.hits

    def probe(self) -> ProbeResult:
        self.probes += 1
        return ProbeResult(outcome="ok")


class SwitchSetTo:
    """The owner's choice as the adapter reads it, changeable between two calls, as the Road map screen changes it."""

    def __init__(self, choice: str) -> None:
        self.choice = choice

    def town_lookup(self) -> str:
        assert self.choice in ("on", "off"), f"the lookup is on or off, never {self.choice!r}"
        return self.choice


def test_a_cut_asked_about_while_the_lookup_is_off_reaches_the_towns_service_not_at_all() -> None:
    """L13/F1031: the offer at a cut while off - the towns service is not called and no town comes back."""
    service = RecordingTowns()
    towns = switchable_towns()(service, SwitchSetTo("off"))

    with pytest.raises(NearbyTownsUnavailableError):
        towns.towns_near(MONCENISIO)

    assert service.asked == [], (
        f"WHAT: the towns service was asked about {service.asked} while the owner had the lookup switched off. WHY: "
        "while the lookup is off nothing about the owner's stop leaves the house at all. HOW: answer the off outcome "
        "without calling the service."
    )


def test_the_start_up_of_the_planner_reaches_the_towns_service_not_at_all_while_the_lookup_is_off() -> None:
    """L13/F1032: the start-up probe while off - the service is not reached and the planner still starts well."""
    service = RecordingTowns()
    towns = switchable_towns()(service, SwitchSetTo("off"))

    outcome = towns.probe()

    assert (outcome.outcome, service.probes) == ("ok", 0), (
        f"WHAT: the planner's start-up read the towns service {service.probes} times and called the lookup "
        f"{outcome.outcome!r} while the owner had it switched off. WHY: a lookup the owner switched off is not a "
        "fault of the planner, and its start-up reaches nothing outside the house. HOW: answer the start-up itself "
        "while the lookup is off."
    )


def test_a_cut_asked_about_while_the_lookup_is_on_is_answered_from_the_towns_service() -> None:
    """L13/F1033: the offer at a cut while on - the service is asked exactly once, about that one point.

    The radius goes with the point, and that it is the one the home server names is read where it leaves the house,
    in the acceptance scenarios of the offer ("only the point of that stop and the radius left the house").
    """
    service = RecordingTowns()
    towns = switchable_towns()(service, SwitchSetTo("on"))

    offered = towns.towns_near(MONCENISIO)

    assert (offered, service.asked) == ((SUSA,), [MONCENISIO]), (
        f"WHAT: the cut was answered {offered} and the towns service was asked about {service.asked}. WHY: while the "
        "lookup is on the planner asks the service about the last stop of that stint, once, and offers what it "
        "names. HOW: pass the call through to the service while the lookup is on."
    )


def test_a_lookup_switched_off_after_the_planner_started_stops_the_very_next_call() -> None:
    """L13/F1034: the switch changed from on to off between two calls, with no restart.

    This is the one the start-up decision cannot answer: the planner built its towns service while the lookup was on
    and the owner switched it off from the Road map screen a moment later.
    """
    service = RecordingTowns()
    switch = SwitchSetTo("on")
    towns = switchable_towns()(service, switch)

    towns.towns_near(MONCENISIO)
    switch.choice = "off"
    with pytest.raises(NearbyTownsUnavailableError):
        towns.towns_near(MONCENISIO)

    assert service.asked == [MONCENISIO], (
        f"WHAT: the towns service was asked about {service.asked} across the two cuts. WHY: the owner's switch takes "
        "effect at once, on the very next cut, with no restart of the planner. HOW: read the switch on every call "
        "instead of once at start-up."
    )
