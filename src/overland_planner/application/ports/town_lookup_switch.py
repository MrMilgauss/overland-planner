"""Driven port: the town lookup switch the owner sets in the app (D21, law L14).

The choice is the closed value `TownLookup`, on or off and nothing else, so a planner can never read back a setting
it cannot act on. `town_lookup()` answers the choice the owner stored, or `None` while he has never touched the
switch: that is what makes the home server's `NEARBY_TOWNS` the default of a fresh install only. `store` keeps the one
choice he made last.

`TownLookupReading` is the read-only role the towns adapter asks on every call; the switch itself is read and
written, by the one service that owns the owner's choice.
"""

from __future__ import annotations

from typing import Literal, Protocol

TownLookup = Literal["on", "off"]


class TownLookupReading(Protocol):
    def town_lookup(self) -> TownLookup | None:
        """The choice the owner stored; `None` while he has never touched the switch."""
        ...


class TownLookupSwitch(TownLookupReading, Protocol):
    def store(self, choice: TownLookup) -> None:
        """Keeps the choice the owner just made; refuses anything that is no choice at all."""
        ...
