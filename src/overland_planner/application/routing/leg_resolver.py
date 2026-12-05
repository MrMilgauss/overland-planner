"""Leg resolver (brief section 8): the road legs of a plan, from the road map, kept once found in the leg store.

The seam for the confidence ladder and the leg store (slices 05 and 06b). It asks for the required pairs it does not
hold yet: each distinct pair once, one origin per road-map call with all of that origin's missing targets (L5, D246),
so that no pair outside the request is asked, and hands on each pair's distance and road time. Identical points need
no road map, because nothing is driven between them (`LegTable` answers 0 m, 0 s): they are never asked, kept or
counted (D369).

The `LegStore` port is the only memory of the legs found (D346): one batch read per resolve, one batch write per
road-map call, by `LegKey`, the pair rounded to 5 decimals with the road map's provider_id and profile (D244, D347).
Only the key is rounded: the road map is asked with the raw coordinates. Within one job two raw pairs with one key
are each asked, and a stored answer is served to a pair only when no other raw pair of the job has its key: a job's
first resolve names every pair its second may ask, and its second the first's pairs (`alongside`), so that an answer
for one point never stands for another point of the same job.

A pair the road map answers with no road at any level is kept as such: it is never asked again, and counts as found
like any other leg. A pair it answers `OffNetwork` counts as found too and is a pair with no road in the table, but is
never handed to the store: the place it names is asked about again in the next request, also after a restart (D245,
D364). Within one request the resolver remembers those places and answers the later pairs from or to them itself, so
a far place costs one question, not one per origin; that memory ends with the request. A request reports the legs it
already holds before it asks anything (`cached`), the legs found after every road-map call (`new`), and the pairs it
actually sent to the road map (`asked`, D354; not those of a far place it answers itself); at the end
`new + cached = total`, its distinct pairs of different points. A leg answered is kept even when the progress that
hears of it ends the request, and when the road map fails on a later call (D248): the failure propagates, and the
legs answered before it are served from the store next time. A request of a trip (`project_id`) tells the store which
roads the trip used (D351). The `observer` is handed to every road-map call, to hear its retries.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass

from overland_planner.application.ports.leg_store import FarNoRoad, LegStore, StoredAnswer
from overland_planner.application.ports.routing_provider import RoutingObserver, RoutingProvider
from overland_planner.application.routing.process_leg_store import ProcessLegStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.leg_key import LegKey, RoadMapKey
from overland_planner.domain.routing.road_leg import LegTable, OffNetwork, RoadLeg, RoadMeasure, RoadPair


@dataclass(frozen=True)
class LegsFound:
    """The legs of one request so far: found by the road map's calls (`new`), known without asking (`cached`), all
    (`total`), pairs of identical points left out; and the pairs actually sent to the road map (`asked`)."""

    new: int
    cached: int
    total: int
    asked: int = 0


def _unheard(_: LegsFound) -> None:
    return None


def _is_road(pair: RoadPair) -> bool:
    """A pair of different points: one of identical points needs no road map (D369)."""
    origin, destination = pair
    return origin != destination


class LegResolver:
    def __init__(self, provider: RoutingProvider, store: LegStore | None = None) -> None:
        self._provider = provider
        self._store: LegStore = store if store is not None else ProcessLegStore()

    @property
    def provider_id(self) -> str:
        return self._provider.provider_id

    @property
    def profile(self) -> str:
        return self._provider.profile

    def identity(self) -> RoadMapKey:
        """The road map's identity as read now: one read of each, to be kept for a whole job."""
        return self.provider_id, self.profile

    def resolve(
        self,
        pairs: Iterable[RoadPair],
        progress: Callable[[LegsFound], None] = _unheard,
        observer: RoutingObserver | None = None,
        *,
        road_map: RoadMapKey | None = None,
        project_id: str | None = None,
        alongside: Collection[RoadPair] = (),
    ) -> LegTable:
        """A table that covers every pair; a road map failure, or one raised by `progress`, propagates. A job hands
        the `road_map` identity it read once at its start, so that its legs are kept under the identity of its run,
        the trip's `project_id` for its usage, and the other resolve's pairs (`alongside`); without an
        identity it is read now."""
        road_map = road_map or self.identity()
        roads = [pair for pair in dict.fromkeys(pairs) if _is_road(pair)]
        request = _Request(road_map, roads, alongside)
        held = request.held(self._store)
        self._record_usage(project_id, request, held)
        targets_by_origin = _missing_by_origin(roads, held)
        found = LegsFound(0, len(held), len(roads))
        progress(found)
        off_network: set[Coordinate] = set()
        for origin, targets in targets_by_origin.items():
            answered, sent, kept = self._answer(request, origin, targets, off_network, observer)
            self._record_usage(project_id, request, kept)
            held.update(answered)
            found = LegsFound(found.new + len(answered), found.cached, found.total, found.asked + sent)
            progress(found)
        return _table_of(held)

    def _record_usage(
        self, project_id: str | None, request: _Request, stored: Mapping[RoadPair, RoadMeasure | None]
    ) -> None:
        if project_id is not None and stored:
            self._store.used(project_id, request.road_map, [request.key(pair) for pair in stored])

    def _answer(
        self,
        request: _Request,
        origin: Coordinate,
        targets: list[Coordinate],
        off_network: set[Coordinate],
        observer: RoutingObserver | None,
    ) -> tuple[dict[RoadPair, RoadMeasure | None], int, dict[RoadPair, RoadMeasure | None]]:
        """The pairs from or to a place already named off the network are answered here, the others by the road map:
        all the pairs answered, how many were sent to the road map, and those handed to the store."""
        known_far = origin in off_network
        answered: dict[RoadPair, RoadMeasure | None] = {
            (origin, target): None for target in targets if known_far or target in off_network
        }
        to_ask = [target for target in targets if (origin, target) not in answered]
        if not to_ask:
            return answered, 0, {}
        from_road_map, kept = self._ask(request, origin, to_ask, off_network, observer)
        return answered | from_road_map, len(to_ask), kept

    def _ask(
        self,
        request: _Request,
        origin: Coordinate,
        targets: list[Coordinate],
        off_network: set[Coordinate],
        observer: RoutingObserver | None,
    ) -> tuple[dict[RoadPair, RoadMeasure | None], dict[RoadPair, RoadMeasure | None]]:
        """The road map's answers for the pairs sent, and those of them handed to the store (never `OffNetwork`)."""
        (row,) = self._provider.matrix([origin], targets, observer)
        answered: dict[RoadPair, RoadMeasure | None] = {}
        kept: dict[RoadPair, RoadMeasure | None] = {}
        for target, cell in zip(targets, row, strict=True):
            if isinstance(cell, OffNetwork):
                off_network.update(cell.places)
                answered[origin, target] = None
            else:
                kept[origin, target] = cell
        if kept:
            self._store.keep(request.road_map, {request.key(pair): measure for pair, measure in kept.items()})
        return answered | kept, kept


