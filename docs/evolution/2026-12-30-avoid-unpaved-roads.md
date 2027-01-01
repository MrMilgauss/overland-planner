# Unpaved roads avoided, on every goal

Date: 2026-12-30. Delivered with the Express route (one executor, independent review). Not deployed on the Pi yet.

## Summary

Every plan now asks one question about the surface, whatever its goal: **Unpaved roads — allowed or avoided**. It
replaces the "Paved only / Unpaved allowed" question that only Most corners had, and the answer is kept with the trip.

With **Allowed**, gravel and dirt roads may be used, as before. With **Avoided**, a plan that would need more than
200 m of unpaved road in one drive fails and names every place and trail it cannot reach, at the start and at the end
of a drive as well. It never succeeds in silence: the planner reads every drive it could use before it chooses the
order, so no gravel road slips into a route on the way in or out of a stop.

A way whose surface the map does not record counts as unpaved when it is a track or a service road, and as paved when
it is a public road. The kilometres of such a public road are shown as "surface unknown". Imported trails are never
judged; the roads to and from them are.

Every plan, with either answer and on every goal, now shows the unpaved kilometres and the unknown kilometres of its
roads, per stop and in total, also when the unpaved part is under 200 m, and 0 as 0. A plan made before this slice
says that it recorded none, and a plan made on a map that does not say which surfaces are unknown asks for the map
update instead, because no new plan on that map would record the figures either. Beside a stop's name the figures take
a line of their own wherever they do not fit, so the name is never cut to make room for them.

A plan that avoids unpaved roads needs a map that says which surfaces are unknown. Every map update writes that list
now; until the owner updates a map, "Avoided" cannot be chosen and is refused with a plain sentence.

## How it was checked

A trip of 60 stops with Avoided planned in 55 s of the 600 s limit on the trial engine of Piemonte, with two
questions to the engine at a time, after every one of its 3540 drives had been read. The two ways of banning a road
were tried on the real engine, including the drive where only the second way finds a road. The drives a plan accepted
are kept with the known roads, so a second plan of an unchanged trip asks for none of them again, and "Forget known
roads" forgets them with the rest.

## Decisions

- D585: one trip setting, `unpaved_roads`, for every goal; an older trip reads as avoided only when it was a Most
  corners trip saved with Paved only.
- D586: the map update writes the list of the ways whose surface the map does not record, with the kind of each.
- D587: a road that cannot be read is never taken for a paved one.
- D588: the straight part between a place and the nearest road counts as unpaved metres of that drive.
- D589: every drive is read before the order is solved; a road over the limit is banned and asked again, both ways.
- D590: what a plan found about a drive is kept, so the next plan of the trip does not ask again.
- D591: Most corners offers only the curvier roads the same check accepts.
- D592: the bans of a drive travel with the run, so the map and the exported file draw the road that was planned.
- D593: the poll shows the check of the surfaces, with its counts, and Stop works there.
- D594: a plan with no paved road fails for a reason of its own, in words of its own.
- D595: a plan that avoids unpaved roads is never served a plan made with another answer or another list.
- Owner, 2026-12-30: an unknown track or service road counts as unpaved; an unknown public road counts as paved.

## What is still open

Motorcycle-only paths, a "Most unpaved" goal and the dates of mountain passes are not in this slice. The Pi has not
had a real map update since the list of unknown surfaces was added, so the owner must update the map once before
"Avoided" can be chosen there.

## Where to read more

The request is in `docs/feature/avoid-unpaved/`; the trials behind it are in
[engine trials](../product/engine-trials.md); the rules for the owner are in the
[user guide](../user-guide.md#planning-the-route) and in [operations](../operations.md#updating-the-map); the design
is [ADR-034](../product/architecture/ADR-034.md), with Amendment 6 of
[ADR-020](../product/architecture/adr-020-road-map-regions-chosen-in-the-app.md) and Amendment 1 of
[ADR-022](../product/architecture/ADR-022.md).

## What the independent review changed (2026-12-31)

The review of the whole change refused the first candidate and named sixteen findings. Four of them changed the
product:

- A list of unknown surfaces whose records ran out of order in the middle was accepted and then searched by halving,
  which read two unread tracks as ways whose surface the map says. Every record is now read when the list is opened.
- The map that served could be let go of while another thread was still reading it, which stopped a plan with a
  reader error. One gate now holds the swap and the readings apart.
- The dialog and the API wrote words of their own where the owner approved "Update the road map first: this map does
  not say which surfaces are unknown." They now carry the approved sentence.
- The words of each kind of road were kept twice, once in the page that writes them and once in a domain table
  nobody read. The dead table is gone.
- A failed plan named the anchors instead of the stops with no paved road: in 56 of 90 generated trips the
  named stops differed from the stops whose every road is unpaved, and the guard accepted it. The rule is now
  one domain owner, `PavedReach`, read by the job and derived again by the guard: every stop with no accepted
  drive into it, or none out of it, is named, and no stop that keeps both. The law over generated trips reads
  the named stops against a plain search of every drive of the trip, instead of permitting the anchors.
- The same rule read only the drives an order needs, which the table holds, so a stop a paved road reached
  from the End, or one that left for the Start, was named as having none. Those drives are now asked before
  the plan fails, for the stops that would be named alone, and their answers travel with the checked table.
  Over every trip of 2 to 6 stops and every cut of 1 to 3 stops, the named stops equal the plain search, and
  they differ from the gravel-only stops in 9 trips alone, each one a trip whose one paved stop has no paved
  partner left at all.

The review also found the tests of two acceptances missing: the browser case of the one question about unpaved
roads, and the laws over generated trips. Both were written, and the browser case that measures the controls of the
dialog, which still counted the controls of the old question, was corrected.

## What was decided while it was built (2026-12-30)

- An anchor with no paved road is named itself, which acceptance 4 already asks for (every such stop, and no stop
  that has one): the run ends as `no paved road` and names the Start, the End, or both, while the stops they cut off
  keep their own roads and are not named. The first build stopped there and named the anchors alone; since
  2027-01-01 one rule names every stop, of any kind, that no accepted drive reaches or leaves, read over the drives
  between all the stops in both directions. Measured on the real engine with the 2026-12-30 build: a 60-stop trip
  with Berzano di Tortona as the End fails after 71.0 s and names Berzano alone; with the rule of 2027-01-01 the
  same trip asks one more drive and fails in 53.7 s, naming Berzano alone as before.
- A pin up to 250 m from a road stands at that road and holds no straight link; farther than that, its link counts as
  unpaved metres and is always over the 200 m limit, so the stop fails and is named.
- A trail whose far end loses every road to the check is cut off and named, although it could be driven back to its
  entry and left on a paved road. The way back is not looked for; the user guide states the limit.
