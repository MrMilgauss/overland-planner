# Product brief: closest\-town

## Request

```text
Currently, I'm entering the point of interests, as locations, coordinates, gpx files. When I'm splitting up the stints, it uses just stops exactly including my last point of interest. I want to add a new functionality that, when a stint is created, it asks whether I want to add the "closest town", so that I could find an hotel or similar. The idea is the following: i put only the places that I really care about, I decide where to cut, and the product (if asked) supports me by suggesting me the closest city. If I accept, it's added to the stint and to the plan. When replanning, these points added by the systems are flushed, as these are not my requested point of interests and might be irrelevant the next time.
```

## Work

L

```text
When I cut a stint, the planner offers up to 3 nearby towns so I can pick one for the night; picked towns join the stint and plan, and a replan drops them.
```

### Rework

None.

## Promises

### P1

Outcome

```text
When I cut a stint, the planner asks whether I want a town near the stint's last stop, so that I can look for a hotel there; I can answer no and my stints stay exactly as I cut them.
```

#### Amendment

None.

### P2

Outcome

```text
I see up to 3 towns near the stint's last stop, each with its name and how far it is, and I pick one of them or none.
```

#### Amendment

None.

### P3

Outcome

```text
The town I pick becomes the last stop of that stint, joins the places of the trip, and shows in the itinerary and in the stint's GPX file.
```

#### Amendment

None.

### P4

Outcome

```text
When I plan the route again, every town the planner added is gone and the planner plans only the places I entered myself.
```

#### Amendment

None.

### P5

Scenario

```text
The planner offers a town for the night where I cut
```

```text
I planned a route of the places I entered myself, and I opened Split into stints
```

```text
I press '+ Start new stint here' between Picos de Europa and the next stop, so that a stint ends at Picos de Europa (place name is a proposal, not supplied)
```

```text
The planner asks whether to add the closest town to the stint that ends at Picos de Europa, and it adds nothing until I answer
```

#### Amendment

None.

### P6

Scenario

```text
I see up to 3 towns with their distance and I choose
```

```text
The planner asked whether to add the closest town to the stint that ends at Picos de Europa
```

```text
I answer yes
```

```text
I see at most 3 towns, the nearest first, each with its name and how far it is from Picos de Europa (for example 'Potes - 12 km'), and I can pick one town or close the list without a change
```

#### Amendment

None.

### P7

Scenario

```text
The town I pick becomes the end of my stint
```

```text
The planner shows 3 towns near Picos de Europa
```

```text
I pick Potes and press Save stints
```

```text
Potes is the last stop of that stint in the itinerary, it is a place of the trip marked as added by the planner, the stint total holds the road to Potes, and the stint GPX file holds Potes as its last waypoint
```

#### Amendment

None.

### P8

Scenario

```text
No town is added when the planner finds none
```

```text
The planner asked whether to add the closest town to the stint that ends at Lago Nero (place name is a proposal, not supplied)
```

```text
I answer yes, and the planner finds no town near Lago Nero or cannot look towns up now
```

```text
The planner says so in plain words, it adds no stop, and the stint stays exactly as I cut it
```

#### Amendment

None.

### P9

Scenario

```text
Planning again keeps only the places I entered
```

```text
My route is cut into 3 stints and the planner added a town to 2 of them
```

```text
I change the trip and press Plan the route
```

```text
The planner first says that the 3 stints and the 2 towns it added will be cleared, and the new route holds only the places I entered myself
```

#### Amendment

None.

### P10

Outcome

```text
The km and the time of that stint change at once when I pick a town; my route stays up to date, and History gets no new plan.
```

#### Amendment

None.

### P11

Outcome

```text
When I join two stints back together, the town the planner added to the first stint goes away with the cut.
```

#### Amendment

None.

### P12

Scenario

```text
The last stint gets no town question
```

```text
I planned a route and I cut it once, so that I have 2 stints
```

```text
I look at the Split into stints dialog
```

```text
Only the stint that ends at my cut gets the question about the closest town; the last stint, which ends at the End I chose, gets none
```

#### Amendment

None.

### P13

Scenario

```text
My stint shows its new time as soon as I pick the town
```

```text
The planner shows 3 towns near Picos de Europa
```

```text
I pick Potes
```

```text
The km and the time of that stint hold the road to Potes at once, my route is still up to date, and History shows no new plan
```

#### Amendment

None.

### P14

Scenario

```text
The town goes away with the cut it was added for
```

```text
Potes is the last stop of the stint that ends at Picos de Europa, added by the planner
```

```text
I join that stint and the next one back together
```

```text
Potes is gone from the itinerary and from the places of the trip, and the joined stint ends at its own last stop
```

#### Amendment

None.

### P15

Outcome

```text
I can delete a town the planner added from the place list of my trip; it leaves its stint at once, and the stint shows its km and time without it.
```

#### Amendment

None.

### P16

Scenario

```text
I delete a town the planner added
```

```text
Potes is in the place list of my trip with the mark 'added by the planner', and it is the last stop of the stint that ends at Picos de Europa
```

```text
I delete Potes in the place list
```

