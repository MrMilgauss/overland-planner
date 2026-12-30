"""What a solve depends on besides its model (ADR-014 section 5): the inputs the fingerprint hashes beside the
canonical model. Pure domain."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SolveSettings:
    """What the solve depends on besides the model."""

    objective: str
    provider_id: str
    budget: int
    solver_identity: str
    road_style: str | None = None  # D35: the profile of a styled plan, nothing at all for the default style
    surfaces: str | None = None  # D595: the answer about unpaved roads and the list it was read with, when avoided
