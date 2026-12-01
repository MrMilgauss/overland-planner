"""ImportWarningService (US-14, D393, D391): Marco dismisses an import warning of an item of his trip.

Driving port: `ImportWarningService` from the catalog facade (the warnings read back through `TrackDetailsService`).
Driven ports: `CatalogUnitOfWork` (in-memory double), `EventLog` (recording double), `Clock`.
Observable universe = what the trip shows: each item's unresolved warnings, the revision and the logged events.
Test Budget: 2 behaviors (a dismissal hides the warning, once and for all, without a revision raise; an unknown
warning or another trip's is refused and nothing changes) x 2 = 4; 2 used.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from overland_planner.application.catalog.facade import (
    ImportWarningService,
    PoiService,
    ProjectNotFoundError,
    ProjectService,
    TrackDetailsService,
    WarningNotFoundError,
)
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {"warnings", "project.revision", "events"}
NOW = datetime(2027, 6, 1, tzinfo=UTC)


class Trips:
    def __init__(self) -> None:
        self.catalog = InMemoryCatalog()
        self.events = RecordingEventLog()
        clock = FakeClock(NOW)
        self.projects = ProjectService(self.catalog.unit_of_work, clock, RecordingEventLog())
        places = PoiService(self.catalog.unit_of_work, clock)
        self.details = TrackDetailsService(self.catalog.unit_of_work, InMemoryFileStore(), RecordingEventLog())
        self.warnings = ImportWarningService(self.catalog.unit_of_work, self.events, clock)
        self.trip, self.other = (self.projects.create(name).id for name in ("Alpi", "Pirenei"))
        for trip in (self.trip, self.other):
            places.add(trip, "Briancon", 44.9, 6.64)
        self.warned = places.add(self.trip, "Briancon centro", 44.9003, 6.64).warnings[0].id
        self.other_warned = places.add(self.other, "Briancon centro", 44.9003, 6.64).warnings[0].id

    def view(self) -> dict[str, Any]:
        return {
            "warnings": tuple((v.item.name, w.warning.text) for v in self.details.list(self.trip) for w in v.warnings),
            "project.revision": self.projects.open(self.trip).revision,
            "events": tuple(self.events.events),
        }


def test_a_dismissed_warning_is_gone_without_a_revision_raise_and_a_second_dismissal_changes_nothing() -> None:
    trips = Trips()
    before = trips.view()
    assert before["warnings"] == (("Briancon centro", "Possible duplicate of 'Briancon' (33 m away)"),)

    trips.warnings.dismiss(trips.trip, trips.warned)
    after_first = trips.view()
    trips.warnings.dismiss(trips.trip, trips.warned)

    dismissed = ("import.warning.dismissed", {"project_id": trips.trip, "warning_id": trips.warned})
    expected = {"warnings": set_to(()), "events": set_to((dismissed,))}
    assert_state_delta(before, after_first, UNIVERSE, expected, strict=True)
    assert trips.view() == after_first | {"events": (dismissed, dismissed)}  # each answer is logged; no state moves
    assert trips.catalog.dismissed == {trips.warned: NOW}


@pytest.mark.parametrize(
    ("which", "refusal"),
    [("unknown", WarningNotFoundError), ("another trip's", WarningNotFoundError), ("no trip", ProjectNotFoundError)],
)
def test_an_unknown_warning_or_another_trips_is_refused_and_nothing_changes(
    which: str, refusal: type[Exception]
) -> None:
    trips = Trips()
    before = trips.view()
    project, warning = {
        "unknown": (trips.trip, 999),
        "another trip's": (trips.trip, trips.other_warned),
        "no trip": ("nope", trips.warned),
    }[which]

    with pytest.raises(refusal):
        trips.warnings.dismiss(project, warning)

    assert_state_delta(before, trips.view(), UNIVERSE, {}, strict=True)
    assert trips.catalog.dismissed == {}
