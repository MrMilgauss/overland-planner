# Slice 04 - the consideration list, nothing silently dropped. US-07a (J-03), US-07b (J-05), US-08 (J-05).
# Executable SSOT (D140). HC-3, HC-4 (stale part), A-3, FR-4.1-4.5, FR-6.3, FR-8.2 (revised).
# Words on screen are the owner's (D329), drawn as the slice 05 grid (D357, D358): the in/out circle ("In plan: <name>",
# dashed when Excluded), the anchor's lock with the anchor line as its tooltip, "Select", "Exclude", "Include", "Done",
# "Unconfirmed roads: N", the status icon "Not reached" (the circle excludes it), "Find an item". API D330, report D331,
# numbering D332.
# The trip is "Alpi Occidentali giugno 2027": 12 items, 5 tracks and 7 POIs, "Casa Marco, Torino" is Start and End.
# Binding: test_slice_04.py (every scenario without @ui) and tests/e2e/consideration-list.spec.ts (@ui, test.fixme).
# Glossary: "Stale" is the planner's word for the screen's "Out of date" (12b, D284).
# Tier B (Mandate 10, D114): not written at DISTILL; DELIVER has a roadmap step for
# tier_b/test_plan_iteration_state_machine.py, reusing these step-methods (review 1, F3).

