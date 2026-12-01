"""Import warnings (D393, D401, D409): their kinds, the detail they are stored with and their sentences. Pure domain.

Never blocking. The sentences carry no "{file}: " prefix (the import result step adds it); the single-point
sentence names its file because that is what it says. `warning_from(kind, detail)` reads a stored warning back.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, ClassVar


@dataclass(frozen=True)
class SinglePointWarning:
    """The track has only one point."""

    file_name: str
    kind: ClassVar[str] = "single_point"

    @property
    def text(self) -> str:
        return f"{self.file_name} contains only 1 point"

    def detail(self) -> dict[str, Any]:
        return {"file_name": self.file_name}


@dataclass(frozen=True)
class JumpWarning:
    """The largest step above the jump threshold; `first_point` counts from 1 along the item's own points."""

    step_m: float
    first_point: int
    more: int
    kind: ClassVar[str] = "jump"

    @property
    def text(self) -> str:
        others = f" and {self.more} more" if self.more else ""
        return (
            f"jump of {self.step_m / 1000:.1f} km between points {self.first_point} and {self.first_point + 1}"
            f"{others} - length includes this jump; fix the file and re-import"
        )

    def detail(self) -> dict[str, Any]:
        return {"step_m": self.step_m, "first_point": self.first_point, "more": self.more}


@dataclass(frozen=True)
class IdenticalFileWarning:
    """Another item of the trip comes from the same original file."""

    name: str
    kind: ClassVar[str] = "identical_file"

    @property
    def text(self) -> str:
        return f"Possible duplicate of '{self.name}'"

    def detail(self) -> dict[str, Any]:
        return {"name": self.name}


@dataclass(frozen=True)
class NearPoiWarning:
    """Another place of the trip is within 50 m; the nearest is named, its distance in whole metres. `item_id` is that
    place's: the warning is resolved when it is removed, never by a rename (16-04 ruling)."""

    name: str
    distance_m: int
    item_id: str
    kind: ClassVar[str] = "near_poi"

    @property
    def text(self) -> str:
        return f"Possible duplicate of '{self.name}' ({self.distance_m} m away)"

    def detail(self) -> dict[str, Any]:
        return {"name": self.name, "distance_m": self.distance_m, "item_id": self.item_id}


ImportWarning = SinglePointWarning | JumpWarning | IdenticalFileWarning | NearPoiWarning
_KINDS: dict[str, type[ImportWarning]] = {
    w.kind: w for w in (SinglePointWarning, JumpWarning, IdenticalFileWarning, NearPoiWarning)
}


def warning_from(kind: str, detail: Mapping[str, Any]) -> ImportWarning:
    """The warning stored with `kind` and `detail`. Raises `KeyError` for an unknown kind."""
    return _KINDS[kind](**detail)
