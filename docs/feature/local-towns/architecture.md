# Architecture brief: local\-towns

## Paradigm

object_oriented

## Shared records

### Decisions

#### D1

```text
The driven port NearbyTowns, its TownHit record and its switched-off outcome are kept; only the adapter behind it changes. The cap of three, the straight-line distance, the road-reachability filter and the logging of ClosestTownService stay exactly as they are.
```
Governed slices: S1

#### D2

```text
Owners: TownIndex owns the towns of one map and which of them lie within the radius of a point; TilesetNearbyTowns owns finding the map that serves, reading its town list once per map, the name rule and the translation of every failure into a port outcome; the refusal types a cut answers with keep their owner in the application layer. The only per-process state added is the towns of the one map that serves.
```
Governed slices: S1

#### D3

```text
The radius stays with the adapter, where the Overpass query held it, so no second owner decides which towns are near a stop. Rejected: a domain gazetteer with its own settlement value object, because it would hold the same fact as the port record TownHit and need a mapping at the boundary that no promise reads; its cost would be a second carrier for one fact.
```
Governed slices: S1

#### D4

```text
The application factory holds one RoadMapService and the towns adapter reads the name of the serving tileset through it. Building a second one for the towns would make two owners of which map serves.
```
Governed slices: S1

#### D5

```text
The towns of a map are read from a town list file that lives inside the serving tileset directory of the road-map volume, beside road-map.json and the outlines. The map update writes it, and the atomic tileset switch the planner already relies on makes the towns of a map arrive and leave with that map.
```
Governed slices: S1, S2

#### D6

```text
The map update makes the town list in the container that already merges the extracts: osmium keeps the place nodes of the merged file and writes one GeoJSON feature per line into the build folder; the promote moves that file into the new tileset with the other map files and covers it with SHA256SUMS. No new step is added to the rebuild, so the Road map screen keeps the four steps it shows.
```
Governed slices: S2

#### D7

```text
A town list that cannot be made fails the rebuild at the merge step with the code towns, so the previous map keeps serving and nothing is half applied. The planner owns the sentence the owner reads for that code, as it owns every other rebuild failure sentence.
```
Governed slices: S2

#### D8

```text
Failure algebra of the towns adapter: no map matched and no town list of the map that serves are one outcome, the towns are not ready yet; a town list that cannot be read at all, because of an input error, a size past the bound or no readable line in a file that is not empty, is the towns cannot be looked up now and degrades the component; a readable list answers the towns within the radius, an empty answer among them. An unreadable line is dropped, as an unreadable settlement of the old service was.
```
Governed slices: S1, S2

#### D9

```text
The words the owner reads are confirmed as the product proposed them: no town near a stop reads No town of your road map is near this stop, and no town list yet reads The town list is not ready yet. It is made with the next road map update.
```
Governed slices: S1, S2

#### D10

```text
The rebuild estimate figures stay as the owner approved them. Keeping the place nodes of the merged file is one more read of that file, about two minutes of a rebuild whose rest is already over an hour for the map of today, which is inside the error of the estimate.
```
Governed slices: S2

#### D11

```text
No model checker claim is made for this change. The one temporal property it could need, that the towns answered are the towns of the map that serves, is inherited unchanged from the tileset switch and prune the planner already relies on for road-map.json and the outlines; the town list is one more file of the same directory and the same atomic move. Quint, TLC, Apalache and Agda are all absent on this host, and no new state model is claimed for them.
```
Governed slices: S1, S2

#### D12

```text
The switch on the Road map screen keeps its place, its name and its behaviour; only the words beneath it change, because the planner asks no service outside the house any more and reads the towns of the map it already holds.
```
Governed slices: S3

### Constraints

#### K1

```text
Unchanged bounds from the closest town offer: the radius is NEARBY_TOWNS_RADIUS_KM, greater than zero, 30 km by default; the kinds of settlement are city, town and village; at most three towns are offered, the nearest first, each with its name and the straight-line distance from the last stop of the stint.
```
Governed slices: S1

#### K2

```text
A town name is kept only when it is printable and at most 60 characters, as the old adapter kept it; a name past that rule, or a feature without a readable name or point, is dropped and never reaches a trip.
```
Governed slices: S1

#### K3

```text
Deviation, narrower than the old lookup: only a settlement that the map holds as a node is read. The old query also took the centre of a settlement mapped as an area, so a settlement that exists only as an area is no longer offered. The reason is that the tool of the map update writes points, and a centre of an area would need a second tool in the container.
```
Governed slices: S1, S2

#### K4

```text
The authority sets no bound on how many towns a map holds. The design bounds the town list file at 128 MB and one line at 4096 bytes; a file past a bound reads as unreadable, never as no town near the stop. Measured on the Pi: the largest region, France, gives 5.3 MB and a longest line of 171 bytes, so both bounds have wide headroom.
```
Governed slices: S1

#### K5

```text
The planner keeps the towns of one map in memory, the map that serves, and lets them go when another map serves. Measured on the Pi, the regions loaded today give a few MB of town list, France the largest at 5.3 MB for 38521 towns, on a Pi with about 11 GB free.
```
Governed slices: S1

#### K6

```text
Nothing of the public town service stays: the address setting NEARBY_TOWNS_URL leaves the settings, the example environment file and the list of settings the diagnostics page shows, and the adapter that spoke to it is deleted with its recorded answers.
```
Governed slices: S1

#### K7

```text
On the Pi every cut answers that the towns are not ready until the first map update that writes a town list. The kept downloads of D578 and the record of the regions are untouched by this change.
```
Governed slices: S1, S2

