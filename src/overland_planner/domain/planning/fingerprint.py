"""The fingerprint of a plan's solver inputs, the key of the fingerprint memo (ADR-014 section 5, FR-5.6). Pure domain.

SHA-256 over the canonical model as far as it exists today: the node item ids in model order, each node's quantised
location (a POI) or entry and exit with `direction_version` and `canonical_sha256` (a track), every arc cost, the
real tables of the model (road metres, Unconfirmed legs and retraces per arc, so an arc's level and the presence of a
retrace arc count), its weighting (mode, W1, W2), the objective, the road map's `provider_id`, the budget and the solver
identity the solver adapter publishes, and the road style of a plan that asks for one (D35: a plan for Shortest
distance or Shortest time carries none, so its canonical text and its value stay exactly fp2). fp2 (07-04) added the
weighting inputs of D124; the phase limits do not exist
yet, and the retrace penalty was dropped (ruling 2026-11-10). The scheme version leads both the hashed text and the
value, so a later scheme that adds inputs misses instead of hitting an old memo. The off-road speed, the names
and the Excluded items are not inputs: they change the totals or nothing, never the order.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.solve_settings import SolveSettings
from overland_planner.domain.planning.tour_model import TourModel

FINGERPRINT_SCHEME = "fp2"
STYLED_FINGERPRINT_SCHEME = "fp3"  # D35, ADR-028: a plan asked in a road style of its own
SURFACE_FINGERPRINT_SCHEME = "fp4"  # D595: a plan that avoids unpaved roads, keyed on the list it was read with
_COORDINATE_DECIMALS = 6  # about 0.1 m


@dataclass(frozen=True)
class Fingerprint:
    value: str

    @classmethod
    def of(cls, snapshot: ProjectSnapshot, model: TourModel, settings: SolveSettings) -> Fingerprint:
        scheme = _scheme_of(settings)
        canonical = {
            "scheme": scheme,
            "nodes": [_node(snapshot.item(item_id)) for item_id in model.node_item_ids],
            "start_node": model.start_node,
            "end_node": model.end_node,
            "arc_m": model.arc_m,
            "real": None
            if model.real is None
            else {name: table for name, table in asdict(model.real).items() if name != "road_s"},
            "weights": None if model.weights is None else asdict(model.weights),
            "objective": settings.objective,
            "provider_id": settings.provider_id,
            "budget": settings.budget,
            "solver": settings.solver_identity,
        }
        if settings.road_style is not None:  # D35: a plan for distance or time keeps the fp2 text byte for byte
            canonical["road_style"] = settings.road_style
        if settings.surfaces is not None:  # D595: never served a plan made with another answer or another list
            canonical["surfaces"] = settings.surfaces
        text = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
        return cls(f"{scheme}:{hashlib.sha256(text.encode()).hexdigest()}")


def _scheme_of(settings: SolveSettings) -> str:
    """Which text this fingerprint is of: a plan that avoids unpaved roads keys on the answer and on the list of
    unread ways it was read with (D595); a styled plan on its profile (D35); every other plan keeps the fp2 text."""
    if settings.surfaces is not None:
        return SURFACE_FINGERPRINT_SCHEME
    return FINGERPRINT_SCHEME if settings.road_style is None else STYLED_FINGERPRINT_SCHEME


def _node(item: CatalogItem) -> list[object]:
    if isinstance(item, TrackItem):
        return [
            "track",
            item.id,
            _quantised(item.entry),
            _quantised(item.exit),
            item.direction_version,
            item.canonical_sha256,
        ]
    return ["poi", item.id, _quantised(item.location)]


def _quantised(point: Coordinate) -> list[float]:
    return [round(point.latitude, _COORDINATE_DECIMALS), round(point.longitude, _COORDINATE_DECIMALS)]
