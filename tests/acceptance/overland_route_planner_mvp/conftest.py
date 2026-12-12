"""Fixtures and step registration for the overland-route-planner-mvp acceptance suite.

Placement (DISTILL D103): tests/acceptance/overland_route_planner_mvp/ holds the .feature files (scenario SSOT),
steps/ the domain step definitions, test_*.py the pytest-bdd bindings. Infrastructure per
docs/architecture/atdd-infrastructure-policy.md.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.compromise_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.consideration_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.device_gpx_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.gpx_import_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.input_hygiene_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.known_roads_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.map_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.performance_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.plan_history_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.platform_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.retrace_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.road_map_script_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.road_map_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.road_map_workflow_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.routing_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.trip_workflow_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.ui_foundation_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.fakes import FakeClock, FakeMountTable
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.workspace import workspace_data_dir


def pytest_bdd_before_step(
    request: pytest.FixtureRequest, feature: Any, scenario: Any, step: Any, step_func: Any
) -> None:
    """Slices 05 (A-4, D186) and 06b (D470): every When starts a fresh count of the roads the planner looks up."""
    if step.type != "when" or not any(request.node.get_closest_marker(name) for name in ("slice_05", "slice_06b")):
        return
    spy = request.getfixturevalue("world").routing_provider
    if isinstance(spy, CountingRoutingProvider):
        spy.mark()


@pytest.fixture
def data_dir() -> Iterator[Path]:
    """The planner's data folder, under the workspace, never the OS temp folder (`tests/common/workspace.py`)."""
    with workspace_data_dir("acceptance") as folder:
        yield folder


@pytest.fixture
def planner_environ(data_dir: Path) -> dict[str, str]:
    """The planner's settings, using the documented .env keys (brief §12). Offline road map; small solver budget."""
    return {
        "DATA_DIR": str(data_dir),
        "ROUTING_PROVIDER": "mock",
        "LOG_LEVEL": "INFO",
        "SOLVER_BUDGET": "500",
    }


@pytest.fixture
def world(tmp_path: Path, data_dir: Path, planner_environ: dict[str, str]) -> Iterator[PlannerWorld]:
    state = PlannerWorld(
        tmp_path=tmp_path,
        data_dir=data_dir,
        environ=planner_environ,
        clock=FakeClock(),
        mount_table=FakeMountTable(),
    )
    yield state
    data_dir.chmod(0o755)
    state.shutdown()
