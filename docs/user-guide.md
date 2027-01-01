# User guide

How to use the Overland Route Planner in the browser, task by task. The planner runs on a home server (see
[operations.md](operations.md)); open its address on a desktop or a phone. Requirements and the reasoning behind each
behaviour are in [REQUIREMENTS.md](../REQUIREMENTS.md) and the [architecture decisions](product/architecture/).

- [Your first route](#your-first-route)
- [Trips and their items](#trips-and-their-items)
- [Adding places and trails](#adding-places-and-trails)
- [GPX files](#gpx-files)
- [Planning the route](#planning-the-route)
- [A route with the most corners](#a-route-with-the-most-corners)
- [Reading the route](#reading-the-route)
- [Roads to check on the ground](#roads-to-check-on-the-ground)
- [Stints](#stints)
- [A nearby town for the night](#a-nearby-town-for-the-night)
- [What changed and earlier plans](#what-changed-and-earlier-plans)
- [Exporting a device-ready GPX](#exporting-a-device-ready-gpx)
- [Copying a trip](#copying-a-trip)
- [Deleting a trip](#deleting-a-trip)
- [The Road map screen](#the-road-map-screen)
- [The Diagnostics screen](#the-diagnostics-screen)

The pictures show a sample trip in Andorra.

## Your first route

1. On **Projects**, type a name and press **New project**.
2. Press **Add** and add your places and your GPX trails.
3. Press **S** on the place where the trip starts and **E** on the place where it ends. They can be the same place.
4. Press **Plan the route**, choose a goal, and press **Start planning**.
5. Read the route, and look at the **⚠** button for the roads to check.
6. Press **Export GPX** and open the file in your navigation app.

## Trips and their items

The home page lists the trips (**Projects**). It also shows a warning when the planner has a problem that puts your data
or your plans at risk. A trip has three steps, shown at the top: **1 Build the trip**, **2 Planning** and **3 Your
route**. You can go back to step 1 at any time.

![Step 1: the places and trails of a trip, with the map](images/build-the-trip-map.png)

**Build the trip** says for which regions roads are loaded and how old the map data is. Under it, **Your trip** lists the
places and trails, one row for each. **All**, **Trails** and **Places** filter the list. In a row:

- the **name** opens the details of the item;
- the **circle** says whether the item is in the plan. Press it to leave the item out or to take it back in. An item that
  is left out stays in the trip. Start and End show a lock: they are always in the plan;
- **S** and **E** make a place the Start or the End. A trail cannot be the Start or the End;
- the **bin** removes the item from the trip. It asks first.

**Select** acts on several rows at once (Exclude, Include, Merge) until **Done**. The button with the sliders opens the
**Trip settings**. The map shows each place as a dot, and each trail as a green dot at its entry and a red square at its
exit. **Terrain** switches to a map with height lines.

## Adding places and trails

**Add** in the workspace opens one dialog with three ways in: **Search for a place** (by name), **Enter coordinates**
(latitude and longitude in decimal degrees) and **Add a GPX file** (one or more trails, see below).

A place or a trail outside the loaded regions stays in the trip, but the planner has no roads there. The page says so.
Add the region on the [Road map screen](#the-road-map-screen), or leave the item out.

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

## Planning the route

**Plan the route** asks what to plan for:

![The dialog Plan the route with its three goals](images/plan-the-route.png)

- **Shortest distance**: the fewest kilometres on roads.
- **Shortest time**: the least driving time on roads.
- **Most corners**: the most winding roads, see [below](#a-route-with-the-most-corners).

Under the goals, every plan asks one more thing:

- **Unpaved roads** — **Allowed**: gravel and dirt roads may be used. **Avoided**: the plan fails if a drive needs
  more than 200 m of unpaved road. Your imported trails are always driven.
- A road whose surface the map does not record counts as unpaved when it is a track or a service road, and as paved
  when it is a public road. The kilometres of a public road the map says nothing about are shown as "surface
  unknown".
- **Avoided** needs a map that says which surfaces are unknown. On an older map the answer cannot be chosen:
  "Update the road map first: this map does not say which surfaces are unknown." Update the map on the
  [Road map screen](#the-road-map-screen).

The answers of the trip's last plan are already chosen. **Start planning** keeps the answers with the trip and starts
the plan. **Cancel**, the ✕ and the Escape key leave the trip as it was.

The planner finds the order of the stops between your Start and your End. It always drives a trail in full, and in the
direction you see in its details. A large trip takes longer; more than 60 places and trails can take longer than three
minutes. **Stop and use best so far** ends the search and keeps the best route found until then.

If a place or trail cannot be reached, the plan fails and names it. Nothing is left out in silence. Your previous route
stays on the page.

**When unpaved roads are avoided.** The planner reads every drive it could use before it chooses the order, so a
stop that only gravel reaches never ends up in the route in silence. The plan then fails, under "Couldn't plan":

- "Unpaved roads are avoided, and 3 stops have no paved road."
- one line for each of them: "Colle dell'Assietta: the road to it has 9.2 km unpaved."
- where the map does not record a surface: "Alpe X: the road to it has 1.4 km unpaved. The map does not record the
  surface of 1.1 km of that; it is a track, so it counts as unpaved."
- a stop the planner can reach but not leave: "Trail Y (trail): the road away from its end has 0.6 km unpaved."
- "Plan again with unpaved roads allowed, or exclude these stops."

Under those lines, "What this plan considered" holds every stop of the trip, and each stop with no paved road reads
"No paved road", whether the road to it or the road away from it is the unpaved one.

One trip can hold both kinds of trouble: a stop that only gravel reaches, and a place no road reaches at all. The card
then reads each place by its own reason. The stops with no paved road read the lines above, and the place no road
reaches reads what it reads when it is alone: how far it lies from the nearest road, or, when it lies outside the road
map, the region to add on the Road map screen. In "What this plan considered" it reads "No road reaches it".

The plan names **every** stop with no paved road left, and no stop that keeps one. Each stop is read by its
own roads: a stop between the Start and the End needs a paved road to it and one away from it, the Start needs
one away from it, and the End one to it. So a Start or an End with none is named itself, while the stops it
cuts off keep their own paved roads and are not named. Two stops with only gravel between them are both named.

A paved road counts even where your route would never drive it. Before the plan fails, the planner asks for the
few roads it has not read yet for those stops, so it never reports a place that a paved road reaches. A failing
plan can therefore take a little longer than a plan that works.

A stop can also fail because **its pin lies beside a track or a service road**, not on the street. The planner then
reads the few metres from the pin to that way as unpaved, and the stop has no paved road even though the village has
one. Move the pin onto the paved street and plan again.

**How far a pin may lie from a road.** Up to 250 m from a road, the planner takes the stop as standing at that road:
the ground between the pin and the road is not counted, and the stop is planned as any other. Farther than 250 m, the
planner drives to the road and crosses the last part in a straight line. That straight part counts as unpaved, and it
is always more than the 200 m a drive may hold, so **with unpaved roads avoided such a stop always fails and is
named**. Move the pin nearer to a road, or plan with unpaved roads allowed.

**A trail whose far end loses its roads.** If every road away from the end of an imported trail is unpaved, the plan
fails and names the trail, even when the trail could be driven back to its start and left there on a paved road. The
planner does not look for that way back. Drive the trail in the other direction, or exclude it.

If every stop has a paved road in and out but no order of them keeps to paved roads, the plan says so: "No order of
your stops keeps to paved roads. Plan again with unpaved roads allowed, or exclude some stops."

## A route with the most corners

**Most corners** is for a motorcycle or a sports car. The route still visits every included place and trail, and it
drives through as many corners as the extra time you allow can buy. A corner is a turn of at least 45 degrees within
100 metres of road. The dialog asks one more thing:

- **How much longer than the fastest route may the whole trip take?** A whole percentage from 0 to 200; a new trip
  starts at 50. It counts driving time on roads, over the whole trip, so the planner spends the extra time where it
  buys the most corners. The stops keep the order of the fastest route.
**Your route** says what the extra time bought: "Most corners · 13% more driving time · 307 corners instead of 226".
Under that line it can add:

- "No curvier route fits the extra driving time you allowed": this is the fastest route. A higher percentage may give
  more corners.
- "A much curvier route needs 29% more driving time than the fastest route.": your limit ruled out a route with at
  least a quarter more corners. Plan again with that percentage or more to get it.
- "Some roads could not be compared, so the plan may drive fewer corners than it could": the planner could not
  draw or check some roads this time.

With **Unpaved roads: avoided**, Most corners offers only roads it has read as paved, at every strength, so the
curvier road it chooses is a paved road. The map data can be wrong about a surface, so look at the road before you
ride it.

## Reading the route

![Step 3: the planned route on the map, with the list of stops](images/your-route.png)

**Your route** shows the distance and the time of the whole trip, divided into road and off-road, and then the stops in
order. Under the totals it says what the roads hold: "On the roads: 0.14 km unpaved · 11.6 km surface unknown". Each
stop says the same of the road into it, after the time of its parts: "drive 0h40 · 0.14 km unpaved · 2.1 km surface
unknown". Both figures are shown for every goal and for either answer about unpaved roads, also when the unpaved part
is under 200 m, and 0 is shown as 0. A stop with no drive of its own, the Start, shows neither. A plan made before
this was recorded says so: "On the roads: this plan did not record unpaved km. Plan again to see them." A plan made on
a map that does not say which surfaces are unknown says what helps instead: "On the roads: unpaved km not known.
Update the road map first: this map does not say which surfaces are unknown." Planning again on that map would record
no figures either; update the map on the [Road map screen](#the-road-map-screen). The number of a stop is the same in the list and on the map. Press a stop to see it on the map; **Show whole
route** goes back. On the map, roads are blue and trails are green, with arrows in the direction of driving.

On a phone the map comes first and the stops follow under it:

<img src="images/your-route-phone.png" alt="The planned route on a phone" width="260">

When you change the trip, the route reads "Out of date, plan again". It stays on the page until you plan again.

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

## A nearby town for the night

![The dialog Split into stints, with three towns offered at the end of the first stint](images/split-into-stints.png)

In **Split into stints**, each stint that ends where you cut the route asks "Add a nearby town?", so that you can look
for a hotel there. The last stint does not ask, because it ends at your End.

- **Yes** lists up to three towns, the nearest first, with the distance in a straight line. The planner offers only
  towns within 30 km that a road reaches. Press a town to add it, or **Close** to add none.
- **No** leaves the small link **Add a nearby town**, if you change your mind.

The town becomes the last stop of the stint at once, marked "added by the planner". The times of both stints change,
because the route now goes through the town, and the town is in the GPX files too. Two buttons beside it pick another
town or take it out. **✕ join back** also takes it out.

Planning again removes the stints and the towns that the planner added. The page says so before you plan: "Your 3 stints
and 2 towns the planner added will be cleared."

The towns come from the road map on your planner. Nothing is asked on the internet, and only towns of the loaded regions
are offered. "The town list is not ready yet" means that the map is older than this function: refresh the map on the
Road map screen.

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

## Copying a trip

To copy a trip, press the copy button in its row on **Projects** ("Copy trip"), change the name if you want to, and
press **Copy trip**. The copy opens. It has the same places and trails with their details, the same Start and End, the
same Excluded items and the same settings. Plans, their History and stints are not copied, so plan the route again in
the copy. The two trips are separate: a change in one does not change the other.

## Deleting a trip

To delete a trip, press the bin at the end of its row on **Projects** ("Delete trip"): the
dialog says how many places, trails and plans go with it (their History and stints too), that the roads the planner
already knows stay because other trips use them, and that this cannot be undone; **Cancel** has the focus, **Delete
trip** deletes it. A trip whose route is being planned is not deleted: the dialog says to wait until the plan ends.

## The Road map screen

The **Road map** screen is where the owner chooses which regions the real-road map holds. It shows one step at a time;
the bar at the top says which one: **Your map**, **Choose changes**, **Review**, **Applying** and, at the end, **Done**
or **Not applied**.

![The Road map screen with one loaded region](images/road-map.png)

- **Your map** lists the loaded regions, their size, how old the map data is (the date of its oldest region data,
  since a region kept from an earlier rebuild is not downloaded again), and a line about the last change that
  worked (for example "Last change: regions changed on 11 Dec, took 64 min"). **Change regions** starts a change;
  **Refresh map data** rebuilds the same regions with fresh data, all of them from the same day. **Roads the planner remembers** is a closed panel
  below: it lists, per trip, the roads the planner already worked out, and **Forget all** clears them so the next plan
  asks the routing engine again. **Offer a nearby town at the end of each stint** switches the
  [towns](#a-nearby-town-for-the-night) on or off.
- **Choose changes** lists the regions as they will be after the change, each marked kept, removing or adding, with
  **Remove** or **Undo** beside it, and **Add a region** to find one by name. Adding a country that holds regions you
  already have (France holding Rhone-Alpes, for example) replaces them, and the screen says so. The bar at the bottom
  counts the changes and the size before and after; **Discard** drops them, **Review changes** moves on. Nothing is
  sent to the Pi while you choose.
- **Review** lists what is added and removed, the size of the new map, how much will be downloaded, about how long
  the rebuild takes and how long planning is paused during it; the current map keeps working until the switch. The Pi
  keeps the download of each region it has for one week, so a change downloads only the regions you add (adding France
  downloads France, not every region again). After that week the data service no longer has that day, so the Pi
  downloads every region again and Review says so before you start; **Refresh map data** always downloads every region
  fresh. The time counts the download at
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

If **Refresh map data** ends as Not applied, your current map still works, and you can try again. Every region of one
update comes from the same day of map data, so a download that runs into the night, or for several days, is safe. When
the Pi cannot get all the regions from the same day, it stops before it builds anything, says so, and keeps your
current map. Press **Try again** in a while: the data service usually has all the regions of one day again within a
day.

## The Diagnostics screen

**Diagnostics** is for the person who runs the planner. It shows how long plans take, how they ended, and whether plans
were refused because the routing engine was not available. You do not need it to plan a trip.