```text
Potes is gone from the place list and from that stint at once, the stint shows its km and time without Potes, and my own places are untouched
```

#### Amendment

None.

### P17

Outcome

```text
I turn the planner's town lookup off and on in the app itself, not in a file or a script on the home server; while it is off, no cut offers me a town and nothing about my stop is sent to the towns service, and my choice is still there after a restart.
```

#### Amendment

None.

### P18

Scenario

```text
I switch the town lookup off in the app and my next cut asks nothing about towns
```

```text
The planner's town lookup is on, as it is today, and my route is planned
```

```text
I switch the town lookup off in the app
```

```text
The next cut I make asks nothing about towns at all, no question and no message, and nothing about that stop is sent to the towns service; the lookup is still off after the planner restarts, until I switch it back on in the app
```

#### Amendment

```text
Lorenzo, the owner, on 2026-12-21, answering 'What should the stint cut show while the lookup is off?' with 'No town question'
```

```text
The open point of decision 21 is settled: while the lookup is off a cut says nothing about towns at all, so the Then now says that in plain words instead of leaving the message open.
```

## Scope

```text
The question 'Add the closest town?' on each stint cut in the Split into stints dialog, answered yes or no by me
```

```text
At most 3 towns near the last stop of the cut stint, the nearest first, each with its name and how far it is
```

```text
One town I pick becomes the last stop of that stint and a place of the trip, in the itinerary, on the map and in the stint GPX file
```

```text
A visible mark on every stop and place the planner added, so that I can tell it from the places I entered myself
```

```text
Planning the route again clears every town the planner added, and says so before it starts
```

```text
A plain message when the planner finds no town near the cut, or cannot look towns up now
```

```text
The km and the time of the stint change at once when I pick a town, with no new plan in History and with the route still up to date
```

```text
Joining two stints back together removes the town the planner added to the first one
```

```text
Delete, in the place list, of a town the planner added, which leaves its stint at once
```

```text
An on/off switch for the planner's town lookup on a screen of the app, which I set myself and which is still as I left it after a restart
```

```text
No hotel, campsite or booking search: the planner gives the town, and I find the place to sleep myself
```

```text
The planner never adds a town on its own: nothing changes until I ask and pick
```

```text
No town question for the last stint, which ends at the End I chose; none for the Start of the trip; and none on a past route, because its stints are read-only
```

```text
The request does not ask to keep an added town through a replan: turning a suggested town into one of my own places is not included
```

```text
Where the switch sits on screen, and how the planner keeps my choice, are not decided here: that is for the design step
```

```text
Only the town lookup's own switch comes into the app here: the towns service address and the search radius stay as they are, and no other setting of the home server moves in this feature
```

## Decisions

```text
Towns are searched from the stint's last stop. Reason: owner decision of 2026-12-17; that stop is where the night starts.
```

#### Status

Confirmed


```text
The town I pick becomes the new end of that stint. Reason: owner decision of 2026-12-17.
```

#### Status

Confirmed


```text
The planner shows at most 3 towns, each with its name and its distance, and I pick one or none. Reason: owner decision of 2026-12-17.
```

#### Status

Confirmed


```text
Planning the route again clears every town the planner added. Reason: the request states it; these towns are not the places I entered myself and can be wrong the next time.
```

#### Status

Confirmed


```text
One town for each stint cut. Reason: one night at the end of a stint needs one place to sleep.
```

#### Status

Proposed


```text
A town means a named city, town or village, and the list is ordered by its distance from the stint's last stop. Reason: the request asks for the closest town where I can find a hotel.
```

#### Status

Proposed


```text
Every stop and place the planner added carries an 'added by the planner' mark, in the itinerary and in the item list. Reason: owner answer Q4 of 2026-12-17; only these places are cleared at the next plan.
```

#### Status

Confirmed


```text
When the planner cannot look towns up now, it says so and changes nothing, and it never invents a town. Reason: the planner searches places by name through an online service today, so the search can be unavailable on the home server.
```

#### Status

Proposed


```text
A town the planner could not drive to is not offered: outside the loaded road map regions, or farther than 1.5 km from the nearest road. Reason: such a stop fails the plan today.
```

#### Status

Proposed


```text
The place names and the distances in the scenarios (Picos de Europa, Potes, 12 km, Lago Nero) are proposals. Reason: the owner supplied no example.
```

#### Status

Proposed


```text
The last stint, the one that ends at the End of the trip, gets no town question. Reason: owner answer Q1 of 2026-12-17; the End is a place the owner chose.
```

#### Status

Confirmed


```text
When I pick a town, the planner works out the road to it at once and for that stint only: the stint shows its new km and time, the route stays up to date, and History gets no new plan. Reason: owner answer Q2 of 2026-12-17; 'Plan the route' clears the planner's towns and would delete the town just picked.
```

#### Status

Confirmed


```text
Joining two stints back together removes the town the planner added to the first stint. Reason: owner answer Q3 of 2026-12-17; the town was there for that night only.
```

#### Status

Confirmed


