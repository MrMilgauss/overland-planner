# Slice 05 - planning again reuses the roads the planner already knows. US-09a, US-09b (J-03), and the owner's three
# additions of D343 (the trip-list grid, "Plan the route" after a plan with no run, the unreachable line).
# Executable SSOT (D140). HC-4, A-4, K4, FR-7.1, 7.2, 7.4, 7.5. DESIGN "Slice 05" (D346-D364), words approved in D363.
#
# A-4 request-counting exception (review H-06, D186): "a road looked up" is one distinct road leg asked of the routing
# port during one plan, counted by the real CountingRoutingProvider (tests/common/routing_fakes.py) around the offline
# road map; locating points, road shapes and health probes do not count. A-4 is literally a promise about requests to
# the routing engine, so these Thens count them; every other Then reads what Marco can see through the planner.
#
# Words: "roads" on screen and in the steps (D329 tone, D353). The planner's field names `legs_new` and `legs_cached`
# (D130) appear only in technical Thens (the run's log line). "Recalculate" is the stories' word; the page's main
# action is "Plan the route" (D284). "Forget" is the owner's word for clearing the leg cache (D356, D363).
#
# The trip is slice 04's "Alpi Occidentali giugno 2027": 12 items (5 trails, 7 places), "Casa Marco, Torino" Start and
# End, so 11 items between them and 11 x 11 + 11 = 132 arcs. The planner looks up distinct pairs of points, and the
# "Jafferau loop" starts and ends in "Bardonecchia", one of the trip's places, so the trip needs 111 distinct pairs,
# one of them from a point to itself: 110 roads (D365). A pair of identical points is no road and is left out of every
# count (D369). With "Via del Sale" Excluded: 90 roads. A new place: 22 new roads; a place of the trip removed and
# added elsewhere: 20. Remembered roads are counted across every road map (D369). The second trip "Valle di Susa weekend" (Casa Marco, Bardonecchia,
# Forte di Fenestrelle, Rifugio III Alpini) has 12 roads, 6 of them shared with the first.
#
# Binding: test_slice_05.py with steps/known_roads_steps.py (every scenario without @ui);
# tests/e2e/known-roads.spec.ts and tests/e2e/trip-grid.spec.ts (@ui, test.fixme until DELIVER).
# Tier B (Mandate 10): not written; the journey is a counting one with a small input space (D366).

