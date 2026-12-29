# One day of map data for every update

Date: 2026-12-29. Delivered with the Express route (one executor, independent review). Deployed on the Pi on 2026-12-29 (`d03f60b4`).

## Summary

An update of the road map failed on 2026-12-24 after 5.3 hours, at the step that merges the regions: France's data was
of 23 December and the data of Italy, Spain and Switzerland of 24 December, because the Pi downloaded each region from
an address that always means "the newest" and the data service published the new day while the download ran. The owner
read only that the regions could not be merged.

Now the Pi asks the service, before it downloads anything, which day each region has, and downloads every region of the
day they all have. A download that crosses midnight, or lasts several days, still brings one day of data. When the
regions cannot all be had of one day, the update stops before it builds anything, the current map keeps working with
its date, the change is kept, and the page says in plain words that the regions could not all be had from the same day
and that the owner can try again in a while.

A change of regions keeps the downloads it already has only while they all hold the same day and the service still has
that day for the region being added; otherwise every region is downloaded again. The data service keeps the files of a
week, so from the seventh day on Review says that every region will be downloaded instead of promising a small
download.

## Decisions

- D580: the day of an update is found once, before anything is downloaded, and it is the oldest day the regions lead to.
- D581: kept downloads are used again only when they all record one day the service still has.
- D582: no single day to be had stops the update with its own reason, before the merge and before the engine is stopped.
- D583: the planner counts a kept download only while its day is at most six days old.
- D584: the disk check and the download figure count what will really be downloaded.

## Where to read more

The request is in `docs/feature/same-day-map-update/`, with the
[corrections to its delivery record](../feature/same-day-map-update/corrections.md); the rules for the owner are in the
[user guide](../user-guide.md#the-road-map-screen) and in [operations](../operations.md#updating-the-map);
the design is Amendment 5 of
[ADR-020](../product/architecture/adr-020-road-map-regions-chosen-in-the-app.md).
