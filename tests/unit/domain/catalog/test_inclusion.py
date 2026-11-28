"""The inclusion rule (D330, D336): Marco includes or excludes items; an anchor is always in the plan.

Driving port: the pure domain value `InclusionChange.chosen(project, items, included)` (its public interface).
Observable universe = what the change answers: `change.item_ids` (the items whose flag changes, each once, in the
order chosen), `project.revision` and `project.anchors` of the project it answers, and the refusal, if any.
Test Budget: 2 behaviors (the items whose flag differs change with one revision, none otherwise; an anchor chosen
with `false` is refused) x 2 = 4; 2 used.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.anchors import Anchors
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.inclusion import AnchorAlwaysIncludedError, InclusionChange
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.project import Project, ProjectName
from tests.common.state_delta import assert_state_delta, set_to, unchanged

PROJECT = "p"
HERE = Coordinate(45.07, 7.69)
UNIVERSE = {"change.item_ids", "project.revision", "project.anchors", "refusal"}
ANCHOR_LINE = "Start and End are always in the plan. Set another Start or End to exclude this one."


def _poi(index: int, included: bool) -> PoiItem:
    return PoiItem(id=f"poi-{index}", project_id=PROJECT, name=f"Place {index}", location=HERE, included=included)


def _track(index: int, included: bool) -> TrackItem:
    return TrackItem(
        id=f"track-{index}",
        project_id=PROJECT,
        name=f"Trail {index}",
        description=None,
        original_sha256="a",
        canonical_sha256="b",
        direction_version=1,
        point_count=2,
        entry=HERE,
        exit=HERE,
        length_m=1.0,
        included=included,
    )


@st.composite
def trips(draw: st.DrawFn) -> tuple[Project, list[CatalogItem], PoiItem]:
    """A project at any revision whose Start and End is one POI (included), and 0-8 other items with any flag."""
    anchor = PoiItem(id="home", project_id=PROJECT, name="Home", location=HERE)
    others: list[CatalogItem] = [
        draw(st.sampled_from([_poi, _track]))(index, draw(st.booleans())) for index in range(draw(st.integers(0, 8)))
    ]
    project = Project.create(PROJECT, ProjectName("Alpi"), datetime(2027, 6, 1, tzinfo=UTC))
    project = Project(
        id=project.id,
        name=project.name,
        revision=draw(st.integers(1, 50)),
        created_at=project.created_at,
        anchors=Anchors.chosen(PROJECT, anchor, anchor),
    )
    return project, others, anchor


def _view(project: Project, item_ids: tuple[str, ...] = (), refusal: str | None = None) -> dict[str, Any]:
    return {
        "change.item_ids": item_ids,
        "project.revision": project.revision,
        "project.anchors": project.anchors,
        "refusal": refusal,
    }


@given(trip=trips(), data=st.data(), included=st.booleans())
def test_the_items_whose_flag_differs_change_once_each_with_one_revision_and_none_otherwise(
    trip: tuple[Project, list[CatalogItem], PoiItem], data: st.DataObject, included: bool
) -> None:
    project, others, anchor = trip
    pool = others + ([anchor] if included else [])  # an anchor may always be chosen with `true`
    chosen = data.draw(st.lists(st.sampled_from(pool), max_size=12)) if pool else []  # duplicates allowed
    differing = tuple(dict.fromkeys(item.id for item in chosen if item.included is not included))

    change = InclusionChange.chosen(project, chosen, included)

    expected_revision = project.revision + 1 if differing else project.revision
    assert_state_delta(
        _view(project),
        _view(change.project, change.item_ids),
        UNIVERSE,
        {
            "change.item_ids": set_to(differing),
            "project.revision": set_to(expected_revision) if differing else unchanged(),
        },
        strict=True,
    )


@given(trip=trips(), data=st.data())
def test_an_anchor_chosen_with_false_is_refused_with_the_anchor_line(
    trip: tuple[Project, list[CatalogItem], PoiItem], data: st.DataObject
) -> None:
    project, others, anchor = trip
    chosen = data.draw(st.permutations([anchor, *data.draw(st.lists(st.sampled_from(others or [anchor])))]))

    with pytest.raises(AnchorAlwaysIncludedError) as refused:
        InclusionChange.chosen(project, chosen, included=False)

    assert str(refused.value) == ANCHOR_LINE
