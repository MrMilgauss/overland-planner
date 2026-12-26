# Acceptance brief: most\-corners

## Slices

### S1

##### Covers

P1

P2

```text
The rider opens his trip and asks the planner for the most corners, allowing at most 25 percent more driving time than the fastest way round, on the one surface this slice plans for, unpaved roads allowed.
```

```text
The trip keeps Most corners and the 25 percent, so the Plan dialog opens on them next time.
```

```text
Marco's trip remembers that he wants the corners and how much extra time he will spend on them. S3 brings the setting for the road surface, so this case no longer says the trip carries none.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

test\_the\_trip\_keeps\_most\_corners\_and\_the\_extra\_time\_limit

```text
The planner stores the goal and the limit but never uses either when it plans; the plan itself is checked by the other cases.
```

###### Obligations

None.

##### Covers

P3

```text
The rider opens the map of his Most corners plan and exports it as a file.
```

```text
Every drive on the map is point for point the road of the curvature that drive was planned on, not the fast road and not a straight line, and the exported file holds those same roads.
```

```text
What Marco rides is the road the planner measured and counted the corners on, both on screen and in the file on his device.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py\:\:test\_the\_map\_and\_the\_exported\_file\_follow\_the\_roads\_the\_plan\_was\_measured\_on

```text
The map and the file agree with each other and with the figures, but the stored shapes are redrawn on every read instead of kept.
```

###### Obligations

None.

##### Covers

P10

```text
The rider plans the same trip for Most corners but allows no extra driving time at all.
```

```text
The plan is made and is ready, every drive is on its fast road, the whole trip costs no extra time at all, the corners of the plan are the corners of the fastest way round, and the result says that no curvier route fits and does not say that roads could not be compared.
```

```text
Marco still gets a plan, the quick one, and reads why there are no more corners in it.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py\:\:test\_with\_no\_extra\_driving\_time\_the\_plan\_is\_the\_fastest\_route

```text
The sentence is said from the limit being zero rather than from every drive having been compared; the case where a drive is left out is not reachable through this road map.
```

###### Obligations



##### Covers

P8

```text
The rider plans the same trip for Shortest time, on the same road map that holds curvier roads.
```

```text
The stops come in the same order, the trip drives the road seconds of the leg table exactly as before this feature, the result names the same road map and profile word for word, and it says nothing at all about corners.
```

```text
Marco's old way of planning gives him the same route and the same driving time as it always has.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py\:\:test\_a\_plan\_for\_shortest\_time\_is\_unchanged

```text
The plan is re-solved instead of reused: the value that makes a solve reusable is not a public observation, and its byte-for-byte equality belongs to the declared unit and golden commands.
```

###### Obligations


##### Covers

P1

P2

```text
The rider presses Plan and reads the dialog on screen: the three goals it offers, which one is selected, and the extra-time question it adds under Most corners.
```

```text
The dialog offers Most corners beside Shortest distance and Shortest time, opens on the trip's last choice, and asks for the most extra driving time only under Most corners.
```

```text
Marco sees the third goal and is asked, in the dialog, how much extra driving time he will spend on corners.
```

##### Disposition

NotTested

```text
What the dialog composes on screen is the web's own; no planner port answers it. The planner-side facts it reads and keeps are covered by the first case. S3 brings the setting for the road surface, so this case no longer says the dialog asks nothing about it.
```

the web unit tests of the Plan dialog and of the goal list\, named by the design as updated by their owner

##### Covers

P3

P4

P5

```text
With Most corners chosen and 25 percent more driving time allowed, the rider presses Plan on a trip of a Start, an End, two places and one GPX trail, where the road map draws, for each drive, a fast road and curvier ones that cost extra time.
```

```text
The stops come in the order of the fastest way round, which is not the shortest, with the trail driven once in its own direction; the trip drives 16,980 s of road against the 15,000 s of the fastest way round, inside the quarter allowed; the great road out of Torino (30 min more) and the cheap curvier road into Cuneo (3 min more) are both taken while the curviest road into the trail (63 min more) keeps its fast road, the drives adding up to the trip total; the place only an unpaved road reaches is an ordinary stop with nothing to check; and the result gives 13 whole percent of extra driving time, in words as well, with 46 corners against 12.
```

```text
Marco gets a curvier route that still visits everything, in the fastest sensible order, no more than a quarter longer than the quick way round, and he reads what the corners cost and how many he gains.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py\:\:test\_the\_curvier\_plan\_spends\_the\_extra\_time\_where\_it\_buys\_most\_and\_says\_what\_it\_cost

```text
A planner that keeps unpaved roads out: the offline road map has no surface in its script in this slice, so the unpaved place answers as any other place and only the ordinary confirmed leg is observable.
```

###### Obligations



### S2

##### Covers

P9

```text
On the page of a trip, the rider presses Plan the route and reads the dialog.
```

```text
A sentence on screen above the goals asks what the planner should plan for, and that same sentence names the group of goals, so the question is in words and not only in the accessible name.
```

```text
Marco reads what he is being asked before he picks a goal.
```

##### Disposition

Tested

tests\/e2e\/plan\-dialog\.spec\.ts

The Plan dialog asks in words what the planner should plan for

```text
The sentence is on screen and names the goals but is worded differently from the one this test fixed; the wording is the design owner's to settle.
```

###### Obligations

None.

##### Covers

P9

```text
On the page of a trip that has a Start and no End, the rider opens the Plan dialog and looks at the button that starts the plan.
```

```text
The button cannot be pressed, the dialog says on screen that an End must be set, the button itself carries that reason, and nothing is planned and nothing kept with the trip.
```

```text
Marco learns that his End is missing before he asks for a plan, instead of being refused after he asks.
```

##### Disposition

Tested

tests\/e2e\/plan\-dialog\.spec\.ts

The Plan dialog tells the rider an End is missing instead of letting him start a plan

```text
The reason is given in different words, or carried another way than as the button's own description; both are the design owner's to settle.
```

###### Obligations

None.

##### Covers

P9

```text
With the Plan dialog open, the rider taps beside it, on the screen behind it, and then presses the Escape key.
```

```text
The tap beside the dialog leaves it open, Escape then closes it, nothing is planned, nothing is kept with the trip, and the trip can be planned afterwards as before.
```

```text
Marco closes the dialog with Escape even after a stray tap beside it, and loses nothing by closing it.
```

##### Disposition

Tested

tests\/e2e\/plan\-dialog\.spec\.ts

The Plan dialog closes on Escape after a tap beside it

```text
A dialog that closes on the tap itself would never reach the key; the test refuses that by requiring the dialog to stay open after the tap.
```

###### Obligations

None.

### S3

##### Covers

P6

```text
The rider builds a trip, reads it before he answers anything, and then asks for the most corners with unpaved roads allowed.
```

```text
The trip he never answered uses paved roads only, and after his answer it keeps unpaved roads allowed.
```

```text
The Plan dialog opens on the surface the rider chose last, and a trip he never asked about plans on paved roads.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

