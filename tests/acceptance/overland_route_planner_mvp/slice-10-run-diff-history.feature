# Slice 10 - see what changed since the last route, and every earlier plan. US-17 (J-03). FR-6.4, FR-6.6 (view only),
# HC-3. Executable SSOT (D140), restated by DISTILL on 2026-12-07 in the owner's words (D491, D494, D495, D504) and the
# DESIGN decisions D496-D503. Persona: Marco on the laptop; Giulia on the 390 px phone.
#
# The trip is "Alpi Occidentali giugno 2027" (Start and End "Casa Marco, Torino") on the offline road map, its roads
# scripted in test code (steps/plan_history_steps.py): with "Via del Sale" the best order is Lago del Moncenisio, Via
# del Sale, Briancon (road 180.0 km, 3h00); without it Briancon, Lago del Moncenisio (road 170.0 km, 2h50); "Forte di
# Fenestrelle" fits between Briancon and Lago del Moncenisio, reached and left only by roads to check on the ground
# (road 180.0 km); no road reaches "Isola del Giglio". Off road the project's 15 km/h; "Via del Sale" is 19.8 km.
# A stop's number is its disc: S, 2, 3 ... E (`discText`). "Moved" (D494, D496): the stop's place among the stops both
# routes share changed; a stop renumbered only because another came or went is not moved.
#
# Bound at the planner (test_slice_10.py): every scenario not tagged @ui. @ui: what the web composes (the box, the plan
# names, the History dialog, an earlier plan's screen), checked by tests/e2e/plan-history.spec.ts (test.fixme until
# DELIVER 19-05/19-06) and, for the plan names, by the Vitest examples of web/src/lib/planWhen.test.ts (19-04, D501).

