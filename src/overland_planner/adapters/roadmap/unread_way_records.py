"""The records of one list of unread surfaces (D586): the ways of a map whose surface the map does not say.

The file holds the 8 bytes `UNREAD02` and then one 8-byte big-endian record per way, `way_id * 4 + kind`, with kind
0 for a public road, 1 for a track, 2 for a service road and 3 for a minor road of any other kind, ascending.
Big-endian keeps the records sorted by way as bytes, so this reader bisects the bytes of the file and never builds a
collection of millions of ids. The first eight bytes say that the file is this list, so anything else that lies in
its place is refused instead of read as ways.

The bytes come from a memory map the caller owns, which this type slices and never exports: the caller can close
its map as soon as another one serves. This type opens nothing, closes nothing and holds no way of its own.
"""

from __future__ import annotations

import mmap

from overland_planner.domain.routing.way_surface import WaySurface

RECORD_BYTES = 8
HEADER = b"UNREAD02"  # what every list of unread surfaces begins with, whatever map it belongs to
KINDS = 4  # how many kinds of road one record tells apart, which is what its lowest bits hold


class UnreadListUnreadableError(Exception):
    """What stands in the place of a list of unread surfaces is not one: its records are not whole or not sorted."""


class UnreadWayRecords:
    """The ways one map leaves unread, read where they lie."""

    def __init__(self, records: bytes | mmap.mmap) -> None:
        self._records = records
        self._count = (len(records) - len(HEADER)) // RECORD_BYTES
        self._refuse_what_is_no_list()

    def surface_of(self, way: int) -> WaySurface:
        """What the map says about this way: it says its surface, or it leaves it unread as a road of one kind. A
        way the list does not hold is a way the map says the surface of."""
        found = self._at(self._first_from(way * KINDS))
        if found is None or found // KINDS != way:
            return WaySurface.SAID
        return WaySurface.of_kind(found % KINDS)

    def _refuse_what_is_no_list(self) -> None:
        """A file that begins as this list begins and holds whole records whose ends are in order is read as the
        list it claims to be; anything else is no list of ours at all."""
        if self._records[: len(HEADER)] != HEADER:
            raise UnreadListUnreadableError(
                f"the file does not begin with {HEADER.decode()}, so it is not a list of unread surfaces"
            )
        if (len(self._records) - len(HEADER)) % RECORD_BYTES:
            raise UnreadListUnreadableError(
                f"the list holds {len(self._records) - len(HEADER)} bytes of records, which is no whole number of "
                f"{RECORD_BYTES}-byte records"
            )
        first, last = self._at(0), self._at(self._count - 1)
        if first is not None and last is not None and first > last:
            raise UnreadListUnreadableError(
                "the records of the list are not sorted: its first way comes after its last"
            )

    def _first_from(self, value: int) -> int:
        """The place of the first record that is not below `value`, found by halving the file (bisect over bytes)."""
        low, high = 0, self._count
        while low < high:
            middle = (low + high) // 2
            if self._read(middle) < value:
                low = middle + 1
            else:
                high = middle
        return low

    def _at(self, place: int) -> int | None:
        """The record at that place; nothing at all outside the file."""
        if place < 0 or place >= self._count:
            return None
        return self._read(place)

    def _read(self, place: int) -> int:
        start = len(HEADER) + place * RECORD_BYTES
        return int.from_bytes(self._records[start : start + RECORD_BYTES], "big")