test\_the\_trip\_remembers\_the\_road\_surface\_marco\_chose

```text
The planner keeps the answer with the trip and then plans without it.
```

###### Obligations


##### Covers

P6

```text
The rider's screen sends the goal together with a road surface the planner cannot plan for.
```

```text
The planner refuses the whole answer, and the trip still reads one of the two surfaces and the goal it had.
```

```text
No trip is ever left standing on a surface nobody can plan for, and nothing of it is half changed.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

test\_a\_road\_surface\_the\_planner\_cannot\_plan\_for\_is\_refused

```text
The planner refuses every field of a trip it does not know, rather than this value.
```

###### Obligations


##### Covers

P6

```text
On a road map that answers the motorcycle roads and the 4x4 roads differently, draws a paved and a faster curvier gravel road on one drive, a gravel road of four kilometres with a curvier paved road beside it on another, a road of eighty metres of compacted track, a road it draws nothing at all for, a curvier road whose surface it cannot read, and, into Sauze d'Oulx, nothing but roads it is unsure of for the winter, whichever way round the planner goes, the rider plans for the most corners with paved roads only and a ninth more driving time.
```

```text
The route comes in the order the motorcycle roads give. The curvier paved road out of Torino is driven although the gravel road there is faster and curvier, and Pragelato is reached by its paved road although that road holds fewer corners. Each stop answers one note about the road into it: nothing at all for a paved road; for the unpaved road into Cuneo the tag of an unpaved road and the sentence that names its four kilometres and that no paved road was found inside the extra time; for the road nobody could compare into Novalesa the tag of a surface not checked and that sentence alone; and for the road the map is unsure of into Sauze d'Oulx its own tag and its winter warning with the surface sentence after it, both kept. The result says that some roads could not be compared, and never that no curvier route fits, and the trail is driven in full.
```

```text
The rider gets the curviest paved roads his extra time pays for, is told in one note per stop where the planner had to use an unpaved road and where it could not check, loses no warning he had before, and his trail is driven whole.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

test\_with\_paved\_only\_the\_curviest\_paved\_roads\_that\_fit\_are\_driven

```text
The planner reads a road's surface once and remembers it for the whole plan, which this trip never asks twice.
```

###### Obligations








##### Covers

P6

```text
The rider opens the map of his paved-only plan and exports it.
```

```text
Every drive drawn and exported is the road of the surface and the curvature the plan was measured on, and no road of the other surface is in the file.
```

```text
What the rider follows on the road is the road the planner measured and promised him, never the gravel road under a stop that reads paved.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

test\_the\_map\_and\_the\_file\_of\_a\_paved\_only\_plan\_hold\_its\_own\_roads

```text
The planner redraws a leg from its curvature alone; only the one drive whose two surfaces are drawn differently catches it.
```

###### Obligations






##### Covers

P6

```text
The rider plans the same trip for the most corners with unpaved roads allowed.
```

```text
The gravel road is driven where it holds more corners, the plan stays within the extra time, and no stop says anything at all about a road surface.
```

```text
With unpaved roads allowed the rider gets the curviest roads of any surface, and the plan claims nothing about surfaces nobody looked at.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

test\_with\_unpaved\_allowed\_the\_gravel\_roads\_are\_driven\_where\_they\_are\_curvier

```text
The planner reads every surface and then ignores what it read, since nothing is left out here.
```

###### Obligations



##### Covers

P6

```text
The rider plans the same paved-only trip a second time, with every road of the first plan already known.
```

```text
The second plan says exactly what the first said, stop by stop: the same roads, the same corners and the same words about each surface.
```

```text
A plan the rider makes again tells him the same about every road, although nothing about a surface is kept with a known road.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

test\_the\_same\_trip\_planned\_again\_says\_the\_same\_about\_every\_road

```text
The planner keeps a surface with the known road and reads it again all the same.
```

###### Obligations


##### Covers

P6

```text
On the same road map, the rider plans the trip for the shortest time.
```

```text
The route and its driving time are the ones the 4x4 roads give, the result says nothing about corners, and no stop says anything about a surface: the stop behind the winter road keeps that warning alone, with no surface sentence after it.
```

```text
The goals the rider already had answer exactly as before, on the same roads, with the same warnings and no new words.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

test\_a\_plan\_for\_shortest\_time\_says\_nothing\_about\_the\_road\_surface

```text
The planner answers the 4x4 roads for every style; only the paved-only case catches that.
```

###### Obligations



##### Covers

P6

```text
With every road of a finished paved-only plan already known to the planner, the rider allows unpaved roads and plans the same trip again.
```

```text
The second plan is the one unpaved roads give, on the gravel roads where they hold more corners, and every stop answers null for both surface fields and keeps only the note it had before this slice.
```

```text
Changing the answer changes the roads: nothing of an earlier plan's surfaces clings to the roads the planner already knows.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

test\_after\_a\_paved\_only\_plan\_the\_unpaved\_plan\_is\_planned\_on\_unpaved\_roads

```text
The planner keeps a surface with the known road and reads it again all the same; only a build that trusts what it kept fails here.
```

###### Obligations


##### Covers

P6

```text
A paved-only plan reaches a place that no road quite reaches, so the drive into it is bridged with a straight part and offers no road to compare.
```

```text
The stop keeps the tag and the sentence of its straight part, the surface sentence follows it, and its surface reads not checked and never null.
```

```text
A place reached across open ground is still told that nobody checked the surface of the road to it.
```

##### Disposition

NotTested

```text
The offline road map cannot script a place away from the road cheaply: it needs the distance-to-the-road machinery of the compromise slice, whose straight parts also enter the distances and times this oracle pins, and the same public state, a drive with no road to compare at all, is already observed on the road the road map draws nothing for. The build must cover it where those words are written: a unit test of the stop words over a stop that has both a compromise and an unread surface, beside the existing compromise-leg scenarios that already drive a place away from the road.
```

the build\, in the unit tests of the stop words of compromise\_words\.py and the existing compromise\-leg acceptance scenarios

### S4

##### Covers

P7

```text
Marco plans his trip for Most corners and allows at most 10 percent more driving time, against a road map whose curviest roads on every drive make up a route of 50 corners against the 40 the limit allows, needing 16,050 s where the fastest route needs 12,500 s
```

```text
The result says, in words, that a much curvier route was ruled out and needs 29 percent more driving time than the fastest route, which is 28.4 percent rounded up; it still says what the extra time he allowed bought, 8 percent more driving time for 40 corners instead of 15; and the corner figures carry that one sentence as the only note shown under them on the result page
```

```text
Marco reads that a far curvier route is there and exactly how much extra time it needs, on the screen he plans from, so he can decide whether to allow it
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py\:\:test\_marco\_reads\_what\_a\_higher\_limit\_would\_give\_him