#### K8

```text
Owner (2026-12-22): towns come from the map data already on the Pi, read at each map update (Option 1).
```

#### K9

```text
Owner (2026-12-22): keep the on/off switch on the Road map screen; its text changes, no outside service.
```

#### K10

```text
Owner (2026-12-22): remove Overpass entirely; no towns outside the loaded regions.
```

#### K11

```text
Unchanged from closest-town: up to 3 towns, name and distance, from the stint's last stop; pick one or none; same radius and kinds of settlement as today.
```

#### K12

```text
The town list of a map is the file towns.geojsonseq inside its tileset directory, beside road-map.json, data-date.txt and the outlines folder, and it is covered by the SHA256SUMS of that directory. A tileset directory without that file is a map with no town list.
```
Governed slices: S1, S2

#### K13

```text
One line of towns.geojsonseq is one GeoJSON feature: properties.name is the town name Marco reads, properties.place is the kind of settlement and is city, town or village, geometry.type is Point, and geometry.coordinates is longitude first and latitude second, as GeoJSON counts them. A line that is not such a feature, that carries no readable name or point, or whose name breaks the name rule, is dropped; a file with lines none of which reads is a refusal.
```
Governed slices: S1, S2

#### K14

```text
Owner (2026-12-22): no EXAMINE (user-view check) for this Request: "No, the previous UX was acceptable for now. I will give you feedback while using the app once is created".
```

### Reuse

None.

### Impact

None.

### Agreement

None.

### Not applicable

agreement

```text
One shared contract is touched and it is recorded as a contract test, the town list file of a tileset, written by the rebuild and read by the planner. The other files of a tileset, the record of the regions, the outlines and the date of the map data, keep their producer and their consumer unchanged; the HTTP towns route gains a code its only consumer, the stint dialog, already shows from the envelope of the planner.
```

### Boundaries

```text
HTTP GET /api/plan-runs/{plan_run_id}/cuts/{cut_at}/towns of the planner API, which the stint dialog of the web page calls when Marco answers yes at a cut; the Road map screen for the switch and for the rebuild result
```

#### Driven ports

```text
NearbyTowns: the settlements within the radius of one point, now the towns of the map that serves
```

```text
TilesetStore and ServedMap: which tileset directory the engine serves and what it holds
```

```text
RoutingProvider through PointClassifier: whether a road comes near a town
```

```text
EventLog: the offered, picked and refused lines of a run
```

```text
Inward: the web page calls the HTTP adapter, the adapter calls the application service, the service depends on the NearbyTowns port, and the new adapter behind that port is the only module that knows the road-map volume holds a town list
```

#### Failures

##### B1

```text
The map that serves holds no town list, because it was built before this change or because no map has been matched yet
```

Refusal

```text
A cut is answered 503 with the code towns_not_ready and the sentence The town list is not ready yet. It is made with the next road map update, and the trip stays exactly as it was
```

##### B2

```text
The town list of the map that serves cannot be read: an input error, a size past the bound, or lines none of which reads as a settlement
```

Refusal

```text
A cut is answered 503 with the code towns_unavailable and the sentence The planner cannot look towns up now, the component reads degraded on the diagnostics page, and the trip stays exactly as it was
```

##### B3

```text
No town of the loaded map lies within the radius of the stop, or a road comes near none of those towns
```

Refusal

```text
A cut is answered an empty list, and the dialog reads No town of your road map is near this stop, with the trip exactly as it was
```

##### B4

```text
The town list cannot be made during a rebuild
```

Refusal

```text
The rebuild fails at the merge step with the code towns, the previous map keeps serving with its own town list, and the Road map screen reads that the rebuild did not finish because the town list could not be made
```

### Observations

```text
The towns offered at a cut, in the order they are shown, each with its name and how far it lies from the last stop of the stint
```

list of TownBody over HTTP

```text
Which region a town came from, whether the map holds further towns past the three offered, and which file or map the planner read them from
```

```text
The refusal a cut is answered with: its code and the sentence Marco reads
```

ErrorEnvelope

```text
Why no town list exists: a map built before this update and a map change still running read the same
```

```text
What left the house while Marco was offered towns: the requests the recording loopback server saw
```

list of requests

```text
Reads of the map files on the Pi, which leave the house not at all
```

```text
The words under the town switch on the Road map screen and what the switch does to a cut
```

the rendered Road map screen

```text
Where the towns come from, which the words say but the behaviour of the switch does not show
```

### Equality

the towns offered at a point

```text
Two town lists are equal when every point is answered the same towns within the radius. The order of the lines of the file, a line repeated, the tags a feature carries and the file name are not observable.
```

### Constructors

TownIndex\.read

read\(lines\: Iterable\[str\]\, radius\_km\: float\) \-\> TownIndex

TilesetNearbyTowns

TilesetNearbyTowns\(directory\: Path \| None\, serving\: Callable\[\[\]\, str \| None\]\, radius\_km\: float\)

NearbyTownsNotReadyError

NearbyTownsNotReadyError\(\) \-\> NearbyTownsUnavailableError

TownsNotReadyError

TownsNotReadyError\(\) \-\> TownsRefusedError with reason towns\_not\_ready and http\_status 503

### Laws

#### L1

```text
The towns answered for a point are exactly the towns of the loaded map whose great-circle distance to that point is at most the radius.
```

Invariant

Adapter

src\/overland\_planner\/adapters\/roadmap\/town\_index\.py

##### Treatment

Broad

###### Generator