class _Request:
    """The keys of one request's road pairs, and the in-job collision rule: a key that another raw pair of the job
    (this request or `alongside`) also has is never served from the store."""

    def __init__(self, road_map: RoadMapKey, roads: list[RoadPair], alongside: Collection[RoadPair]) -> None:
        self.road_map = road_map
        self._keys = {pair: LegKey.of(road_map, pair) for pair in roads}
        others = {pair for pair in alongside if _is_road(pair)} - set(roads)
        raw_pairs_per_key = Counter([*self._keys.values(), *(LegKey.of(road_map, pair) for pair in others)])
        self._servable = {pair: key for pair, key in self._keys.items() if raw_pairs_per_key[key] == 1}

    def key(self, pair: RoadPair) -> LegKey:
        return self._keys[pair]

    def held(self, store: LegStore) -> dict[RoadPair, RoadMeasure | None]:
        """The servable pairs the store knows, from one batch read; a far no road is no road at any level here (step
        18-05 reads its distance in the ladder)."""
        stored = store.known(self.road_map, set(self._servable.values()))
        return {pair: _as_road(stored[key]) for pair, key in self._servable.items() if key in stored}


def _table_of(held: Mapping[RoadPair, RoadMeasure | None]) -> LegTable:
    """A pair answered with no road stays in the table as such, apart from a pair nobody asked."""
    legs = (
        RoadLeg(*pair, measure.distance_m, measure.duration_s, measure.level, measure.reason)
        for pair, measure in held.items()
        if measure is not None
    )
    return LegTable(legs, no_road=[pair for pair, measure in held.items() if measure is None])


def _missing_by_origin(
    roads: Iterable[RoadPair], held: Mapping[RoadPair, RoadMeasure | None]
) -> dict[Coordinate, list[Coordinate]]:
    """The road pairs not held, one entry per origin with its targets in request order (one road-map call each)."""
    targets_by_origin: dict[Coordinate, list[Coordinate]] = {}
    for origin, destination in roads:
        if (origin, destination) not in held:
            targets_by_origin.setdefault(origin, []).append(destination)
    return targets_by_origin


def _as_road(answer: StoredAnswer) -> RoadMeasure | None:
    return None if isinstance(answer, FarNoRoad) else answer
