# Acceptance brief: local\-towns

## Slices

### S1

##### Covers

P1

```text
Marco has planned his route and cut a stint after a stop in a region his road map holds, with no service of any kind outside the house to ask, and asks for the towns at that cut.
```

```text
The planner offers the towns his road map holds within 30 km of that stop, the nearest first, each with its name and how far it lies from it; a town the map holds farther away than that is not offered; the planner's own process opens not one connection while it answers, and no line the planner writes holds the point of that stop.
```

```text
Marco reads the real towns near his stop and can look for a hotel there, with no internet at all and with nothing about his trip leaving the house.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_marco\_is\_offered\_the\_towns\_his\_road\_map\_holds

```text
the planner reads the towns of a map once and keeps answering them after another map serves, which is observed at the adapter and not at this cut
```

###### Obligations


##### Covers

P6

```text
Marco plans his route, cuts a stint and asks for the towns at that cut, while every address the planner's own process tries to open a connection to is written down, answered or refused.
```

```text
Not one connection was opened, from the start of the planner to the offer Marco reads.
```

```text
Marco keeps no address for an outside town service, so a busy service can never stop the offer and no point of his trip can leave the house.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_marco\_is\_offered\_the\_towns\_his\_road\_map\_holds

```text
the OR-Tools child, a process of its own, reached outside the house: this step watches the process that reads the towns and answers the cut, and the child is handed the route alone and never a town
```

###### Obligations

None.

##### Covers

P3

```text
Marco asks for the towns at a cut whose last stop his road map holds no town within 30 km of, the towns of his map lying near another stop of the trip.
```

```text
The planner answers no town at all, nothing reaches outside the house, and his places, stops, stints, revision and plan runs are exactly as they were.
```

```text
Marco is told plainly that no town of his road map is near that stop, and his stints stay exactly as he cut them.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_no\_town\_of\_his\_road\_map\_lies\_near\_the\_stop

```text
a planner that answers an empty list at every cut, which the offer of the first scenario of the same oracle refuses
```

###### Obligations


##### Covers

P4

```text
Marco asks for the towns at a cut while his road map holds no town list yet, as every map built before this change does.
```

```text
The planner answers that the town list is not ready yet and that it is made with the next road map update, told apart by its own name from a lookup that went wrong; nothing reaches outside the house, and his trip is exactly as it was.
```

```text
Marco reads that his towns are still to be made and that a road map update makes them, instead of reading that something went wrong.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_his\_road\_map\_holds\_no\_town\_list\_yet

None.

###### Obligations



##### Covers

P3

```text
Marco asks for the towns at a cut while the town list of his road map cannot be opened at all.
```

```text
The planner answers that it cannot look towns up now, nothing reaches outside the house, and his trip is exactly as it was.
```

```text
Marco reads one plain sentence, is offered no town he could mistake for a real one, and his stints stay exactly as he cut them.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_the\_town\_list\_of\_his\_road\_map\_cannot\_be\_read

```text
a planner that answers that sentence for every state of the town list, which the not ready scenario of the same oracle refuses
```

###### Obligations



##### Covers

P3

```text
Marco asks for the towns at a cut while the town list of his road map holds lines, none of which reads as a town.
```

```text
The planner answers that it cannot look towns up now, nothing reaches outside the house, and his trip is exactly as it was.
```

```text
A town list that says nothing readable never becomes an invented town on his route; he reads the plain sentence instead.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_the\_town\_list\_holds\_nothing\_that\_reads\_as\_a\_town

```text
a planner that refuses any list holding a line it cannot read, which the dropped line scenario of the same oracle refuses
```

###### Obligations


##### Covers

P1

```text
Marco asks for the towns at a cut while the town list of his road map holds one real town beside a line that is no town, a line with no name and a name longer than a name may be.
```

```text
Only the real town is offered, with its name and how far it lies, and his trip is exactly as it was.
```

