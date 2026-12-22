# Acceptance brief: closest\-town

## Slices

### S1

##### Covers

P5

P1

```text
On a planned route, Marco presses '+ Start new stint here' after the stop he cares about, so that a stint ends there, and he looks at the dialog.
```

```text
The question 'Add the closest town?' stands at every cut he made and at none other; nothing is asked of the towns service and the stops and the cuts stay exactly as he made them until he answers.
```

```text
I see the question where I cut, and my stints are untouched until I answer it.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

asks about the closest town at every cut\, never for the last stint and never for the Start

```text
the question stayed on a cut Marco has since joined back: this test reads the questions right after the cuts are made
```

###### Obligations


##### Covers

P2

P6

```text
Marco answers yes at the cut after the stop he cares about, and the towns service names five settlements around that stop, two of them with no road near them.
```

```text
At most three towns come back, the nearest first, each with its name and how far it lies from that stop, and neither of the two no road comes near is among them.
```

```text
I see up to three real towns I could drive to, nearest first, each with how far it is.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

Marco is offered the towns near the stop where he cut

```text
the planner measured the road distance instead of the straight line: the scenario's towns are placed so the two agree in order, and the km shown is checked to the kilometre
```

###### Obligations


##### Covers

P1

```text
At the question 'Add the closest town?' on the stint he just cut, Marco answers no.
```

```text
Nothing is asked of the planner, no list appears, and the stops and the cuts stay exactly as he made them.
```

```text
I can say no and my stints stay as I cut them.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

asks nothing and keeps the stints as they are when Marco answers no

```text
a no were remembered or forgotten for that cut: the promise says nothing about asking again, so this test does not pin it
```

###### Obligations


##### Covers

P6

```text
Marco answers yes at a cut and the planner has towns for it.
```

```text
The dialog lists at most three towns, each read as its name and how far it is, for example 'Potes - 12 km', and it adds no stop and saves nothing while he reads them.
```

```text
I read the towns and their distance in the dialog, and nothing of my plan has moved.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

lists at most three towns with their distance when Marco answers yes\, and changes nothing

```text
the distance were rounded up rather than to the nearest kilometre: one of the three towns is given at 18.4 km and read as 18 km
```

###### Obligations


##### Covers

P6

```text
Marco has the list of towns open at a cut and closes it without picking a town.
```

```text
The list goes away and the stops, the cuts and the names stay exactly as they were.
```

```text
I can look at the towns and walk away without changing anything.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

closes the list of towns again and leaves the stints exactly as they were cut

None.

###### Obligations


##### Covers

P2

```text
The towns service names anything from no settlement to forty settlements around the stop of a cut, each of them within the distance the planner searches.
```

```text
Never more than three towns are offered, none of them nearer than the one before it, each of them one of the settlements that were named, and each with how far it lies from that stop.
```

```text
However many towns lie around my stop, I am given the three nearest and in that order.
```

##### Disposition

Tested

tests\/property\/test\_town\_suggestions\.py

at most three towns are offered and the nearest comes first

```text
the planner also dropped a town the road map cannot reach: this reading is of the ordering and the cap alone, and the dropping is read where the road map answers
```

###### Obligations



##### Covers

P12

```text
Marco asks for the towns of the stint that ends at the End he chose, and for the towns at the Start of the trip.
```

```text
Both are refused with a sentence, no town is offered, nothing at all is asked of the towns service, and the trip is exactly as it was.
```

```text
The stint that ends where my trip ends, and my Start, are never offered a town.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

No town is offered for the last stint\, which ends at the End Marco chose

None.

###### Obligations


##### Covers

P8

```text
Marco answers yes at a cut and the towns service names no settlement at all around that stop.
```

```text
The offer comes back empty, told apart from a service that cannot answer, and no stop, no place and no stint changes.
```

```text
When there is no town near my stop, the planner says so and adds nothing.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

The planner finds no town near the last stop of the stint Marco cut

None.

###### Obligations


##### Covers

P8

```text
Marco has switched the planner's town lookup off in the app, and then answers yes at a cut.
```

```text
The planner answers that its town lookup is switched off, in its own sentence and never the one of a service that cannot answer, offers no town, asks the service nothing at all, and the stint stays exactly as it was cut.
```

```text
With the lookup switched off the planner tells me it is off, not that it is broken, and leaves my stint alone.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

The towns lookup is switched off

```text
a planner that answered the sentence of a service that cannot answer, which this row now tells apart from the owner's own choice
```

###### Obligations


##### Covers

P8

```text
Marco answers yes at a cut and nobody answers at the address of the towns service.
```

```text
The same plain refusal that the towns cannot be looked up now, no town offered, and the stint exactly as it was cut.
```

```text
When the towns service is silent the planner says so instead of waiting on me.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

The towns service does not answer

```text
the ten second limit were longer or shorter: a silent address refuses the connection at once, so this scenario reads the outcome and not the limit
```

###### Obligations


##### Covers

P8

```text
Marco answers yes at a cut and the towns service answers something that does not read as towns.
```

```text
The same plain refusal that the towns cannot be looked up now, no invented town, and the stint exactly as it was cut.
```

```text
A broken answer from the towns service never puts a made-up town in my plan.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

The towns service answers something that is not towns

None.

###### Obligations


##### Covers

P8

```text
The towns service has answered that it is busy, and Marco asks for the towns of that cut again straight away.
```

```text
The same plain refusal, and the service is not asked a second time within the minute it asked to be left alone.
```

```text
A busy towns service is left in peace and I am told, instead of my asking being hammered through.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

Marco asks again after the towns service turned him away as busy

None.

###### Obligations


##### Covers

P2

```text
Marco cuts a stint that ends on a trail he drives, and asks for the towns of that cut.
```

```text
The towns around the point where he leaves the trail come back, the nearest three a road reaches, and the trip is exactly as it was before he asked.
```

```text
A stint that ends on a trail is offered towns too, and my trip stays untouched.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

The towns are offered for a stint that ends on a trail

```text
the towns were measured from where Marco enters the trail rather than where he leaves it: the design does not say which end of a trail the night starts at, and this scenario reads the leaving end
```

###### Obligations


##### Covers

P2

```text
Five towns a road reaches lie around the stop of the cut and Marco asks for them.
```

```text
Only the three nearest come back, in that order, and the two farther ones are left out.
```

```text
I am never given a long list to read: the three nearest towns are the offer.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

Only the three nearest towns are offered when more lie near the stop

None.

###### Obligations


##### Covers

P8

```text
Marco answers yes at a cut and the planner has no town for him, either because none lies near or because the towns cannot be looked up now.
```

```text
The dialog says which of the two it is in plain words, adds no stop, and keeps the cuts exactly as he made them.
```

```text
I read in the dialog why there is no town, and my stint is untouched.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

says in plain words that no town lies near the stop\, and adds no stop

None.

###### Obligations


##### Covers

P8

```text
The towns service takes longer than the ten seconds the planner allows it.
```

