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
like any other leg. A raw `OffNetwork` cell is never handed to the store: it sends the pair down the ladder (below).
Within one request the Confirmed pass remembers the places named off the network, and the job's classifier the far
ones, and leaves the later pairs from or to them to the ladder without asking, so a far place costs one question, not
one per origin. A request reports the legs it
already holds before it asks anything (`cached`), the legs found after every road-map call (`new`), and the pairs it
actually sent to the road map at any level (`asked`, D354; not those of a far place it answers itself); at the end
`new + cached = total`, its distinct pairs of different points. A leg answered is kept even when the progress that
hears of it ends the request, and when the road map fails on a later call (D248): the failure propagates, and the
legs answered before it are served from the store next time. A request of a trip (`project_id`) tells the store which
roads the trip used (D351). The `observer` is handed to every road-map call, to hear its retries.

Slice 06b, the confidence ladder (D454, D456, D458, ADR-016 section 2). The Confirmed pass above is unchanged, cell for
cell: raw coordinates, legal costing, one origin per call. A measure is final; a `None` or `OffNetwork` cell is not:
the pair goes on to the ladder, inside the same `resolve`, so a job's second pass (ADR-017) sees the whole ladder's
answer and a retrace is proposed only when no road exists at any level (HC-1). The ladder locates the points of those
pairs through the job's `PointClassifier` (one legal and one permissive batch, each point once per job). A pair with a
far end is answered no road at once, kept with that end's distance (`FarNoRoad`; beyond the search, D480), and served
from the store next plan. A pair whose two ends have a legal road point within their class distance, one of them more
than `CONFIRMED_SNAP_M` away, is asked legally between those points; a road found is Unconfirmed with its straight
links. Otherwise, or when that finds none, it is asked with access ignored at the points the sending rule picks; a
road found is Unconfirmed, closed road, with any links; else it has no road at any level. Each of these questions is
grouped one call per origin or one per destination, whichever needs fewer calls, so no pair outside the request is
asked. A pair counts as found once its final answer is known, and as asked once however many levels it was sent at.
An all-Confirmed trip asks nothing more than before: no look-up and no question with access ignored (D461).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass

from overland_planner.application.ports.leg_store import BEYOND_THE_SEARCH, FarNoRoad, LegStore, StoredAnswer
from overland_planner.application.ports.routing_provider import RoadCell, RoutingObserver, RoutingProvider
from overland_planner.application.routing.point_classifier import PointClassifier
from overland_planner.application.routing.process_leg_store import ProcessLegStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import Access, Compromise, RoadLimits, Snap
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
    def __init__(
        self, provider: RoutingProvider, store: LegStore | None = None, limits: RoadLimits | None = None
    ) -> None:
        self._provider = provider
        self._store: LegStore = store if store is not None else ProcessLegStore()
        self._limits = limits if limits is not None else RoadLimits()

    @property
    def provider_id(self) -> str:
        return self._provider.provider_id

    @property
    def profile(self) -> str:
        return self._provider.profile

    def identity(self) -> RoadMapKey:
        """The road map's identity as read now: one read of each, to be kept for a whole job."""
        return self.provider_id, self.profile

    def classifier(self) -> PointClassifier:
        """A point classifier for one job: its resolves share it, no other job does (D454)."""
        return PointClassifier(self._provider, self._limits)

    def resolve(
        self,
        pairs: Iterable[RoadPair],
        progress: Callable[[LegsFound], None] = _unheard,
        observer: RoutingObserver | None = None,
        *,
        road_map: RoadMapKey | None = None,
        project_id: str | None = None,
        alongside: Collection[RoadPair] = (),
        classifier: PointClassifier | None = None,
    ) -> LegTable:
        """A table that covers every pair; a road map failure, or one raised by `progress`, propagates. A job hands
        the `road_map` identity it read once at its start, so that its legs are kept under the identity of its run,
        the trip's `project_id` for its usage, the other resolve's pairs (`alongside`) and its `classifier`; without
        an identity it is read now, without a classifier this resolve has its own."""
        road_map = road_map or self.identity()
        roads = [pair for pair in dict.fromkeys(pairs) if _is_road(pair)]
        request = _Request(road_map, roads, alongside)
        held = request.held(self._store)
        self._record_usage(project_id, request, held)
        lookup = _LookUp(self, request, project_id, held, progress, observer, classifier or self.classifier())
        lookup.confirmed_pass(_missing_by_origin(roads, held))
        lookup.ladder()
        return _table_of(held)

    def _record_usage(self, project_id: str | None, request: _Request, stored: Mapping[RoadPair, StoredAnswer]) -> None:
        if project_id is not None and stored:
            self._store.used(project_id, request.road_map, [request.key(pair) for pair in stored])

    def _keep(self, request: _Request, project_id: str | None, final: Mapping[RoadPair, StoredAnswer]) -> None:
        if final:
            self._store.keep(request.road_map, {request.key(pair): answer for pair, answer in final.items()})
            self._record_usage(project_id, request, final)

    def _matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None,
        access: Access,
    ) -> Sequence[Sequence[RoadCell]]:
        if access == "legal":
            return self._provider.matrix(sources, targets, observer)
        return self._provider.matrix(sources, targets, observer, access=access)


