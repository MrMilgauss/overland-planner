# User guide

How to use the Overland Route Planner in the browser, task by task. The planner runs on a home server (see
[operations.md](operations.md)); open its address on a desktop or a phone. Requirements and the reasoning behind each
behaviour are in [REQUIREMENTS.md](../REQUIREMENTS.md) and the [architecture decisions](product/architecture/).

- [Trips and their items](#trips-and-their-items)
- [A route with the most corners](#a-route-with-the-most-corners)
- [Adding places and trails](#adding-places-and-trails)
- [GPX files](#gpx-files)
- [Roads to check on the ground](#roads-to-check-on-the-ground)
- [Stints](#stints)
- [What changed and earlier plans](#what-changed-and-earlier-plans)
- [Exporting a device-ready GPX](#exporting-a-device-ready-gpx)
- [Deleting a trip](#deleting-a-trip)
- [The Road map screen](#the-road-map-screen)

## Trips and their items

The home page lists the trips (**Projects**), shows every warning the planner's health reports (e.g. a data folder
that would not survive a restart) and creates a **New project**. A trip's workspace (`#/projects/<id>`) holds its
places and trails; choose the trip's Start and End there. The item list shows each item's type, name, whether it is
included, and the **S/E**, **Start** or **End** badge. A refusal is shown with the planner's own message. Under the
itinerary the plan page draws the route on a map: arrows show the direction of each trail.

**Plan the route** asks what to plan for. It opens a dialog with three goals, **Shortest distance**,
**Shortest time** and **Most corners**; the answers of the last plan are already chosen. **Start planning** keeps
them with the trip and starts the plan; **Cancel**, the ✕ and the Escape key leave the trip as it was. While the
plan is being made the panel says which goal it is being made for.

## A route with the most corners

**Most corners** is for a motorcycle or a sports car. The route still visits every included place and trail, and it
drives through as many corners as the extra time you allow can buy. A corner is a turn of at least 45 degrees within
100 metres of road. The dialog asks two more things:

- **How much longer than the fastest route may the whole trip take?** A whole percentage from 0 to 200; a new trip
  starts at 50. It counts driving time on roads, over the whole trip, so the planner spends the extra time where it
  buys the most corners. The stops keep the order of the fastest route.
- **May the planner use unpaved roads?** **Paved only** uses paved roads wherever the planner finds one.
  **Unpaved allowed** may use gravel and dirt roads as well. Trails you added are always driven.

**Your route** says what the extra time bought: "Most corners · 27% more driving time · 519 corners instead of 279".
Under that line it can add:

- "No curvier route fits the extra driving time you allowed": this is the fastest route. A higher percentage may give
  more corners.
- "A much curvier route needs 29% more driving time than the fastest route.": your limit ruled out a route with at
  least a quarter more corners. Plan again with that percentage or more to get it.
- "Some roads could not be compared, so the plan may drive fewer corners than it could": the planner could not
  draw or check some roads this time.

With **Paved only**, a stop says when the road into it is not known to be paved. "Uses an unpaved road" gives the
unpaved kilometres and means that the planner found no paved road into that stop within your extra driving time. "The
surface of this road was not checked" means that it may be unpaved. The map data can be wrong about a surface, so look
at the road before you ride it.

## Adding places and trails

**Add** in the workspace opens one dialog with three ways in: **Search for a place** (by name), **Enter coordinates**
(latitude and longitude in decimal degrees) and **Add a GPX file** (one or more trails, see below). Each item of the
trip has an **Include** / **Exclude** switch: an excluded item stays in the trip but the plan leaves it out. **Select**
acts on several rows at once (Exclude, Include, Merge) until **Done**.

## GPX files

"Add", then "Add a GPX file", takes several files at once; every track segment of a
file becomes a trail of its own ("{track name} · part i"). The dialog ends on a result step: per trail its length,
climb (+up / -down m), estimated time, Loop, and any warning ("{file}: {warning}", e.g. a jump between two points or a
duplicate file); per refused file the reason. Warnings never block an import. A row's name opens the item's
**details**: which way a trail is driven (FROM the {side} end ({height} m) TO the {side} end), climb, estimate, notes,
difficulty, category, an own duration ("set by you") and, for a place, a visit time; its Warnings (with Dismiss) and
its History. **Reverse direction…** says which way the trail will be driven after (for a loop, its new turning) and
records it in the history; it changes nothing until confirmed. In Select mode, **Merge** joins two or more parts of the
same file into one trail, in the order of the file. **Trip settings** hold the off-road speed, the loop distance and
the gap warning of the trip. A warning shows as the row's status icon, and **Your route** lists the warnings of the
trails it uses in its Warnings section; visits and own durations count in the itinerary and in the total.
A plan on the offline road map is marked "estimate" (a pill and a map chip), and so is its GPX file name.

## Roads to check on the ground

The planner always prefers roads open to traffic. When none reaches a
place or a trail, it uses a compromise and says so: a road closed to traffic (no access, closed or restricted), or a
straight part between the place and the nearest road, up to 1.5 km (`OFFNETWORK_LINK_MAX_M`); a trail driven back the
way it came is one too. Each such stop carries a short tag ("closed road", "1.2 km off road", "closed road · 0.4 km",
"driven back") whose whole sentence shows when pointed at; **Check before you go** lists them in route order under
"N roads to check on the ground", the map draws them orange dotted with "!", and the GPX file names each one with its
sentence. The straight part counts in the km and, at the trip's off-road speed, in the time. A place farther than
1.5 km from any road fails the plan with how far it is ("Lago Nero is 2.1 km from the nearest road. The planner can
bridge up to 1.5 km. Move it closer to a road, or exclude it.").

## Stints

Each stop of the itinerary shows two figure lines: **total**, in bold, is the time from the
start of its stint to the end of that stop, and under it the parts of the time the stop adds, joined by " · ":
**drive** is the road into the stop, **trail** the off-road part of a trail or of a trail driven back, and **visit** a
visit ("drive 1h30 · trail 6h30"). A stop with no road of its own reads "drive 0h00". Without stints the whole route
is one stint, so the End's total is the route's total. **Split into stints** under the itinerary opens a dialog with the same stops: "+ Start new stint here"
between two stops (never right after the Start) cuts the route there, the ✕ of "New stint starts here · ✕ join back"
joins two stints again, and each stint can be given a name (empty reads "Stint n"); the totals update while you edit,
and **Save stints** keeps them. The itinerary then shows a heading per stint ("{name} · N stops · stint total Xh"), the
totals start again in each stint, the route card adds "· N stints" and the button reads **Edit stints**. Stints never
change the order or make the route out of date. A route that becomes out of date keeps its stints, and beside "Plan the
route" it says "Your N stints will be cleared.": planning again starts with no stints. A past route keeps its stints,
but they can no longer be changed.

## What changed and earlier plans

After planning again, **Your route** shows what changed since your last
route, between the summary and the itinerary ("Since your route of Today, 14:32"): the change in km and in time
("+12.4 km · −0h25"), each stop added, removed or moved ("was 2"), and the roads to check on the ground when their
number changed; past three stops, "Show N more" opens the rest. Planning again with nothing changed reads one line, and
the first route of a trip shows no box. Plans are named by the day and time they were made ("Today, 14:32",
"Yesterday, 18:10", "Thu 3 Dec, 09:15"), never by a number. **History**, beside the title of the route, lists every
plan of the trip, newest first, with its km and time or why it could not plan. Opening one shows it read-only, with its
itinerary and its map ("An earlier plan, read-only. Its trip may differ from today's."); a plan that could not plan
shows what it considered. **Back to your route** returns to today's route. A GPX file is named by the trip and the
plan's date and time ("alpi-occidentali-giugno-2027 2026-12-07 1432.gpx", with " estimate" before ".gpx" on the
offline road map), and the trip inside it reads "Alpi Occidentali giugno 2027, plan of 7 Dec 2026 14:32".

## Exporting a device-ready GPX

The GPX file is standard GPX 1.1 that a phone app opens: its roads
follow the real roads the routing engine drove (not straight lines), every trail keeps all its points in the direction
the plan drives it, and waypoints and tracks come in the order of the itinerary. The file says what the plan
considered ("What this plan considered (N):", each place or trail Included with its stop number, or Excluded), how
many roads to check on the ground, and each place's stop ("Stop 3 - Included"). A plan made before the trip changed
says so first: "The trip changed since this plan." A route without stints downloads the whole trip at once from
**Export GPX**; a route cut into stints opens the **Export GPX** list instead: the whole trip, then one row per stint
with its stops, km and time, its file name and its own **Download**, so each stint is a file of its own
("alpi-occidentali-giugno-2027 2026-12-07 1432 stint 2.gpx"), its first waypoint saying where the stint starts. An earlier plan exports the stints it was saved with. When a
file cannot be given, a red line says why under the button or the row, and no file is saved: road shapes that cannot be
fetched now mean try again later; a road map changed since the plan means plan the route again. A plan that could not
plan has no Export GPX.

## Deleting a trip

To delete a trip, press the bin at the end of its row on **Projects** ("Delete trip"): the
dialog says how many places, trails and plans go with it (their History and stints too), that the roads the planner
already knows stay because other trips use them, and that this cannot be undone; **Cancel** has the focus, **Delete
trip** deletes it. A trip whose route is being planned is not deleted: the dialog says to wait until the plan ends.

## The Road map screen

The **Road map** screen is where the owner chooses which regions the real-road map holds. It shows one step at a time;
the bar at the top says which one: **Your map**, **Choose changes**, **Review**, **Applying** and, at the end, **Done**
or **Not applied**.

- **Your map** lists the loaded regions, their size, how old the map data is (the date of its oldest region data,
  since a region kept from an earlier rebuild is not downloaded again), and a line about the last change that
  worked (for example "Last change: regions changed on 11 Dec, took 64 min"). **Change regions** starts a change;
  **Refresh map data** rebuilds the same regions with fresh data. **Roads the planner remembers** is a closed panel
  below: it lists, per trip, the roads the planner already worked out, and **Forget all** clears them so the next plan
  asks the routing engine again.
- **Choose changes** lists the regions as they will be after the change, each marked kept, removing or adding, with
  **Remove** or **Undo** beside it, and **Add a region** to find one by name. Adding a country that holds regions you
  already have (France holding Rhone-Alpes, for example) replaces them, and the screen says so. The bar at the bottom
  counts the changes and the size before and after; **Discard** drops them, **Review changes** moves on. Nothing is
  sent to the Pi while you choose.
- **Review** lists what is added and removed, the size of the new map, how much will be downloaded, about how long
  the rebuild takes and how long planning is paused during it; the current map keeps working until the switch. The Pi
  keeps the download of each region it has, so a change downloads only the regions you add (adding France downloads
  France, not every region again); **Refresh map data** downloads every region fresh. The time counts the download at
  the speed the Pi's last download had. Choose **Now** or **Tonight**, then
  **Apply now** (or **Schedule for** the time). **Back to changes** keeps your choices. There is no maximum download
  size: only the Pi checks, before it starts, that it has room on its disk. There is no daily limit either: you can
  rebuild as often as you like, one change at a time.
- **Applying** shows when the rebuild started and when it should be ready (once the download runs, from the speed it
  really has), its four steps (check room, download, build
  with planning paused, switch), and how much of the download has arrived. Region changes are locked until it ends.
  **Cancel** stops the rebuild at any step and keeps the current map, except during the switch at the very end, which
  takes a few seconds and cannot be stopped: the change then finishes.
- **Done** says the road map is updated, with the regions, the size, the new map date and how long it took; **See road
  map** goes back to Your map. **Not applied** says the change did not happen and why, in plain words, and that your
  current map is untouched. A change the Pi has no room for ends here, with how much disk is free and how much is
  needed. Your change is kept: **Try again** asks for it once more, **Edit changes** goes back to Choose changes, and
  **Discard changes** drops it.

A trip with places outside the loaded regions shows a coverage warning.