```text
The planner names a route it measured on the strongest road of every drive instead of on the road with the most corners: into Cuneo the curviest road is the one at 0.85, so that planner answers 30 percent, which this scenario refuses; it would still pass if the planner measured the right route and rounded a whole percentage, which the next scenarios and the 28.4 percent of this road map rule out
```

###### Obligations

None.

##### Covers

P7

```text
The same trip and road map planned with no extra driving time allowed at all, so every drive keeps its fast road
```

```text
The plan is the fastest route, 12,500 s for 15 corners at 0 percent more; the result says that no curvier route fits the extra driving time allowed, and beside it that a much curvier route needs 29 percent more driving time than the fastest route; the figures carry both sentences as notes, what fits first, and nothing says roads could not be compared
```

```text
Marco, who allowed nothing, still reads on screen what a curvier route would cost him, instead of only being told that nothing fitted
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py\:\:test\_with\_no\_extra\_time\_marco\_still\_reads\_what\_a\_curvier\_route\_would\_cost

```text
The planner says the new sentence instead of the no-curvier-route one, or says the no-curvier-route sentence for a plan that did take a curvier road somewhere; the first is refused here, the second by the first scenario of this slice and by the plans of the earlier slices
```

###### Obligations


##### Covers

P7

```text
The same trip and road map planned again at exactly the 29 percent the result named
```

```text
The much curvier route is the plan: 16,050 s, 50 corners, 28 percent more driving time, each drive on the road the route names, within the ceiling the limit sets; the result says nothing about a route that was ruled out and the figures carry no note at all
```

```text
The figure Marco was given is the limit that really buys the route, so raising the limit to it gives him that route and nothing on the page sends him round the dialog again
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py\:\:test\_marco\_allows\_the\_time\_the\_result\_named\_and\_gets\_that\_route

```text
The planner rounds the figure down to 28: this scenario passes at 29 percent whatever the rounding, and only the first scenario of this slice, where the sentence must read 29, refuses it
```

###### Obligations



##### Covers

P7

```text
The same trip at 10 percent against a road map whose curviest roads make up a route of 48 corners against the 40 the limit allows, a fifth more, needing the same 16,050 s
```

```text
The plan is the same 40-corner plan at 8 percent more driving time, the result says nothing about a route that was ruled out and the figures carry no note, although that route costs exactly as much extra time as the one that is named in the first scenario
```

```text
Marco is not sent back to the dialog for a route that would hardly be curvier than the one he already has
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py\:\:test\_a\_route\_with\_only\_a\_fifth\_more\_corners\_is\_not\_worth\_telling\_about

```text
The planner weighs the threshold in corners against the fastest route instead of against the plan taken: 48 corners against the 15 of the fastest route is far more than a quarter, so that planner would speak here and fails this scenario; a planner that reads more than a quarter instead of at least a quarter still passes here and fails the first scenario, where the route holds exactly a quarter more
```

###### Obligations

None.

##### Covers

P7

```text
The same trip and road map, where every curvier road is unpaved and every fast road is paved, planned with Paved only at 10 percent and then planned again with unpaved roads allowed in the same world
```

```text
The Paved only plan says that no curvier route fits and shows that sentence alone under its figures, with nothing about a much curvier route, because no paved road of this map is curvier; the plan with unpaved roads allowed then says that a much curvier route needs 29 percent more driving time than the fastest route and shows that sentence alone
```

```text
A rider who asked for paved roads is never told about a route he would not drive, and the same rider who allows unpaved roads is told about it
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py\:\:test\_with\_paved\_only\_there\_is\_no\_curvier\_route\_to\_tell\_about

```text
The planner measures the ruled-out route on every road it drew and only hides the sentence when the plan is Paved only: it would pass both halves here and fail only where a Paved only plan has a curvier paved road of its own, which this road map does not hold
```

###### Obligations

None.

##### Covers

P7

```text
In a browser, Marco plans a trip of three places for Most corners against the planner's own offline road map, which measures the straight line between two places and draws no road to compare on any drive
```

```text
The route shown on the page says that some roads could not be compared, so the plan may drive fewer corners than it could, under the figures of the route, and does not say that no curvier route fits his extra driving time, because nothing was compared
```

```text
Marco reads what became of his limit on the screen he plans from, instead of a result page that says nothing about it
```

##### Disposition

Tested

tests\/e2e\/plan\-notes\.spec\.ts

A Most corners route tells the rider on screen that some roads could not be compared

```text
The page shows the note but puts it somewhere other than under the figures, or shows only this one of the three notes: the unit tests of the route card own the place and the other two sentences
```

###### Obligations

None.

##### Covers

P7

```text
A drawn road is read for its corners: the same road driven the other way, the same road with a point added on a straight between two of its points, a straight line, a hairpin of about 180 degrees, a long gentle curve of many small direction changes inside 100 m, and two points at the same place
```

```text
A road holds the same corners whichever way it is driven and gains none from a point on a straight; the straight line and the gentle curve hold no corner, the hairpin holds one, and repeated points add none
```

```text
The corners Marco is told of, in the plan and in the route that was ruled out, are the corners of the roads themselves, so the same road never counts twice or differently
```

##### Disposition

Tested

tests\/unit\/domain\/routing\/test\_bend\_count\.py

test\_a\_road\_holds\_the\_same\_corners\_whichever\_way\_it\_is\_driven

```text
A counter that gathers a change of direction over more than 100 m of road: the generated roads and the four named shapes refuse it
```

###### Obligations






##### Covers

P7

```text
Trips of 1 to 60 drives, each with 1 to 4 roads or none at all, limits from 0 to 200 percent, a fastest total of 0, a drive whose every curvier road is slower than the whole budget, drives left out because they could not be drawn, every drive left out, one drive left out while a curvier road was taken elsewhere, and a trip of a single drive with a single road
```

```text
A plan is always answered and never above the ceiling the limit sets; with nothing to spend it is the fastest route; the no-curvier-route sentence appears exactly when every comparable drive was compared and kept its fast road, the could-not-be-compared sentence exactly when one was left out; and both totals sum one entry per drive of the order, the drawn seconds of a drive with roads and the measured seconds of a drive without
```