class _LookUp:
    """One resolve's road-map questions: the Confirmed pass, then the ladder for the pairs it left without a road."""

    def __init__(
        self,
        resolver: LegResolver,
        request: _Request,
        project_id: str | None,
        held: dict[RoadPair, StoredAnswer],
        progress: Callable[[LegsFound], None],
        observer: RoutingObserver | None,
        classifier: PointClassifier,
    ) -> None:
        self._resolver = resolver
        self._request = request
        self._project_id = project_id
        self._held = held
        self._progress = progress
        self._observer = observer
        self._classifier = classifier
        self._limits = classifier.limits
        self._cached = len(held)
        self._new = 0
        self._asked: set[RoadPair] = set()
        self._unanswered: list[RoadPair] = []
        self._report()

    def confirmed_pass(self, targets_by_origin: Mapping[Coordinate, list[Coordinate]]) -> None:
        """Today's questions, cell for cell (D454): a pair from or to a place already off the network or far is left
        for the ladder without asking; a measure is final, any other cell sends the pair on."""
        off_network: set[Coordinate] = set()
        for origin, targets in targets_by_origin.items():
            to_ask = []
            for target in targets:
                if self._known_off_the_road(origin, off_network) or self._known_off_the_road(target, off_network):
                    self._unanswered.append((origin, target))
                else:
                    to_ask.append(target)
            if not to_ask:
                continue
            (row,) = self._resolver._matrix([origin], to_ask, self._observer, "legal")
            final: dict[RoadPair, StoredAnswer] = {}
            for target, cell in zip(to_ask, row, strict=True):
                if isinstance(cell, RoadMeasure):
                    final[origin, target] = cell
                else:
                    if isinstance(cell, OffNetwork):
                        off_network.update(cell.places)
                    self._unanswered.append((origin, target))
            self._asked.update((origin, target) for target in to_ask)
            self._found(final)

    def ladder(self) -> None:
        """Pass 2 (ADR-016 section 2): far ends answered at once, then U2 legal, then the question with access
        ignored, else no road at any level."""
        if not self._unanswered:
            return
        self._classifier.locate((end for pair in self._unanswered for end in pair), self._observer)
        far = {pair: self._far_no_road(pair) for pair in self._unanswered if self._has_far_end(pair)}
        self._found(far)
        rest = [pair for pair in self._unanswered if pair not in far]
        legal = {pair: sent for pair in rest if (sent := self._legal_points(pair)) is not None}
        found = self._ask(legal, "legal", closed_road=False)
        permissive = {pair: self._permissive_points(pair) for pair in rest if pair not in found}
        self._ask(permissive, "permissive", closed_road=True, last=True)

    def _known_off_the_road(self, point: Coordinate, off_network: set[Coordinate]) -> bool:
        return point in off_network or self._classifier.is_far(point)

    def _has_far_end(self, pair: RoadPair) -> bool:
        return any(self._classifier.is_far(end) for end in pair)

    def _far_no_road(self, pair: RoadPair) -> FarNoRoad:
        def off_road_m(end: Coordinate) -> int | None:
            if not self._classifier.is_far(end):
                return None
            distance = self._classifier.nearest(end).distance_m
            return BEYOND_THE_SEARCH if distance is None else distance

        return FarNoRoad(off_road_m(pair[0]), off_road_m(pair[1]))

    def _legal_points(self, pair: RoadPair) -> tuple[Snap, Snap] | None:
        """U2 legal: both ends with a legal road point within their class distance, one more than 250 m away."""
        snaps = [self._classifier.nearest(end).legal_sent(self._limits) for end in pair]
        if snaps[0] is None or snaps[1] is None:
            return None
        if max(snap.distance_m for snap in snaps if snap is not None) <= self._limits.confirmed_snap_m:
            return None
        return snaps[0], snaps[1]

    def _permissive_points(self, pair: RoadPair) -> tuple[Snap, Snap]:
        """The sending rule (D456): each end's legal road point within its class distance, else its permissive one."""
        origin, destination = (self._classifier.nearest(end).sent(self._limits) for end in pair)
        if origin is None or destination is None:
            raise ValueError(f"a place that is not far has a road point to send: {pair}")
        return origin, destination

    def _ask(
        self, sent: Mapping[RoadPair, tuple[Snap, Snap]], access: Access, *, closed_road: bool, last: bool = False
    ) -> dict[RoadPair, StoredAnswer | _NotKept]:
        """The pairs asked at those road points, grouped per origin or per destination (fewer calls); a road found is
        final, and at the last level so is no road. Answers the pairs it found final."""
        by_points: dict[tuple[Coordinate, Coordinate], list[RoadPair]] = {}
        for pair, (origin, destination) in sent.items():
            by_points.setdefault((origin.point, destination.point), []).append(pair)
        found: dict[RoadPair, StoredAnswer | _NotKept] = {}
        for sources, targets in _grouped(list(by_points)):
            rows = self._resolver._matrix(sources, targets, self._observer, access)
            final: dict[RoadPair, StoredAnswer | _NotKept] = {}
            for source, row in zip(sources, rows, strict=True):
                for target, cell in zip(targets, row, strict=True):
                    for pair in by_points[source, target]:
                        self._asked.add(pair)
                        if isinstance(cell, RoadMeasure):
                            final[pair] = _compromise_leg(cell, closed_road, sent[pair], self._limits)
                        elif last:
                            final[pair] = None if cell is None else _NOT_KEPT
            found.update(final)
            self._found(final)
        return found

    def _found(self, final: Mapping[RoadPair, StoredAnswer | _NotKept]) -> None:
        kept = {pair: answer for pair, answer in final.items() if not isinstance(answer, _NotKept)}
        self._resolver._keep(self._request, self._project_id, kept)
        self._held.update({pair: None if isinstance(answer, _NotKept) else answer for pair, answer in final.items()})
        self._new += len(final)
        self._report()

    def _report(self) -> None:
        self._progress(LegsFound(self._new, self._cached, len(self._request), len(self._asked)))


