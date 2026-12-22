"""Platform HTTP routes (brief §5): `GET /healthz` (own body, not the error envelope), `GET /api/health`,
`GET /api/config/map` (the map tiles, ADR-004) and the town lookup switch the owner sets in the app (D21),
`GET /api/config/town-lookup` and `PUT /api/config/town-lookup`, which are app-wide settings like the map, not
settings of one trip."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from overland_planner.adapters.http.schemas import MapConfig, TownLookupBody
from overland_planner.application.platform.facade import HealthService, TownLookupService


def platform_routes(health: HealthService, map_config: MapConfig, town_lookup: TownLookupService) -> APIRouter:
    router = APIRouter()

    @router.get("/healthz")
    def healthz() -> JSONResponse:
        liveness = health.liveness()
        if liveness.status == "ok":
            return JSONResponse({"status": "ok"})
        return JSONResponse({"status": "unhealthy", "reason": liveness.reason}, status_code=503)

    @router.get("/api/health")
    def api_health() -> dict[str, Any]:
        detail = health.detail()
        return {
            "status": detail.status,
            "components": {
                name: {"outcome": result.outcome, "reason": result.reason} for name, result in detail.components.items()
            },
            "banners": list(detail.banners),
        }

    @router.get("/api/config/map")
    def api_config_map() -> MapConfig:
        return map_config

    @router.get("/api/config/town-lookup")
    def api_config_town_lookup() -> TownLookupBody:
        """What the Road map screen shows: the choice the owner kept, or his home server's setting while he has set
        the switch never."""
        return TownLookupBody(town_lookup=town_lookup.town_lookup())

    @router.put("/api/config/town-lookup")
    def set_api_config_town_lookup(choice: TownLookupBody) -> TownLookupBody:
        """The switch the owner pressed on the Road map screen: the planner keeps that choice and answers the choice
        it now holds, so the screen shows what was really kept."""
        town_lookup.set_town_lookup(choice.town_lookup)
        return TownLookupBody(town_lookup=town_lookup.town_lookup())

    return router