```text
A broken line of his road map never reaches his trip as a town, and the towns that read are still offered to him.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_a\_line\_that\_reads\_as\_no\_town\_is\_left\_out\_of\_the\_offer

```text
a planner that drops a line for the wrong reason, for example every line past the first, which the offer of two towns in the first scenario refuses
```

###### Obligations


##### Covers

P1

```text
The towns of a map, written line by line as the map update writes them, are read around a stop with a radius: lists of up to 200 towns over the box the loaded regions sit in, radii from 1 to 200 km, and the named cases of a town at the stop itself, a town at the radius exactly, a town one metre inside the radius, a town one metre past it and a list with no town at all.
```

```text
The towns answered are exactly the towns of that list whose straight-line distance to the stop, worked out in the test and never read from the index, is within the radius; the town standing exactly on the circle and the town one metre inside it are offered, the town one metre past it is not.
```

```text
The towns Marco reads at a cut are the real towns his map holds near that stop: none nearer left out, none farther invented, and the town at the very edge of the circle still offered.
```

##### Disposition

Tested

tests\/property\/test\_town\_index\.py

test\_the\_towns\_answered\_are\_the\_towns\_of\_the\_map\_within\_the\_radius

```text
the generated cases leave out a town within one metre of the radius, because which side of that hairline a float lands on is not the law; the radius itself is pinned on its own, with the radius taken from the town's own distance so that the equality is exact
```

###### Obligations






##### Covers

P1

```text
A town the map update writes into the town list, with names of 1 to 60 printable characters including a letter past ASCII and a comma, and points over the box of the loaded regions, is read back by the planner.
```

```text
The town reads back with the same name and the same point to six decimal places, under a metre of what was written.
```

```text
The name Marco reads and the place his route is measured from are the name and the place his map update wrote, never cut or moved.
```

##### Disposition

Tested

tests\/property\/test\_town\_index\.py

test\_a\_town\_the\_map\_update\_writes\_reads\_back\_as\_the\_town\_it\_named

None.

###### Obligations




##### Covers

P1

```text
One line of a map's town list at a time: each of the three kinds of settlement, seven kinds that are no settlement to stay in, a name of 60 characters, a name of 61, a blank name, a name that is not text, a name holding a character that cannot be printed, a feature with no name, with no point, with an empty point, with a line instead of a point, a line that is no feature and an empty line.
```

```text
A city, a town and a village become a town Marco can be offered, the 60-character name among them; every other kind and every line that carries no readable name or point is dropped, and the real town beside it is still offered.
```

```text
A map file can never put an unreadable name, a nameless point or a farmstead on Marco's route, and one bad line never costs him the towns beside it.
```

##### Disposition

Tested

tests\/unit\/adapters\/roadmap\/test\_town\_index\.py

test\_a\_line\_that\_is\_no\_readable\_town\_never\_reaches\_a\_route

```text
a settlement the map holds as an area and not as a node is not offered at all, which is the deviation K3 names
```

###### Obligations


##### Covers

P1

P3

```text
Each state of the town list of the map that serves, asked at a cut: no map matched, no road-map volume at all, a map with no town list, a town list that cannot be opened, one past the 128 MB size bound, one holding a line past its 4096-byte bound, one whose lines none read as a settlement, one readable with no town within 30 km, one readable with a town within it, and the same planner after another map starts to serve.
```

```text
The first three answer that the towns are not ready; the four unreadable states answer that the towns cannot be looked up now and never that they are not ready; a readable list answers the towns within the radius, no town at all being one of those answers; after another map serves, the towns of that map answer.
```

```text
Marco is told a map update will make his town list when that is true, reads that the towns cannot be looked up now when his map file is broken, reads no town near this stop when his map holds none near it, and after a map update is offered the towns of the map he now has.
```

##### Disposition

Tested

tests\/unit\/adapters\/roadmap\/test\_tileset\_nearby\_towns\.py

test\_a\_town\_list\_that\_cannot\_be\_read\_answers\_that\_the\_towns\_cannot\_be\_looked\_up

```text
the size bound is observed with a file well past 128 MB counted either way, made as a sparse file, so the exact number of bytes is not retold here
```

###### Obligations









##### Covers

P1

```text
The diagnostics page reads the town lookup of a planner whose map holds a readable town list, a planner whose map holds no town list yet, and a planner whose town list cannot be opened or is past the size bound.
```

```text
The component reads working for the readable list and for the map with no town list yet, and degraded with a named reason for the two states the planner cannot read.
```

```text
The owner is shown that something is wrong with his road map only when his planner cannot read the file, not while his towns are simply still to be made by a map update.
```

##### Disposition

Tested

tests\/unit\/adapters\/roadmap\/test\_tileset\_nearby\_towns\.py

test\_the\_diagnostics\_page\_reads\_the\_component\_degraded\_only\_when\_the\_file\_is\_unreadable

```text
a town list whose lines all read as no settlement reads working on that page, because the probe reads no towns
```

###### Obligations



##### Covers

P3

```text
The web app shows a cut whose towns the planner answered with no town at all, and the words it shows are read in the dialog of the stints.
```

```text
The dialog reads 'No town of your road map is near this stop.', the sentence the product confirmed, and adds no stop.
```

```text
Marco reads, in the words the product promised, that his own road map holds no town near this stop.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

