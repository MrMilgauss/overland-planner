# Slice 06b - compromise legs are used only when needed, and always explained. US-10b (J-01). FR-5.8, FR-8.2.
# Executable SSOT (D140), restated by DISTILL on 2026-12-05 (D465-D474) in the owner's approved words (sketch v1, D453)
# and his answers of D464, over DESIGN D454-D463. The words on a stop: a short tag and a sentence.
#   closed road         "Uses a road closed to traffic (no access, closed or restricted)."
#   X km off road       "The trail starts X km from the nearest road. The last part is a straight line."
#                       "The previous trail ends X km from the nearest road. The first part is a straight line."
#                       "<name> is X km from the nearest road. The last part is a straight line."
#                       "<name> is X km from the nearest road. The first part is a straight line."        (D464)
#                       "The trail starts X km from the nearest road. The first part is a straight line." (D464)
#   closed road · X km  both sentences, one after the other; a straight part at both ends shows their sum (D464)
#   driven back         "Drives the trail back the way it came. Check it can be driven in reverse."
# Limits: 250 m on the road, 1.5 km longest straight part (D59, D456). Too far: "<name> is X km from the nearest road.
# The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it." with X rounded up (D459).
# Fixtures are synthetic (D380): the persona trip "Alpi Occidentali giugno 2027" from "Casa Marco, Torino", synthetic
# places "Lago Nero", "Rifugio Barbara" and "Rifugio Gardetta" and the synthetic trails of slices 03b and 04; how far
# each lies from the nearest road is stated through the offline road map's script (DESIGN D455).
# Non-@ui scenarios are checked at the planner (test_slice_06b.py); @ui ones in tests/e2e/compromise-legs.spec.ts.
# The routing-engine checks of this slice are in tests/contract/routing_port/ (D181, D468).

