# Slice stints - see the time to each stop and split the route into stints myself. US-32, US-33 (J-01).
# Executable SSOT (D140), written by DISTILL on 2026-12-02 (D430-D436) from the DISCUSS stories as revised to the
# owner's approved sketch v5 (D423) and DESIGN D424-D429, with the D427 ruling: no "+ Start new stint here" right after
# the Start. FR-10.2 as amended (D417). Fixtures are synthetic (D380): the persona trip "Alpi Occidentali giugno 2027"
# with its drive times stated through the offline road map's script; the owner's own files never enter the repository.
# The owner's example: Casa Marco, Torino -> Briancon 3h00 -> Lago del Moncenisio 1h00 -> Via del Sale 8h00 (1h30 of
# road to it and Marco's own 6h30 on the trail) -> home 2h00, 14h00 in all.
# The figures (the parts line, "total", "stint total") are worked out by the web app from what the route already stores
# (D424), so the scenarios that read them are @ui. Non-@ui scenarios are checked at the planner (test_slice_stints.py);
# @ui ones in tests/e2e/stints.spec.ts.

@slice-stints
Feature: Split the planned route into stints
  As Marco, I want to see how long it takes to reach each stop and to split the planned order into stints myself,
  so that I decide where each stint ends without adding up times by hand.

  # ===================== US-32 I see how long it takes to reach each stop (J-01) =====================

  @US-32 @J-01 @FR-10.2 @D418 @ui
  Scenario: Each stop shows its time and the total
    Given the route of "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Briancon" in 3h00, then to "Lago del Moncenisio" in 1h00, then drives "Via del Sale" in 8h00 including the road to it, then home in 2h00
    When Marco plans the route
    Then the itinerary shows "Briancon" drive 3h00 total 3h00, "Lago del Moncenisio" drive 1h00 total 4h00, "Via del Sale" drive 1h30 · trail 6h30 total 12h00 and "Casa Marco, Torino" drive 2h00 total 14h00
    And the Start shows no figures
    And the figures are on each stop itself, not only when the pointer rests on it

  @US-32 @J-01 @FR-10.2 @D418 @ui
  Scenario: A visit counts in its stop and in the total
    Given Marco has set a visit of 1h00 at "Briancon"
    When Marco plans the route
    Then "Briancon" shows drive 3h00 · visit 1h00 and total 4h00
    And "Lago del Moncenisio" shows total 5h00

  @US-32 @J-01 @FR-10.2 @D418 @ui
  Scenario: A trail's time is the road to it and the trail itself
    Given the road to "Via del Sale" takes 1h30 and Marco has set its own time to 6h30
    When Marco plans the route
    Then "Via del Sale" shows drive 1h30 · trail 6h30

  @US-32 @J-01 @FR-10.2 @D418 @ui
  Scenario: The End's total is the route's total
    When Marco plans the route
    Then the End's total equals the total time on the route card

  @US-32 @J-01 @D427 @edge @ui
  Scenario: A route planned before per-stop times shows what it has
    Given a route of "Alpi Occidentali giugno 2027" stored before the per-stop times
    When Marco opens it
    Then its itinerary shows its stops with no figures, and no error

  @US-32 @J-01 @D418 @phone @edge @ui
  Scenario: On a phone the figures sit under the stop's name
    Given Giulia has the planned route of "Alpi Occidentali giugno 2027" open on her 390 px wide iPhone
    Then each stop shows its total and its time under its name, without sideways scrolling
    And tapping a stop still shows it on the map

  # ===================== US-33 I split my planned route into stints myself (J-01) =====================

  @US-33 @J-01 @FR-10.2 @D419 @D426 @driving_port
  Scenario: Marco cuts his route into stints without changing the order
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco starts a new stint at "Via del Sale"
    Then the route has "Stint 1" from "Casa Marco, Torino" to "Lago del Moncenisio" and "Stint 2" from "Via del Sale" to "Casa Marco, Torino"
    And the stops are in the same order as before

  @US-33 @J-01 @D419
  Scenario: Marco names a stint
    Given Marco has started a new stint at "Via del Sale"
    When Marco names the first stint "Alps run"
    Then the route's stints read "Alps run" and "Stint 2"

  @US-33 @J-01 @D427 @edge
  Scenario: A name of only spaces reads as the default name
    Given Marco has started a new stint at "Via del Sale"
    When Marco names the first stint with only spaces
    Then the route's stints read "Stint 1" and "Stint 2"

  @US-33 @J-01 @D427 @error
  Scenario: A stint name longer than 60 characters is refused
    Given Marco has started a new stint at "Via del Sale"
    When Marco names the first stint with 61 characters
    Then he is told "A stint name can be at most 60 characters"
    And the route's stints read "Stint 1" and "Stint 2"

  @US-33 @J-01 @D419 @edge
  Scenario: A stint can hold a single stop
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco starts a new stint at "Via del Sale" and another at the End
    Then the route has a stint holding only "Via del Sale"

  @US-33 @J-01 @HC-1 @D427 @edge
  Scenario: A stint can begin on the way back from a trail
    Given a plan of "Alpi Occidentali giugno 2027" retraces "Colle del Sommeiller" (12.4 km)
    When Marco starts a new stint at the way back from "Colle del Sommeiller"
    Then the route has a stint that begins on the way back from "Colle del Sommeiller"

  @US-33 @J-01 @D427 @edge
  Scenario: Naming the whole route without cutting it keeps one stint
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco names the first stint "Grand tour"
    Then the route has one stint "Grand tour" holding all 5 stops

  @US-33 @J-01 @D427
  Scenario: Marco joins two stints back
    Given Marco has started a new stint at "Via del Sale"
    When Marco joins them back and saves
    Then the route has no stints

  @US-33 @J-01 @HC-4 @D391 @D420 @driving_port
  Scenario: Changing stints does not make the route Out of date and looks up no road
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco starts a new stint at "Lago del Moncenisio"
    Then the route has "Stint 1" from "Casa Marco, Torino" to "Briancon" and "Stint 2" from "Lago del Moncenisio" to "Casa Marco, Torino"
    And the route is still up to date
    And no road was looked up and no route was planned

  @US-33 @J-01 @D420 @D423 @edge
  Scenario: A route that becomes Out of date keeps its stints until it is planned again
    Given Marco has started a new stint at "Via del Sale"
    When Marco sets a visit of 1h00 at "Briancon"
    Then the route is out of date
    And the route still has its 2 stints

  @US-33 @J-01 @HC-4 @D420 @D425 @edge
  Scenario Outline: Planning again starts with no stints
    Given Marco has started a new stint at "Via del Sale"
    When Marco plans the route again <after>
    Then the new route has no stints
    And the earlier route still has its 2 stints

    Examples:
      | after                                         |
      | with nothing changed                          |
      | after setting a visit of 1h00 at "Briancon"   |

  @US-33 @J-01 @US-17 @D420 @D425 @real-io @adapter-integration
  Scenario: A past route keeps its stints
    Given Marco has started a new stint at "Via del Sale" and then planned the route again
    When Marco opens the earlier route
    Then it still has its 2 stints

  @US-33 @J-01 @D427 @error
  Scenario: The stints of a past route cannot be changed
    Given Marco has started a new stint at "Via del Sale" and then planned the route again
    When Marco starts a new stint at "Lago del Moncenisio" on the earlier route
    Then he is told "A newer route exists. Stints can be changed on the latest route only."
    And the earlier route still has its 2 stints

  @US-33 @J-01 @D427 @error @edge
  Scenario: Stints saved after the route was planned again are refused
    Given Marco has opened "Split into stints" on the route of "Alpi Occidentali giugno 2027"
    And the route has been planned again since
    When Marco saves a new stint at "Via del Sale"
    Then he is told "A newer route exists. Stints can be changed on the latest route only."
    And no route has stints

  @US-33 @J-01 @D426 @error @edge
  Scenario: Stints changed from another screen are not overwritten
    Given Marco has opened "Split into stints" on the route of "Alpi Occidentali giugno 2027"
    And Giulia has since started a new stint at "Via del Sale" on her phone
    When Marco saves a new stint at "Lago del Moncenisio"
    Then he is told "The stints were changed elsewhere. Open them again."
    And the route has "Stint 1" from "Casa Marco, Torino" to "Lago del Moncenisio" and "Stint 2" from "Via del Sale" to "Casa Marco, Torino"

  @US-33 @J-01 @D427 @edge
  Scenario: The route before a failed plan can still be split
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And Marco has added "Isola del Giglio", which no road reaches, and the next plan failed
    When Marco starts a new stint at "Via del Sale"
    Then the route has "Stint 1" from "Casa Marco, Torino" to "Lago del Moncenisio" and "Stint 2" from "Via del Sale" to "Casa Marco, Torino"

  @US-33 @J-01 @D426 @error
  Scenario: A failed plan cannot be split
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And Marco has added "Isola del Giglio", which no road reaches, and the next plan failed
    When Marco tries to split the failed plan
    Then he is told "This plan run has no route to split"
    And no route has stints

  @US-33 @J-01 @D427 @edge
  Scenario: A route stored before per-stop times can still be split
    Given a route of "Alpi Occidentali giugno 2027" stored before the per-stop times
    When Marco starts a new stint at "Via del Sale"
    Then the route has "Stint 1" from "Casa Marco, Torino" to "Lago del Moncenisio" and "Stint 2" from "Via del Sale" to "Casa Marco, Torino"

  @US-33 @J-01 @D426 @D427 @technical @error
  Scenario Outline: A split the dialog cannot make is refused
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When stints are saved where <split>
    Then he is told "<sentence>"
    And no route has stints

    Examples:
      | split                                        | sentence                                     |
      | the first stint begins after the Start       | The first stint starts at the Start          |
      | the stints do not follow the route's order   | Stints must follow the order of the route    |
      | a stint begins after the End                 | A stint must start at a stop of this route   |
      | a new stint begins right after the Start     | The first stint needs a stop after the Start |

  # ----- what Marco and Giulia see (the figures are the web app's, D424) -----

  @US-33 @J-01 @D419 @D423 @ui
  Scenario: Each stint shows its own total, and the totals start again in each stint
    Given Marco has set a visit of 1h00 at "Briancon" and planned the route
    When Marco starts a new stint at "Via del Sale" in "Split into stints" and saves
    Then "Stint 1" reads "3 stops · stint total 5h00" and "Stint 2" reads "2 stops · stint total 10h00"
    And "Via del Sale" shows total 8h00 and the End shows total 10h00
    And the route card adds "· 2 stints"
    And the trip list rows keep one line of the same height

  @US-33 @J-01 @D419 @edge @ui
  Scenario: A stint of a single stop shows that stop's time as its total
    When Marco starts a new stint at "Via del Sale" and another at the End in "Split into stints" and saves
    Then the stint holding only "Via del Sale" reads "1 stop · stint total 8h00"

  @US-33 @J-01 @D421 @D423 @ui
  Scenario: The dialog shows the stops as the itinerary does and updates the totals while Marco edits
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco opens "Split into stints" under the itinerary
    Then the dialog shows each stop with its total in bold and its time below, not as a table
    And after he presses "+ Start new stint here" before "Via del Sale", the line "New stint starts here · ✕ join back" appears and "Stint 2" reads "stint total 10h00"
    And the name of each stint shows "Stint 1", "Stint 2" until he types one

  @US-33 @J-01 @D427 @edge @ui
  Scenario: The dialog offers no new stint right after the Start
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco opens "Split into stints" under the itinerary
    Then there is no "+ Start new stint here" between the Start and "Briancon"
    And there is one between every two later stops

  @US-33 @J-01 @D421 @error @ui
  Scenario: Cancelling the dialog changes nothing
    Given the route of "Alpi Occidentali giugno 2027" is split into 2 stints
    When Marco joins them back in "Split into stints" and presses Cancel
    Then the itinerary still shows its 2 stints
    And the button under the itinerary reads "Edit stints"

  @US-33 @J-01 @D421 @ui
  Scenario: The button under the itinerary says whether the route has stints
    Given the route of "Alpi Occidentali giugno 2027" is planned
    Then the button under the itinerary reads "Split into stints"
    And after Marco saves 2 stints it reads "Edit stints"

  @US-33 @J-01 @D420 @D423 @D428 @ui
  Scenario: Marco is told before planning again that his stints will be cleared
    Given the route of "Alpi Occidentali giugno 2027" is split into 2 stints
    When the route becomes Out of date
    Then it still shows its 2 stints
    And beside "Plan the route" it reads "Your 2 stints will be cleared."
    And no confirmation is asked when he plans the route again

  @US-33 @J-01 @D426 @error @ui
  Scenario: Stints changed from another screen are told inside the dialog
    Given Marco has opened "Split into stints" while Giulia saves stints on her phone
    When Marco presses "Save stints"
    Then the dialog says "The stints were changed elsewhere. Open them again."
    And it shows the stints Giulia saved

  @US-33 @J-01 @D423 @phone @ui
  Scenario: Giulia reads the stints on her phone
    Given the route of "Alpi Occidentali giugno 2027" is split into 2 stints with the first named "Alps run"
    When Giulia opens it on her 390 px wide iPhone
    Then she reads "Alps run · 3 stops · stint total 4h00" and "Stint 2 · 2 stops · stint total 10h00" without sideways scrolling
