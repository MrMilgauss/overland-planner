"""The choice of one road per drive within one limit for the whole trip (D12, L4, L7, L9, L11, C2).

Test Budget: 9 behaviors (the most corners the limit pays for; the four-term order with the surfaces read; the whole
trip never above the ceiling, wherever the ceiling lies; a plan is always made; the sentence matches what happened; the
figures a run keeps and is read back with; a drive whose curvier road could not be read; the curviest road of every
drive answered whatever the limit; the dominated states dropped without changing the answer) x 2 = 18. The best choice
is worked out here by trying every combination of roads, which is only honest for a handful of drives (L11 bounds its
enumeration to 8); the trip-sized cases check the ceiling and the sentences instead.
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from dataclasses import replace

from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.catalog.corner_limit import CornerLimit
from overland_planner.domain.catalog.unpaved_roads import DEFAULT_UNPAVED_ROADS
from overland_planner.domain.planning.corner_choice import CornerChoice, CornerFigures
from overland_planner.domain.routing.leg_surface import UNPAVED_THRESHOLD_M
from overland_planner.domain.routing.leg_variant import LeftOutCause, LegVariant, VariantSet
from overland_planner.domain.routing.road_style import corner_styles

CORNER_STYLES = corner_styles(DEFAULT_UNPAVED_ROADS)
BASELINE_STYLE = CORNER_STYLES[0]


def roads(seconds_and_bends: Sequence[tuple[int, int]]) -> list[LegVariant]:
    """The roads of one drive, the first of them the baseline, each at the next curvature strength."""
    return [
        LegVariant(CORNER_STYLES[min(index, len(CORNER_STYLES) - 1)], seconds * 10, seconds, bends)
        for index, (seconds, bends) in enumerate(seconds_and_bends)
    ]


def best_by_hand(legs: Sequence[Sequence[LegVariant]], limit: CornerLimit, baseline_s: int) -> tuple[int, int]:
    """The most corners of every combination of roads that fits the limit, and the quickest way of driving them."""
    fitting = [
        (sum(road.bends for road in taken), sum(road.seconds for road in taken))
        for taken in itertools.product(*legs)
        if sum(road.seconds for road in taken) <= limit.ceiling_s(baseline_s)
    ]
    most = max(bends for bends, _ in fitting)
    return most, min(seconds for bends, seconds in fitting if bends == most)


small_legs = st.lists(
    st.lists(st.tuples(st.integers(1, 60), st.integers(0, 6)), min_size=1, max_size=3),
    min_size=1,
    max_size=4,
)
trip_legs = st.lists(
    st.lists(st.tuples(st.integers(1, 20_000), st.integers(0, 300)), min_size=1, max_size=4),
    min_size=1,
    max_size=60,
)
limits = st.integers(0, 200)


@settings(max_examples=200, deadline=None)
@given(drives=small_legs, percent=limits)
def test_the_choice_is_the_best_of_every_combination_of_roads(
    drives: list[list[tuple[int, int]]], percent: int
) -> None:
    """L4 and C2 on small trips: exactly the corners and the driving time of the best combination."""
    legs = [roads(drive) for drive in drives]
    baseline_s = sum(leg[0].seconds for leg in legs)
    limit = CornerLimit.of(percent)
    outcome = CornerChoice.best([VariantSet.of(leg) for leg in legs], limit, baseline_s)
    assert (outcome.bends, outcome.road_s) == best_by_hand(legs, limit, baseline_s)


@settings(max_examples=50, deadline=None)
@given(drives=trip_legs, percent=limits)
def test_a_trip_sized_plan_is_made_and_never_above_the_ceiling(
    drives: list[list[tuple[int, int]]], percent: int
) -> None:
    """L4 and L7 on trips of up to 60 drives: a selection is always answered and it fits the limit."""
    legs = [VariantSet.of(roads(drive)) for drive in drives]
    baseline_s = sum(leg.baseline.seconds for leg in legs)
    limit = CornerLimit.of(percent)
    outcome = CornerChoice.best(legs, limit, baseline_s)
    assert len(outcome.chosen) == len(legs)
    assert outcome.road_s <= limit.ceiling_s(baseline_s)
    assert outcome.bends >= outcome.fastest_bends


def test_with_no_extra_time_the_plan_is_the_fastest_route_and_no_curvier_route_fits() -> None:
    """L7: the baseline road of every drive fits any limit, and the sentence says the choice was made."""
    legs = [VariantSet.of(roads([(100, 1), (130, 9)])), VariantSet.of(roads([(50, 2), (52, 7)]))]
    outcome = CornerChoice.best(legs, CornerLimit.of(0), 150)
    assert outcome.road_s == 150
    assert (outcome.bends, outcome.fastest_bends, outcome.extra_pct) == (3, 3, 0)
    assert (outcome.no_curvier_route, outcome.some_not_compared) == (True, False)


def test_a_drive_left_out_is_never_told_that_no_curvier_route_fits() -> None:
    """D45: the two sentences are never both true, and a left-out drive gets its own one."""
    left_out = VariantSet.of(roads([(100, 1)]), LeftOutCause.LOOKUP_FAILED)
    legs = [left_out, VariantSet.of(roads([(50, 2), (52, 7)]))]
    outcome = CornerChoice.best(legs, CornerLimit.of(0), 150)
    assert (outcome.no_curvier_route, outcome.some_not_compared) == (False, True)
    assert outcome.left_out == (LeftOutCause.LOOKUP_FAILED,)


def test_a_plan_drawn_slightly_faster_than_its_baseline_costs_no_extra_time_at_all() -> None:
    """A curvier road can be drawn a little faster than the baseline road of the same drive; the plan then costs no
    extra time, never less than none, so the rider never reads a negative percentage."""
    curvier_and_quicker = VariantSet.of(roads([(10_600, 380), (10_480, 383)]))
    outcome = CornerChoice.best([curvier_and_quicker], CornerLimit.of(0), 10_600)

    assert outcome.road_s < 10_600, "the chosen road is the quicker, curvier one"
    assert (outcome.bends, outcome.fastest_bends) == (383, 380)
    assert outcome.extra_pct == 0
    assert outcome.figures.extra_pct == 0
    assert CornerFigures.of_stored(outcome.figures.stored()) == outcome.figures, "a stored run reads back the same"


def test_a_trip_that_drives_no_road_at_all_keeps_its_baseline_and_says_no_extra_time() -> None:
    """Y8: with a baseline total of 0 the extra time is nothing at all, never a percentage of nothing."""
    outcome = CornerChoice.best([VariantSet.of(roads([(0, 0)]))], CornerLimit.of(25), 0)
    assert outcome.road_s == 0
    assert outcome.extra_pct is None
    assert outcome.no_curvier_route


def test_the_curviest_roads_of_every_drive_are_answered_whatever_the_limit() -> None:
    """D39 and D41: the most-bends selection is answered from S1, for the sentence S4 composes."""
    legs = [VariantSet.of(roads([(100, 1), (130, 9)])), VariantSet.of(roads([(50, 2), (52, 7)]))]
    outcome = CornerChoice.best(legs, CornerLimit.of(0), 150)
    assert (outcome.most_bends, outcome.most_bends_s) == (16, 182)


# ------------------------------------------------------------------ L11: the four-term order, the surfaces read

PAVED_M = 0
UNPAVED_M = UNPAVED_THRESHOLD_M + 1_000
# the three surface states a road can be read as: paved, unpaved with its metres, and a road nobody could read
SURFACES = st.sampled_from([PAVED_M, UNPAVED_M, None])
surfaced_legs = st.lists(
    st.lists(st.tuples(st.integers(1, 60), st.integers(0, 6), SURFACES), min_size=1, max_size=3),
    min_size=1,
    max_size=8,  # L11: the enumeration this is checked against is bounded to 8 drives
)


def surfaced(drive: Sequence[tuple[int, int, int | None]]) -> list[LegVariant]:
    """The roads of one drive, the first the baseline, each at the next strength, with what was read of its surface."""
    return [
        LegVariant(CORNER_STYLES[min(index, len(CORNER_STYLES) - 1)], seconds * 10, seconds, bends, unpaved_m=unpaved_m)
        for index, (seconds, bends, unpaved_m) in enumerate(drive)
    ]


def best_of_the_four_terms(
    legs: Sequence[Sequence[LegVariant]], limit: CornerLimit, baseline_s: int
) -> tuple[int, int, int]:
    """The best candidate of the order of D12 over every combination: the most drives on a road read as paved, then
    the most corners, then the least driving time."""
    ranked = [
        (
            sum(1 for road in taken if road.surface.is_paved),
            sum(road.bends for road in taken),
            -sum(road.seconds for road in taken),
        )
        for taken in itertools.product(*legs)
        if sum(road.seconds for road in taken) <= limit.ceiling_s(baseline_s)
    ]
    return max(ranked)


@settings(max_examples=200, deadline=None)
@given(drives=surfaced_legs, percent=limits)
def test_the_choice_answers_the_best_of_the_four_terms(
    drives: list[list[tuple[int, int, int | None]]], percent: int
) -> None:
    """L11: a road read as paved is chosen over an unpaved or unread one even with fewer corners whenever it fits."""
    legs = [surfaced(drive) for drive in drives]
    offered = [VariantSet.of(leg, reads_surface=True) for leg in legs]
    baseline_s = sum(leg[0].seconds for leg in legs)
    limit = CornerLimit.of(percent)

    outcome = CornerChoice.best(offered, limit, baseline_s)

    kept = [list(one.variants) for one in offered]
    assert (outcome.paved_drives, outcome.bends, -outcome.road_s) == best_of_the_four_terms(kept, limit, baseline_s)
    for one, chosen in zip(offered, outcome.chosen, strict=True):
        assert one.baseline in one.variants, "L10: no drive ever loses its baseline"
        assert chosen is one.baseline or chosen.surface.is_paved, (
            "L10: the road chosen is the baseline of that drive or a road read as paved"
        )


@settings(max_examples=100, deadline=None)
@given(drives=surfaced_legs, percent=limits)
def test_with_unpaved_allowed_the_choice_is_the_one_the_corners_alone_give(
    drives: list[list[tuple[int, int, int | None]]], percent: int
) -> None:
    """L10: where no surface is read the plan is the plan the same inputs gave before this feature."""
    legs = [surfaced(drive) for drive in drives]
    baseline_s = sum(leg[0].seconds for leg in legs)
    limit = CornerLimit.of(percent)

    read_none = CornerChoice.best([VariantSet.of(leg) for leg in legs], limit, baseline_s)
    without_surface = CornerChoice.best(
        [VariantSet.of([replace(road, unpaved_m=None) for road in leg]) for leg in legs], limit, baseline_s
    )

    assert read_none.chosen == without_surface.chosen, "the roads chosen are the ones the corners alone give"
    assert read_none.paved_drives == 0, "a set built without reading the surface holds no surface fact at all"
    assert read_none.figures.not_compared == 0, "nothing is uncompared where no surface was read"


# --------------------------------------------------------- the chooser answers the same with far fewer states kept
def quickest_per_value_unpruned(legs: Sequence[VariantSet], ceiling_s: int) -> tuple[LegVariant, ...] | None:
    """The chooser as it was before the dominated states were dropped, kept here as the reference of that change: it
    keeps every pair of paved drives and corners the trip reaches, which is what made a 60-drive trip costly."""
    roads = [sorted(leg.variants, key=lambda one: (one.style.curvature, one.seconds, one.bends)) for leg in legs]
    layers: list[dict[tuple[int, int], tuple[int, tuple[int, int], int]]] = []
    reached: dict[tuple[int, int], tuple[int, tuple[int, int], int]] = {(0, 0): (0, (0, 0), 0)}
    for leg in roads:
        nxt: dict[tuple[int, int], tuple[int, tuple[int, int], int]] = {}
        for value, (seconds, _, _) in reached.items():
            for index, road in enumerate(leg):
                driven = seconds + road.seconds
                if driven > ceiling_s:
                    continue
                reaching = (value[0] + (1 if road.surface.is_paved else 0), value[1] + road.bends)
                standing = nxt.get(reaching)
                if standing is None or (driven, index) < (standing[0], standing[2]):
                    nxt[reaching] = (driven, value, index)
        if not nxt:
            return None
        layers.append(nxt)
        reached = nxt
    value = max(reached)
    taken: list[LegVariant] = []
    for leg, layer in zip(reversed(roads), reversed(layers), strict=True):
        _, before, index = layer[value]
        taken.append(leg[index])
        value = before
    return tuple(reversed(taken))


trip_sized_legs = st.lists(
    st.lists(st.tuples(st.integers(1, 600), st.integers(0, 40), SURFACES), min_size=1, max_size=4),
    min_size=1,
    max_size=60,  # a trip of 60 drives, the largest the planner plans
)


@settings(max_examples=50, deadline=None)
@given(drives=trip_sized_legs, percent=limits)
def test_dropping_the_dominated_states_answers_exactly_what_keeping_them_all_answered(
    drives: list[list[tuple[int, int, int | None]]], percent: int
) -> None:
    """The same roads, the same order, the same ties: a state another state beats on every term cannot lead anywhere
    the other cannot lead as well, so dropping it changes no answer, only the work."""
    offered = [VariantSet.of(surfaced(drive), reads_surface=True) for drive in drives]
    baseline_s = sum(leg.baseline.seconds for leg in offered)
    limit = CornerLimit.of(percent)

    outcome = CornerChoice.best(offered, limit, baseline_s)

    reference = quickest_per_value_unpruned(offered, limit.ceiling_s(baseline_s))
    expected = tuple(leg.baseline for leg in offered) if reference is None else reference
    assert outcome.chosen == expected


# ------------------------------------------------------------- D37: the figures a run keeps and is read back with

WRITTEN = CornerFigures(
    limit_pct=75,
    baseline_s=4_000,
    extra_pct=42,
    bends=61,
    fastest_bends=17,
    most_bends=93,
    most_bends_s=9_100,
    not_compared=3,
    no_curvier_route=False,
)


def test_a_run_keeps_every_figure_under_its_own_name_and_is_read_back_whole() -> None:
    """D37: what a corners run writes into its inputs, each figure under its own name, and the same figures read back
    from it; a figure kept under another name, or read from another name, would reach the rider as nothing."""
    kept = WRITTEN.stored()

    assert kept == {
        "limit_pct": 75,
        "baseline_s": 4_000,
        "extra_pct": 42,
        "bends": 61,
        "fastest_bends": 17,
        "most_bends": 93,
        "most_bends_s": 9_100,
        "not_compared": 3,
        "no_curvier_route": False,
    }
    assert CornerFigures.of_stored(kept) == WRITTEN


def test_a_run_that_never_asked_for_most_corners_carries_no_figures_at_all() -> None:
    """A plan of another goal, and anything that is no figures at all, is read back as nothing to say."""
    assert [CornerFigures.of_stored(stored) for stored in (None, {}, {"objective": "time"}, [], "corners")] == [
        None
    ] * 5


def test_a_run_written_before_a_figure_existed_is_read_back_with_that_figure_at_nothing() -> None:
    """A run of an older planner carries the limit and the fastest route alone: every figure added since reads as
    nothing driven and nothing left out, never as a run that cannot be read at all."""
    older = {"limit_pct": 50, "baseline_s": 3_600, "extra_pct": None}

    assert CornerFigures.of_stored(older) == CornerFigures(
        limit_pct=50,
        baseline_s=3_600,
        extra_pct=None,
        bends=0,
        fastest_bends=0,
        most_bends=0,
        most_bends_s=0,
        not_compared=0,
        no_curvier_route=False,
    )


def test_a_trip_with_no_drive_at_all_is_a_plan_with_nothing_to_say() -> None:
    """A trip of one stop drives nothing: no road is chosen, no corner is driven and no curvier route is named."""
    limit = CornerLimit.of(50)

    outcome = CornerChoice.best([], limit, 0)

    assert (outcome.chosen, outcome.baseline, outcome.left_out) == ((), (), ())
    assert (outcome.limit, outcome.baseline_s) == (limit, 0)
    assert (outcome.most_bends, outcome.most_bends_s, outcome.unread) == (0, 0, 0)
    assert outcome.figures.much_curvier_pct is None


def test_a_drive_whose_curvier_road_could_not_be_read_is_counted_once_among_those_not_compared() -> None:
    """D45, D49: a drive is counted once however many of its roads went unread, and a drive whose roads were all read
    is not counted at all."""
    unread = [
        VariantSet.of(surfaced([(100, 1, PAVED_M), (130, 9, None), (140, 9, None)]), reads_surface=True),
        VariantSet.of(surfaced([(100, 1, PAVED_M), (130, 9, None)]), reads_surface=True),
        VariantSet.of(surfaced([(50, 2, PAVED_M), (52, 7, PAVED_M)]), reads_surface=True),
    ]

    outcome = CornerChoice.best(unread, CornerLimit.of(50), 250)

    assert [leg.unread for leg in unread] == [True, True, False]
    assert (outcome.unread, outcome.figures.not_compared) == (2, 2)
    assert outcome.some_not_compared and not outcome.no_curvier_route


def test_a_ceiling_below_the_roads_as_drawn_keeps_every_drive_on_its_baseline_road() -> None:
    """L7: a plan is always made. The leg table measured this trip faster than the road map draws it, so at no extra
    time at all not one drawn road fits, and every drive keeps the road the table holds."""
    legs = [VariantSet.of(roads([(100, 1), (130, 9)])), VariantSet.of(roads([(50, 2), (52, 7)]))]

    outcome = CornerChoice.best(legs, CornerLimit.of(0), 100)  # the table says 100 s, the drawn baselines take 150

    assert outcome.chosen == outcome.baseline
    assert outcome.road_s == 150 and outcome.extra_pct == 50