```text
Whatever Marco's trip and limit, he gets a plan, the extra time he reads is a share of the whole trip, and the sentence he reads matches what really happened
```

##### Disposition

Tested

tests\/unit\/domain\/planning\/test\_corner\_choice\.py

test\_a\_trip\_sized\_plan\_is\_made\_and\_never\_above\_the\_ceiling

```text
A chooser that leaves a drive without roads out of both totals: the generated trips with such drives refuse it
```

###### Obligations










##### Covers

P7

```text
The two committed reference trips, a dense one and a sparse one, are turned into their solver models after this feature
```

```text
Each model matches its recorded pin, cell for cell
```

```text
A trip Marco plans for Shortest distance or Shortest time is planned exactly as it was before the corners goal existed
```

##### Disposition

Tested

tests\/perf\/test\_golden\_model\_pin\.py

tests\/perf\/test\_golden\_model\_pin\.py\:\:test\_the\_production\_models\_of\_i1\_and\_i2\_match\_their\_recorded\_pins

```text
A model that changed in a part no pin covers: the recorded pin is the whole model, so it would be refused
```

###### Obligations



##### Covers

P7

```text
The reference trips are planned and their order compared with the committed golden order
```

```text
The order of the dense reference trip is unchanged
```

```text
The route Marco already knows for his old trips comes back the same
```

##### Disposition

Tested

tests\/golden\/test\_golden\_order\.py

tests\/golden\/test\_golden\_order\.py\:\:test\_the\_reference\_projects\_plan\_to\_their\_committed\_golden\_order

```text
An order that changed only for a trip the golden set does not hold
```

###### Obligations


##### Covers

P7

```text
A trip for Shortest distance and a trip for Shortest time are fingerprinted, and the roads of a distance trip are resolved
```

```text
Both fingerprints are the pinned values, byte for byte, and the distance trip resolves its drives at the 4x4 profile
```

```text
A plan Marco made before this feature is still recognised as the same plan, so his history and his reused plans stay as they were
```

##### Disposition

Tested

tests\/unit\/domain\/planning\/test\_fingerprint\.py

tests\/unit\/domain\/planning\/test\_fingerprint\.py\:\:test\_a\_plan\_in\_a\_road\_style\_of\_its\_own\_takes\_the\_fp3\_scheme\_and\_a\_plan\_without\_one\_stays\_fp2

```text
A fingerprint that takes the new road style into a plan that has none: the pinned values refuse it
```

###### Obligations



##### Covers

P7

```text
The modules of this feature are read by the repository's import contracts
```

```text
The domain imports no adapter and no application module, the application imports no adapter, and the catalog and routing directions hold
```

```text
The planner keeps the shape that lets the corners goal be changed without touching what Marco already relies on
```

##### Disposition

Tested

tests\/ci\/test\_repo\_hygiene\.py

tests\/ci\/test\_repo\_hygiene\.py\:\:test\_import\_contracts\_hold

```text
A crossing inside a module the contracts do not name
```

###### Obligations


##### Covers

P7

```text
The recorded answers of the routing engine for the motorcycle costing at each strength and for the surface of a drawn road are read back through the real provider
```

```text
Each answer gives the measure, the drawn road with its metres and seconds, the located point or the unpaved metres the recording holds, the first surface error makes the provider ask the other way once, and a strength the engine rejects is refused instead of answered neutrally
```

```text
What Marco is told about corners and surfaces is what the engine on his own planner really answers
```

##### Disposition

Tested

tests\/contract\/routing\_port\/test\_engine\_recordings\.py

tests\/contract\/routing\_port\/test\_engine\_recordings\.py\:\:test\_the\_engine\_answers\_the\_recorded\_surface\_question\_as\_recorded

```text
A provider that answers a neutral value where the engine rejects the request, on a strength no recording holds
```

###### Obligations


##### Covers

P7

```text
A route card is given corner figures whose notes hold the much curvier sentence, or the not-compared sentence, or both with the one about what fits
```

```text
Each note is shown under the figures line, in the order the figures give them, and no note is shown when the list is empty
```

```text
Marco reads every sentence about his limit in the same place, under the figures of the route
```

##### Disposition

NotTested

```text
The planner's oracle can observe which sentences the result carries, not where the page puts them; the browser case of this slice shows one of the three reaching the screen, and the other two need a route card fed with figures no shared browser road map produces
```

the web unit test of the route card\, which the design names as a target of this slice

##### Covers

P7

```text
The sentences of a run are composed for a Most corners plan whose figures hold no corners at all, because no drive of the trip was driven on a road the map drew
```

```text
The much curvier sentence is not said, and the other sentences of the run are the ones that plan always gave
```

```text
A rider whose trip drives no measured road reads nothing about a route that was never there
```

##### Disposition

NotTested

```text
No road map of a whole trip leaves a plan with no corners at all without also leaving it nothing to plan, so the planner's oracle cannot reach this case; the build observes it where the sentences are composed
```

the build\, in the unit tests of the run sentences at tests\/unit\/domain\/planning\/test\_run\_messages\.py

##### Covers

P7

```text
The sentences of a run are composed for a plan whose much curvier route needs more than 200 percent more driving time than the fastest route
```

```text
The figure is said as measured, rounded up, with no cap at the highest limit the dialog takes
```

```text
Marco is told the true cost of the route, even when it is more than he could ask for, instead of a figure that would buy him nothing
```

##### Disposition

NotTested

```text
A trip whose curviest roads cost more than three times the fastest route is a road map built for one figure alone, and the planner's oracle would pin the cap in the figures it already pins; the build observes it where the sentence is composed
```

the build\, in the unit tests of the run sentences at tests\/unit\/domain\/planning\/test\_run\_messages\.py

##### Covers

P7

```text
The sentences of a run are composed for a plan to which all three sentences of the limit apply at once
```

```text
The notes read no curvier route fits, then the much curvier route, then the roads that could not be compared, and the lines of the messages keep their own order
```

```text
Marco reads the sentences about his limit in the same order every time, whichever of them apply
```

##### Disposition

NotTested

```text
No one road map leaves all three sentences at once on a trip the planner's oracle can also pin for its figures, so the order of the full list cannot be observed through the planner; the build observes it where the sentences are composed
```

the build\, in the unit tests of the run sentences at tests\/unit\/domain\/planning\/test\_run\_messages\.py

##### Covers

P7

```text
The result of a run that holds no corner figures at all, as every plan for Shortest distance and Shortest time does, is read
```