@slice-10 @pending
Feature: What changed since my last route, and every earlier plan
  As Marco, after planning again I want to see what changed against my last route and to look back at earlier plans,
  so that I can compare variants without copying numbers into a spreadsheet.

  # ------------------------------------------------------------------------------------------ what changed
  @US-17 @J-03 @FR-6.4 @D494 @D496 @D498 @driving_port
  Scenario: Marco sees what changed after excluding a trail
    Given Marco has planned "Alpi Occidentali giugno 2027" with "Via del Sale"
    And Marco has excluded "Via del Sale"
    When Marco plans the route again
    Then what changed since his route before lists "Via del Sale" as removed
    And it lists "Lago del Moncenisio" as moved, was 2
    And it lists no other stop
    And the total changed by −29.8 km and −1h29
    And the road changed by −10.0 km and −0h10, off road by −19.8 km and −1h19
    And the roads to check on the ground are not among the changes

  @US-17 @J-03 @FR-6.4 @D494 @D496 @D497
  Scenario: A place added shows as added, and the stop after it is not moved
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco adds "Forte di Fenestrelle" and plans the route again
    Then what changed since his route before lists "Forte di Fenestrelle" as added at 3
    And it lists no other stop
    And the total changed by +10.0 km and +0h10
    And the road changed by +10.0 km and +0h10, off road by 0.0 km and 0h00
    And the roads to check on the ground went from 0 to 2

  @US-17 @J-03 @FR-6.4 @D494 @D496 @D497 @edge
  Scenario: A stop renumbered only because another left is not moved
    Given Marco has added "Forte di Fenestrelle" to "Alpi Occidentali giugno 2027" and planned the route again
    When Marco excludes "Forte di Fenestrelle" and plans the route again
    Then what changed since his route before lists "Forte di Fenestrelle" as removed
    And it lists no other stop
    And the roads to check on the ground went from 2 to 0

  @US-17 @J-03 @FR-6.4 @D494 @edge
  Scenario: A stop deleted from the trip reads as removed
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco deletes "Lago del Moncenisio" from the trip and plans the route again
    Then what changed since his route before lists "Lago del Moncenisio" as removed
    And it lists no other stop
    And the total changed by −60.0 km and −1h00

  @US-17 @J-03 @FR-6.4 @A-6 @D496 @edge
  Scenario: Planning again with nothing changed shows no changes
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco plans the route once more with nothing changed
    Then his route reads "No changes" since his route before
    And it lists no stop

  @US-17 @J-03 @D492 @D496 @edge
  Scenario: The first route of a trip has nothing to compare with
    Given Marco has made "Alpi Occidentali giugno 2027" with "Via del Sale" and has not planned it yet
    When Marco plans the route for the first time
    Then his route has nothing to compare with

  @US-17 @J-03 @D492 @D496 @error @edge
  Scenario: A failed plan between two routes is skipped
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    And Marco has added "Isola del Giglio", which no road reaches, and the next plan failed
    When Marco excludes "Isola del Giglio" and plans the route again
    Then his route reads "No changes" since his route before the failed plan
    And it lists no stop

  @US-17 @J-03 @D492 @D496 @error @edge
  Scenario: A failed plan has nothing to compare with
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco adds "Isola del Giglio", which no road reaches, and plans the route again
    Then the failed plan has nothing to compare with

  # -------------------------------------------------------------------------------------------- the words
  @US-17 @J-03 @FR-8.2 @D491 @D500 @D504 @error
  Scenario: A failed plan is told without a plan number
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco adds "Isola del Giglio", which no road reaches, and plans the route again
    Then the plan fails with "'Isola del Giglio' cannot be connected to any other stop."
    And nothing Marco reads about it names a plan number or a confidence level

  @US-17 @J-03 @US-02b @D514 @real-io @adapter-integration
  Scenario: The GPX file and the trip inside it are named by the plan's date and time
    Given the planner runs on Rome time
    And Marco planned "Alpi Occidentali giugno 2027" with "Via del Sale" on 7 December 2026 at 14:32
    When Marco exports his route as a GPX file
    Then the file he downloads is named "alpi-occidentali-giugno-2027 2026-12-07 1432 estimate.gpx"
    And the trip name inside the file is "Alpi Occidentali giugno 2027, plan of 7 Dec 2026 14:32 (estimate)"

  # ------------------------------------------------------------------------------------------ plan history
  @US-17 @J-03 @FR-6.6 @D493 @D499 @driving_port
  Scenario: Marco sees every plan of the trip in his plan history
    Given Marco has excluded "Isola del Giglio" from "Alpi Occidentali giugno 2027" after a failed plan and planned the route again
    When Marco opens the plan history
    Then it lists 4 plans in the order they were made, each with the time it was made
    And each route shows its km, its time and how many roads to check on the ground
    And the failed plan shows "'Isola del Giglio' cannot be connected to any other stop." and no km or time

  @US-17 @J-03 @FR-6.6 @HC-3 @D493 @D503 @edge
  Scenario: An earlier plan keeps its own route after a stop is deleted from the trip
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    And Marco has deleted "Lago del Moncenisio" from the trip
    When Marco opens his first plan
    Then it shows "Lago del Moncenisio" at 2, "Via del Sale" at 3 and "Briancon" at 4, with the time it was made
    And opening it changed nothing in the trip or its plans

  @US-17 @J-03 @FR-6.6 @HC-3 @D503 @error
  Scenario: An earlier failed plan keeps what it considered
    Given Marco has excluded "Isola del Giglio" from "Alpi Occidentali giugno 2027" after a failed plan and planned the route again
    When Marco opens the failed plan
    Then it shows "Isola del Giglio" as not reached, with the time it was made
    And it says "'Isola del Giglio' cannot be connected to any other stop."

  @US-17 @J-03 @FR-6.6 @D499 @error
  Scenario: The plan history of a trip that no longer exists is refused
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco opens the plan history of a trip deleted in another window
    Then the planner answers that it does not know that trip
    And nothing changed in his trip or its plans

  @US-17 @J-03 @FR-6.6 @D498 @error
  Scenario: A plan that no longer exists is refused
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco opens a plan that no longer exists
    Then the planner answers that it does not know that plan
    And nothing changed in his trip or its plans

  @US-17 @J-03 @FR-6.6 @D499 @edge
  Scenario: A trip never planned has an empty plan history
    Given Marco has made "Alpi Occidentali giugno 2027" with "Via del Sale" and has not planned it yet
    When Marco opens the plan history
    Then it lists no plan

  # -------------------------------------------------------------------------------------------- older plans
  @US-17 @J-03 @D496 @D498 @technical @edge @real-io @adapter-integration
  Scenario: A route compared with one stored before the planner kept totals has nothing to compare with
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    And his first route was stored before the planner kept totals
    When Marco opens his route
    Then his route has nothing to compare with

  @US-17 @J-03 @D497 @D513 @technical @edge @real-io @adapter-integration
  Scenario: The roads to check are left out of the comparison with a route stored before compromise roads
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    And his first route was stored before the planner told compromise roads apart
    When Marco opens his route
    Then what changed since his route before lists "Via del Sale" as removed
    And the roads to check on the ground are left out of the changes

  @US-17 @J-03 @D499 @technical @edge
  Scenario: The plan list still answers everything it answered before
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco opens the plan history
    Then each plan still has its number, status, out-of-date flag, reproducible flag and not-fully-optimised flag
    And each plan also has the time it was made

  # ----------------------------------------------------------------------- for any trip (layer 1-2, Hypothesis)
  # Traces A-6 but is not tagged @A-6: that tag is the A_6 marker, which CI job 10 leaves out and job 11 runs only
  # when slow (D231), so this heavy_property would run in no job.
  @US-17 @J-03 @FR-6.4 @D496 @property
  Scenario: Planning any trip again with nothing changed shows no changes
    # 1000 at the ci Hypothesis profile, 100 at dev, 50 at mutation (tests/conftest.py, D192)
    Given 1000 randomly generated trips, each planned once
    When each is planned again with nothing changed
    Then each new route reads "No changes" since the route before, listing no stop

  @US-17 @J-03 @FR-6.4 @D494 @D496 @property
  Scenario: Every stop of either route is added, removed, moved or kept in its order
    Given 1000 randomly generated trips, each planned once
    When some of each trip's stops are excluded, included again or deleted, and the trip is planned again
    Then every stop only in the new route is added and every stop only in the route before is removed
    And the stops both routes share that are not moved keep their order
    And no more stops are moved than needed to keep that order

  # --------------------------------------------------------------------------------- the screens (@ui)
  @US-17 @J-03 @FR-6.4 @D495 @D502 @ui
  Scenario: The change box sits between the summary and the itinerary
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco looks at Your route
    Then between the summary and the itinerary he reads "Since your route of {when}", {when} being the earlier plan's name
    And the total "−29.8 km · −1h29", then the road and off-road line
    And one line for "Lago del Moncenisio" with its disc and "was 2"
    And one line for "Via del Sale", its name struck through on a grey disc, and "removed"

  @US-17 @J-03 @D502 @ui @edge
  Scenario: A part that did not change reads without a sign
    Given Marco has added "Forte di Fenestrelle" to "Alpi Occidentali giugno 2027" and planned the route again
    When Marco looks at Your route
    Then the off-road part reads "0.0 km · 0h00", without a sign
    And the line for "Forte di Fenestrelle" reads "added" beside its disc 3

  @US-17 @J-03 @D497 @D502 @ui
  Scenario: The roads to check on the ground show only when their count changed
    Given Marco has added "Forte di Fenestrelle" to "Alpi Occidentali giugno 2027" and planned the route again
    When Marco looks at Your route
    Then the box reads "Roads to check on the ground: 0 → 2"
    And after excluding a trail with no road to check the box has no such line

  @US-17 @J-03 @D495 @D502 @ui @edge
  Scenario: More than three changed stops fold behind "Show N more"
    Given Marco's new route has 5 changed stops
    When Marco looks at Your route
    Then the box shows 3 of them and "Show 2 more"
    And pressing "Show 2 more" shows all 5

  @US-17 @J-03 @A-6 @D502 @ui @edge
  Scenario: Planning again with nothing changed reads one line
    Given Marco has planned the route again with nothing changed
    When Marco looks at Your route
    Then the box reads only "No changes since your route of {when}."

  @US-17 @J-03 @D492 @D502 @ui @edge
  Scenario: The first route shows no change box
    Given Marco has planned his trip for the first time
    When Marco looks at Your route
    Then there is no change box between the summary and the itinerary

  @US-17 @J-03 @D513 @D502 @ui @edge
  Scenario: The change box stays on a route that is out of date
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    And Marco has since excluded "Briancon"
    When Marco looks at Your route
    Then the route reads "Out of date"
    And the change box still reads "Since your route of {when}" with "Via del Sale" removed

  @US-17 @J-03 @D491 @D501 @ui
  Scenario Outline: A plan is named by the day and time it was made
    # Vitest examples of web/src/lib/planWhen.test.ts (DELIVER 19-04): fixed TZ, injected "now", plus a DST-change day
    Given it is Monday 7 December 2026, 15:00 in Marco's time zone
    When a plan made <made> is named
    Then it reads "<name>"

    Examples:
      | made                            | name               |
      | today at 14:32                  | Today, 14:32       |
      | yesterday at 18:10              | Yesterday, 18:10   |
      | on Thursday 3 December at 09:15 | Thu 3 Dec, 09:15   |
      | on 12 November 2025 at 09:15    | 12 Nov 2025, 09:15 |

  @US-17 @J-03 @FR-6.6 @D493 @D495 @D503 @ui
  Scenario: The plan history lists every plan, newest first
    Given Marco has excluded "Isola del Giglio" from "Alpi Occidentali giugno 2027" after a failed plan and planned the route again
    When Marco presses "History" on Your route
    Then the "Plan history" dialog lists 4 plans, newest first, one row of the same height each
    And each route's row shows its name, its km and time and, when there are any, "N to check"
    And the failed plan's row reads "Couldn't plan" in red and its failure sentence, cut, with the whole sentence when pointed at
    And the row of the route on show is marked "on show"

  @US-17 @J-03 @D495 @D499 @ui @edge
  Scenario: A plan not fully optimised is marked in the history
    Given Marco's earlier plan was stopped before it was fully optimised
    When Marco opens the plan history
    Then its row is marked "not fully optimised"

  @US-17 @J-03 @D495 @D503 @ui @edge
  Scenario: History is offered on Your route, on Couldn't plan and on an earlier plan
    Given the trip has a plan
    Then "History" is in the title row of Your route, of Couldn't plan and of an earlier plan
    And it is not offered while a plan is being made

  @US-17 @J-03 @FR-6.6 @HC-3 @D495 @D503 @ui
  Scenario: An earlier plan opens read-only with its map
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Marco opens his first plan from the plan history
    Then the panel is titled "Plan of {when}" and reads "An earlier plan, read-only. Its trip may differ from today's."
    And it shows that plan's totals, its stints and its stops, "Via del Sale" among them
    And its "⚠ N" opens its own roads to check, without "Search again"
    And the map draws that plan
    And "Back to your route" is the main action and "Export GPX" the second
    And there is no change box

  @US-17 @J-03 @D503 @D513 @ui @edge
  Scenario: An earlier plan is left by going back, by building the trip, by a new plan or by reloading
    Given Marco is looking at his first plan
    When he presses "Back to your route"
    Then Your route shows his latest route again and the map draws it
    And opening "Build the trip", planning the route or reloading the page also leaves the earlier plan

  @US-17 @J-03 @D513 @ui @edge
  Scenario: An earlier plan stays open when a plan being made finishes
    Given Marco is looking at his first plan while a plan Giulia started on her phone is being made
    When that plan finishes
    Then the earlier plan stays open, titled "Plan of {when}"
    And after "Back to your route" Your route shows the new route

  @US-17 @J-03 @D504 @ui @error @edge
  Scenario: Back to your trip when the trip has no route
    Given every plan of the trip has failed
    When Marco opens an earlier failed plan from the plan history
    Then the main action reads "Back to your trip"

  @US-17 @J-03 @FR-8.2 @HC-3 @D495 @D503 @ui @error
  Scenario: An earlier failed plan shows Couldn't plan and what it considered
    Given Marco has excluded "Isola del Giglio" from "Alpi Occidentali giugno 2027" after a failed plan and planned the route again
    When Marco opens the failed plan from the plan history
    Then it reads "Couldn't plan" and "'Isola del Giglio' cannot be connected to any other stop."
    And "What this plan considered" lists "Isola del Giglio" as not reached
    And no action is offered on its items

  @US-17 @J-03 @FR-8.2 @D513 @ui @error @edge
  Scenario: An earlier failed plan shows only what it stored, not today's road map
    Given a plan failed because no road reaches "Isola del Giglio", which lies outside the road map loaded today
    And a later plan of the trip is ready
    When Marco opens the failed plan from the plan history
    Then its row and its panel read only "'Isola del Giglio' cannot be connected to any other stop."
    And neither reads a line about the road map loaded today

  @US-17 @J-03 @D491 @D500 @ui @error
  Scenario: The headings of a failed plan name no plan number
    Given Marco's latest plan failed because of "Isola del Giglio"
    And Marco has changed the trip since
    When Marco looks at Couldn't plan
    Then he reads "The trip changed since the plan of {when} failed. Plan the route again."
    And the list is headed "What this plan considered"
    And no line on the screen names a plan number

  @US-17 @J-03 @D499 @ui @edge
  Scenario: A plan stored before this update shows in the history without figures
    Given an earlier plan of the trip was stored before the planner kept totals
    When Marco opens the plan history
    Then its row shows its name and "Route ready" without km or time

  @US-17 @J-03 @D495 @D502 @phone @ui @edge
  Scenario: Giulia reads the change box on her phone
    Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
    When Giulia looks at Your route on her phone
    Then every line of the change box stays on one line, long names cut with "…"