```text
The planner stops waiting at ten seconds and gives the same plain refusal.
```

```text
A slow towns service never leaves me waiting at the cut.
```

##### Disposition

NotTested

```text
The ten second limit itself is the adapter's own reading of the service, whose contract test (T2, tests/contract/nearby_towns) is not a support of this value; at this value the same outcome is read from a service nobody answers at. A scenario that waits ten seconds would also break the suite's time budget.
```

DESIGN owner of T2

##### Covers

P2

```text
Marco asks for the towns of a cut while the towns service answers anything it can: no settlement, up to ten of them, or that it cannot answer at all.
```

```text
The cut is answered every time, with its towns or with the plain sentence that they cannot be looked up now, and the whole public reading of the trip, its places, its route, its stints, its revision and how many plans it holds, is the same after the answer as before it.
```

```text
Asking what towns are near my cut never moves anything in my trip, whatever the service says.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

offering towns at a cut leaves the trip exactly as it was

```text
the planner changed something a reader cannot see: this reading is the public one, the places, the route, the stints, the revision and the plan count
```

###### Obligations



##### Covers

P2

```text
Marco answers yes at the cut after the stop he cares about and the planner looks the towns up.
```

```text
One request leaves the house, carrying the point of that stop and how far around it to look and nothing else: no trip name, no place name, no item of the trip and no second point; and no line the planner writes down holds that point.
```

```text
Only where I want to sleep goes out, and even that is not written down.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

Marco is offered the towns near the stop where he cut

```text
the planner wrote the point into a file of its own instead of its log: what is read here is the request that left the house and the lines the planner wrote while it answered
```

###### Obligations

None.

##### Covers

P8

```text
Marco answers yes at a cut, the towns service names five settlements, and the road map comes near none of them.
```

```text
The offer comes back empty, and the dialog says that the planner found no town near the last stop of this stint, not that it cannot look towns up now, and no stop, no place and no stint changes.
```

```text
When every town near me has no road, the planner tells me there is none near the last stop of that stint rather than pretending it is broken.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

No town is offered when a road comes near none of the towns around the stop

```text
the dialog showed that sentence for a service that cannot answer too: the two sentences are read apart in the dialog's own cases
```

###### Obligations


##### Covers

P2

```text
The towns service answers as it does today: settlements as single points and as areas with their centre, rows whose name or place cannot be read, and answers that are not settlements at all.
```

```text
Every settlement that can be read comes back as a town with its name and where it lies, in the order the service gave them; a row without a readable name or point is left out; and anything that cannot be read as settlements is the one sentence that the towns cannot be looked up now.
```

```text
The planner keeps offering me towns when the map service changes its answers, and never shows me a half-read one.
```

##### Disposition

Tested

tests\/contract\/nearby\_towns\/test\_recorded\_town\_answers\.py

a recorded answer is read into the towns it names with their points

```text
the live service changed its shape since these answers were recorded: they are replayed, so only a new shape would be read here
```

###### Obligations


### S2

##### Covers

P3

P7

```text
Marco cuts his route after the lake, asks for the closest town and picks the nearest one he is offered
```

```text
The town is the last stop of that stint in the itinerary, a place of the trip, a numbered stop on the map and the last waypoint of the stint file, each marked as added by the planner, and every other stop and place stays his own
```

```text
I end my stint in a town where I can sleep, and I can tell it from the places I entered myself
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_marco\_ends\_his\_first\_stint\_in\_the\_town\_he\_picked

```text
the planner stored the town but left it out of the stint file, which the last waypoint of that file would have to be the town for
```

###### Obligations


##### Covers

P10

P13

```text
Marco picks the town offered at the cut that ends his first stint
```

```text
That stint holds the 20 km road into the town in its km and its time, the first road of the next stint is the 100 km measured from the town, the route still reads up to date and the trip history holds no new plan
```

```text
I see at once what the night in the town costs me in km and time, and nothing of my route has to be planned again
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_marco\_ends\_his\_first\_stint\_in\_the\_town\_he\_picked

```text
the planner measured the next road from the stop before the town, which the first road of the next stint being the road from the town rules out
```

###### Obligations


##### Covers

P10

```text
Marco, whose first stint already ends in a town the planner added, cuts again after the trail and picks a town for that night too
```

```text
The second town ends the second stint, the first town stays at its own cut, the trip history holds no new plan and the route still reads up to date
```

```text
I can pick a town for every night I cut, and each stays where I put it
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_marco\_picks\_a\_town\_for\_his\_second\_night\_too

```text
the second pick moved the first town to the new cut, which the first town still ending stint 1 rules out
```

###### Obligations


##### Covers

P10

```text
Marco picks a town from a Split into stints dialog he opened before the route was planned again
```

```text
He reads that a newer route exists and that stints can be changed on the latest route only, no town is added to either route, and his trip is exactly as it was
```

```text
A town I pick on a route that is no longer the newest is refused with a plain sentence, and nothing is changed behind my back
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_no\_town\_is\_added\_when\_a\_newer\_route\_exists

```text
the planner refused the pick but had already added the place to the trip, which the unchanged reading of the whole trip rules out
```

###### Obligations


##### Covers

P3

```text
Marco picks a town while Giulia has saved other stints on her phone since his dialog opened
```

```text
He reads that the stints were changed elsewhere and should be opened again, no town is added and no stint is saved
```

```text
When somebody else has changed the stints, my pick is refused and nothing of my trip is half written
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_no\_town\_is\_added\_when\_the\_stints\_changed\_elsewhere

```text
the planner saved the stints and refused only the town, which the unchanged reading of the whole trip rules out
```

###### Obligations

None.

##### Covers

P3

```text
A request names the stint that ends at the End Marco chose and asks for a town there
```

```text
The request is refused with the sentence of a refused request, no stop and no place is added, and the trip is exactly as it was
```

```text
The planner never offers me a town for the last stint, which ends at the End I chose, and nothing can put one there
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_no\_town\_can\_be\_picked\_for\_the\_last\_stint

```text
the planner refused the row but asked the towns service first, which this scenario does not read and the offer scenarios of the first slice do
```

###### Obligations

None.

##### Covers

P3

```text
A request names a row that is a stop of the route but not a cut of the stints it saves
```

```text
The request is refused with the sentence of a refused request, no stop and no place is added, and the trip is exactly as it was
```

```text
A town can only be added to a night I cut myself
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_no\_town\_can\_be\_picked\_at\_a\_row\_marco\_did\_not\_cut

```text
the planner took the row and saved a cut there as well, which the unchanged reading of the whole trip rules out
```

###### Obligations

None.

##### Covers

P3

P10

```text
Marco picks a town the road map can find no road to
```

```text
He reads that the road to the town cannot be worked out now, no town is added, the stints are not saved and the stint stays exactly as it was cut
```

