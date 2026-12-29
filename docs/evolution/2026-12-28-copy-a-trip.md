# Copy a trip

Date: 2026-12-28. Built directly, with tests and without an independent review. Commit `46ddc97f`, deployed on
the Pi on 2026-12-28.

## Summary

Every row of **Projects** has a copy button. It asks for a name and makes a second trip with the same places and trails
with their details, the same Start and End, the same Excluded items and the same settings; the copy opens at once.
Plans, their history and stints are not copied, so the route is planned again in the copy. The two trips are separate
from that moment: a change or a deletion in one does not touch the other (FR-1.1).

The owner asked for a way to copy an existing trip.

## Where to read more

The rules for the owner are in the [user guide](../user-guide.md#copying-a-trip).