```text
There is no list of sentences to show, because there is no corners block to carry one, and nothing about corners reaches the page
```

```text
A rider who planned for time or distance reads nothing about corners on his result
```

##### Disposition

NotTested

```text
The planner's oracle already pins that a plan for Shortest time carries no corner figures at all, in the scenarios of the first slice, so what is left is that the reading of a run answers no notes where it answers no figures; the build observes it where the result is read
```

the build\, in the unit tests of the run queries at tests\/unit\/application\/planning\/test\_plan\_run\_queries\.py

## Expectations

### Rows

#### E1

##### Promises

P1

```text
Pressing Plan the route on a trip opens a dialog that offers three goals to choose from, named in plain words: Shortest distance, Shortest time and Most corners, and all three can be picked at desktop width and at phone width.
```

```text
A visible third goal does not show that picking it reaches the planner: a dialog with the right three names can still plan the same route for all three. The names on screen also say nothing about which roads the loaded map can offer each goal.
```

yes

None.

None.

#### E2

##### Promises

P1

```text
When the rider opens the Plan dialog again on a trip that was already planned, the goal used last for that trip is the one already selected, and a second trip opens on its own last goal, not on the first trip's goal.
```

```text
One browser session cannot show that the last choice survives closing and reopening the app, a map update or a different browser, and the screen does not show which goal a brand new trip starts on.
```

yes

None.

None.

#### E3

##### Promises

P2

```text
Selecting Most corners makes the dialog ask for the most extra driving time as a percentage of the fastest route, worded so a rider reads what it means, and it starts at plus 50 percent on a trip that never used Most corners.
```

```text
A field on screen does not show that the number entered is the number the route obeys, and the dialog does not show what happens to a percentage left empty, set to a huge value or typed as text.
```

yes

None.

None.

#### E4

##### Promises

P2

```text
The percentage entered for a trip is shown again when that trip's Plan dialog is reopened, and another trip shows its own percentage instead of that one.
```

```text
The screen cannot show how long the answer is kept or that it survives an app restart, and it cannot show a limit that is stored and then ignored when the route is planned.
```

yes

None.

None.

#### E5

##### Promises

P3

```text
The itinerary of a Most corners plan contains every place of the trip that is not excluded and every GPX trail of the trip, with no included place and no trail left out.
```

```text
The itinerary does not reveal a place the planner dropped as unreachable unless it says so, and a recorded or synthetic map cannot show a real place that has no road access.
```

yes

None.

None.

#### E6

##### Promises

P3

```text
For the same trip, the same limit and the same surface answer, the Most corners route runs over visibly curvier roads than the Shortest time route of that trip, and each GPX trail appears complete and in the trip's own direction, not reversed and not cut short.
```

```text
The map and the itinerary do not show which routes the planner compared, so they cannot show that the chosen route has the most corners of them all, only that it is curvier than the fastest route.
```

yes

None.

None.

#### E7

##### Promises

P4

```text
The whole trip's road driving time in a Most corners plan, read from the result, is not more than the Shortest time plan's road driving time for the same trip and the same surface answer plus the chosen percentage.
```

```text
The result's own figures are the only evidence on screen, so a plan that mis-measures its driving time still looks correct, and recorded roads carry no real traffic or weather time.
```

yes

None.

None.

#### E8

##### Promises

P4

```text
A Most corners plan is accepted when one drive between two stops is more than the chosen percentage longer than its fastest version, as long as the whole trip's road driving time stays within the limit: the limit is not applied to each drive.
```

```text
One trip of this kind does not show that the planner never applies the limit per drive, and the rider can only check it when the result shows the time of each drive as well as the total.
```

yes

None.

None.

#### E9

##### Promises

P5

```text
The result of a Most corners plan states the extra driving time against the fastest route in a form the rider reads directly, and that figure matches the difference between this plan's road driving time and the Shortest time plan's road driving time for the same trip.
```

```text
The statement does not say which fastest route it was compared with, so a wrong baseline, for example the other surface answer or another stop order, reads on screen as a correct number.
```

yes

None.

None.

#### E10

##### Promises

P6

```text
Selecting Most corners makes the dialog ask, in plain words, for Paved only or Unpaved allowed, and Paved only is the answer selected on a trip that never answered this question.
```

```text
A visible choice does not show that the answer reaches the planned roads, and the dialog says nothing about roads whose surface the map does not state.
```

yes

None.

None.

#### E11

##### Promises

P6

```text
With Paved only, the roads of a Most corners plan contain no unpaved road, except a road that is the only way to a stop or a trail, and then the result says that an unpaved road had to be used; with Unpaved allowed on the same trip, unpaved roads are used where they give more corners.
```

```text
The rider cannot see the map's own surface labels, so the check rests on what the fixture claims, and a few trips cannot show that no unpaved road ever slips into a paved only plan.
```

yes

None.

None.

#### E12

##### Promises

P6

P3

```text
Every GPX trail of the trip is driven in full under both answers: choosing Paved only does not drop, shorten or skip a trail that runs on unpaved ground.
```

```text
Two captured plans cannot cover every kind of trail, for example one that starts away from any road or crosses a gap, and the screen does not show how an unpaved trail is reached when only unpaved roads lead to it.
```

yes

None.

None.

#### E13

##### Promises

P7

```text
When a much curvier route exists for the trip but needs more extra time than the chosen limit, the result says that a curvier route was ruled out by the limit and says how much extra time that route would need, in the same readable form as the other times.
```

```text
When no such sentence appears the rider cannot tell whether no curvier route exists or the planner failed to report one, and the screen does not define how much curvier a route must be to be reported.
```

yes

None.

None.

#### E14

##### Promises

P8

```text
For a trip planned with Shortest time or Shortest distance on the same map, the route, the order of the stops and the driving time are the same as in the plan recorded for that trip before Most corners existed, and no extra-time or surface question appears for these two goals.
```

```text
Only the trips and the recorded map that were captured can be compared, so this cannot show that no other trip or map region changed, and an old entry in the plan history can look unchanged while the planner behind it has changed.
```

yes

None.

None.

#### E15

##### Promises

P9

```text
The Plan dialog states its question in words that say what the plan should aim at, instead of a bare field name or a technical term, and the wording stays readable at desktop width and at phone width.
```

```text
Readable wording cannot be judged for a language or a screen reader that was not captured, and clear words do not show that the dialog acts on the answer given.
```

yes

None.

None.

#### E16

##### Promises

P9

```text
When only a Start is set for the trip, the Plan button in the dialog cannot be pressed and the dialog says that an End is needed, naming the missing End rather than only greying the button out.
```

