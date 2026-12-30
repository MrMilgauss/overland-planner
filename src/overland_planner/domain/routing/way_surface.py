"""What the road map says about the surface of one way of a road (D586, D587). Pure domain: standard library only.

The map update lists the ways the map leaves unread. A way that is not in that list says its surface, and the engine
answers what it is. A way that is in it says nothing, and what a plan makes of it follows the kind of road it is
(owner, 2026-12-30): an unread track or service road counts as unpaved and can make a plan that avoids unpaved roads
fail; an unread public road counts as paved, and the plan shows its kilometres as not checked.

The kind is kept, and not only whether the road is a minor one, because a plan that fails names it to the rider: "it
is a track, so it counts as unpaved" (D594). A minor road of any other kind open to motor vehicles is named as a
minor road, which is all the map says about it.
"""

from __future__ import annotations

from enum import StrEnum


class WaySurface(StrEnum):
    """What the road map answers about one way: it says the surface, or it leaves the way unread as a road of one of
    these kinds."""

    SAID = "said"
    UNREAD_TRACK = "unread_track"
    UNREAD_SERVICE = "unread_service"
    UNREAD_OTHER_MINOR = "unread_other_minor"
    UNREAD_PUBLIC = "unread_public"

    @classmethod
    def of_kind(cls, kind: int) -> WaySurface:
        """The answer for a way of the list, by the kind the list records for it; an unknown kind is read as a minor
        road of another kind, which is the answer that never takes a road for a paved one."""
        return _BY_KIND.get(kind, cls.UNREAD_OTHER_MINOR)

    @property
    def kind(self) -> int:
        """The number the list records this kind by; a way the map says the surface of is in no list."""
        return next(kind for kind, surface in _BY_KIND.items() if surface is self)

    @property
    def counts_as_unpaved(self) -> bool:
        """Whether a plan counts the metres of this way as unpaved: an unread minor road is never taken for paved."""
        return self in _MINOR

    @property
    def counts_as_not_checked(self) -> bool:
        """Whether a plan shows the metres of this way as not checked: an unread public road is driven as a paved
        road, and the rider still reads how many of its kilometres nobody could check."""
        return self is WaySurface.UNREAD_PUBLIC

    @property
    def road_words(self) -> str:
        """How a plan that fails names this kind of road to the rider (D594)."""
        return _WORDS[self]


_BY_KIND = {
    0: WaySurface.UNREAD_PUBLIC,
    1: WaySurface.UNREAD_TRACK,
    2: WaySurface.UNREAD_SERVICE,
    3: WaySurface.UNREAD_OTHER_MINOR,
}
_MINOR = frozenset({WaySurface.UNREAD_TRACK, WaySurface.UNREAD_SERVICE, WaySurface.UNREAD_OTHER_MINOR})
_WORDS = {
    WaySurface.SAID: "a road whose surface the map says",
    WaySurface.UNREAD_TRACK: "a track",
    WaySurface.UNREAD_SERVICE: "a service road",
    WaySurface.UNREAD_OTHER_MINOR: "a minor road",
    WaySurface.UNREAD_PUBLIC: "a public road",
}
