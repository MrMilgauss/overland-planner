"""The body of a trip settings change (brief §5, D130): the settings Marco may change, at least one of them."""

from __future__ import annotations

from pydantic import BaseModel


class ProjectUpdate(BaseModel):
    """The project's settings, at least one: `objective` (`distance`, `time` or `corners`), the off-road speed, the
    loop distance (whole metres), the jump threshold (the screen's "gap warning", km) and `corner_extra_pct`, the most
    extra driving time Most corners may spend on the whole trip, as a whole percentage of the fastest route, and
    `corner_surface`, whether Most corners may use unpaved roads (`paved_only` or `unpaved_allowed`). Their rules (a
    known objective, a speed above 0 and finite, loop 10-2,000 m, gap 0.5-100 km, a limit of 0 to 200 whole percent, a
    known surface, one at least given) are the domain's, not checked here."""

    offroad_speed_kmh: float | None = None
    objective: str | None = None
    loop_distance_m: float | None = None
    jump_threshold_km: float | None = None
    corner_extra_pct: float | None = None
    corner_surface: str | None = None
