"""`TownLookupSwitch` on SQLAlchemy Core (D21): the one `app_settings` row of the town lookup switch.

`SqlAlchemyAppSettings` is bound to the connection of one transaction, as every repository of this folder is, and
writes the one row of a setting rather than a second row beside it: the owner has one switch, so the planner keeps
one choice, the last one he made. A value that is no choice at all is refused before anything is written, and a row
that somehow holds one reads as nothing stored, so the planner never acts on a setting it cannot act on.

The store the planner holds for its whole life, which opens one transaction per call around this adapter, is
`StoredAppSettings` in its own file beside this one.
"""

from __future__ import annotations

from sqlalchemy import Connection, select
from sqlalchemy.dialects.sqlite import insert

from overland_planner.adapters.persistence.tables import app_settings
from overland_planner.application.ports.town_lookup_switch import TownLookup

TOWN_LOOKUP = "town_lookup"
_CHOICES: tuple[TownLookup, ...] = ("on", "off")


class SqlAlchemyAppSettings:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def town_lookup(self) -> TownLookup | None:
        """The choice the owner stored, or `None` while he has never touched the switch."""
        query = select(app_settings.c.value).where(app_settings.c.key == TOWN_LOOKUP)
        stored = self._connection.execute(query).scalar_one_or_none()
        return stored if stored in _CHOICES else None

    def store(self, choice: TownLookup) -> None:
        """Keeps the choice the owner made last in the one row of that setting."""
        self._refuse_anything_but_a_choice(choice)
        upsert = insert(app_settings).values(key=TOWN_LOOKUP, value=choice)
        self._connection.execute(
            upsert.on_conflict_do_update(index_elements=[app_settings.c.key], set_={"value": choice})
        )

    @staticmethod
    def _refuse_anything_but_a_choice(choice: str) -> None:
        if choice in _CHOICES:
            return
        raise ValueError(
            f"WHAT: the town lookup was set to {choice!r}. WHY: the lookup is on or off and nothing else, so the "
            "planner can never read back a setting it cannot act on. HOW: set it to 'on' or 'off', which is what the "
            "switch on the Road map screen sends."
        )