says in plain words that no town lies near the stop\, and adds no stop

```text
the same dialog reads the other refusal, that the towns cannot be looked up now, which the case beside it pins
```

###### Obligations


##### Covers

P3

```text
A cut is asked for its towns while the towns of the map cannot be given: the map holds no town list yet, the owner has switched the lookup off, or the town list cannot be read at all.
```

```text
Each cause is answered with its own sentence and its own code at 503, and the planner's log of the refusal names the run and that code and nothing of the stop or of a town.
```

```text
Marco reads which of the three it is: a map update will make his towns, he switched the lookup off himself, or his planner cannot read the list at all.
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

test\_each\_answer\_the\_towns\_of\_the\_map\_cannot\_give\_is\_its\_own\_words\_at\_the\_cut

None.

###### Obligations





##### Covers

P1

```text
A cut is offered the towns of the map, some of them dropped because no road comes near them.
```

```text
One line of the planner's own log names the trip, the run, the cut and how many towns were offered, and holds no town name and no point; nothing is logged as a refusal.
```

```text
What the planner writes about Marco's offer can be followed without any place of his trip reaching the log.
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

test\_an\_offer\_is\_logged\_with\_the\_cut\_and\_how\_many\_towns\_it\_held

None.

###### Obligations


##### Covers

P1

```text
Marco takes a town for the night at a cut, then gives it up again.
```

```text
Each of the two is logged once, naming the trip, the run and the cut it changed, with no town name anywhere in the log.
```

```text
Taking a night and giving it up are both readable afterwards, at the cut they happened at.
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

test\_a\_pick\_and\_a\_delete\_are\_each\_logged\_once\_with\_the\_cut\_they\_changed

None.

###### Obligations

None.

### S2

##### Covers

P2

```text
Marco's planner serves the map he had, which holds one town near the stop he cut after; the rebuild of his change has made the new map, holding a town of the region he added and none of the region he removed; the new map begins to serve, and he asks for the towns at that cut.
```

```text
He is offered the town of the region he added, with how far it lies, and the town of the region he removed is not offered any more.
```

```text
The towns Marco is offered are the towns of the regions he has now: what he added brings its towns, what he removed takes its towns away.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_map\_change\.py

test\_the\_towns\_of\_the\_region\_he\_added\_are\_offered\_once\_the\_new\_map\_serves

```text
the switch itself is the planner beginning to serve the new map, as the rebuild leaves it; that the rebuild writes that map is the deploy check
```

###### Obligations


##### Covers

P2

```text
The rebuild of his change has already made the new map in the volume, but it does not serve yet, and Marco asks for the towns at the cut after his stop.
```

```text
He is offered the town of the map that serves, and no town of the map that is still being built.
```

```text
While a map update runs, Marco keeps the towns of the map he has, and never reads the towns of a map his planner does not serve yet.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_map\_change\.py

test\_the\_map\_he\_has\_keeps\_answering\_while\_the\_update\_runs

None.

###### Obligations


##### Covers

P4

```text
His planner serves a map made before the towns came from the road map, the rebuild of his change has made the new map with the towns of his regions, and that map begins to serve; he asks for the towns at the cut after his stop.
```

```text
The cut is offered the towns of the new map, where the map before it had none to give.
```

```text
A map update is what gives Marco his towns: once it has run, the same cut that had none offers them.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_map\_change\.py

test\_the\_towns\_of\_his\_regions\_arrive\_with\_the\_next\_map\_update

```text
the plain words of a map with no town list are pinned where they are answered, in the oracle of the first slice
```

###### Obligations


##### Covers

P2

```text
A map update runs to its end on the Pi, with the regions the owner asked for.
```

```text
The new map's folder holds the towns of that map, one settlement per line, and its integrity file covers them with the right checksum; no build folder keeps a copy.
```

```text
The towns of the map Marco's planner serves arrive with that map and are protected against damage like every other file of it.
```

##### Disposition

Tested

tests\/deploy\/test\_tiles\_refresh\_regions\.py

test\_the\_towns\_of\_the\_new\_map\_travel\_into\_it\_under\_the\_integrity\_check

```text
the settlements themselves come from the stand-in of the merge container, because the tool that keeps them lives in that container and not on this host
```

###### Obligations


##### Covers

P2