```text
When the planner cannot work out the road to the town it says so and leaves my stint alone
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_no\_town\_is\_added\_when\_the\_road\_cannot\_be\_worked\_out

```text
the planner added the town with no road at all, which the unchanged reading of the whole trip rules out
```

###### Obligations

None.

##### Covers

P3

```text
Towns are held against the cuts of any split, over routes of 2 to 40 stops with 1 to 12 cuts and up to 12 towns picked at cuts inside and outside that split
```

```text
A route holds at most one town for a cut and only for a cut of the split that was saved, every other set of towns being refused
```

```text
A night the planner added never appears at a cut I did not make, and never twice at one cut
```

##### Disposition

Tested

tests\/property\/test\_planned\_towns\.py

test\_a\_route\_holds\_one\_town\_at\_most\_for\_each\_cut\_the\_owner\_saved

```text
a town whose cut was removed is dropped quietly instead of refused, which the edge cases of the same law pin
```

###### Obligations



##### Covers

P3

```text
The cuts of a route of 2 to 40 stops are read as the rows the owner sees them at and back, with a town on any subset of them
```

```text
Every cut reads back as the row that was stored, and no stint ever starts at a town the planner added
```

```text
My stints mean the same thing wherever they are read, however many towns the planner added
```

##### Disposition

Tested

tests\/property\/test\_planned\_towns\.py

test\_a\_cut\_reads\_back\_as\_the\_row\_that\_was\_stored

```text
a cut is shifted onto its own town row, which the second observation of the same test rules out
```

###### Obligations



##### Covers

P3

P10

```text
The towns of a route are woven into its stored stops, over routes of 2 to 40 stops with their roads, trails and visits and a town on any subset of the cuts
```

```text
Every stored stop keeps its place and its order, exactly one row is added for each town, and the stint totals add up to the route total
```

```text
Adding a night never moves or loses a stop I entered, and my stints still add up to the whole trip
```

##### Disposition

Tested

tests\/property\/test\_planned\_towns\.py

test\_weaving\_keeps\_every\_stop\_and\_leaves\_the\_stints\_adding\_up

```text
the town row is added but the totals after it are not worked out again, which the stint totals adding up to the route total rules out
```

###### Obligations



##### Covers

P13

```text
Marco presses the button that adds the town offered at the cut ending his first stint, in the Split into stints dialog
```

```text
The dialog sends the pick with the stints it holds and the version it opened with, then shows the town as the last row of that stint with the stint total holding the road to it and the next stint measured from the town
```

```text
The moment I pick the town my stint shows its new time, with no plan and no waiting
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

sends the pick with the stints it holds and shows the stint ending in the town at once

```text
the dialog reads the whole route again instead of taking the answer of the pick, which the single call this test counts rules out
```

###### Obligations

None.

##### Covers

P3

```text
The itinerary shows a route whose third stop is a town the planner added
```

```text
That row says it was added by the planner and every stop Marco entered himself says nothing of the kind
```

```text
In my itinerary I see at a glance which stop the planner added for me
```

##### Disposition

Tested

web\/src\/lib\/Itinerary\.test\.ts

marks the stop the planner added and leaves every stop Marco entered himself unmarked

```text
every row carries the mark, which the unmarked rows of the same test rule out
```

###### Obligations

None.

##### Covers

P10

```text
The stint figures are worked out for a route that holds a town the planner added, with 20 minutes of road into it and 2h00 on from it
```

```text
The stint that ends at the town holds that road in its total, the next stint is measured from the town, and the stints still add up to the route total, where a stint left with no total of its own breaks that sum instead of counting as nothing
```

```text
The figures beside my stints count the drive to the town I sleep in
```

##### Disposition

Tested

web\/src\/lib\/stintLayout\.test\.ts

holds the road into the town in the total of the stint it ends\, and starts the next stint there

```text
the town row is counted twice, which the stints adding up to the route total rules out
```

###### Obligations

None.

##### Covers

P3

P7

```text
Marco cuts his route after the lake in the browser, answers the town question, picks the town offered and presses Save stints, against the running planner
```

```text
The town is the last row of that stint in the dialog and then in the itinerary, marked as added by the planner, and the planner answers it among the places of the trip with the same mark
```

```text
On my own screen the town I pick becomes the end of my stint and joins my trip
```

##### Disposition

Tested

tests\/e2e\/closest\-town\.spec\.ts

Marco ends his first stint in the town he picked for the night

```text
the browser shows the town without the planner having stored it, which reading the places of the trip from the planner rules out
```

###### Obligations

None.

##### Covers

P3

```text
The dialog shows a route that already holds a town the planner added at the cut ending the first stint
```

```text
No new stint can be started between the last stop Marco entered and the town the planner added for that night, while every stop he entered himself can still start one
```

```text
I cannot cut a stint in the middle of the night the planner added for me
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

offers no new stint above the row of a town the planner added

```text
no cut is offered anywhere, which the count of the cuts still offered rules out
```

###### Obligations

None.

##### Covers

P13

P10

```text
Marco picks the town offered at the cut ending his first stint, in the Split into stints dialog
```

```text
Of the figures the dialog shows, the two that read as stint totals are stint total 4h20 for the stint that now ends in the town and stint total 4h00 for the next one, worked out from the route the pick answered; the figures the dialog also writes beside every stop row are not the ones read here.
```

```text
The stint totals beside my stints change the moment I pick the town, and the next stint starts there
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

holds the road into the town in the figures of the stint it ends\, and the next stint starts there

```text
the dialog keeps the totals it had before the pick, which the two new stint totals rule out; the figures beside each stop row are not observed here, and the stint layout case and the stop row cases own them
```

###### Obligations

None.

##### Covers

P3

```text
Marco picks a town in the dialog and the planner answers that the road to it cannot be worked out
```

```text
The sentence stands in the dialog as an alert, the stops and the cut stay exactly as Marco made them and the page is handed no new stints
```

```text
When the road to the town cannot be worked out I read why, and my split is still as I made it
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

says in plain words that the road to the town cannot be worked out\, and adds no stop

```text
the dialog closed and lost the split on the refusal, which the stops and the cut it still shows rule out
```

###### Obligations

None.

##### Covers

P15

```text
The road map has lost the road from Lago del Moncenisio on to the stop the next stint starts at, and Marco deletes the town
```

```text
He is told that the road to the town cannot be worked out now, the town stays the last stop of its stint, and the places, the stints, the revision and History are exactly as they were
```

```text
When the planner cannot measure the drive again it keeps the plan Marco has instead of giving him a wrong one
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

No town is deleted when the road that takes its place cannot be worked out

```text
the planner opens the transaction first and rolls it back, which Marco cannot tell from a refusal before it opens
```

###### Obligations


##### Covers

P15

```text
A place Marco entered himself, Lago del Moncenisio, is deleted as a town of the route that holds the town Bardonecchia
```

```text
The planner answers that the route holds no such town, the place stays in the list, Bardonecchia is still the last stop of stint 1, and nothing of the trip changes
```