```text
Latitudes from 35 to 52 and longitudes from minus 10 to 19, the box the loaded regions sit in, for the asked point and for every town of the list; names from one to 60 printable characters; radius from 1 to 200 km
```

at most 200 towns in a list\, at least one

the native seed of the suite\, printed on a failure and replayable

###### Must include

```text
a town at the radius exactly
```

```text
a town one metre past the radius
```

```text
a town at the same point as the stop
```

```text
a list with no town at all
```

one list\, no nesting

```text
the native shrinking of the suite, towards the shortest list and the smallest coordinates
```

```text
The straight-line distance worked out from the generated coordinates themselves, never from the index, decides which towns the answer must hold
```

```text
A town one metre past the radius is answered, or a town one metre inside it is left out
```

##### Evidence

tests\/property\/test\_town\_index\.py

#### L2

```text
A town the map update writes reads back in the planner with the same name and the same point to six decimal places.
```

RoundTrip

Adapter

src\/overland\_planner\/adapters\/roadmap\/town\_index\.py

##### Treatment

Broad

###### Generator

```text
Names of one to 60 printable characters, including letters with accents and a name with a comma; points over the box of the loaded regions
```

at most 200 towns

the native seed of the suite\, printed on a failure

###### Must include

```text
a name with a letter past ASCII
```

```text
a point with a negative longitude
```

one list\, no nesting

```text
the native shrinking of the suite
```

```text
The name and point the test generated, compared with the name and point the index answers after the line has been written and read
```

```text
A name that comes back changed or cut, or a point that moves by more than one metre
```

##### Evidence

tests\/property\/test\_town\_index\.py

docs\/feature\/local\-towns\/evidence\/pi\-osmium\-probe\.md

#### L3

```text
Each state of the town list has one outcome at a cut: no map matched and no town list are the towns are not ready; a file past the size bound, a file that cannot be read and a file whose lines none read as a settlement are the towns cannot be looked up now; a readable file is the towns within the radius, none of them among those answers.
```

Invariant

Adapter

src\/overland\_planner\/adapters\/roadmap\/tileset\_nearby\_towns\.py

##### Treatment

Finite

###### Cases

```text
no tileset matched the engine
```

```text
the serving tileset holds no town list
```

```text
the town list is larger than the bound
```

```text
the town list cannot be read at all
```

```text
the town list holds lines and none of them reads as a settlement
```

```text
the town list is readable and no town lies within the radius
```

```text
the town list is readable and towns lie within the radius
```

```text
Seven named states of one file, a closed set, so examples read better than generated cases
```

##### Evidence

tests\/unit\/adapters\/roadmap\/test\_tileset\_nearby\_towns\.py

#### L4

```text
A cut the planner cannot answer leaves the trip exactly as it was: the same places, the same stops, the same stints, the same revision and no new plan run.
```

Invariant

Application

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

##### Treatment

Finite

###### Cases

```text
the towns are not ready
```

```text
the towns cannot be looked up now
```

```text
the town lookup is switched off
```

```text
Three named refusals of one read-only operation, already the law of the closest town offer, kept unchanged
```

##### Evidence

None.

#### L5

```text
A tileset directory holds the town list of its own map only: the promote writes it inside the new directory under SHA256SUMS, the prune deletes it with its map, and a rollback to the previous map answers with the town list of that map.
```

Invariant

Infrastructure

deploy\/scripts\/tiles\-refresh\.sh

##### Treatment

Finite

###### Cases

```text
a rebuild that ended well leaves the town list in the new tileset and under its SHA256SUMS
```

```text
a rebuild that failed before the switch leaves no town list in any tileset
```

```text
the prune deletes the town list with the tileset it belongs to
```

```text
The states of one directory under the existing offline rebuild harness, a closed set
```

##### Evidence

None.

### Refuted

```text
The planner can read the towns out of the map files themselves at the moment of a cut, so no town list has to be stored at all.
```

```text
The carrier is wrong: the map files are one merged file of about ten GB that the rebuild deletes after the build, and the kept region downloads are in a format the planner cannot read without the map tool, which lives only in the rebuild container.
```

```text
After a rebuild that ended well only the tileset and the kept downloads remain; a cut asked at that moment has nothing to read, and reading ten GB per cut would never answer in the time a dialog has.
```

```text
Every settlement of the loaded map is offered.
```

```text
The law is narrower than it reads: only settlements the map holds as a node are written to the town list, because the tool of the map update writes points.
```

```text
A village mapped only as an area, with no place node, lies 5 km from the stop and is not offered.
```

### Claims

#### C1

```text
A settlement whose name is not printable, is empty or is longer than 60 characters cannot reach a trip, a plan or the log.
```

```text
A name from a map file is data the owner did not write; an unprintable or endless name would land in his itinerary, his GPX file and his exports.
```

src\/overland\_planner\/adapters\/roadmap\/town\_index\.py

```text
One line of the town list of the map that serves
```

TownIndex\.read

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

```text
The towns offered at a cut hold no such name
```

```text
A caller that builds a TownHit itself; the pick route, which takes the name from the client and is checked by the request model of the HTTP adapter as before
```

#### C2

```text
No point of the trip and no name of the trip can leave the house for a town lookup, because the planner holds no address, no client and no setting for a town service any more.
```

```text
The stop Marco cut at says where he sleeps; the old lookup sent that point to a public service.
```

src\/overland\_planner\/adapters\/roadmap\/tileset\_nearby\_towns\.py

```text
The point of the last stop of the stint that ends at the cut
```

TilesetNearbyTowns

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

```text
The recording loopback server of the acceptance universe saw no request at all while towns were offered
```

