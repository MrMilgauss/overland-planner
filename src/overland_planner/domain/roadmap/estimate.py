"""How long a road-map rebuild takes (D305, D579).

pause = round(6 x GB of the new map) minutes (the build and the switch, planning paused); total = round(the rest of the
rebuild + the download) minutes, where the rest (checks, merge, build, switch) is 7.1 x GB of the map + 2.5 and the
download is its bytes at the speed the Pi last measured (none yet: Geofabrik's 0.7 MB/s a file, measured). 7.1 is
D305's 8.2 less 1.1, a GB downloaded at the Pi's own 15 MB/s, so D305's approved figures come back at that speed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

BYTES_PER_GB = 1_000_000_000
DEFAULT_BYTES_PER_SECOND = 700_000
_REST_PER_GB = 7.1
_REST_FIXED = 2.5
_PAUSE_PER_GB = 6


@dataclass(frozen=True)
class Estimate:
    total_minutes: int
    pause_minutes: int


def rest_minutes(map_bytes: int) -> float:
    """Everything but the download: the checks, the merge, the build and the switch of the whole map."""
    return _REST_PER_GB * map_bytes / BYTES_PER_GB + _REST_FIXED


def download_minutes(download_bytes: int, bytes_per_second: float) -> float:
    return download_bytes / bytes_per_second / 60


def estimate(map_bytes: int, download_bytes: int, bytes_per_second: int = DEFAULT_BYTES_PER_SECOND) -> Estimate:
    total = rest_minutes(map_bytes) + download_minutes(download_bytes, bytes_per_second)
    return Estimate(
        total_minutes=math.floor(total + 0.5),
        pause_minutes=math.floor(_PAUSE_PER_GB * map_bytes / BYTES_PER_GB + 0.5),
    )