```text
A place Marco entered himself is never removed by the delete the planner uses for its own towns
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

A place Marco entered himself is never deleted as a town of his route

```text
the planner answers the same refusal to every town delete, which the delete of a town it did add rules out
```

###### Obligations


##### Covers

P15

```text
A town is picked at one cut of a route of 3 to 12 stops with up to 4 cuts and then deleted, over 100 generated routes and the named shapes a cut takes
```

```text
The route, the figures of every stint and the rows its cuts start at read exactly as they do on the same route with that town never picked, that route being built on its own rather than played back
```

```text
Deleting a town leaves the plan of Marco as if he had never picked it
```

##### Disposition

Tested

tests\/property\/test\_planned\_towns\.py

deleting a town leaves the route as if it had never been picked

```text
the planner works the road back out and lands on the stored figure by chance on these routes
```

###### Obligations


##### Covers

P15

P16

```text
Marco has picked the town Bardonecchia for the night at the cut after Lago del Moncenisio, and he deletes it in the place list of his trip
```

```text
Bardonecchia is gone from the place list and from that stint at once: stint 1 ends at Lago del Moncenisio again and shows its km and its time without the town, the first road of the next stint is measured from Lago del Moncenisio again, the file of that stint ends at Lago del Moncenisio, every place Marco entered himself is unchanged with its Excluded state, the cuts read back exactly as Marco saved them when he picked the town, at the rows of the route as it now reads with the town row gone, the route still reads up to date, the shown route is still the latest and History shows no new plan
```

```text
Marco removes a town he no longer wants and his stint ends at his own stop again at once, with nothing to plan again
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

Marco deletes the town he picked and ends his stint at his own stop again

```text
the planner keeps the deleted town on a stored run it no longer shows, which a reading of the latest route cannot see
```

###### Obligations



##### Covers

P15

```text
The place list of a planned trip shows the row of a town the planner added, and Marco presses its bin and answers yes
```

```text
The row reads added by the planner and carries the bin alone, with no Excluded switch and no Start or End disc; the bin asks Remove? in place, calls nothing until Marco answers yes, and then hands the removal up once
```

```text
Marco sees which row the planner added, can delete it after one question, and cannot switch it out of the plan or make it the Start or the End
```

##### Disposition

Tested

web\/src\/lib\/TripRow\.test\.ts

a town the planner added carries the mark and the bin alone while the trip is planned

```text
the row draws the bin for every place while the trip is planned, which the read-only case of the list rules out
```

###### Obligations


##### Covers

P15

```text
A planned trip holds a town the planner added beside the places Marco entered himself, and he deletes the town in the place list
```

```text
The planner row is the one row of the planned trip that draws a button, the bin, every other row draws none, and the removal is handed up with that item as it already is
```

```text
The place list of a planned trip stays read-only except for the towns the planner added, which Marco can delete
```

##### Disposition

Tested

web\/src\/lib\/TripList\.test\.ts

the bin of the planner row is drawn alone while the trip is planned

```text
the page sends the delete of a planner town to the place delete of the catalog, which this list cannot see
```

###### Obligations


##### Covers

P3

P7

```text
Marco picks the nearest town offered at the cut that ends his first stint, holding the split he made and the version his dialog opened with
```

```text
The town is the last stop of that stint, reached by the road into it, the first road of the next stint is measured from the town, the split Marco holds is saved, and the town is one more place of his trip carrying the planner's mark
```

```text
I end my stint in the town I picked, and the town is in my place list, told apart from the places I entered myself
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

the town Marco picks is the last stop of that stint with the road into it

```text
the planner stored the town as a place Marco entered himself
```

###### Obligations

None.

##### Covers

P10

P13

```text
Marco picks a town at the cut that ends his first stint and reads his trip back
```

```text
The km and the time of that stint hold the road into the town, History holds the same one plan it held before and the trip revision is the one it had, so the route stays up to date
```

```text
My stint shows what the night costs me in km and time, my route is still up to date and History gets no new plan
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

picking a town adds no plan and leaves the trip revision where it was

None.

###### Obligations


##### Covers

P3

```text
A pick arrives on a route with no itinerary, on a route a newer one has replaced, with a version other than the stored one, with a split the rules refuse, at a row that is no cut of that split, or with a road the map cannot work out
```

```text
Each is refused with its own sentence and its own code, and the itinerary, the split, the towns, the places and the plans of the trip read exactly as they read before
```

```text
When the planner cannot add the town I picked it tells me why, and nothing of my trip is touched
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

a pick is refused with the code the split itself is refused with

```text
the planner wrote the place of the town and then refused the stints
```

###### Obligations

None.

##### Covers

P15

P16

```text
Marco deletes the town the planner added to his first stint from the place list of his planned trip
```

```text
The stint ends at his own stop again by the road the route drove before, the town leaves the place list while every place he entered himself stays Included as it was, the cut he made reads back at the row it was saved at, and no plan and no revision is added
```

```text
The night I no longer want leaves my trip without touching my own places, my cuts or my route
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

deleting the town takes its place out of the trip and leaves Marco\'s own places

None.

###### Obligations


##### Covers

P15

```text
The same town is made as a place the planner added at a cut and as a place Marco entered himself
```

```text
The place the planner added carries the mark, Included and with no role in the trip, the place Marco entered carries none, and a town with no name is refused with the same sentence a place with no name is
```

```text
In my place list I can always tell a town the planner added from a place I entered myself
```

##### Disposition

Tested

tests\/unit\/domain\/catalog\/test\_poi\.py

a town the planner adds carries its mark and a place Marco enters carries none

None.

###### Obligations

None.

##### Covers

P3

```text
A trip stored before this release, with its places, its trail, its route and the split the owner saved, is upgraded to the release that adds the towns, and then rolled back
```

```text
The upgrade adds the table of the towns of a route and the mark on a place and nothing else, every place stored before reads as a place the owner entered himself, and the trip, its places, its routes and its split are unchanged; the rollback removes exactly that table and that mark and keeps everything else, the split included
```

```text
After the update my trip, my places and my cuts are exactly as I left them, and none of them is shown as added by the planner
```

##### Disposition

Tested

tests\/integration\/migrations\/test\_alembic\_round\_trip\.py

the release adds the towns of a run and the mark on every place\, and its rollback drops exactly them

```text
the update marked every place stored before as added by the planner
```

###### Obligations

None.

##### Covers

P3

P15

```text
A trip holding a town the planner added is rolled back to the release before the towns
```

```text
What the rollback says it loses is what happens: the town is no longer a stop of any stint while the place it became keeps its row in the trip beside every place the owner entered, and the rollback names the pre-migration copy as the way to keep the nights
```

```text
If the planner is rolled back I lose the nights it suggested, never a place of my trip, and I am told so beforehand
```

##### Disposition

Tested

tests\/integration\/migrations\/test\_alembic\_round\_trip\.py

the rollback loses every town the planner added and keeps its place\, as it says

None.

###### Obligations

