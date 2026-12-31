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
import sys
from array import array
from itertools import pairwise

from overland_planner.domain.routing.way_surface import WaySurface

RECORD_BYTES = 8
HEADER = b"UNREAD02"  # what every list of unread surfaces begins with, whatever map it belongs to
KINDS = 4  # how many kinds of road one record tells apart, which is what its lowest bits hold
ORDER_BLOCK = 1 << 16  # how many records the order check holds at one time, so no list of millions is ever built


class UnreadListUnreadableError(Exception):
    """What stands in the place of a list of unread surfaces is not one: a record of it is not whole, or one of
    them comes before the record ahead of it, which no list this reader may halve ever does."""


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
        """A file that begins as this list begins and holds whole records, every one of them in order, is read as
        the list it claims to be; anything else is no list of ours at all. Halving a list only finds the way it
        looks for while every record is in order, so a list out of order anywhere is refused and never searched."""
        if self._records[: len(HEADER)] != HEADER:
            raise UnreadListUnreadableError(
                f"the file does not begin with {HEADER.decode()}, so it is not a list of unread surfaces"
            )
        if (len(self._records) - len(HEADER)) % RECORD_BYTES:
            raise UnreadListUnreadableError(
                f"the list holds {len(self._records) - len(HEADER)} bytes of records, which is no whole number of "
                f"{RECORD_BYTES}-byte records"
            )
        self._refuse_records_out_of_order()

    def _refuse_records_out_of_order(self) -> None:
        """Every record of the list, read a block at a time, comes at or after the record before it."""
        last_of_the_block_before: int | None = None
        for first_place in range(0, self._count, ORDER_BLOCK):
            block = self._block_from(first_place)
            if last_of_the_block_before is not None and last_of_the_block_before > block[0]:
                self._refuse_the_pair(first_place - 1, last_of_the_block_before, block[0])
            for step, (earlier, later) in enumerate(pairwise(block)):
                if earlier > later:
                    self._refuse_the_pair(first_place + step, earlier, later)
            last_of_the_block_before = block[-1]

    def _block_from(self, first_place: int) -> array[int]:
        """The records from that place on, up to `ORDER_BLOCK` of them, as the numbers they stand for."""
        count = min(ORDER_BLOCK, self._count - first_place)
        start = len(HEADER) + first_place * RECORD_BYTES
        block = array("Q", bytes(self._records[start : start + count * RECORD_BYTES]))
        if sys.byteorder == "little":
            block.byteswap()  # the records are big-endian, so on this machine their bytes read the other way round
        return block

    def _refuse_the_pair(self, place: int, earlier: int, later: int) -> None:
        raise UnreadListUnreadableError(
            f"the records of the list are not sorted: record {place} holds way {earlier // KINDS} and record "
            f"{place + 1} holds way {later // KINDS}, which comes before it, so the ways of this list cannot be "
            f"found by halving it; update the map again on the Road map screen to write the list afresh"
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
