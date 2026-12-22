"""The owner's town lookup choice, read and set (law L14).

Driving port: the application service the routes of the app read and set the switch through, reached through the
module facade, as the import rules require. Driven port: the store the choice is kept in (a double that holds the
rows it is given, built inside each test), standing for the one row of the planner's own database.

Observable: the choice the planner reads back, the rows the store holds afterwards, and the choice a planner built
again over the same store reads - the restart. The law is that the owner's stored choice wins, always, and that the
home server's setting is read only while he has never touched the switch: it is the default of a fresh install.

The name of the service, of its read and of its set are DISTILL's spelling of what the design names in words (a
service that reads the switch and sets it, falling back to the server default only when nothing is stored, exported
by the platform facade); DELIVER owns them and may rename one with its code in the same commit, saying so.
"""

from __future__ import annotations

import importlib
from typing import Any

import pytest

FRESH_INSTALL_ON = "on"  # what the home server is installed with today, and what a fresh install still starts with
FRESH_INSTALL_OFF = "off"


def town_lookup_service() -> Any:
    """The service this law is about, or the assertion that says it is still missing."""
    module = "overland_planner.application.platform.facade"
    found = getattr(importlib.import_module(module), "TownLookupService", None)
    assert found is not None, (
        f"WHAT: the platform module exports no TownLookupService ({module}). WHY: the owner sets the town lookup in "
        "the app, so one service owns the choice he set and the default the home server was installed with, and the "
        "routes reach it the one allowed way. HOW: add the service and export it from the facade."
    )
    return found


class StoredChoice:
    """The store the choice is kept in: nothing stored at first, one row per setting afterwards."""

    def __init__(self, stored: str | None = None) -> None:
        self.rows: dict[str, str] = {} if stored is None else {"town_lookup": stored}

    def town_lookup(self) -> str | None:
        """The choice the owner stored, or nothing at all while he has never touched the switch."""
        return self.rows.get("town_lookup")

    def store(self, choice: str) -> None:
        assert choice in ("on", "off"), f"the lookup is on or off, never {choice!r}"
        self.rows["town_lookup"] = choice


@pytest.mark.parametrize(
    ("server_setting", "read"),
    [(FRESH_INSTALL_ON, "on"), (FRESH_INSTALL_OFF, "off")],
    ids=["a server installed with the lookup on", "a server installed with the lookup off"],
)
def test_an_owner_who_never_touched_the_switch_reads_what_his_server_was_installed_with(
    server_setting: str, read: str
) -> None:
    """L14/F1037 and L14/F1038: nothing stored - the home server's setting is the default of a fresh install."""
    store = StoredChoice()

    shown = town_lookup_service()(store, server_setting).town_lookup()

    assert shown == read, (
        f"WHAT: a planner nobody has touched the switch of shows the lookup {shown!r} although its home server was "
        f"installed with it {server_setting!r}. WHY: until the owner sets the switch himself, the planner behaves as "
        "the server it was installed on, so an existing home server keeps what it does today. HOW: read the server "
        "setting while nothing is stored."
    )


@pytest.mark.parametrize(
    ("stored", "server_setting"),
    [("off", FRESH_INSTALL_ON), ("on", FRESH_INSTALL_OFF)],
    ids=["switched off on a server installed with it on", "switched on on a server installed with it off"],
)
def test_the_choice_the_owner_stored_beats_the_server_setting_before_and_after_a_restart(
    stored: str, server_setting: str
) -> None:
    """L14/F1039: a stored choice, either way, is the one the planner reads, before and after it starts again.

    The second case is the one a planner that keeps only "off" and reads nothing stored as "on" gets wrong: it would
    lose the owner's "on" at the next restart of a home server installed with the lookup off.
    """
    store = StoredChoice(stored=stored)
    service = town_lookup_service()

    before = service(store, server_setting).town_lookup()
    after_the_restart = service(store, server_setting).town_lookup()

    assert (before, after_the_restart) == (stored, stored), (
        f"WHAT: the planner reads the lookup {before!r} and {after_the_restart!r} after a restart, although the owner "
        f"set it {stored!r} himself and only the home server says {server_setting!r}. WHY: the switch is the owner's "
        "own, whichever way he set it: the setting of the server is the default of a fresh install and never "
        "overrides him, however often the planner starts. HOW: keep every choice he makes and read it back first, "
        "with the server setting read only while nothing at all is stored."
    )


def test_the_switch_set_twice_leaves_the_planner_with_one_choice_and_the_last_one() -> None:
    """L14/F1040: set on, then set off, then read - the planner reads off and holds one choice, not two."""
    store = StoredChoice()
    service = town_lookup_service()(store, FRESH_INSTALL_ON)

    service.set_town_lookup("on")
    service.set_town_lookup("off")

    assert (service.town_lookup(), store.rows) == ("off", {"town_lookup": "off"}), (
        f"WHAT: after switching the lookup on and then off the planner reads {service.town_lookup()!r} and holds "
        f"{store.rows}. WHY: the owner has one switch, so the planner keeps one choice, the last one he made, and "
        "never a pile of older ones to read the wrong answer from. HOW: write the one row of that setting."
    )