class _NotKept:
    """An `OffNetwork` cell at the last level: no road for this request, never handed to the store (D458)."""


_NOT_KEPT = _NotKept()


def _compromise_leg(cell: RoadMeasure, closed_road: bool, sent: tuple[Snap, Snap], limits: RoadLimits) -> RoadMeasure:
    """A road found on the ladder: Unconfirmed, with the road closed to traffic when asked with access ignored, and a
    straight link at each end sent more than `CONFIRMED_SNAP_M` from its place (D456)."""
    links = [snap.distance_m if snap.distance_m > limits.confirmed_snap_m else 0 for snap in sent]
    compromise = Compromise(closed_road, links[0], links[1])
    return RoadMeasure(cell.distance_m, cell.duration_s, "unconfirmed", compromise.reason_code, compromise)


def _grouped(pairs: list[tuple[Coordinate, Coordinate]]) -> list[tuple[list[Coordinate], list[Coordinate]]]:
    """One call per origin or one per destination, whichever needs fewer calls; each call asks only its pairs."""
    by_origin: dict[Coordinate, list[Coordinate]] = {}
    by_destination: dict[Coordinate, list[Coordinate]] = {}
    for origin, destination in pairs:
        by_origin.setdefault(origin, []).append(destination)
        by_destination.setdefault(destination, []).append(origin)
    if len(by_origin) <= len(by_destination):
        return [([origin], targets) for origin, targets in by_origin.items()]
    return [(sources, [destination]) for destination, sources in by_destination.items()]


class _Request:
    """The keys of one request's road pairs, and the in-job collision rule: a key that another raw pair of the job
    (this request or `alongside`) also has is never served from the store."""

    def __init__(self, road_map: RoadMapKey, roads: list[RoadPair], alongside: Collection[RoadPair]) -> None:
        self.road_map = road_map
        self._keys = {pair: LegKey.of(road_map, pair) for pair in roads}
        others = {pair for pair in alongside if _is_road(pair)} - set(roads)
        raw_pairs_per_key = Counter([*self._keys.values(), *(LegKey.of(road_map, pair) for pair in others)])
        self._servable = {pair: key for pair, key in self._keys.items() if raw_pairs_per_key[key] == 1}

    def __len__(self) -> int:
        return len(self._keys)

    def key(self, pair: RoadPair) -> LegKey:
        return self._keys[pair]

    def held(self, store: LegStore) -> dict[RoadPair, StoredAnswer]:
        """The servable pairs the store knows, from one batch read: a road, no road, or a far no road (final)."""
        stored = store.known(self.road_map, set(self._servable.values()))
        return {pair: stored[key] for pair, key in self._servable.items() if key in stored}


def _table_of(held: Mapping[RoadPair, StoredAnswer]) -> LegTable:
    """A pair answered with no road (or far) stays in the table as such, apart from a pair nobody asked; a far end's
    distance from the nearest road with it (D459)."""
    legs = (
        RoadLeg(*pair, answer.distance_m, answer.duration_s, answer.level, answer.reason, answer.compromise)
        for pair, answer in held.items()
        if isinstance(answer, RoadMeasure)
    )
    far: dict[Coordinate, int] = {}
    for pair, answer in held.items():
        if isinstance(answer, FarNoRoad):
            far.update(
                (end, metres)
                for end, metres in zip(pair, (answer.from_off_road_m, answer.to_off_road_m), strict=True)
                if metres is not None
            )
    no_road = [pair for pair, answer in held.items() if not isinstance(answer, RoadMeasure)]
    return LegTable(legs, no_road=no_road, far=far)


def _missing_by_origin(
    roads: Iterable[RoadPair], held: Mapping[RoadPair, StoredAnswer]
) -> dict[Coordinate, list[Coordinate]]:
    """The road pairs not held, one entry per origin with its targets in request order (one road-map call each)."""
    targets_by_origin: dict[Coordinate, list[Coordinate]] = {}
    for origin, destination in roads:
        if (origin, destination) not in held:
            targets_by_origin.setdefault(origin, []).append(destination)
    return targets_by_origin
