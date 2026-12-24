# Acceptance brief: most\-corners

## Slices

### S1

##### Covers

P1

P2

```text
The rider opens his trip and asks the planner for the most corners, allowing at most 25 percent more driving time than the fastest way round.
```

```text
The trip keeps Most corners and the 25 percent, so the Plan dialog opens on them next time, and the trip carries no road-surface setting at all.
```

```text
Marco's trip remembers that he wants the corners and how much extra time he will spend on them, and is never asked about the road surface.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py\:\:test\_the\_trip\_keeps\_most\_corners\_and\_the\_extra\_time\_limit

```text
The planner stores the goal and the limit but never uses either when it plans; the plan itself is checked by the other cases.
```

###### Obligations

None.

##### Covers

P3

P4

```text
With Most corners chosen and 25 percent more driving time allowed, the rider presses Plan on a trip of a Start, an End, two places and one GPX trail, where the road map draws, for each drive, a fast road and curvier ones that cost extra time.
```

```text
The stops come in the order of the fastest way round, which is not the shortest, with the trail driven once in its own direction; the whole trip drives more road seconds than the fastest way round and no more than a quarter above it; the great road out of Torino and the cheap curvier road into Cuneo are both taken while the dear road into the trail keeps its fast road; the drives add up to the trip total; and the place only an unpaved road reaches is an ordinary stop with nothing to check on the ground.
```

```text
Marco gets a curvier route that still visits everything, in the fastest sensible order, and the whole day is no more than a quarter longer than the quick way round.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py\:\:test\_the\_curvier\_plan\_visits\_everything\_and\_spends\_the\_extra\_time\_where\_it\_buys\_most

```text
A planner that keeps unpaved roads out: the offline road map has no surface in its script in this slice, so the unpaved place answers as any other place and only the ordinary confirmed leg is observable.
```

###### Obligations



##### Covers

P5

```text
The rider reads the result of the Most corners plan he has just made with 25 percent more driving time allowed.
```

```text
The result gives the extra driving time as 22 whole percent of the fastest way round, says it in words, and counts 34 corners on the plan against 5 on the fastest way round, counted on the roads the road map draws and not guessed from the curvature asked for.
```

```text
Marco sees what the corners cost him in time and how many more corners he gets for it.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py\:\:test\_the\_result\_says\_what\_the\_corners\_cost\_and\_how\_many

```text
The sentence names the right percentage but in words the rider cannot place; only the figure and the words driving time are pinned.
```

###### Obligations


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
The dialog offers Most corners beside Shortest distance and Shortest time, opens on the trip's last choice, asks for the most extra driving time only under Most corners, and asks nothing about the road surface.
```

```text
Marco sees the third goal and is asked, in the dialog, how much extra driving time he will spend on corners.
```

##### Disposition

NotTested

```text
What the dialog composes on screen is the web's own; no planner port answers it. The planner-side facts it reads and keeps are covered by the first case.
```

the web unit tests of the Plan dialog and of the goal list\, named by the design as updated by their owner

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

None.
