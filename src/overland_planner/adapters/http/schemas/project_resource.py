"""The body a trip is read back as (brief §5, D130): its name, its revision and its settings."""

from __future__ import annotations

from pydantic import BaseModel

from overland_planner.domain.catalog.project import Project


class ProjectResource(BaseModel):
    id: str
    name: str
    revision: int
    offroad_speed_kmh: float
    objective: str
    loop_distance_m: int
    jump_threshold_km: float
    corner_extra_pct: int
    corner_surface: str

    @classmethod
    def of(cls, project: Project) -> ProjectResource:
        return cls(
            id=project.id,
            name=project.name.value,
            revision=project.revision,
            offroad_speed_kmh=project.offroad_speed.kmh,
            objective=project.objective.value,
            loop_distance_m=project.loop_distance.value,
            jump_threshold_km=project.jump_threshold.value,
            corner_extra_pct=project.corner_limit.percent,
            corner_surface=project.corner_surface.value,
        )