```text
A map update merges the regions and makes the towns of the new map, and then stops before that map starts serving, because the road rules of it could not be applied.
```

```text
No map of the planner holds a town list, not even the folder the new map was being made in: nothing of the unfinished update reached a map.
```

```text
A map update that did not finish never changes the towns Marco is offered, even when it had already made them.
```

##### Disposition

Tested

tests\/deploy\/test\_tiles\_refresh\_regions\.py

test\_a\_rebuild\_that\_failed\_leaves\_the\_towns\_of\_no\_map\_behind

```text
the stage it stops at is read back from the failure the owner is shown, so the case cannot quietly stop before the towns were made
```

###### Obligations


##### Covers

P2

```text
Two older maps on the planner hold their own town lists, and a map update runs to its end, after which the planner keeps only the new map and the one before it.
```

```text
Every town list left belongs to a map that is still there, and the new map has its own.
```

```text
The towns of a map leave with that map, so Marco is never offered the towns of a map his planner no longer has.
```

##### Disposition

Tested

tests\/deploy\/test\_tiles\_refresh\_regions\.py

test\_the\_towns\_of\_a\_map\_go\_when\_that\_map\_goes

None.

###### Obligations


##### Covers

P4

```text
A map update merges the regions but cannot make the towns of the new map, and the owner later reads what happened on the Road map screen.
```

```text
The update stops before anything is switched, the map that serves keeps serving, and the owner reads in plain words that the towns could not be made, told apart from a merge that failed and naming no file and no code.
```

```text
When his planner cannot make the towns of a new map, Marco keeps the map he has and reads why, instead of getting a map whose towns are missing.
```

##### Disposition

Tested

tests\/deploy\/test\_tiles\_refresh\_regions\.py

test\_a\_rebuild\_that\_cannot\_make\_the\_towns\_stops\_and\_names\_the\_towns

```text
the exact words of that sentence are the planner's own, within the law every rebuild sentence keeps; the words are read back in tests/unit/application/roadmap/test_messages.py
```

###### Obligations

None.

##### Covers

P2

```text
A map update writes the towns of the new map on the Pi, and the planner that serves that map is asked for the towns around one of them.
```

```text
The planner answers exactly the towns the update wrote, each with the name and the point of its line, and a map of the same planner without a town list is not read as that map's.
```

```text
The towns Marco reads are the towns his own map update wrote, at the places it put them.
```

##### Disposition

Tested

tests\/contract\/nearby\_towns\/test\_town\_list\_file\.py

test\_the\_towns\_the\_map\_update\_wrote\_are\_the\_towns\_the\_planner\_offers

```text
the place nodes come from the stand-in of the merge container; what the check proves is where the file lands and that the planner reads back the towns those lines name
```

###### Obligations


##### Covers

P2

```text
The map before an update holds its own towns, the update makes a new map with other towns, and the planner is then put back on the map from before.
```

```text
The towns answered are the towns of the map it is back on, and not the towns of the map that was rolled back.
```

```text
After a rollback Marco is offered the towns of the map he is back on, as if the update had never run.
```

##### Disposition

Tested

tests\/contract\/nearby\_towns\/test\_town\_list\_file\.py

test\_a\_map\_the\_planner\_goes\_back\_to\_answers\_with\_its\_own\_towns

```text
the rollback itself is the pointer going back to that map, which its own script owns; what is read here is which towns answer then
```

###### Obligations


### S3

##### Covers

P5

```text
Marco switches the planner's town lookup off on the Road map screen, asks for the towns at the cut after "Lago del Moncenisio", restarts the planner, then switches the lookup back on and asks again.
```

```text
With the lookup off the planner answers that the town lookup is switched off and his trip is exactly as it was; the screen reads the lookup off, and still off after a restart; with it back on the cut is offered "Susa 8 km", then "Bardonecchia 12 km", then "Lanslebourg 18 km" and the screen reads the lookup on.
```