```text
None for towns; the place search and the region list keep their own addresses and their own switches, which this change does not touch
```

### States

Admitted

```text
A map that serves with a town list, read once and kept while that map serves
```

crafter

Admitted

```text
A map that serves with no town list: every cut is answered that the towns are not ready
```

crafter

Admitted

```text
A town list a line of which cannot be read: that line is dropped and the rest is answered
```

crafter

Excluded

```text
A town answered from a map that does not serve, because the town list travels inside the tileset directory and the switch is one atomic move
```

architect

Excluded

```text
A town invented when the file cannot be read: an unreadable list is a refusal, never an empty answer
```

architect

Excluded

```text
A request leaving the house for a town: no address, no client and no setting for a town service is left
```

architect

Admitted

```text
Measured on the Pi on 23 December 2026, in the pinned merge container with osmium-tool 1.15.0 and the tags kept to the name and the kind: France gives 38521 towns in 5.3 MB with a longest line of 171 bytes, Italy 15897 towns with a longest line of 192 bytes, and the export of Switzerland takes six seconds. So the list of a region is megabytes, not hundreds of them, and every line is far inside the line bound.
```

crafter

### Models

None.

### Closure

```text
The towns offered at a cut come from the map loaded on the Pi
```

Safety

Pass

DesignedNotBuilt

```text
Every outcome of the town list is named and closed: not ready, cannot be looked up now, and the towns within the radius. An unreadable file and an unreadable line cannot become an invented town, and no outside address is left to ask.
```

##### Evidence

None.

```text
The towns offered at a cut come from the map loaded on the Pi
```

Inhabitation

Pass

DesignedNotBuilt

```text
A town list written by the map update, read by TownIndex.read, answered by TilesetNearbyTowns through the switch wrapper and offered by ClosestTownService, builds a real offer from admitted input with no cycle.
```

##### Evidence

None.

```text
The towns offered at a cut come from the map loaded on the Pi
```

PublicReachability

Pass

DesignedNotBuilt

```text
The path ends at the existing public port GET /api/plan-runs/{plan_run_id}/cuts/{cut_at}/towns, which the stint dialog already calls; no new port and no new route is needed.
```

##### Evidence

None.

```text
The towns offered at a cut come from the map loaded on the Pi
```

Liveness

Pass

DesignedNotBuilt

```text
Not applicable: a lookup is a bounded read of one file in the planner process, with no waiting on another party, no retry and no queue. Nothing in the change waits for progress.
```

##### Evidence

None.

```text
The map update writes the town list of the map it builds
```

Safety

Pass

DesignedNotBuilt

```text
The town list is written into the build folder and moved into the new tileset by the same promote that moves road-map.json, under SHA256SUMS; a failure before the switch leaves the previous map serving and no town list anywhere.
```

##### Evidence

None.

```text
The map update writes the town list of the map it builds
```

Liveness

Pass

DesignedNotBuilt

```text
Not applicable: the rebuild is one sequential script with the stop of the owner looked for between steps, as before; this change adds no waiting.
```

##### Evidence

None.

```text
The map update writes the town list of the map it builds
```

Inhabitation

Pass

DesignedNotBuilt

```text
The merged extracts of the regions the owner chose are the input the place nodes are kept from, so a real town list is built from the files the rebuild already downloads and keeps.
```

##### Evidence

None.

```text
The map update writes the town list of the map it builds
```

PublicReachability

Pass

DesignedNotBuilt

```text
The rebuild is started from the Road map screen through the existing change workflow, and its result reaches the owner as the rebuilt or not applied message of that screen.
```

##### Evidence

None.

### Risks

#### Y1

Stressor

```text
Negated assumption: every settlement of the map is held as a node. A settlement mapped only as an area carries no node.
```

```text
Every settlement held as a node is offered, which is the great majority
```

```text
A settlement that exists only as an area is never offered, as the scope out of towns past the loaded regions is accepted
```

```text
An area read as a point at a wrong place, or a town offered with no name
```

```text
A town Marco knows is near is not offered; he can enter the place himself, as he always could
```

owner

#### Y2

Stressor

```text
Negated assumption: the tool of the map update accepts the flags the script passes in the pinned container. Measured once on the Pi with osmium-tool 1.15.0, so the remaining case is a later image of that container changing the form the tool accepts.
```

```text
The previous map keeps serving and keeps its own town list; nothing is half applied
```

```text
The rebuild fails at the merge step and the owner reads one plain sentence with the code towns
```

```text
A new map that serves with no town list or with a silently empty one
```

```text
A later version of the container image could refuse the form; the rebuild then fails loudly instead of serving a map without towns
```

crafter

#### Y3

Stressor

```text
Negated assumption: the planner has memory to spare for the towns of one map. The list is far larger than measured.
```

```text
A list past the size bound is a refusal, so the planner never reads a file it cannot hold
```

```text
Cuts answer that the towns cannot be looked up now while the file is past the bound
```

```text
A planner that stops serving because it read a town list
```

```text
The measured list of the largest region is 5.3 MB, so the bound of 128 MB has wide headroom; a map of very many regions is the only case left
```

architect

#### Y4

Stressor

```text
Negated assumption: the engine answers which map it serves. During a rebuild the engine is stopped.
```

```text
The last matched map is kept, and that map is the one still serving, so its towns are the right towns
```

```text
While no map was ever matched, a cut answers that the towns are not ready
```

```text
Towns of a map that is not serving
```

```text
None beyond what the road map screen already carries for a stopped engine
```

architect

#### Y5

SinglePointOfFailure

```text
The town list of the map that serves is the only source of towns; the owner removed every outside fallback.
```