None.

### S3

##### Covers

P11

P14

```text
Marco cut his route after the lake and after the trail, the planner added the closest town as the last stop of the first stint, and he then joined that stint back into the next one and saved the stints.
```

```text
Read back from the planner: the town is gone from the itinerary, gone from the places of the trip and in no stint file; the file of the joined stint ends at the last place Marco entered himself and its last track is his own trail; the cut he kept is still cut after that stop; the route still reads up to date and History holds no new plan.
```

```text
A night Marco no longer needs leaves no stop behind in his plan.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_join\_back\.py

test\_a\_night\_marco\_no\_longer\_needs\_leaves\_no\_stop\_behind

```text
the planner cleared every town of the route on any save instead of the town of the cut that is gone
```

###### Obligations



##### Covers

P11

```text
Marco picked a town for each of his two nights and then joined the first stint back into the next one and saved the stints.
```

```text
The town of the cut he joined back is gone from the itinerary and from the places of his trip, while the town of the cut he kept is still the last stop of that stint, still a place of his trip and still marked as added by the planner, and the route is still cut after it.
```

```text
Only the night Marco gave up goes away; the night he still wants stays exactly where he picked it.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_join\_back\.py

test\_the\_town\_of\_the\_cut\_marco\_keeps\_stays

```text
the planner kept a town whose cut is gone as long as it also kept the other one
```

###### Obligations


##### Covers

P11

```text
With a town added for his first night, Marco saves a split the planner refuses, one whose new stint starts right after the Start.
```

```text
The planner answers the plain sentence that the first stint needs a stop after the Start, the town is still a place of his trip and still the last stop of its stint, and nothing of the trip, its routes, its stints or its history changed.
```

```text
A split the planner refuses takes no night away: Marco loses nothing by trying.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_join\_back\.py

test\_a\_split\_the\_planner\_refuses\_takes\_no\_night\_away

```text
the save deleted the nights of the cuts that are gone before it checked the rules, as long as that refusal happens to come first
```

###### Obligations


##### Covers

P11

```text
Over routes of 2 to 40 stops cut up to 12 times, with a town picked at any subset of those cuts, the route is asked which towns a newly saved split keeps and which places go with the rest, including the shapes a join back takes: no town, nothing joined back, everything joined back, one cut of two joined back, and a cut the save adds.
```

```text
The towns kept are exactly those of the cuts the saved split still holds, the places answered are exactly those of the other towns, and what is kept is always a set of towns that saved split can hold.
```

```text
Whatever Marco cut and whatever he joins back, he never reads a night at a row he did not cut and never keeps a place he cannot explain.
```

##### Disposition

Tested

tests\/property\/test\_planned\_towns\.py

test\_a\_saved\_split\_keeps\_the\_towns\_of\_its\_own\_cuts\_and\_loses\_the\_others

```text
the answer kept a town of a cut that is gone whenever the saved split holds no cut at all
```

###### Obligations


##### Covers

P11

```text
The save of the stints is asked to store a split that no longer holds the cut one of two added towns was picked for, on a trip that also holds a place Marco entered himself.
```

```text
The town of the cut that is gone and the place it became are both gone when the one transaction commits, the other town and every place Marco entered are untouched, the stints are stored at the next version, and the stints answered back read at the rows of the route as it now reads, one night shorter.
```

```text
The night and its place leave together the moment Marco saves, so his place list and his itinerary never disagree.
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_run\_stints\_service\.py

test\_a\_save\_whose\_split\_drops\_a\_cut\_loses\_that\_night\_and\_its\_place\_and\_keeps\_the\_other

```text
the save deleted the town but left its place in the trip, or wrote them in two transactions
```

###### Obligations



##### Covers

P11

```text
The same save is asked for the split it already has, and then for a split at a version other than the stored one.
```

```text
The split it already has keeps both towns and both places and only moves the version; the save at the wrong version answers its own sentence and leaves every town, every place and every stint exactly as they were.
```

```text
Saving the stints Marco already has, or saving them too late, never costs him a night.
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_run\_stints\_service\.py

test\_a\_save\_that\_keeps\_its\_cuts\_keeps\_every\_night\_and\_every\_place and test\_a\_refused\_save\_loses\_no\_night\_and\_no\_place

```text
the save never deleted a town at all
```

###### Obligations


##### Covers

P11

```text
In Split into stints, on a route whose first stint ends in a town the planner added, Marco reads the join back line of that cut.
```

```text
The line names the town that goes back with the cut.
```

```text
Marco sees which night he gives up before he gives it up.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

names on the cut line the town that goes back with the cut

```text
the line named a town on every cut, whatever that cut ends with
```

###### Obligations

None.

##### Covers

P11

```text
Marco presses the join back of the cut his night sits at and then Save stints.
```

```text
The town row leaves the itinerary the dialog shows at once, and the save sends the split without that cut, at the version the dialog opened with.
```

```text
What Marco reads on the screen is what he saves.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

drops the row of the town with the cut it belonged to\, and saves the split without that cut

```text
the dialog kept the town row until the planner answered the save
```

###### Obligations

None.

##### Covers

P14

```text
On the page of his trip, Marco picks the closest town at a cut and then opens his trip again.
```

```text
The list of his places shows the town with its planner mark, with no reload of the page and no new plan started.
```

```text
The night the planner added is one of Marco places as soon as he picks it.
```

##### Disposition

Tested

web\/src\/lib\/WorkspacePage\.test\.ts

lists the town the planner added as soon as the owner picks it\, marked as the planner added it

```text
the page read its places again only because something else on it asked for a reload
```

###### Obligations

None.

##### Covers

P11

```text
On the page of his trip, Marco joins that stint back, saves the stints and opens his trip again.
```

```text
The list of his places no longer shows the town, his own places are all still there, no reload of the page was needed and no new plan started.
```

```text
Marco list of places always agrees with the route the planner answered.
```

##### Disposition

Tested

web\/src\/lib\/WorkspacePage\.test\.ts

takes the town out of the list when the owner joins that stint back and saves the stints

```text
the page read its places again only because something else on it asked for a reload
```

###### Obligations

None.

### S4

##### Covers

P12

P1

```text
Routes of one stint, of two stints and of four stints are opened in Split into stints.
```

```text
A route of one stint asks nothing at all, a route cut once asks at the first stint only, and a route cut three times asks at the first three and never at the fourth.
```

```text
Marco is asked about a town exactly where he cut, and never for the stint that ends where he chose to end.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

asks about the closest town at every cut\, never for the last stint and never for the Start

None.

###### Obligations




##### Covers

P15

P16

```text
Marco deletes, in his place list, a town the planner added to a trip that also holds places of his own.
```

```text
The trip revision read before equals the one read after, History holds the same number of plans with the same route shown, every place of his own is still listed with its Excluded state, and the cuts read back exactly as Marco saved them when he picked the town, at the rows of the route as it now reads.
```

