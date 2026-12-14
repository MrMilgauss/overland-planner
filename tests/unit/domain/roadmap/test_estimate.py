"""estimate (D305, D579): pause = round(6 x GB of the map); total = round(7.1 x GB of the map + 2.5 + the download's
minutes at the measured speed). 7.1 is D305's 8.2 less 1.1, the download of a GB at the Pi's own 15 MB/s, so D305's
approved figures come back at that speed; with no speed measured yet, Geofabrik's 0.7 MB/s a file.

Test Budget: 2 behaviors (the figures, longer for more data or a slower line) x 2 = 4.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.roadmap.estimate import DEFAULT_BYTES_PER_SECOND, estimate

GB = 1_000_000_000
PI_LINE = 15_000_000  # the Pi's own line, bytes a second


@pytest.mark.parametrize(
    ("map_gb", "download_gb", "speed", "total", "pause"),
    [
        (6.4, 6.4, PI_LINE, 55, 38),  # the owner-approved screens (D305), downloaded at the Pi's own speed
        (6.6, 6.6, PI_LINE, 57, 40),
        (6.8, 6.8, PI_LINE, 58, 41),
        (6.4, 6.4, DEFAULT_BYTES_PER_SECOND, 200, 38),  # every region at Geofabrik's 0.7 MB/s: 152 minutes of download
        (8.3, 3.5, DEFAULT_BYTES_PER_SECOND, 145, 50),  # France added, the rest kept: only France is downloaded
        (4.8, 0, DEFAULT_BYTES_PER_SECOND, 37, 29),  # a region removed: nothing to download
    ],
)
def test_the_figures_count_the_build_of_the_whole_map_and_the_download_at_its_speed(
    map_gb: float, download_gb: float, speed: int, total: int, pause: int
) -> None:
    result = estimate(round(map_gb * GB), round(download_gb * GB), speed)
    assert (result.total_minutes, result.pause_minutes) == (total, pause)


@given(
    sizes=st.tuples(st.integers(0, 40 * GB), st.integers(0, 40 * GB)),
    downloads=st.tuples(st.integers(0, 40 * GB), st.integers(0, 40 * GB)),
    speeds=st.tuples(st.integers(100_000, 50_000_000), st.integers(100_000, 50_000_000)),
)
def test_more_map_more_download_or_a_slower_line_never_takes_less(
    sizes: tuple[int, int], downloads: tuple[int, int], speeds: tuple[int, int]
) -> None:
    (small, large), (less, more), (slow, fast) = sorted(sizes), sorted(downloads), sorted(speeds)
    low, high = estimate(small, less, fast), estimate(large, more, slow)
    assert low.total_minutes <= high.total_minutes
    assert low.pause_minutes <= high.pause_minutes