```text
This says nothing about other incomplete trips, for example one with no Start or with no places at all, and a disabled button cannot show whether a plan could still be started another way.
```

yes

None.

None.

#### E17

##### Promises

P9

```text
Pressing Escape closes the Plan dialog and starts no plan, and it still closes the dialog after the rider has tapped or clicked beside it; the trip screen stays as it was.
```

```text
Chromium at phone width is not a phone: it cannot show a touch device without a hardware Escape key, nor the back gesture, nor an on-screen keyboard covering the dialog.
```

yes

None.

None.

#### E18

##### Promises

P10

```text
When no curvier route fits the limit, for example with a limit of plus 0 percent or on a trip whose places are joined by one road only, the plan still succeeds, the route shown is the fastest route for that trip, and the result says that no curvier route fits the limit; no error and no empty result appear.
```

```text
The sentence cannot show that curvier roads were really looked for, so a planner that never searched produces the same screen, and the limit of plus 0 percent may be refused by the dialog before any plan is made.
```

yes

None.

None.

#### E19

##### Promises

P3

```text
For the same trip and the same surface answer, the Most corners plan at the chosen limit is visibly curvier on the map than the plan of that same trip at a limit of 0 percent, and each GPX trail appears complete and in the trip's own direction, not reversed and not cut short.
```

```text
The screen does not show which routes the planner compared, so the rider learns only that the route is curvier than the 0 percent plan, not that it has the most bends of all routes compared. If the dialog refuses a limit of 0 percent, the row has no baseline to compare with and becomes an observation gap.
```

yes

None.

None.

#### E20

##### Promises

P4

```text
The whole trip's road driving time of a Most corners plan is not more than the road driving time of the same trip with the same surface answer planned at a limit of 0 percent, plus the chosen percentage.
```

```text
Both figures are the app's own, so a planner that mis-measures its driving time still reads as correct, and recorded roads carry no real traffic or weather time. If the dialog refuses a limit of 0 percent, the row has no baseline and becomes an observation gap.
```

yes

None.

None.

#### E21

##### Promises

P5

```text
The result of a Most corners plan states the extra driving time against the fastest route in a form the rider reads directly, and that figure equals the difference between this plan's whole-trip road driving time and the road driving time of the same trip with the same surface answer planned at a limit of 0 percent, within the rounding the result shows.
```

```text
The result does not say which route it compared with, so the figure can only be shown to agree with the 0 percent plan. If the dialog refuses a limit of 0 percent, the figure cannot be checked at all: an observation gap.
```

yes

None.

None.

#### E22

##### Promises

P7

```text
When the limit rules out a much curvier route, the result says that a curvier route was ruled out by the limit and says how much extra driving time that route would need, in the same readable form as the other times of the result.
```

```text
The ruled-out route is never drawn, so the rider cannot count its bends and cannot check the 25 percent more bends that define much curvier; and when no such sentence appears, the rider cannot tell whether no such route exists or the planner failed to report one.
```

yes

None.

None.

#### E23

##### Promises

P3

P4

```text
A Most corners plan visits the stops in the same order as the same trip with the same surface answer planned at a limit of 0 percent, with Start and End unchanged; only the roads between the stops differ.
```

```text
A trip whose stops have only one plausible order shows nothing here. If the dialog refuses a limit of 0 percent, the order has nothing to be compared with: an observation gap.
```

yes

None.

None.

### Waivers

None.

## Charter

None.

## Examination

### E1

met

#### Observations

```text
Plan dialog on trip 'EXAM C' (Start Dronero only, never planned), Chromium 1440x950 and 390x844: the dialog reads 'What should the planner plan for?' above three enabled radios named Shortest distance (checked), Shortest time, Most corners. Picking Most corners adds 'How much longer than the fastest route may the whole trip take?' with a number field showing 50 (min 0, max 200) and the suffix '% more driving time', and 'May the planner use unpaved roads?' with 'Paved only - Paved roads wherever the planner finds one.' (checked) and 'Unpaved allowed - Gravel and dirt roads may be used.'. With Shortest distance or Shortest time selected neither extra question is shown. At 390 px the dialog box is 358 px wide with scrollWidth==clientWidth and scrollHeight==clientHeight (no clipping) and each of the three goal radios was clicked and reported checked.
```

### E2

met

#### Observations

```text
Reopening the Plan dialog per trip in one Chromium session: trip 'EXAM A' (last planned Most corners, 200 percent, Unpaved allowed) opens with plan-goal=corners checked, number field 200, plan-surface=unpaved_allowed checked; trip 'EXAM B' (last planned Most corners, 10 percent, Paved only) opens with plan-goal=corners, number field 10, plan-surface=paved_only; trip 'EXAM C' (never planned) opens with plan-goal=distance and, after choosing Most corners, 50 and Paved only. Each trip shows its own stored answers, not the previously opened trip's.
```

### E3

met

#### Observations

```text
Plan dialog on trip 'EXAM C' (Start Dronero only, never planned), Chromium 1440x950 and 390x844: the dialog reads 'What should the planner plan for?' above three enabled radios named Shortest distance (checked), Shortest time, Most corners. Picking Most corners adds 'How much longer than the fastest route may the whole trip take?' with a number field showing 50 (min 0, max 200) and the suffix '% more driving time', and 'May the planner use unpaved roads?' with 'Paved only - Paved roads wherever the planner finds one.' (checked) and 'Unpaved allowed - Gravel and dirt roads may be used.'. With Shortest distance or Shortest time selected neither extra question is shown. At 390 px the dialog box is 358 px wide with scrollWidth==clientWidth and scrollHeight==clientHeight (no clipping) and each of the three goal radios was clicked and reported checked.
```

### E4

met

#### Observations

```text
Reopening the Plan dialog per trip in one Chromium session: trip 'EXAM A' (last planned Most corners, 200 percent, Unpaved allowed) opens with plan-goal=corners checked, number field 200, plan-surface=unpaved_allowed checked; trip 'EXAM B' (last planned Most corners, 10 percent, Paved only) opens with plan-goal=corners, number field 10, plan-surface=paved_only; trip 'EXAM C' (never planned) opens with plan-goal=distance and, after choosing Most corners, 50 and Paved only. Each trip shows its own stored answers, not the previously opened trip's.
```

### E5

met

#### Observations

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

### E6

met

#### Observations

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

