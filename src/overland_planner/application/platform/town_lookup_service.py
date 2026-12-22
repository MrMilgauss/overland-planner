"""The owner's town lookup choice, read and set (D21, law L14).

The choice the owner stored wins, always, whichever way he set it; the home server's `NEARBY_TOWNS` is read only
while nothing at all is stored, which is the state a freshly installed planner is really in. So an existing home
server keeps what it does today, and a restart never overrides the owner.
"""

from __future__ import annotations

from overland_planner.application.ports.town_lookup_switch import TownLookup, TownLookupSwitch


class TownLookupService:
    def __init__(self, switch: TownLookupSwitch, fresh_install_default: TownLookup) -> None:
        self._switch = switch
        self._fresh_install_default = fresh_install_default

    def town_lookup(self) -> TownLookup:
        """What the Road map screen shows: the owner's own choice, or his server's setting while he made none."""
        stored = self._switch.town_lookup()
        return self._fresh_install_default if stored is None else stored

    def keep_the_fresh_install_choice(self) -> None:
        """Writes the home server's setting as the owner's choice while he has never touched the switch, so one
        stored choice decides every lookup from the first start on. A choice he made is left exactly as it is."""
        if self._switch.town_lookup() is None:
            self._switch.store(self._fresh_install_default)

    def set_town_lookup(self, choice: TownLookup) -> None:
        """The switch the owner just pressed: the planner keeps that one choice and nothing older."""
        self._switch.store(choice)