```text
The offer works whenever the planner runs and the map has a town list
```

```text
No town at all while the map has no town list, said in plain words
```

```text
A silent empty offer that reads like no town is near
```

```text
A first map update is needed before the offer works on the Pi; the owner accepted that with the removal of the outside service
```

owner

#### Y6

Bypass

```text
An outside writer: a town list hand edited, truncated or replaced in the volume, or a file left by a tool other than the rebuild.
```

```text
A line that does not read is dropped and a file no line of which reads is a refusal
```

```text
Fewer towns than the map really holds, with no warning
```

```text
A name or a point from such a file reaching a trip without the name rule
```

```text
Nobody but the rebuild is meant to write the volume; the integrity file of the tileset is the record that would show it
```

owner

#### Y7

Stressor

```text
Second set, walked over the finished design: the Pi loses power between the promote and the switch of the pointers.
```

```text
The previous map and its town list keep serving, because the pointer was never written
```

```text
A new tileset directory with a town list nobody serves stays for inspection, and the next prune or rebuild clears it
```

```text
A town list of the unfinished map answered while the previous map serves
```

```text
Disk held by a tileset nobody serves until the next rebuild, which the existing rebuild already carries
```

crafter

#### Y8

Stressor

```text
Second set: a rollback to the previous tileset after the new map has served.
```

```text
Each tileset carries its own town list, so the rollback answers with the towns of the map it brings back
```

```text
Towns of the older map, which are the towns of the map that then serves
```

```text
Towns of the map that was rolled back
```

```text
None; the rollback script needs no change, because the town list sits inside the directory it switches to
```

crafter

#### Y9

Stressor

```text
Second set: two rebuilds on the same day, the second while the planner holds the towns of the first in memory.
```

```text
The towns kept in memory belong to a named tileset and its file marks; another name or another file makes the planner read again
```

```text
One read of the new list at the first cut after the switch
```

```text
Towns of the first rebuild answered once the second map serves
```

```text
None
```

crafter

#### Y10

Stressor

```text
Second set: the owner switches the town lookup off and on again while the planner runs.
```

```text
The switch is read on every call, as before, so off means no cut asks and on reads the map again at the next cut
```

```text
Nothing
```

```text
A lookup that keeps answering after the owner switched it off
```

```text
None; the switch wrapper is unchanged
```

crafter

### Architectural tests

#### T1

```text
The new towns adapter keeps the general laws of this repository: bootstrap over adapters over application over domain, the application reaches the platform settings only through its facade, and no framework or client reaches the domain. These existing contracts govern every module, the new one included, so no row is added to them.
```

pyproject\.toml

```text
uv run lint-imports
```

### Contract tests

None.

## Slices

### S1

#### Targets

src\/overland\_planner\/adapters\/roadmap\/town\_index\.py

Create

```text
The towns of one map and which of them lie within the radius of a point, read from the lines of the town list with the name rule applied
```

src\/overland\_planner\/adapters\/roadmap\/tileset\_nearby\_towns\.py

Create

```text
The NearbyTowns adapter on the road-map volume: the map that serves, its town list read once per map, every failure translated into a port outcome, and a probe that reads no towns
```

src\/overland\_planner\/application\/planning\/town\_refusals\.py

Create

```text
The refusal family of a cut, moved out of the town service unchanged before the behaviour changes, and gaining the not ready refusal
```

src\/overland\_planner\/application\/ports\/nearby\_towns\.py

Extend

```text
One more named outcome, the towns are not ready, and a contract that no longer speaks of a service outside the house
```

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Extend

```text
The refusals move out, and the new outcome is translated into the refusal a cut answers with
```

src\/overland\_planner\/bootstrap\/app\_factory\.py

Extend

```text
One RoadMapService owner, the new towns adapter wired behind the switch wrapper, the old adapter unwired
```

src\/overland\_planner\/bootstrap\/settings\.py

Extend

```text
The address of the town service leaves the settings and the list the diagnostics page shows
```

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Extend

```text
The towns route answers one more code and no longer promises a service that can be busy
```

src\/overland\_planner\/adapters\/http\/errors\.py

Extend

```text
The list of codes the planner answers with holds the new one
```

\.env\.example

Extend

```text
The address of the town service and its usage policy note go; the switch and the radius stay
```

web\/src\/lib\/StintsDialog\.svelte

Extend

```text
The sentence for no town near names the road map of the owner
```

deploy\/compose\.yaml

Extend

```text
The NEARBY_TOWNS_URL line of the planner service goes, so no address of a town service is passed to the planner any more; NEARBY_TOWNS stays, because it is still the switch default of a fresh install, and NEARBY_TOWNS_RADIUS_KM stays, because the radius is unchanged
```

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-local\-towns\-from\-the\-map\.feature

#### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_local_towns_from_the_map.py
uv run pytest -q tests/unit/adapters/roadmap tests/unit/application/planning tests/property/test_town_index.py tests/property/test_town_suggestions.py
uv run lint-imports
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/closest\_town\_steps\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/road\_map\_fakes\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-suggest\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_join\_back\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_replan\.py

tests\/e2e\/closest\-town\.spec\.ts

\.github\/scripts\/build\-road\-map\-fixture\.py

tests\/property\/test\_town\_index\.py

tests\/unit\/adapters\/roadmap\/test\_town\_index\.py

tests\/unit\/adapters\/roadmap\/test\_tileset\_nearby\_towns\.py

web\/src\/lib\/StintsDialog\.test\.ts

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

None.

None.

#### Public oracle

