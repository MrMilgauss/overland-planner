"""The roads one drive offers, once the surface of a paved-only plan has decided (D24, D49, D58, L10).

Driving port: `VariantSet.of` and `LegVariant.surface`, from the domain. No driven port: pure domain.
Observable universe: the roads a drive offers to the choice, and whether any road of it went unread.
- The surface filter runs before dominance: a road read as paved is never dropped for a road read as unpaved or not
  read, whatever their corners and seconds, and a faster curvier gravel road no longer hides the paved one.
- The baseline is never dropped, so a drive whose only road is unpaved keeps it and says so.
- A curvier road whose surface could not be read is not offered, and its drive is counted among those whose roads
  could not all be compared.
- A plan that reads no surface holds no surface fact at all, so an Unpaved allowed plan offers exactly the roads it
  offered before this slice.
Test Budget: 4 behaviors (the paved road survives a faster curvier gravel one; the baseline is never dropped; an
unread curvier road leaves its drive uncompared; no surface read means no surface fact) x 2 = 8; 5 used.
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.catalog.unpaved_roads import DEFAULT_UNPAVED_ROADS
from overland_planner.domain.routing.leg_surface import UNPAVED_THRESHOLD_M, LegSurface
from overland_planner.domain.routing.leg_variant import LegVariant, VariantSet
from overland_planner.domain.routing.road_style import corner_styles

STYLES = corner_styles(DEFAULT_UNPAVED_ROADS)
PAVED = 0
GRAVEL = UNPAVED_THRESHOLD_M + 1_000


def road(index: int, seconds: int, bends: int, unpaved_m: int | None) -> LegVariant:
    return LegVariant(STYLES[index], seconds * 10, seconds, bends, unpaved_m=unpaved_m)


def test_a_paved_road_survives_a_faster_curvier_gravel_one() -> None:
    baseline = road(0, 100, 3, PAVED)
    paved = road(1, 140, 8, PAVED)
    gravel = road(3, 120, 40, GRAVEL)

    offered = VariantSet.of((baseline, gravel, paved), reads_surface=True)

    assert offered.variants == (baseline, paved), "the gravel road is never offered beside a paved baseline"
    assert [one.bends for one in VariantSet.of((baseline, gravel, paved)).variants] == [3, 40], (
        "without the surface read, dominance drops the paved road for the faster, curvier gravel one"
    )


def test_a_drive_whose_only_road_is_unpaved_keeps_it() -> None:
    baseline = road(0, 100, 3, GRAVEL)
    gravel = road(3, 150, 40, GRAVEL)

    offered = VariantSet.of((baseline, gravel), reads_surface=True)

    assert offered.variants == (baseline,), "a road read as unpaved is never offered beside the baseline"
    assert offered.baseline.surface is LegSurface.UNPAVED, "the drive says what the road it keeps really is"
    assert offered.all_compared, "every road of this drive was read, so nothing went uncompared"


def test_a_paved_road_is_offered_beside_a_baseline_that_is_not_paved() -> None:
    baseline = road(0, 100, 3, GRAVEL)
    paved = road(2, 160, 2, PAVED)

    offered = VariantSet.of((baseline, paved), reads_surface=True)

    assert offered.variants == (baseline, paved), "a paved road is offered even with fewer corners than the baseline"


def test_a_curvier_road_nobody_could_read_leaves_its_drive_uncompared() -> None:
    baseline = road(0, 100, 3, PAVED)
    unread = road(3, 150, 40, None)

    offered = VariantSet.of((baseline, unread), reads_surface=True)

    assert offered.variants == (baseline,), "a road whose surface could not be read is never offered"
    assert offered.unread and not offered.all_compared, "its drive is counted among those not all compared"
    assert offered.compared, "the drive itself is not left out of the choice: it keeps its baseline in it"


@settings(max_examples=100, deadline=None)
@given(
    drive=st.lists(
        st.tuples(st.integers(1, 2_000), st.integers(0, 300), st.sampled_from([PAVED, GRAVEL, None])),
        min_size=1,
        max_size=4,
    )
)
def test_the_baseline_is_never_dropped_and_only_paved_roads_join_it(drive: list[tuple[int, int, int | None]]) -> None:
    roads = [road(min(index, 3), seconds, bends, unpaved_m) for index, (seconds, bends, unpaved_m) in enumerate(drive)]

    offered = VariantSet.of(roads, reads_surface=True)

    assert offered.baseline == roads[0], "the road the extra time is measured from is always kept"
    assert all(one.surface.is_paved for one in offered.variants[1:]), "only roads read as paved are offered beside it"
    assert offered.unread == any(one.surface is LegSurface.NOT_CHECKED for one in roads[1:])
    read_none = VariantSet.of(roads)
    assert all(one.unpaved_m is None for one in read_none.variants), "a plan that reads nothing holds no surface fact"