@slice-05
Feature: Planning again reuses the roads the planner already knows
  As Marco, I want planning again to look up only the roads the planner has never seen, and to see how many it
  looked up and how many it already knew, so that trying variants on an evening is cheap and quick;
  and I want to make the planner forget a trip's roads when I no longer trust them.

  # ===================== US-09a Plan again without looking up known roads (J-03) =====================

  @US-09a @J-03 @HC-4 @A-4 @K4 @kpi @driving_port
  Scenario: Excluding an item looks up no road
    Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has excluded "Via del Sale"
    When he presses Recalculate
    Then plan run #4 succeeds
    And no road was looked up
    And the planner counted 0 new roads and 90 already known
    And the run's log line records legs_new 0 and legs_cached 90

  @US-09a @J-03 @HC-4 @A-4 @K4 @kpi @driving_port
  Scenario: Adding one place looks up only the roads to and from it
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has added POI "Rifugio III Alpini" at 45.0450, 6.5911
    When he presses Recalculate
    Then plan run #5 succeeds
    And every road looked up has "Rifugio III Alpini" at one end
    And 22 roads were looked up, each once
    And the planner counted 22 new roads and 110 already known
    And the run's log line records legs_new 22 and legs_cached 110

  @US-09a @J-03 @FR-7.5 @technical @driving_port
  Scenario: While roads are looked up the planner says how many are still to come
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has added POI "Rifugio III Alpini" at 45.0450, 6.5911
    When he presses Recalculate and the first new road is still being looked up
    Then the planner said 22 new roads were still to look up, with 110 already known
    And once they were found it counted 22 new roads and 110 already known

  @US-09a @J-03 @HC-4 @FR-7.1 @edge @driving_port
  Scenario: A place added again a metre away reuses its roads
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has removed "Briancon" and added it again at 44.899001, 6.643002
    When he presses Recalculate
    Then plan run #5 succeeds
    And no road was looked up

  @US-09a @J-03 @HC-4 @FR-7.1 @technical @edge @driving_port
  Scenario: A place added again across a rounding step looks up only its own roads
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has removed "Briancon" and added it again at 44.89901, 6.64300
    When he presses Recalculate
    Then every road looked up has "Briancon" at one end
    And 20 roads were looked up, each once
    And the run's log line records legs_new 20 and legs_cached 90

  @US-09a @J-03 @HC-4 @A-4 @edge @driving_port
  Scenario: Including an item again looks up no road
    Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has excluded "Via del Sale"
    And he has planned the route again
    And Marco has included "Via del Sale" again
    When he presses Recalculate
    Then no road was looked up
    And the planner counted 0 new roads and 110 already known
    And the planner remembers 110 roads of "Alpi Occidentali giugno 2027"

  @US-09a @J-03 @HC-4 @edge @driving_port
  Scenario: A trail removed and imported again reuses its roads
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has removed "Strada dell'Assietta" and imported "assietta.gpx" again
    When he presses Recalculate
    Then no road was looked up
    And the planner remembers 110 roads of "Alpi Occidentali giugno 2027"

  @US-09a @J-03 @HC-4 @FR-7.1 @real-io @adapter-integration @driving_port
  Scenario: Known roads survive a restart
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And the planner was then restarted
    When Marco recalculates without changing anything
    Then no road was looked up
    And the planner counted 0 new roads and 110 already known

  @US-09a @J-03 @HC-4 @FR-7.1 @edge @real-io @driving_port
  Scenario: A place far from any road is remembered after a restart
    # Restated at slice 06b (D458, D480, D481): a place far from any road is kept with how far it is (or as beyond
    # the search), so after a restart it is not looked up again; a new road map (a rebuild) asks again.
    Given plan run #5 failed because of "Isola del Giglio"
    And the planner was then restarted
    When he presses Recalculate
    Then "Isola del Giglio" was not looked up again
    And no road was looked up

  @US-09a @J-03 @A-6 @technical @real-io @driving_port
  Scenario: The same trip planned again after a restart gives the same route
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And the planner was then restarted
    When Marco chooses "Re-optimise (ignore previous result)"
    Then no road was looked up
    And plan run #5 has the same order and totals as plan run #4

  @US-09a @J-03 @A-4 @K4 @kpi @driving_port
  Scenario: The diagnostics count the switch-only plans that looked up a road
    Given plan run #1 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has excluded and included "Via del Sale" three times, planning the route after each change
    When Marco opens the diagnostics page
    Then 0 of the 6 switch-only plans looked up a road
    And 600 of the 710 roads needed were already known when planning

  @US-09a @J-03 @K4 @edge @driving_port
  Scenario: A switch-only plan that brings in an item never planned before is shown as looking up roads
    Given plan run #1 was computed with "Via del Sale" Excluded
    And Marco has included "Via del Sale" again
    When he presses Recalculate
    Then every road looked up has "Via del Sale" at one end
    And 20 roads were looked up, each once
    And 1 of the 1 switch-only plans looked up a road

  @US-09a @J-03 @FR-7.5 @ui
  Scenario: Planning again says that no road needs looking up
    Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
    When Marco excludes "Via del Sale" and presses "Plan the route"
    Then the planning line reads "Looking up roads: 0 new, 90 already known"

  @US-09a @J-03 @FR-7.5 @ui
  Scenario: The planning line counts the new roads as they are found
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has added the place "Rifugio III Alpini"
    When he presses "Plan the route" and 5 of the new roads have been found
    Then the planning line reads "Looking up roads: 5 of 22 new, 110 already known"
    And once all are found it reads "Looking up roads: 22 new, 110 already known"

  @US-09a @J-03 @FR-7.5 @ui
  Scenario: The route's details say how its roads were found
    Given plan run #5 of "Alpi Occidentali giugno 2027" looked up 22 new roads and knew 110
    When Marco opens the details of "Your route"
    Then the row "Roads" reads "22 looked up, 110 already known"

  @US-09a @J-03 @FR-7.5 @edge @ui
  Scenario: A route made before the planner counted its roads has no Roads row
    Given plan run #1 of "Alpi Occidentali giugno 2027" was made before the planner counted its roads
    When Marco opens the details of "Your route"
    Then the details show no "Roads" row

  @US-09a @J-03 @K4 @kpi @ui
  Scenario: The diagnostics page shows how planning again went
    Given Marco excluded and included "Via del Sale" three times this week, planning the route after each change
    When Marco opens the diagnostics page
    Then the section "Planning again" reads "Switch-only plans that asked the routing engine: 0 % (0 of 6)"
    And it reads "Roads already known when planning: 85 % (600 of 710)"

  # ===================== US-09b Make the planner forget known roads (J-03) =====================

  @US-09b @J-03 @HC-4 @driving_port
  Scenario: After the road map is rebuilt every road is looked up again
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And the road map has been rebuilt since
    When he presses Recalculate
    Then all 110 roads of the trip were looked up again
    And the planner remembers 220 roads of "Alpi Occidentali giugno 2027", those of both road maps

  @US-09b @J-03 @FR-7.4 @driving_port
  Scenario: Forgetting the roads of one trip looks them all up again
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    When Marco forgets the roads of "Alpi Occidentali giugno 2027"
    Then he is told 110 roads were forgotten
    And the planner remembers no road of "Alpi Occidentali giugno 2027"
    And the route of "Alpi Occidentali giugno 2027" is still up to date
    And the next plan of "Alpi Occidentali giugno 2027" looks up all 110 of its roads

  @US-09b @J-03 @FR-7.4 @driving_port
  Scenario: Forgetting every road looks up every trip's roads again
    Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
    When Marco forgets every road
    Then he is told 116 roads were forgotten
    And the planner remembers no road
    And the next plan of "Valle di Susa weekend" looks up all 12 of its roads

  @US-09b @J-03 @FR-7.4 @edge @driving_port
  Scenario: Forgetting one trip's roads also forgets the roads it shares with another trip
    Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
    When Marco forgets the roads of "Alpi Occidentali giugno 2027"
    Then he is told 110 roads were forgotten
    And the planner remembers 6 roads of "Valle di Susa weekend"
    And the next plan of "Valle di Susa weekend" looks up only the 6 roads it shares with "Alpi Occidentali giugno 2027"

  @US-09b @J-03 @FR-7.4 @error @driving_port
  Scenario: Forgetting is refused while a plan of another trip is being made
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And a first plan of "Valle di Susa weekend" is being made
    When Marco forgets the roads of "Alpi Occidentali giugno 2027"
    Then he sees "A plan is being made. Forget the roads when it has finished."
    And the planner still remembers 110 roads of "Alpi Occidentali giugno 2027"

  @US-09b @J-03 @FR-7.4 @edge @driving_port
  Scenario: Forgetting when the planner remembers no road changes nothing
    Given "Alpi Occidentali giugno 2027" has never been planned
    When Marco forgets every road
    Then he is told 0 roads were forgotten
    And the planner remembers no road

  @US-09b @J-03 @FR-7.4 @ui
  Scenario: The Road map screen lists the roads the planner remembers
    Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
    When Marco opens the Road map screen
    Then the box "Roads the planner remembers" reads "116 roads between stops, kept so that planning again is quick. Forget them if a route looks wrong after the roads changed."
    And it has a row "Alpi Occidentali giugno 2027" with "110 roads" and a row "Valle di Susa weekend" with "12 roads"

  @US-09b @J-03 @FR-7.4 @ui
  Scenario: Marco forgets the roads of one trip from its row
    Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
    When Marco presses "Forget the roads of Alpi Occidentali giugno 2027" and then "Yes, forget the roads of Alpi Occidentali giugno 2027"
    Then the box says "Forgot 110 roads of Alpi Occidentali giugno 2027"
    And the only row left is "Valle di Susa weekend" with "6 roads"

  @US-09b @J-03 @FR-7.4 @error @ui
  Scenario: Keeping the roads leaves the row as it was
    Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
    When Marco presses "Forget the roads of Alpi Occidentali giugno 2027" and then "Keep them"
    Then the row "Alpi Occidentali giugno 2027" still reads "110 roads"
    And nothing was forgotten

  @US-09b @J-03 @FR-7.4 @ui
  Scenario: Marco forgets every road from the box
    Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
    When Marco presses "Forget all"
    Then the button turns into "Forget all 116 roads?" with yes and no
    And choosing yes makes the box say "Forgot every road"

  @US-09b @J-03 @FR-7.4 @error @ui
  Scenario: The box refuses to forget while a plan is being made
    Given a plan of "Valle di Susa weekend" is being made
    When Marco presses "Forget all" and then yes
    Then the box shows "A plan is being made. Forget the roads when it has finished."
    And the rows still read as before

  @US-09b @J-03 @FR-7.4 @phone @edge @ui
  Scenario: On a phone the box rows stay one line
    Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
    When Giulia opens the Road map screen on her phone
    Then each trip row of the box is one line 44 px high with a cut name, its count and its bin
    And the page does not scroll sideways

  # ===================== D343 additions (owner-approved, D357, D359, D360) =====================

  @D359 @US-25 @J-03 @edge @ui
  Scenario: A plan that stopped without a new route offers to plan again
    Given plan run #4 of "Alpi Occidentali giugno 2027" is Out of date
    And the last plan stopped before a new route was found
    When Marco looks at the route card
    Then it reads "Out of date" with "The plan stopped before a new route was found. Your route below is from before the last changes."
    And "Plan the route" is its main action

  @D359 @US-25 @J-03 @edge @ui
  Scenario: A plan that stopped without a new route over an up-to-date route keeps the card as it was
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And the last plan stopped before a new route was found
    When Marco looks at the route card
    Then it reads as an up-to-date route with "Export GPX" as its main action

  @D360 @US-08 @J-05 @error @ui
  Scenario: A place inside the road map that no road reaches is not told to move inside it
    Given plan run #6 failed because no road reaches "Rifugio III Alpini", which is inside the road map
    When Marco opens "Couldn't plan"
    Then he reads "No road reaches these from your other stops, though they are inside the road map. Exclude them, or check where they start and end."

  @D360 @US-08 @J-05 @error @ui
  Scenario: A place outside the road map that no road reaches is named with the regions
    Given plan run #6 failed because no road reaches "Isola del Giglio", which is outside the road map of "Rhône-Alpes"
    When Marco opens "Couldn't plan"
    Then he reads "No road reaches these from your other stops. Isola del Giglio is outside the road map (Rhône-Alpes): add its region on the Road map screen, or exclude it."

  @D360 @US-08 @J-05 @error @ui
  Scenario: Two places outside the road map are named together
    Given plan run #6 failed because no road reaches "Isola del Giglio" and "Isola di Capraia", both outside the road map of "Rhône-Alpes"
    When Marco opens "Couldn't plan"
    Then he reads "No road reaches these from your other stops. Isola del Giglio and Isola di Capraia are outside the road map (Rhône-Alpes): add their region on the Road map screen, or exclude them."

  @D360 @US-08 @J-05 @error @ui
  Scenario: Without knowing the road map the line makes no claim about it
    Given plan run #6 failed because no road reaches "Isola del Giglio"
    And the planner cannot say which places its road map covers
    When Marco opens "Couldn't plan"
    Then he reads only "No road reaches these from your other stops."

  @D357 @US-07a @J-03 @ui
  Scenario: Every row of the trip list is one line of the same height
    Given project "Alpi Occidentali giugno 2027" has 12 items, one named "Strada dell'Assietta, Colle delle Finestre and the Sestriere ridge"
    When Marco opens "Build the trip"
    Then every row is one line 44 px high
    And each row shows a type tag, the name, a status slot, the in/out circle, the S and E discs and the bin

  @D357 @US-07a @J-03 @edge @ui
  Scenario: A cut name shows in full on hover, focus and tap
    Given the name "Strada dell'Assietta, Colle delle Finestre and the Sestriere ridge" is too long for its row
    When Marco points at it, moves the focus to it or taps it
    Then its full name shows as a tooltip
    And a name that fits is neither focusable nor shown as a tooltip

  @D357 @US-07a @J-03 @HC-4 @ui
  Scenario: The in/out circle takes an item out of the plan and back
    Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
    When Marco presses "In plan: Via del Sale"
    Then the circle of "Via del Sale" is dashed, its name grey and its tooltip "Include in the plan"
    And the route reads "Out of date"
    And pressing it again fills the circle with the tooltip "Exclude from the plan"

  @D357 @US-07a @J-03 @HC-2 @error @ui
  Scenario: Start and End carry a lock instead of the circle
    Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
    When Marco moves the focus to "Casa Marco, Torino: always in the plan"
    Then its tooltip reads "Start and End are always in the plan. Set another Start or End to exclude this one."
    And pressing it changes nothing

  @D357 @US-07a @J-03 @HC-2 @ui
  Scenario: The S and E discs of a place set the Start and the End
    Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
    When Marco presses "Start: Cuneo"
    Then the disc is half filled with the tooltip "Start, not saved yet: choose an End too"
    And pressing "End: Cuneo" makes "Cuneo" the Start and End, both discs filled

  @D357 @US-07a @J-03 @HC-2 @error @ui
  Scenario: A trail cannot be the Start or the End
    Given "Via del Sale" is in the item list of "Alpi Occidentali giugno 2027"
    When Marco moves the focus to "Start: Via del Sale"
    Then its tooltip reads "Only a place can be the start"
    And the "End: Via del Sale" disc's tooltip reads "Only a place can be the end"

  @D357 @US-07a @J-03 @error @ui
  Scenario: The bin asks in place and Keep leaves the item
    Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
    When Marco presses "Remove Colle del Sommeiller" and then "Keep Colle del Sommeiller"
    Then "Colle del Sommeiller" is still in the item list
    And its row never grew while it asked

  @D357 @US-07a @J-03 @HC-4 @ui
  Scenario: Confirming the bin removes the item
    Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
    When Marco presses "Remove Colle del Sommeiller" and then "Remove Colle del Sommeiller: yes"
    Then "Colle del Sommeiller" is no longer in the item list
    And the focus is on the bin of the next row

  @D357 @US-07a @J-03 @HC-4 @ui
  Scenario: Select turns the type tags into tick boxes and the bulk bar takes the toolbar's place
    Given Marco has chosen "Select"
    When he ticks "Colle del Sommeiller", "Maira-Varaita ridge" and "Jafferau loop" and chooses "Exclude"
    Then the toolbar line reads "3 excluded" with Exclude, Include and Done, at the same height
    And "Casa Marco, Torino" keeps its type tag and has no tick box

  @D357 @US-08 @J-05 @error @ui
  Scenario: One status icon says what the last plan found, and the circle excludes it
    Given plan run #6 failed because of "Isola del Giglio"
    When Marco opens "Build the trip"
    Then the row of "Isola del Giglio" shows the status icon "Not reached" and no "Exclude it" button
    And pressing "In plan: Isola del Giglio" excludes it and the route reads "Out of date"

  @D357 @US-07a @J-03 @error @ui
  Scenario: A refusal is told on one line under the toolbar
    Given "Via del Sale" was removed from the trip in another window
    When Marco presses "In plan: Via del Sale"
    Then one line under the toolbar names "Via del Sale" and says why nothing changed
    And no row grew

  @D357 @US-07a @J-03 @edge @ui
  Scenario: While a plan is being made the row buttons are not drawn
    Given Marco has pressed "Plan the route" and the plan is still being made
    When he looks at the item list
    Then no row has an in/out circle, S or E disc or bin, and the columns have not moved
    And "Select" is not offered

  @D357 @US-07a @J-03 @phone @edge @ui
  Scenario: On a phone every row keeps its four buttons
    Given project "Alpi Occidentali giugno 2027" has 12 items
    When Giulia opens "Build the trip" on her phone
    Then every row shows its in/out circle, S and E discs and bin, each at least 36 x 40 px
    And the page does not scroll sideways