```text
Deleting a suggested night costs Marco nothing: no new plan, no change to his own places and the cuts he made still his.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

test\_marco\_deletes\_the\_town\_he\_picked

None.

###### Obligations





##### Covers

P15

```text
A town picked at the first row a cut may sit at and at the last one, at the only cut of a route with one cut, and at a cut of a route that already holds a town at another cut, each then deleted.
```

```text
The itinerary, the figures of every stint and the saved cuts read exactly as they do for the same route with that town never picked.
```

```text
However Marco cut his route, deleting a suggested night leaves it as if he had never been offered one.
```

##### Disposition

Tested

tests\/property\/test\_planned\_towns\.py

test\_the\_delete\_undoes\_the\_pick\_at\_the\_shapes\_a\_cut\_takes

None.

###### Obligations


##### Covers

P4

```text
The import contracts of the planner are run over the whole source tree while this change is in.
```

```text
Every general law still holds: adapters depend on application and application on domain and never the other way, the domain holds no framework and no logging, the application reaches the towns service and the road map through their ports only, each adapter package stands alone, and the modules meet through their facades.
```

```text
The planner keeps the shape that lets it be changed safely, so a new town or a new screen cannot quietly tangle it.
```

##### Disposition

Tested

tests\/ci\/test\_repo\_hygiene\.py

test\_import\_contracts\_hold

None.

###### Obligations


##### Covers

P3

P4

```text
The document the planner serves is compared with the recorded one, the two town operations and the two marks included.
```

```text
They are the same, so the web app and the planner cannot drift apart across a release.
```

```text
Marco's screens and his planner stay in step: what one offers, the other serves.
```

##### Disposition

Tested

tests\/contract\/http\/test\_openapi\_snapshot\.py

test\_openapi\_matches\_the\_snapshot

None.

###### Obligations


##### Covers

P4

```text
Any trip cut into one to eight stints with a town the planner added on any subset of those cuts, spread over the routes it has stored, places of Marco's own beside them and the Start either set or off, with a plan asked for.
```

```text
Afterwards no route of the trip holds a town the planner added and the trip holds no place of one, whether the plan started or was refused for a missing anchor; a trip the planner added nothing to is left exactly as it was, and every place Marco entered himself is still where he put it, the one at the very spot a town stands at included.
```

```text
Whatever Marco's trip holds when he asks for a plan, the nights the planner suggested are gone from every route and his own places are not.
```

##### Disposition

Tested

tests\/unit\/application\/planning\/test\_plan\_request\_clears\_towns\.py

test\_a\_plan\_leaves\_no\_town\_and\_no\_planner\_place\_whatever\_the\_trip\_holds

```text
the planner cleared the towns of every trip instead of this one, were the second trip of the reading not watched beside it
```

###### Obligations





##### Covers

P4

P9

```text
Marco's route is cut into three stints and the planner has added a town to two of those cuts; he changes his trip and presses Plan the route.
```

```text
The new route holds only the places he entered himself, his place list holds no place the planner added, and no route of his trip still holds one.
```

```text
Planning again gives Marco a route made of his own places, and the towns the planner suggested are gone from his list and from every route.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_replan\.py

test\_planning\_again\_leaves\_marco\_with\_the\_places\_he\_entered\_himself

```text
the planner deleted the places of the towns but left a town held against an earlier route, which only the generated reading of every route catches
```

###### Obligations


##### Covers

P4

```text
With a town the planner added at two cuts, Marco takes the Start off his trip and presses Plan the route.
```

```text
He is told to set the Start before calculating, no new route is made, and the towns and their places are cleared just the same.
```

```text
A press the planner refuses makes no route and still leaves Marco's list free of the towns it had added.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_replan\.py

test\_a\_plan\_the\_planner\_refuses\_clears\_the\_towns\_just\_the\_same

None.

###### Obligations



##### Covers

P4

```text
Marco enters a place of his own at the very spot a town the planner added stands at, then changes his trip and presses Plan the route.
```

```text
His own place is still in his list, where he put it, and only the places marked as added by the planner are gone.
```

```text
Marco keeps every place he entered himself, even one at a spot the planner had suggested.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_replan\.py

test\_a\_place\_marco\_entered\_where\_a\_town\_stands\_stays

None.

###### Obligations



##### Covers

P9

```text
The sentence the planner shows before it plans again is read for a route of three stints with two towns the planner added, for one of two stints with one town, and for one with no town.
```

```text
It names the stints and the towns the planner added and says they will be cleared; with no town it reads as it does today, and with no stint it says nothing.
```

```text
Marco reads in one line what planning again will clear: his stints and the nights the planner suggested.
```

##### Disposition

Tested

web\/src\/lib\/stintLayout\.test\.ts

clearedLine with the towns the planner added

None.

###### Obligations

None.

##### Covers

P9

```text
Marco is on the step that builds his trip, with a route of three stints holding two towns the planner added, and looks at Plan the route.
```

```text
The line beside Plan the route says that the three stints and the two towns the planner added will be cleared.
```

```text
Before Marco plans again he is told, where he presses, that the nights the planner suggested go with his stints.
```

##### Disposition

Tested

web\/src\/lib\/PlanPanel\.test\.ts

says beside Plan the route that the towns the planner added will be cleared with the stints

None.

###### Obligations

None.

##### Covers

P9

```text
Marco looks at the card of a route that is out of date, cut into three stints with two towns the planner added.
```

```text
The same line under Plan the route on the route card says that the three stints and the two towns the planner added will be cleared.
```

```text
Wherever Marco presses Plan the route, he reads the same warning about the nights the planner suggested.
```

##### Disposition

Tested

web\/src\/lib\/RouteCard\.test\.ts

says under Plan the route that the towns the planner added will be cleared with the stints

None.

###### Obligations

None.

##### Covers

P9

```text
Marco opens what the planner wants him to check on a route of three stints holding two towns the planner added, and reads it beside Search again.
```

```text
The same line says that the three stints and the two towns the planner added will be cleared.
```

```text
Searching again from the check tells Marco the same thing as Plan the route: the nights the planner suggested go too.
```

##### Disposition

Tested

web\/src\/lib\/CheckDialog\.test\.ts

says beside Search again that the towns the planner added will be cleared with the stints

None.

###### Obligations

None.

##### Covers

P4

```text
The place list of the trip on the page holds a town the planner added beside the places Marco entered himself, and he presses Plan the route.
```

```text
Once the new route is the one the page reads, the list holds the town no more and every place Marco entered himself is still in it.
```

```text
On the page where Marco reads his places, the nights the planner suggested are gone as soon as he has planned again.
```

##### Disposition

Tested

web\/src\/lib\/WorkspacePage\.test\.ts

takes the town the planner added out of the list when the owner plans the route again

```text
the page read its list again for some other reason than the plan, which this case cannot tell from the plan trigger
```

###### Obligations


##### Covers

P4

```text
The route on show holds a night the planner added between the stops Marco entered himself, and he presses Plan the route; the planner refuses the plan because the trip has no Start.
```