```text
Shapes and exports of trip 'EXAM A' read at GET /api/plan-runs/{id}/geometry and /export.gpx. Each run answers 5 LineStrings (4 kind road, 1 kind track). Turns of at least 45 degrees counted on the drawn road lines: Shortest time 114, Most corners limit 0 125, limit 5 141, limit 50 186 (7598 points), limit 200 186, Paved only limit 50 179 (7460 points, a different shape from the Unpaved allowed run on the Susa and trail drives). In the GPX export of every run the trail track 'EXAM Finestre trail' holds exactly the 7 points of the imported file, first 45.036,7.05 and last 45.0717,7.0533, the same direction as the source file, and the road legs hold 1396 to 2483 points each (real road shapes, not straight lines).
```

### E7

met

#### Observations

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

### E8

met

#### Observations

```text
Whole-trip versus per-drive limit, trip 'EXAM A' Most corners at limit 5 percent: the run is ready with road_s 13948 against the reported fastest baseline_s 13306, that is 4.8 percent extra (extra_pct 4), while two single drives exceed 5 percent against the Shortest time run's legs: the drive into the trail 4706 s against 4254 s (+10.6 percent) and the drive into Susa 2746 s against 2556 s (+7.4 percent). The drives into Saluzzo (4544 s) and Cuneo (1952 s) keep their fastest times.
```

### E9

met

#### Observations

```text
Trip 'EXAM A' route page at 390 px after the Most corners run at limit 200: the figures line reads 'Most corners . 14% more driving time . 480 corners instead of 282', with 'Road 229.8 km 4h14 . Off-road 4.0 km 0h16' above it and the five stops below. Computed against the same trip's other runs, the plan's road time 15244 s is 14.57 percent above the Shortest time run's 13305 s and 14.75 percent above the limit-0 run's 13285 s, while the corners block names a third fastest-route figure, baseline_s 13306. The shown whole percentage 14 is the figure rounded down, whereas the ruled-out note on the same trip reports 15 percent for a route the limit-50 plan reaches at 14 percent.
```

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

### E10

met

#### Observations

```text
Plan dialog on trip 'EXAM C' (Start Dronero only, never planned), Chromium 1440x950 and 390x844: the dialog reads 'What should the planner plan for?' above three enabled radios named Shortest distance (checked), Shortest time, Most corners. Picking Most corners adds 'How much longer than the fastest route may the whole trip take?' with a number field showing 50 (min 0, max 200) and the suffix '% more driving time', and 'May the planner use unpaved roads?' with 'Paved only - Paved roads wherever the planner finds one.' (checked) and 'Unpaved allowed - Gravel and dirt roads may be used.'. With Shortest distance or Shortest time selected neither extra question is shown. At 390 px the dialog box is 358 px wide with scrollWidth==clientWidth and scrollHeight==clientHeight (no clipping) and each of the three goal radios was clicked and reported checked.
```

### E11

met

#### Observations

```text
Surface answer reaching the roads on trip 'EXAM A' at limit 50: the Paved only run reports leg_surface paved for the trail, Saluzzo and Cuneo and leg_surface unpaved with leg_unpaved_m 7841 for Susa, whose check reads tag 'unpaved road', sentence 'Uses an unpaved road: 7.8 km of it. The planner found no paved road into this stop within your extra driving time.'. Every stop of the Unpaved allowed run and of the Shortest time run reports leg_surface null and leg_unpaved_m null. The Unpaved allowed run drives a different road into Susa (leg_s 2746, 21.43 km) than the Paved only run (leg_s 2556, 19.95 km, identical to the Shortest time leg) and reaches 480 bends against 462.
```

```text
Shapes and exports of trip 'EXAM A' read at GET /api/plan-runs/{id}/geometry and /export.gpx. Each run answers 5 LineStrings (4 kind road, 1 kind track). Turns of at least 45 degrees counted on the drawn road lines: Shortest time 114, Most corners limit 0 125, limit 5 141, limit 50 186 (7598 points), limit 200 186, Paved only limit 50 179 (7460 points, a different shape from the Unpaved allowed run on the Susa and trail drives). In the GPX export of every run the trail track 'EXAM Finestre trail' holds exactly the 7 points of the imported file, first 45.036,7.05 and last 45.0717,7.0533, the same direction as the source file, and the road legs hold 1396 to 2483 points each (real road shapes, not straight lines).
```

### E12

met

#### Observations

```text
Shapes and exports of trip 'EXAM A' read at GET /api/plan-runs/{id}/geometry and /export.gpx. Each run answers 5 LineStrings (4 kind road, 1 kind track). Turns of at least 45 degrees counted on the drawn road lines: Shortest time 114, Most corners limit 0 125, limit 5 141, limit 50 186 (7598 points), limit 200 186, Paved only limit 50 179 (7460 points, a different shape from the Unpaved allowed run on the Susa and trail drives). In the GPX export of every run the trail track 'EXAM Finestre trail' holds exactly the 7 points of the imported file, first 45.036,7.05 and last 45.0717,7.0533, the same direction as the source file, and the road legs hold 1396 to 2483 points each (real road shapes, not straight lines).
```

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

### E13

met

#### Observations

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

```text
Trip 'EXAM B' (Start Pinerolo, End Sestriere) planned Most corners at limit 10 percent, Paved only: the run finished with corners limit_pct 10, baseline_s 3685, extra_pct 0, bends 86, fastest_bends 86 and notes 'No curvier route fits the extra driving time you allowed' and 'A much curvier route needs 25% more driving time than the fastest route.', and the trip page shows both sentences as their own lines under the route figures, with 'total 1h01', the stops and an Export GPX button present: the plan succeeded and shows no error.
```

### E14

met

#### Observations

```text
Same trips on both planners, the new version at 127.0.0.1:8395 and the version before this feature (main 8c45af8) at 127.0.0.1:8396, same engine and same map date 2026-12-26: trip 'E14 one' (Start Torino, End Cuneo, Susa, Saluzzo, my 7-point GPX trail of 3981.1 m) and trip 'E14 two' (Start Torino, End Cuneo, six included places Pinerolo, Sestriere, Susa, Fenestrelle, Saluzzo, Dronero), each planned for Shortest time and for Shortest distance. All four pairs answer exactly the same: E14 one Shortest time road 241.78 km / 13305 s, order Torino, trail, Susa, Saluzzo, Cuneo; E14 one Shortest distance road 236.808 km / 13755 s, order Torino, Susa, trail, Saluzzo, Cuneo; E14 two both goals road 237.003 km / 13722 s, order Torino, Susa, Sestriere, Fenestrelle, Pinerolo, Saluzzo, Dronero, Cuneo. Every per-stop leg time and leg km is equal, and the drawn roads are equal too: the same number of lines (5 and 7), the same point counts (5807, 6962, 6929) and identical SHA-256 digests of all line coordinates rounded to five decimals (c73588395670ae8b, 929fc0b37a9e3d88, 3d9cfccdda8fa868 on both hosts). Both goals answer a null corners block on the new version.
```

