"""What the road map says about the surface of one way of a road (D586, D587). Pure domain: standard library only.

The map update lists the ways the map leaves unread. A way that is not in that list says its surface, and the engine
answers what it is. A way that is in it says nothing, and what a plan makes of it follows the kind of road it is
(owner, 2026-12-30): an unread track or service road counts as unpaved and can make a plan that avoids unpaved roads
fail; an unread public road counts as paved, and the plan shows its kilometres as not checked.
"""

from __future__ import annotations

from enum import StrEnum


class WaySurface(StrEnum):
    """The three answers the road map gives about one way: it says the surface, or it leaves a minor road unread, or
    it leaves a public road unread."""

    SAID = "said"
    UNREAD_MINOR = "unread_minor"
    UNREAD_PUBLIC = "unread_public"

    @classmethod
    def unread(cls, minor: bool) -> WaySurface:
        """The answer for a way of the list: a minor road, or a public one."""
        return cls.UNREAD_MINOR if minor else cls.UNREAD_PUBLIC

    @property
    def counts_as_unpaved(self) -> bool:
        """Whether a plan counts the metres of this way as unpaved: an unread minor road is never taken for paved."""
        return self is WaySurface.UNREAD_MINOR

    @property
    def counts_as_not_checked(self) -> bool:
        """Whether a plan shows the metres of this way as not checked: an unread public road is driven as a paved
        road, and the rider still reads how many of its kilometres nobody could check."""
        return self is WaySurface.UNREAD_PUBLIC