```text
Quint exploration of the add-and-clear rules is waived for this feature. Reason: the owner chose 'Skip it' on 2026-12-17 (to save Mac disk space, 12 GB free, and time); quint is not installed (command not found). The edge cases (last stint, pick, join back, trip change, plan again) are written by hand as scenarios here, and the independent review and the examiner still check them.
```

#### Status

Confirmed


```text
A town the planner added can be deleted in the place list, and it leaves its stint at once. Reason: owner decision of 2026-12-18; the owner keeps control of every place in the trip, also of the ones the planner suggested.
```

#### Status

Confirmed


```text
The row of a town the planner added shows no Exclude switch and no Start or End anchor. Reason: not asked of the owner; an added town is there for one night of one plan, and the next plan clears it anyway.
```

#### Status

Proposed


```text
No source-blind check of the running app before this feature goes live. Reason: owner decision of 2026-12-21; the project has no program yet that starts the app and acts on it for a checker who cannot see the code. The feature is checked by its tests, by the independent reviews and by the browser test.
```

#### Status

Confirmed


```text
The on/off switch for the town lookup belongs on a screen of the app, and it is built in this feature. Reason: owner decision of 2026-12-21; today the switch is only a setting on the home server (on by default), which breaks the owner's standing rule that his own settings and operations belong in the app, never in a file or a script.
```

#### Status

Confirmed


```text
The town lookup is on for everybody until the owner switches it off, as it is today. Reason: owner decision of 2026-12-17 that the planner offers towns at a cut; the switch only gives the owner a way to stop the offer, it does not change what happens when the lookup is on.
```

#### Status

Confirmed


```text
Quint exploration is waived for the town lookup switch too. Reason: the value is one switch the owner sets and reads back, and its one sad path (off: no town offered, nothing sent) is written here by hand; the owner waived Quint for this feature on 2026-12-17 and quint is still not installed on this machine (command not found, checked 2026-12-21).
```

#### Status

Confirmed


```text
While the town lookup is off, a cut says nothing about towns at all: no question and no message. Reason: owner decision of 2026-12-21; the owner switched the lookup off himself in the app, so a question he cannot answer has no place at the cut. A cut asks about towns again as soon as the lookup is on.
```

#### Status

Confirmed


## Journey

```text
I plan a route that holds only the places and trails I entered myself
```

```text
Not supplied by the owner
```

```text
I open Split into stints and cut the route after a place I care about, where I want to sleep
```

```text
Not supplied by the owner
```

```text
The planner asks whether I want the closest town to that stint, so that I can find a hotel
```

```text
Not supplied by the owner
```

```text
I answer yes and see at most 3 towns with their name and distance from my last stop
```

```text
Not supplied by the owner
```

```text
I pick one town, or none; the picked town becomes the last stop of that stint at once, with the stint's new km and time
```

```text
Not supplied by the owner
```

```text
I press Save stints and see the town in the itinerary, on the map and in the stint GPX file, marked as added by the planner
```

```text
Not supplied by the owner
```

```text
Later I change the trip and plan the route again: the towns the planner added are cleared with the stints, and I cut the new route again from my own places
```

```text
Not supplied by the owner
```

```text
At any time I can switch the planner's town lookup off in the app; while it is off, a cut offers me no town and nothing about my stops is sent to the towns service, and I switch it back on in the app when I want the offers again
```

```text
Not supplied by the owner
```

## Slices

### S1

```text
I cut a stint and the planner offers up to 3 real towns near its last stop, with their distance, and changes nothing until I pick.
```

#### Promises

P1

P2

P5

P6

P8

P12

#### Depends on

None.

#### Slice work

M

```text
I can see at the cut whether the planner's towns are useful for a hotel, before anything touches my plan.
```

##### Rework

None.

### S2

```text
The town I pick is the last stop of that stint at once, with the stint's new km and time, in the saved stints, the itinerary and the stint GPX file, marked as added by the planner.
```

#### Promises

P3

P7

P10

P13

P15

P16

#### Depends on

S1

#### Slice work

L

```text
I end my stint in a town where I can sleep, I see what it costs me in km and time, and my phone gets it in the stint file.
```

##### Rework

None.

### S3

```text
I join two stints back together and the town the planner added to the first stint goes away with the cut.
```

#### Promises

P11

P14

#### Depends on

S2

#### Slice work

S

```text
A night I no longer need leaves no stop behind in my plan.
```

##### Rework

None.

### S4

```text
Planning the route again says the towns the planner added will be cleared, and the new route holds only the places I entered myself.
```

#### Promises

P4

P9

#### Depends on

S2

#### Slice work

S

```text
A new plan starts from my own places only, so a town that suited the last plan cannot stay in the way.
```

##### Rework

None.

### S5

```text
I switch the planner's town lookup off in the app and my next cut asks nothing about towns at all, with nothing about that stop sent to the towns service; I switch it back on in the app and the cut offers towns again; either way the switch is still as I left it after a restart.
```

#### Promises

P17

P18

#### Depends on

S1

#### Slice work

S

```text
I keep the planner's town lookup under my own hand, in the app, without touching a file or a script on the home server.
```

##### Rework

None.
