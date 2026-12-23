#!/usr/bin/env python3
"""Build the fixture road map of CI job 7 (and of a local run) under the folder given as the one argument.

  <dir>/volume/tilesets/20261127/   road-map.json, outlines/*.poly of the eight regions and the town list of that
                                    map, map date 27 Nov 2026
  <dir>/changes/                    empty, world-writable: the planner (uid 10001) and the specs write notes
  <dir>/road-map-script.yaml        the offline road map's script (MOCK_PLAN, slice 06b D455): the synthetic "Lago Nero"
                                    of tests/e2e/compromise-legs.spec.ts lies 1.2 km from the nearest road, so the real
                                    planner reaches it with a straight part; every other pair is the straight line x 1.3

Mounted by deploy/compose.ci.yaml; the specs read `ROAD_MAP_FIXTURE_DIR/changes`. Run with `uv run python`.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tests.acceptance.overland_route_planner_mvp.steps.compromise_steps import CompromiseMap
from tests.acceptance.overland_route_planner_mvp.steps.road_map_fakes import build_volume, town_line
from tests.acceptance.overland_route_planner_mvp.steps.road_map_steps import EIGHT

TILESET = "20261127"
LAGO_NERO = (44.95, 7.6869)  # compromise-legs.spec.ts and steps/places.py: due south of "Casa Marco, Torino"
LAGO_NERO_OFF_ROAD_M = 1200
TOWN_OF_THE_MAP = (
    "Oulx",
    45.0333,
    6.8333,
)  # closest-town.spec.ts: 21 km from Briancon, where stint 1 ends (30 km radius)


def main(target: Path) -> None:
    build_volume(
        target / "volume",
        {TILESET: (list(EIGHT), datetime(2026, 11, 27, 12, tzinfo=UTC))},
        towns={TILESET: [town_line(*TOWN_OF_THE_MAP)]},
    )
    changes = target / "changes"
    changes.mkdir(parents=True, exist_ok=True)
    changes.chmod(0o777)
    script = CompromiseMap()
    script.away_from_the_road(LAGO_NERO, LAGO_NERO_OFF_ROAD_M, LAGO_NERO_OFF_ROAD_M)
    script.write(target / "road-map-script.yaml")
    (target / "road-map-script.yaml").chmod(0o644)
    for folder in (target / "volume").rglob("*"):
        folder.chmod(0o755 if folder.is_dir() else 0o644)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