```text
Plan dialog of the new version with Shortest distance or Shortest time selected, read in Chromium at 1440x950: the dialog holds only the question 'What should the planner plan for?', the three goal radios and the buttons; no extra-time question, no surface question and zero number fields are present for either of the two older goals. Correcting my earlier observation about the field: with Most corners selected, Playwright's getByLabel('How much longer than the fastest route may the whole trip take?') finds exactly one element, the number input id 'corner-extra' holding 50, and the input carries a label element with for='corner-extra' whose text is that whole question. The field therefore does have its own label; only aria-label is absent, which is not needed. A percentage outside 0 to 200, an empty field and typed text were still not probed.
```

### E15

met

#### Observations

```text
Plan dialog on trip 'EXAM C' (Start Dronero only, never planned), Chromium 1440x950 and 390x844: the dialog reads 'What should the planner plan for?' above three enabled radios named Shortest distance (checked), Shortest time, Most corners. Picking Most corners adds 'How much longer than the fastest route may the whole trip take?' with a number field showing 50 (min 0, max 200) and the suffix '% more driving time', and 'May the planner use unpaved roads?' with 'Paved only - Paved roads wherever the planner finds one.' (checked) and 'Unpaved allowed - Gravel and dirt roads may be used.'. With Shortest distance or Shortest time selected neither extra question is shown. At 390 px the dialog box is 358 px wide with scrollWidth==clientWidth and scrollHeight==clientHeight (no clipping) and each of the three goal radios was clicked and reported checked.
```

### E16

met

#### Observations

```text
Escape and the disabled button: on trip 'EXAM C' the dialog shows 'Set an End: press E on a place.' and the 'Start planning' button reports disabled=true while 'Cancel' and the X stay enabled. After a mouse click at (3,3)/(4,4) beside the dialog followed by the Escape key, the dialog count went to 0 at 1440x950 and at 390x844, and the trip page afterwards still read 'No plan yet' for EXAM C and the unchanged route for EXAM A: no plan was started. A plain Escape with no outside click also closed the dialog on trips A and B.
```

### E17

met

#### Observations

```text
Escape and the disabled button: on trip 'EXAM C' the dialog shows 'Set an End: press E on a place.' and the 'Start planning' button reports disabled=true while 'Cancel' and the X stay enabled. After a mouse click at (3,3)/(4,4) beside the dialog followed by the Escape key, the dialog count went to 0 at 1440x950 and at 390x844, and the trip page afterwards still read 'No plan yet' for EXAM C and the unchanged route for EXAM A: no plan was started. A plain Escape with no outside click also closed the dialog on trips A and B.
```

### E18

met

#### Observations

```text
Trip 'EXAM B' (Start Pinerolo, End Sestriere) planned Most corners at limit 10 percent, Paved only: the run finished with corners limit_pct 10, baseline_s 3685, extra_pct 0, bends 86, fastest_bends 86 and notes 'No curvier route fits the extra driving time you allowed' and 'A much curvier route needs 25% more driving time than the fastest route.', and the trip page shows both sentences as their own lines under the route figures, with 'total 1h01', the stops and an Export GPX button present: the plan succeeded and shows no error.
```

### E19

met

#### Observations

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

```text
Shapes and exports of trip 'EXAM A' read at GET /api/plan-runs/{id}/geometry and /export.gpx. Each run answers 5 LineStrings (4 kind road, 1 kind track). Turns of at least 45 degrees counted on the drawn road lines: Shortest time 114, Most corners limit 0 125, limit 5 141, limit 50 186 (7598 points), limit 200 186, Paved only limit 50 179 (7460 points, a different shape from the Unpaved allowed run on the Susa and trail drives). In the GPX export of every run the trail track 'EXAM Finestre trail' holds exactly the 7 points of the imported file, first 45.036,7.05 and last 45.0717,7.0533, the same direction as the source file, and the road legs hold 1396 to 2483 points each (real road shapes, not straight lines).
```

### E20

met

#### Observations

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

### E21

met

#### Observations

```text
Trip 'EXAM A' route page at 390 px after the Most corners run at limit 200: the figures line reads 'Most corners . 14% more driving time . 480 corners instead of 282', with 'Road 229.8 km 4h14 . Off-road 4.0 km 0h16' above it and the five stops below. Computed against the same trip's other runs, the plan's road time 15244 s is 14.57 percent above the Shortest time run's 13305 s and 14.75 percent above the limit-0 run's 13285 s, while the corners block names a third fastest-route figure, baseline_s 13306. The shown whole percentage 14 is the figure rounded down, whereas the ruled-out note on the same trip reports 15 percent for a route the limit-50 plan reaches at 14 percent.
```

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

### E22

met

#### Observations

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```

```text
Trip 'EXAM B' (Start Pinerolo, End Sestriere) planned Most corners at limit 10 percent, Paved only: the run finished with corners limit_pct 10, baseline_s 3685, extra_pct 0, bends 86, fastest_bends 86 and notes 'No curvier route fits the extra driving time you allowed' and 'A much curvier route needs 25% more driving time than the fastest route.', and the trip page shows both sentences as their own lines under the route figures, with 'total 1h01', the stops and an Export GPX button present: the plan succeeded and shows no error.
```

### E23

met

#### Observations

```text
Seven plan runs of trip 'EXAM A' (Start Torino, End Cuneo, Included Susa and Saluzzo, Included GPX trail 'EXAM Finestre trail', 3.98 km) read from GET /api/plan-runs/{id}, all status ready. Shortest time: road_s 13305, stops Torino, trail, Susa, Saluzzo, Cuneo, corners block null. Shortest distance: road_s 13755, stop order Torino, Susa, trail, Saluzzo, Cuneo, corners null. Most corners unpaved_allowed at limit 0: road_s 13285, corners limit_pct 0, baseline_s 13306, extra_pct 0, bends 325, fastest_bends 282, note 'A much curvier route needs 15% more driving time than the fastest route.'. At limit 5: road_s 13948, extra_pct 4, bends 379, same note. At limit 50: road_s 15244, extra_pct 14, bends 480, no notes. At limit 200: identical to limit 50 (road_s 15244, bends 480). Most corners paved_only at limit 50: road_s 15054, extra_pct 13, bends 462. The stop order of every Most corners run is Torino, trail, Susa, Saluzzo, Cuneo, the same as the limit-0 run and the Shortest time run, with Start Torino and End Cuneo unchanged, and every run lists all four places and the trail with track_km 3.981.
```
