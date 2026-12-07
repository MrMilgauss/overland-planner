"""Instants as SQLite hands them back: without a zone. Every instant is written as UTC, so a naive one read is UTC."""

from __future__ import annotations

from datetime import UTC, datetime


def read_utc(moment: datetime) -> datetime:
    """A stored instant as an aware UTC datetime: a naive one is UTC, an aware one is converted."""
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)