```text
The switch stays Marco's own: off means no cut asks about towns at all, on means he is offered the towns of the road map loaded on this planner, and his choice survives a restart.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-switch\.feature

uv run pytest \-q tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_switch\.py

```text
the words under the switch still named a service outside the house: this row reads the behaviour of the switch, not the words of the box.
```

###### Obligations

None.

##### Covers

P5

```text
Marco opens the Road map screen and reads the box about the towns the planner may look up.
```

```text
The box says that the towns come from the road map loaded on this planner and names no service outside the house.
```

```text
Marco reads where his towns come from before he decides whether the lookup may run.
```

##### Disposition

NotTested

```text
The design of this slice records that the new words are verified by review alone, because the owner asked for no user view check on this Request and no test pins the wording; the acceptance oracle pins no prose on a screen. The scenarios of this slice keep the behaviour of the switch and lost the step that nothing was asked of a service outside the house, as the design's Impact row says, because no such service is left to ask: the lookup reads the town list of the map on this planner, and that nothing leaves the house is already observed by the from-the-map oracle of S1.
```

design

##### Covers

P5

```text
The repository's own import contracts are read over every module of the planner, the new town list adapter and the switch of its lookup included.
```

```text
Every contract holds: bootstrap over adapters over application over domain, the application reaches the platform settings only through its facade, no framework or client reaches the domain, and the fifteen named contracts are all configured.
```

```text
The planner keeps the shape that lets the owner's home server be changed one part at a time, so a new way of finding towns cannot quietly tie the screens to the map files.
```

##### Disposition

Tested

tests\/ci\/test\_repo\_hygiene\.py

uv run pytest \-q tests\/ci\/test\_repo\_hygiene\.py\:\:test\_import\_contracts\_hold

```text
a new module were added with no import at all: the law reads the direction of the imports that exist, not that a module has any.
```

###### Obligations


## Expectations

### Rows

#### E1

##### Promises

P1

```text
When I cut a stint, the planner offers me towns that belong to the road map loaded on my own planner: every town it names lies in a region I have loaded, and no town comes from anywhere else.
```

```text
Seeing the offered towns does not show where they came from. A user cannot tell a town read from the loaded map from a town that an outside service returned and the planner remembered, so the source itself stays unobserved from the screen alone.
```

yes

None.

None.

#### E2

##### Promises

P1

```text
With the house internet unreachable or an outside town service busy, a cut still offers towns and never waits, hangs or fails because of the network.
```

```text
One successful offline cut cannot show that nothing about my trip leaves the house: a later or background request, a request on another port or host, or data sent before the cut would not appear in this observation.
```

yes

yes

None.

#### E3

##### Promises

P2

```text
After I add a region on the Road map screen and the new map serves, a cut near that region offers towns of that region, which it did not offer before.
```

```text
The offer is observed only near the stop I test. A user does not see whether towns of the new region appear everywhere in it, nor at what moment in the map change the new towns start to be offered.
```

yes

None.

None.

#### E4

##### Promises

P2

```text
After I remove a region on the Road map screen and the new map serves, a cut near that region no longer offers any town of the removed region.
```

```text
Absence near one stop does not show complete removal: a user cannot see whether towns of the removed region are still offered near other stops, nor whether the old list is replaced or merely hidden.
```

yes

None.

None.

#### E5

##### Promises

P3

```text
When no town of the loaded map lies near the last stop of the stint, for example a stop outside every loaded region, the planner tells me in plain words that it found no town, and my stints stay exactly as I cut them.
```

```text
The message is visible but the rule behind it is not: a user cannot see how near a town must be, so a stop just inside and a stop just outside that limit look the same, and a wrongly set limit would pass unnoticed.
```

yes

None.

None.

#### E6

##### Promises

P4

```text
When the planner has no town list yet, a map built before this update or a map change still running, a cut tells me in plain words that the towns are not ready and what I should do, and my stints stay exactly as I cut them.
```

```text
The words do not reveal their cause: a user cannot tell a genuinely absent list from another failure reported with the same sentence, and cannot see whether following the advice really makes the towns ready.
```

yes

None.

None.

#### E7

##### Promises

P5

```text
The town switch is still on the Road map screen and works as before: with it off no cut asks me about towns, with it on cuts offer towns again.
```

```text
A silent cut shows no question but not an absent lookup: a user cannot see whether the planner still looks towns up out of sight while the switch is off.
```

yes

None.

None.

#### E8

##### Promises

P5

```text
The text beside the town switch says the towns come from the road map on this planner and names no public or outside town service.
```

```text
Reading this one text shows nothing about other wording: help pages, messages, settings and the user guide may still speak of a public service, and that stays outside this observation.
```

yes

None.

None.

#### E9

##### Promises

P6

```text
Nowhere in the planner do I find a setting, an address or an option for the public town service (Overpass), and no action of mine makes the planner ask that service.
```

```text
This is a claim of absence. Walking a finite set of screens and watching a finite set of actions cannot show that no hidden setting, no stored address and no unused request path remains; only candidate review can judge that global absence.
```

yes

None.

None.

### Waivers

None.

## Charter

None.

## Examination

None.