@slice-04
Feature: Every item accounted for
  As Marco, I want one list where I choose what counts, and a report on every plan that names every item
  as in the plan, Excluded or not reached, so that nothing I chose is ever silently dropped.

  # ===================== US-07a Choose what counts (J-03) =====================

  @US-07a @J-03 @HC-4 @driving_port
  Scenario: Excluding a trail marks the plan stale without recalculating
    Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
    When Marco excludes "Via del Sale"
    Then the plan is marked Stale
    And no new plan run has been created

  @US-07a @J-03 @HC-2 @error @ui
  Scenario: Start and End cannot be excluded
    Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
    When Marco looks at the row "Casa Marco, Torino"
    Then it has no in/out circle but the lock
    And the lock's tooltip reads "Start and End are always in the plan. Set another Start or End to exclude this one."

  @US-07a @J-03 @HC-2 @technical @error @driving_port
  Scenario: Excluding Start or End is refused even when asked directly
    Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
    When Marco tries to exclude "Casa Marco, Torino"
    Then he sees "Start and End are always in the plan. Set another Start or End to exclude this one."
    And nothing in the trip has changed

  @US-07a @J-03 @HC-2 @error @driving_port
  Scenario: Excluding Start or End among several items is refused and nothing changes
    Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
    And "Via del Sale", "Casa Marco, Torino" and "Jafferau loop" are selected
    When Marco chooses "Exclude"
    Then he sees "Start and End are always in the plan. Set another Start or End to exclude this one."
    And nothing in the trip has changed

  @US-07a @J-03 @driving_port
  Scenario: Marco excludes three tracks at once
    Given plan run #1 of "Alpi Occidentali giugno 2027" is up to date
    And "Colle del Sommeiller", "Maira-Varaita ridge" and "Jafferau loop" are selected
    When Marco chooses "Exclude"
    Then exactly those 3 tracks are Excluded
    And the plan is marked Stale

  @US-07a @J-03 @driving_port
  Scenario: Marco brings two tracks back at once
    Given "Colle del Sommeiller", "Maira-Varaita ridge" and "Jafferau loop" are Excluded
    And "Colle del Sommeiller" and "Jafferau loop" are selected
    When Marco chooses "Include"
    Then exactly those 2 tracks are in the plan again
    And "Maira-Varaita ridge" is still Excluded

  @US-07a @J-03 @error @driving_port
  Scenario: A choice that names an item no longer in the trip changes nothing
    Given "Via del Sale" and "Colle del Sommeiller" are Excluded
    And "Via del Sale" and "Jafferau loop" are selected
    And "Jafferau loop" was removed from the trip in another window
    When Marco chooses "Include"
    Then he is told that one of the chosen items is no longer in the trip
    And nothing in the trip has changed

  @US-07a @J-03 @technical @error @driving_port
  Scenario: Choosing Exclude with nothing selected changes nothing
    Given plan run #1 of "Alpi Occidentali giugno 2027" is up to date
    When Marco chooses "Exclude" with nothing selected
    Then he is told that nothing was selected
    And nothing in the trip has changed

  @US-07a @J-03 @HC-4 @edge @driving_port
  Scenario: Excluding an item that is already Excluded changes nothing
    Given "Via del Sale" is Excluded
    And plan run #2 of "Alpi Occidentali giugno 2027" is up to date
    When Marco excludes "Via del Sale"
    Then plan run #2 is still up to date
    And nothing in the trip has changed

  @US-07a @J-03 @HC-2 @edge @driving_port
  Scenario: Choosing an Excluded place as Start brings it into the plan
    Given "Briancon" is Excluded
    When Marco sets "Briancon" as Start and "Casa Marco, Torino" as End
    Then "Briancon" shows a Start badge
    And "Briancon" is in the plan again

  @US-07a @J-03 @ui
  Scenario: Marco filters the list to tracks only
    Given project "Alpi Occidentali giugno 2027" has 5 tracks and 7 POIs
    When Marco filters the item list by Trails
    Then he sees the 5 tracks and no POI

  @US-07a @J-03 @ui
  Scenario: The filter and the count line say how many are in the plan
    Given "Via del Sale" and "Colle del Sommeiller" are Excluded
    When Marco opens "Build the trip"
    Then the filter reads "All 12", "Trails 5" and "Places 7"
    And the count line reads "10 of 12 in plan"
    And with Trails chosen it reads "3 of 5 trails in plan"

  @US-07a @J-03 @HC-4 @ui
  Scenario: The switch takes an item out of the plan and back
    Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
    When Marco presses the in/out circle of "Via del Sale"
    Then its circle is dashed with the tooltip "Include in the plan"
    And pressing it again fills it with the tooltip "Exclude from the plan"

  @US-07a @J-03 @HC-4 @ui
  Scenario: Marco excludes three trails at once and the bar says so
    Given Marco has chosen "Select"
    And he has ticked "Colle del Sommeiller", "Maira-Varaita ridge" and "Jafferau loop"
    When he chooses "Exclude"
    Then the bar reads "3 excluded" until he chooses "Done"
    And the three rows' circles are dashed
    And no other row has changed

  @US-07a @J-03 @HC-4 @edge @ui
  Scenario: A change marks the route Out of date and no plan starts
    Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
    When Marco presses the in/out circle of "Via del Sale"
    Then the route reads "Out of date" with "Plan the route" as the main action
    And no plan is being made

  @US-07a @J-03 @edge @ui
  Scenario: While a plan is being made the list cannot be changed
    Given Marco has pressed "Plan the route" and the plan is still being made
    When he looks at the item list
    Then no row has an in/out circle
    And "Select" is not offered

  @US-07a @J-03 @error @ui
  Scenario: Cancelling a removal keeps the item
    Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
    When Marco cancels the removal of "Colle del Sommeiller"
    Then "Colle del Sommeiller" is still in the item list

  @US-07a @J-03 @HC-4 @HC-3 @driving_port
  Scenario: Confirming a removal deletes the item and marks the plan stale
    Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
    And plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    When Marco confirms the removal of "Colle del Sommeiller" from the project
    Then "Colle del Sommeiller" is no longer in the item list
    And the plan is marked Stale
    And the report of plan run #4 still shows "Colle del Sommeiller" as in the plan

  # ===================== US-07b Consideration report (J-05, HC-3) =====================

  @US-07b @J-05 @HC-3 @A-3 @K3 @kpi @driving_port
  Scenario: Every project item is accounted for in the results
    Given project "Alpi Occidentali giugno 2027" has 12 items
    And plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
    When Marco opens plan run #4
    Then the consideration report lists all 12 items
    And 10 are in the plan with their route position
    And the report shows "Via del Sale" and "Colle del Sommeiller" as Excluded

  @US-07b @J-05 @HC-3 @A-3 @K3 @kpi @property
  Scenario: The report is complete for any project
    # 1000 at the ci Hypothesis profile (HYPOTHESIS_PROFILE=ci), 100 at dev and 50 at mutation (tests/conftest.py, D192)
    Given 1000 randomly generated projects with items randomly in or out of the plan
    When a plan is generated for each
    Then each consideration report lists every project item once
    And each status matches whether the item was in the plan at the time of the run

  @US-07b @J-05 @HC-3 @edge @driving_port
  Scenario: A past report keeps the selection it was computed with
    Given plan run #4 was computed with "Via del Sale" Excluded
    When Marco includes "Via del Sale" again without recalculating
    Then the report of plan run #4 still shows "Via del Sale" as Excluded
    And the plan is marked Stale

  @US-07b @J-05 @HC-3 @edge @driving_port
  Scenario: Home in a round trip is listed once
    Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
    When Marco opens the consideration report of plan run #4
    Then "Casa Marco, Torino" appears once, in the plan at positions 1 and 11

  @US-07b @J-05 @HC-3 @FR-5.8 @edge @driving_port
  # "not fully optimised (time limit)" and US-06b's "stopped before a valid route was found" (slice-03 feature,
  # "Stopping before any valid route fails the run with a reason") are the same run words; the time-limit variant is
  # pinned by tests/unit/domain/planning/test_run_messages.py (SHOWN, test_a_run_shows_its_run_time_its_label_...).
  Scenario: The report states how far a plan was optimised and how many roads are Unconfirmed
    Given every road into "Briancon" and into "Lago del Moncenisio" is Unconfirmed
    And a plan run of "Alpi Occidentali giugno 2027" was stopped after a valid route was found
    When Marco opens its consideration report
    Then the report header shows "not fully optimised (stopped)"
    And it counts 2 Unconfirmed roads

  @US-07b @J-05 @HC-3 @error @driving_port
  Scenario: The report states why a run failed
    Given a plan run of the 60-item project failed because no valid route was found within the feasibility limit
    When Marco opens its consideration report
    Then the report shows the run as Failed with reason "timeout"
    And every item is still listed with its status

  @US-07b @J-05 @HC-3 @edge @driving_port
  Scenario: A plan made before the planner listed what it considered says so
    Given plan run #1 of "Alpi Occidentali giugno 2027" was made before the planner listed what it considered
    When Marco opens plan run #1
    Then its report says it lists nothing considered
    And its itinerary is still shown

  @US-07b @J-05 @HC-3 @edge @driving_port
  Scenario: A plan that reuses an earlier route carries its own report
    Given plan run #4 was computed with "Via del Sale" Excluded
    When Marco recalculates without changing anything
    Then plan run #5 reuses the route of plan run #4
    And the report of plan run #5 lists all 12 items with "Via del Sale" Excluded

  @US-07b @J-05 @HC-3 @ui
  Scenario: Marco finds out whether Via del Sale is in this plan
    Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
    When Marco types "via del sale" in "Find an item" under "What this plan included"
    Then the only row left is "Via del Sale" reading "Excluded"
    And the report heading line reads "12 items: 10 in the plan, 2 excluded"

  @US-07b @J-05 @HC-3 @edge @ui
  Scenario: The report numbers the stops as the map does
    Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
    When Marco opens "Your route"
    Then "Casa Marco, Torino" reads "Start and End" in the report
    And the first stop after the Start reads "Stop 2", as its disc on the map

  @US-07b @J-05 @HC-3 @FR-5.8 @edge @ui
  Scenario: The report counts the Unconfirmed roads of the route
    Given a plan run of "Alpi Occidentali giugno 2027" uses 2 Unconfirmed roads
    When Marco opens "Your route"
    Then the report header reads "Unconfirmed roads: 2"

  @US-07b @J-05 @HC-3 @edge @ui
  Scenario: A plan made before the planner listed what it considered says so on screen
    Given plan run #1 of "Alpi Occidentali giugno 2027" was made before the planner listed what it considered
    When Marco opens "Your route"
    Then the report section reads "This plan was made before the planner listed what it considered."

  @US-07b @J-05 @HC-3 @phone @edge @ui
  Scenario: On a phone the list and the report fit without sideways scrolling
    Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
    When Giulia opens "Build the trip" and then "Your route" on her phone
    Then neither page scrolls sideways
    And every in/out circle can be tapped

  # ===================== US-08 Unreachable item named (J-05, HC-3, FR-8.2) =====================

  @US-08 @J-05 @HC-3 @FR-8.2 @error @driving_port
  Scenario: An unreachable island fails the run and is named
    Given plan run #5 of "Alpi Occidentali giugno 2027" is up to date
    And Marco has added POI "Isola del Giglio" in the plan
    And no road connects "Isola del Giglio" with any other stop at any confidence level
    When Marco presses Recalculate
    Then plan run #6 fails with "'Isola del Giglio' cannot be connected to any other stop"
    And the report of plan run #6 shows "Isola del Giglio" as Failed with reason "unreachable"

  @US-08 @J-05 @driving_port
  Scenario: Excluding the unreachable item lets the run succeed
    Given plan run #6 failed because of "Isola del Giglio"
    And Marco has excluded "Isola del Giglio"
    When Marco presses Recalculate
    Then plan run #7 succeeds
    And its report shows "Isola del Giglio" as Excluded

  @US-08 @J-05 @HC-3 @error @driving_port
  Scenario: A failed run never presents a partial plan
    Given plan run #6 failed because of "Isola del Giglio"
    When Marco opens plan run #6
    Then no itinerary and no "Export GPX" are offered for plan run #6
    And plan run #5 is still shown as the latest successful run
    And the report of plan run #6 lists every other item as in the plan, without a position

  @US-08 @J-05 @FR-8.2 @edge @driving_port
  Scenario: One missing connection does not fail the plan
    Given no road connects "Briancon" and "Lago del Moncenisio" directly, but both connect to other stops
    And plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    When Marco recalculates
    Then the plan succeeds with an order that avoids that connection
    And its report lists every item of the trip as in the plan

  @US-08 @J-05 @FR-5.8 @edge @driving_port
  # The next rule of the order, fewer retraces before road km, is bound in slice 03b ("An order with fewer retraces
  # wins over a shorter order") and tests/unit/domain/planning/test_solver_model_builder.py
  # (test_with_equal_unconfirmed_legs_the_order_without_a_retrace_wins_over_a_shorter_one), 07-08.
  Scenario: Confirmed connections are preferred over a shorter compromise
    Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
    And an Unconfirmed road would make the route of plan run #4 20 km shorter
    When Marco recalculates
    Then the best order found uses no Unconfirmed road, though it is longer
    And its report counts no Unconfirmed roads

  @US-08 @J-05 @FR-8.2 @technical @error @driving_port
  Scenario: Every unreachable item is named, not only the first
    Given project "Alpi Occidentali giugno 2027" includes POIs "Isola del Giglio" and "Isola di Capraia"
    And neither island connects with any other stop at any confidence level
    When Marco presses Recalculate
    Then the plan run fails naming both "Isola del Giglio" and "Isola di Capraia"
    And the report shows both as Failed with reason "unreachable"

  @US-08 @J-05 @HC-3 @error @ui
  Scenario: A failed plan's report names what was not reached
    Given plan run #6 failed because of "Isola del Giglio"
    When Marco opens "Couldn't plan"
    Then the report is headed "What this plan considered"
    And it reads "13 items: 1 not reached, 12 not planned"
    And "Isola del Giglio" is under "Not reached" reading "No road reaches it"

  @US-08 @J-05 @HC-3 @error @ui
  Scenario: An item the last plan could not reach is tagged and excluded with one click
    Given plan run #6 failed because of "Isola del Giglio"
    When Marco opens "Build the trip"
    Then the row of "Isola del Giglio" shows the status icon "Not reached"
    And pressing its in/out circle makes the circle dashed and the route "Out of date"