```text
The refusal stands in plain words, and the route Marco goes on reading holds the night no more, while every stop he entered himself is still in it.
```

```text
Even when the planner cannot plan, the nights it suggested are gone from the route I read; it never shows me a night that no longer exists.
```

##### Disposition

Tested

web\/src\/lib\/PlanPanel\.test\.ts

takes the night the planner added out of the route on show when the plan is refused

```text
the panel reads the route again on every press, cleared or not, which this case cannot tell from reading it because the press cleared the nights
```

###### Obligations


### S5

##### Covers

P17

P18

```text
On a trip with a ready route the owner opens the Road map screen and switches the planner's town lookup off.
```

```text
The planner keeps the choice and the screen reads back that the lookup is off, with nothing asked of the towns service for setting it.
```

```text
I switch the town lookup off in the app itself, and the screen shows me it is off.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_switch\.py

test\_marco\_switches\_the\_town\_lookup\_off\_in\_the\_app

```text
the planner answers the choice it was asked for instead of the choice it kept, which the restart scenario and the repository observations then fail on
```

###### Obligations


##### Covers

P18

P17

```text
With the town lookup switched off in the app, the owner cuts his route after a stop and the cut asks the planner about the towns of that cut.
```

```text
The cut is answered the off outcome, which is not the sentence of a service that cannot be reached, and the towns service receives no request at all; no stop, stint, place, route or plan of the trip changes.
```

```text
While the lookup is off, my cut tells me nothing about towns and nothing about my stop leaves the house.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_switch\.py

test\_a\_cut\_asks\_nothing\_about\_towns\_while\_the\_lookup\_is\_off

```text
a planner that decided at start-up would pass had it started after the switch was set; the scenario sets the switch while the planner runs, so it cannot
```

###### Obligations


##### Covers

P18

```text
The owner has the town lookup switched off and cuts his route in the Split into stints dialog.
```

```text
The cut shows no question about towns and no message about towns at all, and the dialog asks the planner nothing about that stop.
```

```text
A cut says nothing about towns while I have the lookup off: no question for me to answer and no notice.
```

##### Disposition

Tested

web\/src\/lib\/StintsDialog\.test\.ts

StintsDialog with the town lookup switched off asks nothing about towns at a cut and asks the planner nothing about that stop

None.

###### Obligations


##### Covers

P17

```text
The owner switches the town lookup off in the app and the planner is restarted on the same home server, which was installed with the lookup on.
```

```text
The screen still shows the lookup off after the restart, and the start-up of the restarted planner asked the towns service nothing.
```

```text
My choice is still as I left it after a restart, until I switch it back on myself.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_switch\.py

test\_the\_lookup\_is\_still\_off\_after\_the\_planner\_restarts

```text
the choice is kept only in the memory of the process, which this restart of the same planner would catch, and the repository observation catches on disk
```

###### Obligations


##### Covers

P17

P18

```text
After a restart with the lookup off, the owner switches the planner's town lookup back on in the app and asks for the towns at the cut after his stop.
```

```text
The cut is offered the three nearest towns a road reaches, each with its name and how far it lies, and the screen shows the lookup on.
```

```text
I switch the lookup back on in the app when I want the offers again, and the next cut offers me towns.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_switch\.py

test\_marco\_switches\_the\_lookup\_back\_on\_and\_is\_offered\_towns\_again

None.

###### Obligations


##### Covers

P17

```text
The towns service is reached the two ways anything reaches it, the offer at a cut and the start-up of the planner, with the lookup off, with it on, and with it switched off between two calls while the planner runs.
```

```text
While the lookup is off neither way makes any call at all and the off outcome comes back; while it is on the service is asked exactly once about that one point; a lookup switched off after the planner started stops the very next cut.
```

```text
Nothing about my stops is sent to the towns service while I have the lookup off, however the planner was started and whenever I switched it.
```

##### Disposition

Tested

tests\/unit\/adapters\/geocoding\/test\_switchable\_nearby\_towns\.py

test\_a\_lookup\_switched\_off\_after\_the\_planner\_started\_stops\_the\_very\_next\_call

None.

###### Obligations





##### Covers

P17

```text
The planner is read for the owner's choice with nothing stored on a home server installed with the lookup on and on one installed with it off, with a choice of his own stored either way against a server that says the opposite, and after he has used the switch twice.
```

```text
Nothing stored reads the server's setting, which is only the default of a fresh install; a stored choice, on as well as off, is read back before and after a restart and is never overridden; and two uses of the switch leave one choice, the last one.
```

```text
The switch is mine whichever way I set it: the home server only decides what a fresh install starts with, and the planner keeps the last choice I made.
```

##### Disposition

Tested

tests\/unit\/application\/platform\/test\_town\_lookup\_service\.py

test\_the\_choice\_the\_owner\_stored\_beats\_the\_server\_setting\_before\_and\_after\_a\_restart

```text
a planner that stored nothing at all and answered from memory would pass a single reading, which is why each case is read from a service built again over the same store
```

###### Obligations





##### Covers

P17

```text
The owner's choice is written on the planner's real database, off in one reading and on in the other, and read back by a planner built again on the same folder, with the switch used three times and with a value that is no choice at all offered to it.
```

```text
Each choice is read back from the one row of that setting, a planner nobody has touched the switch of holds no setting at all, three uses leave one row, and anything but on or off is refused with the kept choice untouched.
```

```text
The planner really keeps the choice I made, either way, so it is there after a restart and it can never read back a setting it cannot act on.
```

##### Disposition

Tested

tests\/integration\/adapters\/persistence\/test\_app\_settings\_repository\.py

test\_the\_switch\_the\_owner\_set\_is\_read\_back\_by\_a\_planner\_built\_again\_on\_the\_same\_database

```text
a planner that wrote a row for one of the two choices only, reading the other as nothing stored, which the on reading of this observation fails on
```

###### Obligations


##### Covers

P17

```text
The planner's database is upgraded to the revision that holds the owner's own settings and then downgraded again, with a trip, its places and its routes stored in it.
```

```text
The upgrade adds the settings table with its key and value and touches no table the trip is stored in, a second row for the same setting is refused, the downgrade drops exactly that table and says what it loses, and the trip, its places and its routes are unchanged throughout.
```

```text
Keeping my switch costs me nothing of my trips, and a downgrade tells me it takes the setting back to the home server's.
```

##### Disposition

Tested

tests\/integration\/migrations\/test\_alembic\_round\_trip\.py

test\_0016\_adds\_the\_owner\_settings\_with\_one\_row\_a\_key\_and\_its\_downgrade\_drops\_exactly\_that

None.

###### Obligations


##### Covers

P17

```text
The owner opens the Road map screen, where the planner keeps what it may fetch from outside, and presses the switch of the town lookup.
```

```text
The screen shows the choice the planner kept, in its own box beside the other things the planner fetches from outside, and a press sends the closed choice to the planner once and then shows what it kept.
```