@slice-06b
Feature: Compromise legs, used only when needed and always explained
  As Marco, I want the planner to reach places and trails that no open road quite reaches, telling me each time
  what the compromise is, so that I know exactly what to check on the ground before I drive.

  # ===================== the compromises and their words (D453, D456, D457, D464) =====================

  @US-10b @J-01 @FR-5.8 @D454 @D457 @driving_port
  Scenario: A road closed to traffic is used only when no open road reaches the place
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Rifugio Barbara" and back
    And only a road closed to traffic connects "Casa Marco, Torino" and "Rifugio Barbara"
    When Marco plans the route
    Then the road to "Rifugio Barbara" is tagged "closed road"
    And it reads "Uses a road closed to traffic (no access, closed or restricted)."
    And the road back to "Casa Marco, Torino" is tagged "closed road"

  @US-10b @J-01 @FR-5.8 @D456 @D457 @FR-4.6
  Scenario: A place away from the road is reached and left with a straight part
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Lago Nero" and back
    And "Lago Nero" is 1200 m from the nearest road
    When Marco plans the route
    Then the road to "Lago Nero" is tagged "1.2 km off road"
    And it reads "Lago Nero is 1.2 km from the nearest road. The last part is a straight line."
    And the road back to "Casa Marco, Torino" is tagged "1.2 km off road"
    And it reads "Lago Nero is 1.2 km from the nearest road. The first part is a straight line."
    And each of the two roads counts its 1.2 km straight part in its distance, and in its time at the trip's 15 km/h

  @US-10b @J-01 @FR-5.8 @D456 @D457
  Scenario: A trail that starts away from the road is reached with a straight last part
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" over the trail "Via del Sale" and back
    And the trail "Via del Sale" starts 1200 m from the nearest road
    When Marco plans the route
    Then the road to "Via del Sale" is tagged "1.2 km off road"
    And it reads "The trail starts 1.2 km from the nearest road. The last part is a straight line."

  @US-10b @J-01 @FR-5.8 @D456 @D457
  Scenario: A road that leaves a trail's end away from the road starts with a straight part
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" over the trail "Via del Sale" and back
    And the trail "Via del Sale" ends 900 m from the nearest road
    When Marco plans the route
    Then the road from "Via del Sale" to "Casa Marco, Torino" is tagged "0.9 km off road"
    And it reads "The previous trail ends 0.9 km from the nearest road. The first part is a straight line."

  @US-10b @J-01 @FR-5.8 @D457 @D464 @edge
  Scenario: A road with a straight part at both ends shows their sum
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" over the trail "Via del Sale" to "Lago Nero"
    And the trail "Via del Sale" ends 900 m from the nearest road
    And "Lago Nero" is 700 m from the nearest road
    When Marco plans the route
    Then the road from "Via del Sale" to "Lago Nero" is tagged "1.6 km off road"
    And it reads "The previous trail ends 0.9 km from the nearest road. The first part is a straight line. Lago Nero is 0.7 km from the nearest road. The last part is a straight line."

  @US-10b @J-01 @FR-5.8 @D457 @edge
  Scenario: A road closed to traffic that still ends away from the place shows both
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Rifugio Barbara" and back
    And "Rifugio Barbara" is 400 m from the nearest road, and that road is closed to traffic
    When Marco plans the route
    Then the road to "Rifugio Barbara" is tagged "closed road · 0.4 km"
    And it reads "Uses a road closed to traffic (no access, closed or restricted). Rifugio Barbara is 0.4 km from the nearest road. The last part is a straight line."

  @US-10b @J-01 @HC-1 @FR-5.8 @D464 @edge
  Scenario: After driving a trail back, the road from its start begins with a straight part
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" over the trail "Colle del Sommeiller" and back
    And no road leaves the end of "Colle del Sommeiller" at any level
    And the trail "Colle del Sommeiller" starts 600 m from the nearest road
    When Marco plans the route
    Then the trail "Colle del Sommeiller" is tagged "driven back" after it is driven
    And it reads "Drives the trail back the way it came. Check it can be driven in reverse."
    And the road from "Colle del Sommeiller" to "Casa Marco, Torino" is tagged "0.6 km off road"
    And it reads "The trail starts 0.6 km from the nearest road. The first part is a straight line."

  # ===================== used only when needed (D454, D461) =====================

  @US-10b @J-01 @FR-5.8 @D454 @edge
  Scenario: A road open to traffic is never replaced by a compromise
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Rifugio Barbara" and "Lago Nero" and back
    And an open road of 80 km connects "Casa Marco, Torino" and "Rifugio Barbara"
    And "Lago Nero" is 1200 m from the nearest road
    When Marco plans the route
    Then the roads between "Casa Marco, Torino" and "Rifugio Barbara" have no tag
    And the planner looked for a compromise only on the roads to and from "Lago Nero"

  @US-10b @J-01 @FR-5.8 @D454 @edge
  Scenario: A longer route on roads open to traffic is chosen over a shorter one that needs a road closed to traffic
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Rifugio Barbara" and "Lago Nero" and back
    And the only road from "Casa Marco, Torino" to "Rifugio Barbara" is a road of 10 km closed to traffic
    And every other road of the trip is open to traffic and 100 km long
    When Marco plans the route
    Then the route goes to "Lago Nero" first and then to "Rifugio Barbara"
    And no stop of the route is tagged

  @US-10b @J-01 @HC-4 @D461 @technical
  Scenario: A trip whose roads are all open asks nothing more than before
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Briancon" and "Lago del Moncenisio" and back
    And every road of the trip is open to traffic
    When Marco plans the route
    Then no stop of the route is tagged
    And the planner neither looked for the nearest road of any place nor asked for a road closed to traffic

  # ===================== the 1.5 km limit and the too-far failure (D456, D459, D464) =====================

  @US-10b @J-01 @FR-5.8 @FR-8.2 @D456 @D459 @edge
  Scenario Outline: The straight part stops at 1.5 km
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Lago Nero" and back
    And "Lago Nero" is <metres> m from the nearest road
    When Marco plans the route
    Then <outcome>

    Examples:
      | metres | outcome                                                                                                  |
      | 250    | the road to "Lago Nero" has no tag                                                                       |
      | 251    | the road to "Lago Nero" is tagged "0.3 km off road"                                                      |
      | 1500   | the road to "Lago Nero" is tagged "1.5 km off road"                                                      |
      | 1501   | the plan fails naming "Lago Nero" 1501 m from the nearest road, beyond the 1500 m the planner can bridge |

  @US-10b @J-01 @FR-8.2 @D459 @error
  Scenario: A place too far from any road fails the plan with how far it is
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Lago Nero" and back
    And "Lago Nero" is 2100 m from the nearest road
    When Marco plans the route
    Then the plan fails naming "Lago Nero" 2100 m from the nearest road, beyond the 1500 m the planner can bridge
    And no other place is named

  @US-10b @J-01 @FR-8.2 @D459 @D464 @error
  Scenario: Several places too far are each named with how far they are
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Rifugio Barbara" and "Lago Nero" and back
    And "Rifugio Barbara" is 1800 m from the nearest road
    And "Lago Nero" is 2100 m from the nearest road
    When Marco plans the route
    Then the plan fails naming "Rifugio Barbara" 1800 m and "Lago Nero" 2100 m from the nearest road, beyond the 1500 m the planner can bridge

  @US-10b @J-01 @FR-8.2 @D464 @error
  Scenario: A Start too far from any road is the one named
    Given the trip "Alpi Occidentali giugno 2027" goes from "Rifugio Gardetta" to "Briancon" and "Lago del Moncenisio" and back
    And "Rifugio Gardetta" is 2400 m from the nearest road
    When Marco plans the route
    Then the plan fails naming "Rifugio Gardetta" 2400 m from the nearest road, beyond the 1500 m the planner can bridge
    And no other place is named

  @US-10b @J-01 @FR-8.2 @D464 @D482 @error @edge
  Scenario Outline: A trip straight between its Start and End names the one too far from any road
    Given the trip "Alpi Occidentali giugno 2027" goes from <start> straight to <end>
    And "Rifugio Gardetta" is 2400 m from the nearest road
    When Marco plans the route
    Then the plan fails naming "Rifugio Gardetta" 2400 m from the nearest road, beyond the 1500 m the planner can bridge
    And no other place is named

    Examples:
      | start                | end                  |
      | "Rifugio Gardetta"   | "Casa Marco, Torino" |
      | "Casa Marco, Torino" | "Rifugio Gardetta"   |

  # ===================== what to check on the ground (D457, D460) =====================

  @US-10b @J-01 @FR-5.8 @D457 @D460
  Scenario: Every road to check on the ground carries its words, in route order, retraces included
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" over the trail "Colle del Sommeiller" to "Rifugio Barbara"
    And no road leaves the end of "Colle del Sommeiller" at any level
    And only a road closed to traffic connects the start of "Colle del Sommeiller" and "Rifugio Barbara"
    When Marco plans the route
    Then the roads to check on the ground are, in route order, "Colle del Sommeiller" tagged "driven back" and "Rifugio Barbara" tagged "closed road"
    And no other stop of the route is tagged

  @US-10b @J-01 @US-18b @FR-5.8 @D457 @real-io @adapter-integration
  Scenario: The GPX file names each compromise road with its sentence
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Lago Nero" and back
    And "Lago Nero" is 1200 m from the nearest road
    And Marco has planned the route
    When Marco exports the route as GPX
    Then the name of the road to "Lago Nero" ends with "[UNCONFIRMED - Lago Nero is 1.2 km from the nearest road. The last part is a straight line.]"
    And the name of the road back to "Casa Marco, Torino" ends with "[UNCONFIRMED - Lago Nero is 1.2 km from the nearest road. The first part is a straight line.]"

  @US-10b @US-15 @J-01 @FR-5.8 @D457 @D462
  Scenario: On the map a compromise road carries its sentence
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Lago Nero" and back
    And "Lago Nero" is 1200 m from the nearest road
    And Marco has planned the route
    When Marco opens its map
    Then the road to "Lago Nero" is drawn as a compromise reading "Lago Nero is 1.2 km from the nearest road. The last part is a straight line."
    And it is drawn from "Casa Marco, Torino" to "Lago Nero" itself, the straight part included

  # ===================== what the planner remembers (D458) =====================

  @US-10b @US-09a @J-01 @D458 @edge
  Scenario: A place too far from any road is remembered with how far it is
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Lago Nero" and back
    And "Lago Nero" is 2100 m from the nearest road
    And Marco has planned the route
    When Marco plans the route again, ignoring the previous result
    Then the plan fails naming "Lago Nero" 2100 m from the nearest road, beyond the 1500 m the planner can bridge
    And the planner looked up nothing about "Lago Nero" again

  @US-10b @US-09a @J-01 @D458 @technical @edge @real-io @adapter-integration
  Scenario: After the update, a place the planner had found no road to is looked at once more
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" to "Rifugio Barbara" and back
    And only a road closed to traffic connects "Casa Marco, Torino" and "Rifugio Barbara"
    And before the update the planner remembered that no road connects "Casa Marco, Torino" and "Rifugio Barbara"
    When Marco plans the route
    Then the road to "Rifugio Barbara" is tagged "closed road"
    And the planner asked once more for the roads between "Casa Marco, Torino" and "Rifugio Barbara"

  # ===================== on the real road map (D459) =====================

  @US-10b @J-01 @FR-8.2 @D459 @technical @requires_external @real_provider @pi @error
  Scenario: A summit far from any road cannot be connected
    Given the planner routes on Valhalla on Marco's Pi
    And a trip of his includes the place "Vetta del Monte Bianco" at 45.8326, 6.8652
    When Marco plans that trip
    Then the plan fails naming "Vetta del Monte Bianco" more than 1500 m from the nearest road

  # ===================== in the browser (D453, D459, D460, D462) =====================

  @US-10b @J-01 @FR-5.8 @D453 @D460 @ui
  Scenario: The stop shows the short reason and the whole sentence when pointed at
    Given the route of "Alpi Occidentali giugno 2027" reaches "Rifugio Barbara" only by a road closed to traffic
    When Marco opens Your route
    Then the stop "Rifugio Barbara" shows the amber tag "closed road"
    And pointing at the tag shows "Uses a road closed to traffic (no access, closed or restricted)."
    And the row stays one line

  @US-10b @J-01 @FR-5.8 @D453 @D460 @phone @edge @ui
  Scenario: On a phone the longest tag keeps the stop on one line
    Given the route of "Alpi Occidentali giugno 2027" reaches "Rifugio Barbara" by a road closed to traffic that ends 1.5 km from it
    When Giulia opens Your route on her 390 px wide phone
    Then the stop "Rifugio Barbara" shows the tag "closed road · 1.5 km" in full, its name cut short if needed
    And the row stays one line, without sideways scrolling

  @US-10b @J-01 @FR-5.8 @D453 @D460 @ui
  Scenario: Check before you go lists each road to check on the ground in route order
    Given the route of "Alpi Occidentali giugno 2027" drives "Colle del Sommeiller" back the way it came, then reaches "Lago Nero" 1.2 km from the nearest road
    When Marco presses "⚠ N" on Your route
    Then "Check before you go" has the box "2 roads to check on the ground"
    And it lists, in route order, "Colle del Sommeiller" with "Drives the trail back the way it came. Check it can be driven in reverse." and "Lago Nero" with "Lago Nero is 1.2 km from the nearest road. The last part is a straight line.", each with its disc
    And the box "roads not confirmed" is gone

  @US-10b @J-01 @FR-5.8 @D453 @D460 @edge @ui
  Scenario: One road to check is told as one
    Given the route of "Alpi Occidentali giugno 2027" reaches "Lago Nero" 1.2 km from the nearest road and has no other compromise
    When Marco presses "⚠ N" on Your route
    Then "Check before you go" has the box "1 road to check on the ground"

  @US-10b @J-01 @HC-1 @D460 @edge @ui
  Scenario: A route whose only compromise is a trail driven back still asks to check it
    Given the route of "Alpi Occidentali giugno 2027" drives "Colle del Sommeiller" back the way it came and has no other compromise
    When Marco opens Your route
    Then the title row shows "⚠ N" counting the box "1 road to check on the ground"
    And the stop shows the tag "driven back"

  @US-10b @J-01 @FR-8.2 @D453 @D459 @error @ui
  Scenario: A place too far from any road is told how far it is and what the planner can bridge
    Given a plan of "Alpi Occidentali giugno 2027" failed because "Lago Nero" is 2100 m from the nearest road
    When Marco opens Your route
    Then he reads "Lago Nero is 2.1 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it."

  @US-10b @J-01 @FR-8.2 @D459 @edge @ui
  Scenario: 1,501 m reads 1.6 km, never 1.5 km
    Given a plan of "Alpi Occidentali giugno 2027" failed because "Lago Nero" is 1501 m from the nearest road
    When Marco opens Your route
    Then he reads "Lago Nero is 1.6 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it."

  @US-10b @J-01 @FR-8.2 @D464 @error @ui
  Scenario: Several places too far get one line each and the limit once
    Given a plan of "Alpi Occidentali giugno 2027" failed because "Rifugio Barbara" is 1800 m and "Lago Nero" 2100 m from the nearest road
    When Marco opens Your route
    Then he reads "Rifugio Barbara is 1.8 km from the nearest road." and "Lago Nero is 2.1 km from the nearest road."
    And then once "The planner can bridge up to 1.5 km. Move them closer to a road, or exclude them."

  @US-10b @J-01 @FR-8.2 @D464 @error @ui
  Scenario: A Start too far from any road is named in the failure
    Given a plan of "Alpi Occidentali giugno 2027" failed because its Start "Rifugio Gardetta" is 2400 m from the nearest road
    When Marco opens Your route
    Then he reads "Rifugio Gardetta is 2.4 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it."
    And no other place is named

  @US-10b @J-01 @FR-8.2 @D360 @D459 @edge @ui
  Scenario: A place outside the road map keeps its own line
    Given a plan of "Alpi Occidentali giugno 2027" failed because "Isola del Giglio" is outside the road map
    When Marco opens Your route
    Then he reads the line that "Isola del Giglio" is outside the road map, not a distance from the nearest road

  @US-10b @J-01 @D459 @edge @ui
  Scenario: A failed plan stored before this update shows the lines it showed before
    Given a plan of "Alpi Occidentali giugno 2027" that failed before this update, so it holds no distance from the nearest road
    When Marco opens Your route
    Then he reads the same failure lines as before the update, and no error

  @US-10b @US-15 @J-01 @FR-5.8 @D462 @ui
  Scenario: The map draws a compromise road along the road, orange dotted with "!"
    Given the route of "Alpi Occidentali giugno 2027" reaches "Lago Nero" 1.2 km from the nearest road
    When Marco opens the map of the route
    Then the road to "Lago Nero" is drawn orange dotted with a "!" whose title is its sentence
    And it is not drawn grey as "route not available"
