"""The owner's own settings on SQLite: the one row that keeps the town lookup switch (law L14).

Integration level: single examples on a real SQLite file at head in a workspace data folder, as the other
repositories of this folder are checked. What a fake cannot show is checked here: that the choice really survives on
disk, that a planner built again over the same file reads it back, and that no value but the closed choice ever
reaches a row.

The name of the adapter and of its read and write are DISTILL's spelling of what the design names in words (one
adapter over one row of app_settings, refusing any value that is not the closed choice); DELIVER owns them and may
rename one with its code in the same commit, saying so.
"""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.application.ports.probe import ProbeResult
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[4]


@pytest.fixture
def database() -> Iterator[SqliteDatabase]:
    with workspace_data_dir("integration") as data_dir:
        database = SqliteDatabase(data_dir)
        assert DatabaseStartup(database, AlembicMigrator(database, REPO_ROOT / "migrations"), FakeClock()).probe() == (
            ProbeResult(outcome="ok")
        )
        try:
            yield database
        finally:
            database.engine.dispose()


def app_settings() -> Any:
    """The adapter the switch is kept with, or the assertion that says it is still missing."""
    module = "overland_planner.adapters.persistence.app_settings_repository"
    try:
        found = getattr(importlib.import_module(module), "SqlAlchemyAppSettings", None)
    except ModuleNotFoundError:
        found = None
    assert found is not None, (
        f"WHAT: the planner has no store for the owner's own settings ({module}.SqlAlchemyAppSettings). WHY: the "
        "switch the owner sets in the app is still as he left it after a restart, so it is kept where every durable "
        "fact of this planner is kept. HOW: add the adapter over the app_settings row."
    )
    return found


def _rows(database: SqliteDatabase) -> list[tuple[Any, ...]]:
    with database.engine.connect() as connection:
        return [tuple(row) for row in connection.exec_driver_sql("SELECT key, value FROM app_settings").fetchall()]


@pytest.mark.parametrize("choice", ["off", "on"], ids=["switched off", "switched on"])
def test_the_switch_the_owner_set_is_read_back_by_a_planner_built_again_on_the_same_database(
    database: SqliteDatabase, choice: str
) -> None:
    """The restart as the owner meets it: the choice is on disk, not in the memory of the planner that took it.

    Either way he set it: a planner that writes a row for one of the two choices only loses the other at the next
    restart of a home server installed the other way round.
    """
    store = app_settings()
    with database.engine.begin() as connection:
        store(connection).store(choice)

    with database.engine.begin() as connection:
        read_back = store(connection).town_lookup()

    assert (read_back, _rows(database)) == (choice, [("town_lookup", choice)]), (
        f"WHAT: a planner built again on the same database reads the lookup {read_back!r} and the database holds "
        f"{_rows(database)}. WHY: the owner set the switch once, either way, and it is still as he left it after a "
        "restart. HOW: keep the choice he made in its row and read that row."
    )


def test_a_planner_nobody_has_touched_the_switch_of_has_nothing_stored_at_all(database: SqliteDatabase) -> None:
    """Nothing stored is what makes the home server's setting the default of a fresh install, and it is the state a
    freshly installed planner is really in."""
    with database.engine.begin() as connection:
        stored = app_settings()(connection).town_lookup()

    assert (stored, _rows(database)) == (None, []), (
        f"WHAT: a planner nobody has touched the switch of answers {stored!r} with the rows {_rows(database)}. WHY: "
        "while nothing is stored the planner follows the server it was installed on, so 'nothing stored' is told "
        "apart from a choice the owner made. HOW: answer nothing at all until the owner sets the switch."
    )


def test_setting_the_switch_again_rewrites_the_one_row_rather_than_adding_a_second(database: SqliteDatabase) -> None:
    """One switch, one row: a second row for the same setting would let the planner read the wrong answer back."""
    store = app_settings()
    with database.engine.begin() as connection:
        kept = store(connection)
        kept.store("off")
        kept.store("on")
        kept.store("off")

    assert _rows(database) == [("town_lookup", "off")], (
        f"WHAT: the database holds {_rows(database)} after the owner used the switch three times. WHY: the planner "
        "keeps the choice he made last and nothing else. HOW: write the one row of that setting."
    )


def test_nothing_but_the_closed_choice_ever_reaches_a_row(database: SqliteDatabase) -> None:
    """A value that is neither on nor off is refused before it is written, and the choice already kept stays."""
    store = app_settings()
    with database.engine.begin() as connection:
        store(connection).store("off")

    # A refusal of a value is a ValueError in this planner (the domain's own refusals are its subclasses); DELIVER may
    # raise a named subclass of it with its code in the same commit, saying so.
    with database.engine.begin() as connection, pytest.raises(ValueError):
        store(connection).store("maybe")

    assert _rows(database) == [("town_lookup", "off")], (
        f"WHAT: the database holds {_rows(database)} after a value that is no choice at all was offered to it. WHY: "
        "the lookup is on or off, so a planner can never read back a setting it cannot act on. HOW: refuse anything "
        "but the closed choice before writing."
    )