```text
The switch is on a screen of the app I already use for what the planner fetches from outside, and it shows what is really kept.
```

##### Disposition

Tested

web\/src\/lib\/RoadMapPage\.test\.ts

Road map page\: the switch over the town lookup keeps the choice the owner makes on the screen and then shows what the planner kept

None.

###### Obligations


##### Covers

P18

```text
The workspace of a planned trip is opened while the planner has the owner's town lookup off, and the stints dialog it opens is cut.
```

```text
The page reads the switch from the planner and hands it to the cut, so the dialog asks nothing about towns and nothing about that stop is asked of the planner.
```

```text
Wherever I open my stints from, the cut follows the switch I set, not a value the screen made up.
```

##### Disposition

Tested

web\/src\/lib\/WorkspacePage\.test\.ts

Workspace page\: the town lookup the owner switched off opens a cut that says nothing about towns while the owner has the lookup off

None.

###### Obligations


##### Covers

P18

```text
The route panel is opened with the lookup off and with the lookup on, and the stints dialog is opened at a route that is already cut.
```

```text
The cut asks about the closest town while the lookup is on and asks nothing at all while it is off, so the panel passes the owner's choice on rather than deciding for itself.
```

```text
The cut asks me about a town only while I have the lookup on.
```

##### Disposition

Tested

web\/src\/lib\/PlanPanel\.test\.ts

PlanPanel\: the town lookup the owner set asks about the closest town at a cut only while the lookup is on

None.

###### Obligations


##### Covers

P17

```text
A setting that is neither on nor off arrives at the planner's switch after the owner has switched the lookup off.
```

```text
The planner refuses it where it arrives, with the sentence the owner reads, and still answers the choice he made.
```

```text
A setting that is no choice at all never reaches my planner, and nothing I chose is lost to it.
```

##### Disposition

Tested

tests\/integration\/bootstrap\/test\_composition\_root\.py

test\_a\_setting\_that\_is\_no\_choice\_at\_all\_is\_refused\_and\_the\_planner\_keeps\_what\_the\_owner\_chose

None.

###### Obligations


## Expectations

### Rows

#### E1

##### Promises

P1

P5

```text
After I press '+ Start new stint here', the planner asks me whether to add a town near the last stop of the stint I just ended, and nothing is added to the stint or to my places until I answer.
```

```text
The promise does not say how the question behaves if I make several cuts before answering, nor whether the question comes back after I dismiss the dialog without an answer.
```

yes

None.

None.

#### E2

##### Promises

P1

```text
When I answer no to the town question, the stint keeps exactly the stops I cut and no new place appears anywhere in the trip.
```

```text
Nothing says whether my no is remembered for that cut, or whether I can ask for a town later for a cut I already declined.
```

yes

None.

None.

#### E3

##### Promises

P2

P6

```text
When I answer yes, I see at most 3 towns, nearest first, and each line names the town and how far it is from the stint's last stop (for example 'Potes - 12 km').
```

```text
The promise does not fix the distance unit or rounding, how far the planner searches, or what I see while the lookup is still running.
```

yes

None.

None.

#### E4

##### Promises

P2

P6

```text
I can close the list of towns without picking one, and then the stint and my places stay exactly as they were.
```

```text
It is not stated whether closing the list counts as a no for that cut, or whether the same list can be opened again for the same cut.
```

yes

None.

None.

#### E5

##### Promises

P3

P7

```text
The town I pick becomes the last stop of that stint in the itinerary and joins the places of the trip, where it is marked as added by the planner.
```

```text
The promise does not say where the mark is visible, nor whether I can rename, exclude or delete a planner-added place the way I can with a place I entered.
```

yes

None.

None.

#### E6

##### Promises

P3

P7

```text
After I save the stints, the stint total holds the road to the picked town and the stint's GPX file holds that town as its last waypoint.
```

```text
Nothing is promised about the first drive and the total of the next stint, which the road onward from the town also changes, nor about a GPX file I exported before I picked.
```

yes

None.

None.

#### E7

##### Promises

P10

P13

```text
The km and the time of that stint hold the road to the town as soon as I pick it, without me pressing Plan the route.
```

```text
The promise does not say how long 'at once' may take, what I see while the road is being worked out, or what happens if that single calculation fails.
```

yes

None.

None.

#### E8

##### Promises

P10

P13

```text
Picking a town leaves my route marked up to date and adds no new plan to History.
```

```text
It is not said whether the added town is recorded anywhere a later reader can see, so History cannot show that the plan now ends a stint in a town the planner proposed.
```

yes

None.

None.

#### E9

##### Promises

P8

```text
When the planner finds no town near the stint's last stop, or cannot look towns up at that moment, it says so in plain words, adds no stop, and leaves the stint exactly as I cut it.
```

```text
The user cannot tell from the promise whether the message separates 'no town nearby' from 'the lookup is off or unreachable', nor whether I can try again.
```

yes

None.

None.

#### E10

##### Promises

P12

```text
In Split into stints, only a stint that ends at a cut I made gets the town question; the stint that ends at the End I chose gets none.
```

```text
Nothing covers a cut made at the stop just before the End, or a trip I have not cut at all, so I cannot tell whether a question appears in those cases.
```

yes

None.

None.

#### E11

##### Promises

P11

P14

```text
When I join two stints back together, the town the planner added to the first stint is gone from the itinerary and from the places of the trip, and the joined stint ends at its own last stop.
```

```text
The promise covers joining only; it does not say what happens to a planner-added town when I move the cut instead, or when I had meanwhile changed that town myself.
```

yes

None.

None.

#### E12

##### Promises

P4

P9

```text
When I change the trip and press Plan the route, the planner first tells me that my stints and the towns it added will be cleared, and how many of each, before it plans.
```

```text
The promise does not say whether I can stop at that message and keep my stints, nor whether the message also appears when the planner added no town.
```

yes

None.

None.

#### E13

##### Promises

P4

P9

```text
After the route is planned again, it holds only the places I entered myself and no town the planner added survives.
```

```text
Nothing says whether a cleared town is listed or recoverable afterwards, nor what happens to a town I had entered myself that is also the town the planner once proposed.
```

yes

None.

None.

#### E14

##### Promises

P15

P16

```text
I can delete a town the planner added from the place list of my trip, and it is gone from the place list and from its stint at once, without me pressing Plan the route.
```

```text
Nothing says whether I am asked to confirm, whether the delete can be undone, whether the cut itself stays so that the stint then ends at my own last stop, or whether I can delete the same town from the itinerary instead of the place list.
```

yes

None.

None.

#### E15

##### Promises

P15

P16

```text
After I delete a planner-added town, that stint shows its km and time without the town, and every place I entered myself is untouched.
```

```text
The promise is silent about the stint GPX file that held the town as its last waypoint, about the next stint's first drive and total that the road onward had changed, and about whether my route stays marked up to date with no new plan in History.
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