```text
Marco has planned the route of his trip and cut a stint after a stop in a region his road map holds. The planner can reach nothing outside the house. He asks for the towns at that cut: GET /api/plan-runs/{plan_run_id}/cuts/{cut_at}/towns of the planner API, the call the stint dialog makes when he answers yes.
```

```text
The planner answers the three nearest towns of the map loaded on it, each with its name and how far it lies from the last stop of that stint, nearest first; the recording loopback server of the universe saw no request at all; and a cut whose stop lies outside every loaded region is answered an empty list, which the dialog reads as no town of your road map being near this stop. His places, stops, stints, revision and plan runs are exactly as they were.
```

```text
A request reaching the recording server; a town answered that the loaded map does not hold, or a town of the map within the radius left out; more than three towns, or an order that is not nearest first; an empty list answered for a stop that has towns near it; or any change to his trip.
```

##### Promises

P1

P3

P6

#### Prefactoring

```text
L2: move the refusal family of a cut, TownsRefusedError with CutNotOfferedError, TownsUnavailableError, TownsSwitchedOffError, CutNotPickedError and RoadUnavailableError, out of closest_town_service.py into town_refusals.py as one file for that one sum type, and point every reader at it. The file the slice changes holds eight top level types; the variants of the refusal stay together, the service stays alone. PlannerTownNotFoundError is not a refusal of that family and stays with the service.
```

```text
Every sentence, code and status a cut is answered with, and the trip after each refusal
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

##### Verification

```text
uv run pytest -q tests/unit/application/planning/test_closest_town_service.py tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_suggest.py
uv run lint-imports
```

#### Records

##### Decisions

```text
Where each observation of this slice lives, so that every law has an executable projection the acceptance designer writes: L1 and L2 are properties of the index in tests/property/test_town_index.py; the kinds of settlement kept and dropped and the name rule are examples in tests/unit/adapters/roadmap/test_town_index.py; the seven states of the town list, the size bound and the degraded outcome the diagnostics page reads are examples in tests/unit/adapters/roadmap/test_tileset_nearby_towns.py; the offer, the no town answer and what left the house are the acceptance oracle. The crafter writes no test.
```

##### Constraints

None.

##### Reuse

NearbyTowns

src\/overland\_planner\/application\/ports\/nearby\_towns\.py\:42

Extend

```text
The port is what the closest town offer already depends on and what was built to make the source replaceable; it gains one named outcome, the towns are not ready, and keeps everything else.
```

SwitchableNearbyTowns

src\/overland\_planner\/adapters\/geocoding\/switchable\_nearby\_towns\.py\:21

Reuse

```text
It wraps any NearbyTowns and reads the switch on every call; it knows nothing of the source, so it keeps the switch behaviour of the Road map screen unchanged.
```

TilesetDirReader

src\/overland\_planner\/adapters\/roadmap\/tileset\_dir\_reader\.py\:67

Reuse

```text
It owns the listing of the road-map volume and the marks a directory is read again by; the new adapter follows its pattern of a cache per directory and reads its own file, so neither reader holds the other knowledge.
```

served

src\/overland\_planner\/application\/roadmap\/service\.py\:358

Reuse

```text
It is the one owner of which tileset the engine serves, matching the engine answer, the listing of the volume and the hint of the rebuild; the towns adapter asks it instead of matching again.
```

TownSuggestions\.nearest

src\/overland\_planner\/domain\/planning\/town\_suggestion\.py\:55

Reuse

```text
It already owns the order and the cap of three over any settlement with a name and a point, so the new source needs no ordering of its own.
```

great\_circle\_distance\_m

src\/overland\_planner\/domain\/catalog\/coordinate\.py\:38

Reuse

```text
The straight-line distance is already the domain rule the offer uses; the new index measures the radius with the same method, so one owner decides how far a town is.
```

TownLookupService

src\/overland\_planner\/application\/platform\/town\_lookup\_service\.py\:13

Reuse

```text
The stored switch and its fresh install default are untouched by a change of source.
```

##### Impact

deleted adapter

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py

Migrated

```text
Deleted with the public service; its name rule moves to the new reader and its unit tests go with it
```

deleted contract test

tests\/contract\/nearby\_towns\/test\_recorded\_town\_answers\.py

Migrated

```text
The recorded answers of the public service have no producer any more; the town list file contract test takes its place
```

acceptance oracle of the closest town offer

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-suggest\.feature

Migrated

```text
Its towns come from a faked service at the network edge; the source becomes the town list of the fixture map, and the scenarios for a busy or silent service are replaced by the not ready and cannot be read outcomes
```

acceptance steps

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/closest\_town\_steps\.py

Changed

```text
The step that places towns near a stop writes them into the town list of the fixture map instead of answering a request
```

acceptance fakes

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/road\_map\_fakes\.py

Changed

```text
The towns service fake and its answer record go; build_volume gains the town list of a fixture map, and the recording server stays in the universe to show that nothing was asked
```

unit tests of the switch wrapper

tests\/unit\/adapters\/geocoding\/test\_switchable\_nearby\_towns\.py

UnchangedCompatible

```text
It wraps any NearbyTowns and tests the switch, not the source
```

contract snapshot

tests\/contract\/http\/openapi\.json

Changed

```text
The towns route documents one more code, so the snapshot is regenerated with make openapi-snapshot and committed with the change
```

web client

web\/src\/lib\/api\.ts

UnchangedCompatible

```text
A refusal already shows the sentence the planner sent, so the not ready words reach the dialog with no change
```

end to end spec

tests\/e2e\/closest\-town\.spec\.ts

Changed

```text
It sets up the offer through the faked service; it reads the town list of the fixture map instead
```

fixture road map builder

\.github\/scripts\/build\-road\-map\-fixture\.py

Changed

```text
The fixture map of the browser checks gains a town list, so a cut in those checks is offered towns
```

architecture record

docs\/product\/architecture\/ADR\-021\.md

UnchangedCompatible

```text
Its decision on how a picked town is held stands; only the sentence on where towns come from is replaced, by the new record of this feature, which names it
```

compose contract test

tests\/deploy\/test\_compose\_contract\.py

Changed

```text
It checks which settings the compose file passes to the planner, so the row for the address of the town service goes with it while the switch and the radius rows stay
```

acceptance oracle of the town pick

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

Changed

```text
It sets up the towns of a cut through the faked service; the towns come from the town list of the fixture map instead, and the acceptance designer owns that move
```

acceptance oracle of the join back

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_join\_back\.py

Changed

```text
Same setup of the towns of a cut, moved to the town list of the fixture map by the acceptance designer
```

acceptance oracle of the replan

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_replan\.py

Changed

```text
Same setup of the towns of a cut, moved to the town list of the fixture map by the acceptance designer
```

web component test

web\/src\/lib\/StintsDialog\.test\.ts

Changed

```text
It pins the sentence the dialog shows when no town is near, so the one string changes with the dialog; the acceptance designer owns it as a support of this slice
```

unit tests of the towns offer

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

Changed

```text
The refusals move to their own file and one more refusal joins them, so this file needs unit cases for the not ready and the switched off refusals and for the branches of the service that no case reaches; the acceptance designer owns it as a support of this slice, the crafter writes no test
```

##### Agreement

None.

##### Not applicable

contract_tests

```text
The one shared contract this feature touches, the town list file, has its producer in the rebuild script, which slice S2 builds; before S2 lands there is no real producer output to feed the real consumer, and a hand written file would be no contract check. S1 reads the file and is checked at its own adapter and through the public port.
```

##### Boundaries

None.

##### Observations

None.

##### Equality

None.

##### Constructors

None.

##### Laws

None.

##### Refuted

None.

##### Claims

None.

##### States

None.

##### Models

None.

##### Closure

None.

##### Risks

None.

##### Architectural tests

None.

##### Contract tests

None.

### S2

#### Targets

deploy\/scripts\/tiles\-refresh\.sh

Extend

```text
After the merge, in the same container run, keep the place nodes of the merged file and write the town list into the build folder; move it into the new tileset in the promote under SHA256SUMS; fail the merge step with the code towns when it cannot be made
```

src\/overland\_planner\/application\/roadmap\/messages\.py

Extend

```text
One more rebuild failure code, towns, with the words the owner reads and what to do
```

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-local\-towns\-map\-change\.feature

#### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_local_towns_map_change.py
uv run pytest -q tests/deploy/test_tiles_refresh_regions.py tests/unit/application/roadmap/test_messages.py
uv run pytest -q tests/contract/nearby_towns/test_town_list_file.py
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_map\_change\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/road\_map\_workflow\_steps\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/road\_map\_fakes\.py

tests\/contract\/nearby\_towns\/test\_town\_list\_file\.py

tests\/deploy\/test\_tiles\_refresh\_regions\.py

tests\/unit\/application\/roadmap\/test\_messages\.py

tests\/deploy\/shims\/\_shim\.py

None.

None.

#### Public oracle

```text
Marco adds a region on the Road map screen and the rebuild runs to its end, so the new map serves. He then plans a route inside the region he added, cuts a stint there and asks for the towns at that cut, through the same towns call of the planner API. The second stimulus is the same call while the map that serves has no town list at all.
```

```text
After the new map serves, the cut is offered the towns of the region he added, and a cut in a region he removed is offered none of its towns any more. While the map that serves has no town list, the cut is answered that the town list is not ready yet and that it is made with the next road map update, and his stints stay exactly as he cut them.
```

```text
A town of a region he removed still offered after the new map serves; no town offered in the region he added; the not ready answer given while the serving map holds a town list, or the cannot be looked up now answer given while it holds none; or a cut that changes his stints.
```

##### Promises

P2

P4

#### Prefactoring

None.

#### Records

##### Decisions

```text
The town list is written only by a rebuild that carries the list of regions, which is every rebuild the owner starts from the Road map screen, the only way he changes maps. This is not a new exception: the record of the regions and the outlines already travel with that same list, so the town list follows the rule its neighbours in the tileset already follow, and no second gate is invented. A map built by the old fixed set of regions, by hand on the Pi, carries no record either and the planner already reports it as an unknown map; it carries no town list, so a cut on it reads that the town list is not ready yet and that it is made with the next road map update, which is exactly what the owner should do.
```

```text
The export form, measured in the pinned container with osmium-tool 1.15.0 and retained at docs/feature/local-towns/evidence/pi-osmium-probe.md: osmium export writes the town list with the sequence format and the record separator switched off by the key and value form the tool accepts, the comma form being refused, and with a configuration that keeps only the name and the kind of a settlement. The tag filter is not a nicety: without it one line of France is 4493 bytes and breaks the line bound of the town list, while with it the longest line of France is 171 bytes. The offline harness cannot refuse a wrong form, because its stand-in container accepts any argument, so this retained probe is the evidence for the form and the first rebuild on the Pi is where a wrong one fails loudly.
```

##### Constraints

None.

##### Reuse

promote

deploy\/scripts\/tiles\-refresh\.sh\:639

Extend

```text
The promote already moves the record of the regions, the date of the map data and the outlines into the new tileset and hashes them; the town list is one more file of the same move, so the switch stays one atomic move.
```

osmium

deploy\/scripts\/tiles\-refresh\.sh\:561

Extend

```text
The container of the merge step already installs the tool that reads the map files and already holds the merged file, so keeping the place nodes needs no new container, no new step and no network.
```

failure\_message

src\/overland\_planner\/application\/roadmap\/messages\.py\:36

Extend

```text
The planner owns every sentence the owner reads for a rebuild code; the new code is one row of that one table.
```

##### Impact

rebuild script tests

tests\/deploy\/test\_tiles\_refresh\_regions\.py

Changed

```text
The offline rebuild harness gains the town list: it is written, it travels into the new tileset under the integrity file, it is absent after a failed run, and a rebuild that cannot make it fails with the code towns
```

rebuild result messages test

tests\/unit\/application\/roadmap\/test\_messages\.py

Changed

```text
One more code to read back as the sentence the owner sees
```

rollback script

deploy\/scripts\/tiles\-rollback\.sh

UnchangedCompatible

```text
It switches the pointer to a tileset directory, and the town list travels inside that directory, so the rollback brings the towns of the map it brings back with no change
```

first tileset seed

deploy\/scripts\/tiles\-seed\.sh

UnchangedCompatible

```text
A seeded map has no town list, which is the not ready state the owner reads until the first rebuild
```

rebuild shims of the offline harness

tests\/deploy\/shims\/\_shim\.py

Changed

```text
The stand-in for the merge container must leave a town list behind, so that the offline harness can observe the file travelling into the new tileset; the acceptance designer owns it as a support of this slice
```

##### Agreement

None.

##### Not applicable

prefactoring

```text
Per touched file: deploy/scripts/tiles-refresh.sh is a shell script, not a file of types, and holds the rebuild as a sequence of steps, so no move of types applies to it; src/overland_planner/application/roadmap/messages.py holds one table of codes and the two functions that read it, one concept in one file, so nothing moves.
```

##### Boundaries

None.

##### Observations

None.

##### Equality

None.

##### Constructors

None.

##### Laws

None.

##### Refuted

None.

##### Claims

None.

##### States

None.

##### Models

None.

##### Closure

None.

##### Risks

None.

##### Architectural tests

None.

##### Contract tests

###### T3

```text
A town list the map update writes reads back in the planner as the towns it named: the two parties are the rebuild script on the Pi and the planner, and a list written by an older rebuild is read by a newer planner, so the file outlives the version that wrote it. The producer side is the rebuild, which this slice builds, so the check belongs here and not before.
```

towns\.geojsonseq of a tileset\, one GeoJSON feature per line

deploy\/scripts\/tiles\-refresh\.sh

src\/overland\_planner\/adapters\/roadmap\/town\_index\.py

```text
The towns the planner answers near a point of the recorded map, read through the port, with their names and points
```

tests\/contract\/nearby\_towns\/test\_town\_list\_file\.py

```text
uv run pytest -q tests/contract/nearby_towns/test_town_list_file.py
```

### S3

#### Targets

web\/src\/lib\/RoadMapPage\.svelte

Extend

```text
The words under the town switch say that the towns come from the map on this planner and that nothing is asked outside the house; the switch, its name and its behaviour stay
```

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-switch\.feature

#### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_switch.py
npm --prefix web run check
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_switch\.py

None.

None.

#### Public oracle

```text
Marco opens the Road map screen, reads the box about the towns the planner may look up, and switches the town lookup off; he then cuts a stint and reads what the dialog offers.
```

```text
The box says that the towns come from the map loaded on this planner and names no service outside the house; with the lookup off, no cut asks about towns at all, no question and no message, and his trip is exactly as it was.
```

```text
The box still speaks of a public service or of asking outside the house; or a cut asks about towns while the lookup is off.
```

##### Promises

P5

#### Prefactoring

None.

#### Records

##### Decisions

```text
This slice changes words on one screen only. The behaviour of the switch is unchanged and is already proven by the switch scenarios of the closest town offer, which stay green; the new words are verified by review alone, because the owner asked for no user view check on this Request, and no test pins them. So this slice has no red of its own.
```

##### Constraints

None.

##### Reuse

None.

##### Impact

acceptance oracle of the switch

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-switch\.feature

Changed

```text
Its scenarios keep the behaviour of the switch and lose the step that nothing was asked of a service outside the house; the acceptance designer owns that move with its test module
```

##### Agreement

None.

##### Not applicable

contract_tests

```text
The slice changes words on one screen and the switch it already carries; no shared contract and no persisted data is touched, and the page and the planner ship in the same image.
```

architectural_tests

```text
The slice changes the text of one Svelte component; it reaches no boundary, no dependency direction and no owner of a fact, and the general laws already govern everything it touches.
```

prefactoring

```text
The only file the slice touches, web/src/lib/RoadMapPage.svelte, is one component in one file, so there is nothing to move; the paragraph it changes is inside that component.
```

reuse

```text
The slice adds no code target: it changes the text of the box the Road map screen already has, which the page itself owns.
```

agreement

```text
No shared contract is touched: the words live in the page that shows them, and no producer or consumer reads them.
```

##### Boundaries

None.

##### Observations

None.

##### Equality

None.

##### Constructors

None.

##### Laws

None.

##### Refuted

None.

##### Claims

None.

##### States

None.

##### Models

None.

##### Closure

None.

##### Risks

None.

##### Architectural tests

None.

##### Contract tests

None.

## ADRs

- 022 Towns from the map files on the Pi — Accepted
