# Slice 08 - fix backwards and broken input data before it reaches the plan. US-13, US-14 (J-02).
# Executable SSOT (D140), restated by DISTILL on 2026-11-30 (D403-D410) from the DISCUSS gap check and DESIGN D385-D402.
# HC-1 (explicit reverse), FR-2.6, FR-2.7, FR-6.7, FR-8.3. ADR-018 (versioned track files, crash consistency).
# Fixtures are synthetic, built in test code (steps/gpx_corpus.py, D403); the owner's files never enter the repository.
# A trail's direction is said as the owner approved it (D402): FROM the {compass side} end ({height} m) TO the
# {compass side} end ({height} m); a loop by its turning. Warnings never block an import (D393).
# "The original kept by the planner is unchanged" is the FR-2.3 exception (D186). The crash Given writes the reversed
# file a crashed reverse leaves behind with the planner's own file store while the planner is stopped (waiver W6, D406).
# Non-@ui scenarios are checked at the planner (test_slice_08.py); @ui ones in tests/e2e/input-hygiene.spec.ts.

@slice-08
Feature: Backwards and broken trail data is fixed or flagged
  As Marco, I want to turn round a trail I recorded backwards on purpose, and to be warned about broken or duplicate
  data, so that bad input never quietly reaches my plan.

  # ===================== US-13 Reverse a backwards recording (J-02, HC-1) =====================

  @US-13 @J-02 @HC-1 @FR-2.7 @driving_port @real-io @adapter-integration
  Scenario: Marco fixes a descent recorded uphill
    Given the route of the day trip over "Colle del Jafferau descent" and "Briancon" is up to date
    And the details of "Colle del Jafferau descent" say it is driven FROM the east end (1,030 m) TO the west end (2,800 m)
    When Marco reverses the direction of "Colle del Jafferau descent"
    Then the details of "Colle del Jafferau descent" say it is driven FROM the west end (2,800 m) TO the east end (1,030 m)
    And the history of "Colle del Jafferau descent" shows the time of the reverse and "now FROM the west end TO the east end"
    And the route is out of date
    And the original of "jafferau-descent.gpx" kept by the planner is byte-identical to the file he chose

  @US-13 @J-02 @HC-1 @FR-2.7 @edge
  Scenario: Reversing a loop flips its driving direction
    Given Marco has added the GPX file "jafferau-loop.gpx"
    And "Jafferau loop" is driven clockwise, starting and ending at the north end
    When Marco reverses the direction of "Jafferau loop"
    Then "Jafferau loop" is driven anticlockwise, starting and ending at the north end

  @US-13 @J-02 @HC-1
  Scenario: Nothing but the explicit action changes a trail's direction
    Given the route of the day trip over "Strada dell'Assietta" and "Briancon" is up to date
    And Marco has renamed "Strada dell'Assietta" to "Assietta high road" and noted "ford at km 12" on it
    When Marco plans the route
    Then "Assietta high road" runs from Pian dell'Alpe to Sestriere in its details, the itinerary and the exported file

  @US-13 @J-02 @HC-1 @D395 @error
  Scenario: A reverse confirmed from an outdated dialog is refused
    Given Marco has added the GPX file "jafferau-descent.gpx"
    And the reverse dialog of "Colle del Jafferau descent" is open in two windows
    And Marco has confirmed the reverse in the first window
    When Marco confirms the reverse in the second window
    Then he is told the direction of the trail has changed since the dialog opened
    And "Colle del Jafferau descent" was reversed once: FROM the west end (2,800 m) TO the east end (1,030 m), with one history entry

  @US-13 @J-02 @HC-1 @D395 @edge
  Scenario: A trail out of the plan can be reversed and stays out of the plan
    Given Marco has added the GPX file "jafferau-descent.gpx"
    And Marco has excluded "Colle del Jafferau descent"
    When Marco reverses the direction of "Colle del Jafferau descent"
    Then the details of "Colle del Jafferau descent" say it is driven FROM the west end (2,800 m) TO the east end (1,030 m)
    And "Colle del Jafferau descent" is still out of the plan

  @US-13 @J-02 @D389 @D401 @edge
  Scenario: The trip's own loop distance and gap warning survive a reverse
    Given Marco has added the GPX file "jafferau-descent.gpx"
    And Marco has set the trip's loop distance to 100 m and its gap warning to 2 km
    When Marco reverses the direction of "Colle del Jafferau descent"
    Then the trip's loop distance is still 100 m and its gap warning 2 km

  @US-13 @J-02 @HC-1 @technical @error @infrastructure-failure @real-io @adapter-integration
  Scenario: A reverse interrupted by a crash leaves the trail as it was
    Given the route of the day trip over "Colle del Jafferau descent" and "Briancon" is up to date
    And the planner stopped abruptly after writing the reversed trail but before recording the change
    When the planner starts again
    Then the details of "Colle del Jafferau descent" say it is driven FROM the east end (1,030 m) TO the west end (2,800 m)
    And the history of "Colle del Jafferau descent" is empty
    And exporting the earlier route gives exactly the same file as before

  @US-13 @J-02 @HC-1 @technical @edge @real-io
  Scenario: A trail reversed while a plan is being made keeps that plan on the old direction
    Given a plan of the day trip over "Strada dell'Assietta" and "Briancon" is being made
    When Marco reverses the direction of "Strada dell'Assietta" before the plan finishes
    Then the finished route drives "Strada dell'Assietta" from Pian dell'Alpe to Sestriere
    And the finished route is out of date at once

  @US-13 @J-02 @HC-1 @ui
  Scenario: The reverse dialog says which way the trail will be driven
    Given the trip "Alpi Occidentali giugno 2027" with "Colle del Jafferau descent" is open in Marco's desktop browser
    When he chooses "Reverse direction" in the details of "Colle del Jafferau descent"
    Then the dialog says "Colle del Jafferau descent will be driven FROM the west end (2,800 m) TO the east end (1,030 m). Your route will be out of date."
    And after "Reverse" the details say "FROM the west end (2,800 m) TO the east end (1,030 m)" and the history shows "Reversed on"

  @US-13 @J-02 @HC-1 @error @ui
  Scenario: Cancelling the reverse dialog changes nothing
    Given the trip "Alpi Occidentali giugno 2027" with "Colle del Jafferau descent" is open in Marco's desktop browser
    When he chooses "Reverse direction" in the details of "Colle del Jafferau descent" and then "Cancel"
    Then the details still say "FROM the east end (1,030 m) TO the west end (2,800 m)"
    And the history has no new entry and the route is not marked Out of date

  @US-13 @J-02 @HC-1 @edge @ui
  Scenario: The reverse dialog of a loop states its new turning
    Given the trip "Alpi Occidentali giugno 2027" with "Jafferau loop" is open in Marco's desktop browser
    When he chooses "Reverse direction" in the details of "Jafferau loop"
    Then the dialog says "Jafferau loop will be driven anticlockwise, starting and ending at the north end"

  @US-13 @J-02 @HC-1 @edge @ui
  Scenario: An end with no height is named by its compass side only
    Given the trip "Alpi Occidentali giugno 2027" with "Maira-Varaita ridge" is open in Marco's desktop browser
    When he chooses "Reverse direction" in the details of "Maira-Varaita ridge"
    Then the dialog says "Maira-Varaita ridge will be driven FROM the east end TO the west end. Your route will be out of date."

  # ===================== US-14 Broken data warnings and Results Warnings (J-02) =====================

  @US-14 @J-02 @FR-2.6 @error
  Scenario: A huge jump between points is flagged on import
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX file "lombarda-glitch.gpx"
    Then "Colle della Lombarda" is added with the warning "jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import"
    And "Colle della Lombarda" is 29.7 km long, the jump included

  @US-14 @J-02 @FR-2.6 @error @edge
  Scenario: A trail with a single point is flagged and still added
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX file "sommeiller-stub.gpx", which contains 1 point
    Then "Sommeiller stub" is added with the warning "sommeiller-stub.gpx contains only 1 point"
    And the details of "Sommeiller stub" show 0.0 km, the same point at both ends, a climb of "n/a" and no "Loop" label

  @US-14 @J-02 @FR-2.6 @D401 @edge
  Scenario: A trail of a single point can be planned
    Given the route of the day trip over "Sommeiller stub" and "Briancon" is up to date
    When Marco plans the route
    Then the itinerary reaches "Sommeiller stub" with 0.0 km off-road

  @US-14 @J-02 @FR-8.3 @error
  Scenario: The same file imported twice is flagged as a duplicate
    Given Marco has added the GPX file "assietta.gpx"
    When Marco adds the GPX file "assietta.gpx" again
    Then "Strada dell'Assietta (2)" is added with the warning "Possible duplicate of 'Strada dell'Assietta'"

  @US-14 @J-02 @FR-8.3 @edge
  Scenario Outline: Places close to an existing place are flagged
    Given Marco has added the place "Briancon" to the trip "Alpi Occidentali giugno 2027"
    When Marco adds the place "Briancon centro" <distance> m north of "Briancon"
    Then "Briancon centro" is added <outcome>

    Examples:
      | distance | outcome                                                       |
      | 30       | with the warning "Possible duplicate of 'Briancon' (30 m away)" |
      | 80       | without a warning                                             |

  @US-14 @J-02 @FR-2.6 @technical @edge
  Scenario: Sparse tracks are not flagged as jumps
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX files "forum-sparse.gpx" and "forum-gap.gpx" in one go
    Then "Forum sparse track" is added without a warning
    And "Forum gap track" is added with the warning "jump of 5.1 km between points 6 and 7 - length includes this jump; fix the file and re-import"

  @US-14 @J-02 @FR-2.6 @D393 @edge
  Scenario: A new gap warning leaves the warnings already given as they were
    Given Marco has added the GPX file "lombarda-glitch.gpx"
    When Marco sets the trip's gap warning to 20 km
    Then the details of "Colle della Lombarda" still show the warning "jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import"
    And the trip needs no new route for it

  @US-14 @J-02 @FR-2.6 @D393 @edge
  Scenario: A new gap warning applies to the files added after it
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    And Marco has set the trip's gap warning to 20 km
    When Marco adds the GPX file "lombarda-second-try.gpx"
    Then "Colle della Lombarda again" is added without a warning

  @US-14 @J-02 @FR-2.6 @error
  Scenario Outline: A gap warning outside 0.5 to 100 km is refused
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco sets the trip's gap warning to <km> km
    Then he is told "Gap warning must be 0.5 to 100 km"
    And the trip's gap warning is still 5 km

    Examples:
      | km  |
      | 0.4 |
      | 101 |

  @US-14 @J-02 @FR-6.7 @error
  Scenario: The results list unresolved import warnings for the run
    Given the route of the day trip over "Strada dell'Assietta" and "Briancon" is up to date
    And Marco has added the GPX files "lombarda-glitch.gpx" and "assietta.gpx"
    When Marco plans the route
    Then the Warnings section of the route lists "Colle della Lombarda: jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import"
    And it lists "Strada dell'Assietta (2): Possible duplicate of 'Strada dell'Assietta'"
    And it lists nothing else

  @US-14 @J-02 @FR-6.7 @D393
  Scenario: A resolved warning disappears from the next run
    Given the route lists the warnings of "Colle della Lombarda" and "Strada dell'Assietta (2)"
    And Marco has removed "Strada dell'Assietta (2)"
    When Marco plans the route
    Then the Warnings section of the route lists only "Colle della Lombarda: jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import"

  @US-14 @J-02 @FR-6.7 @D391 @D393
  Scenario: A dismissed warning is gone and the route stays up to date
    Given the route lists the warnings of "Colle della Lombarda" and "Strada dell'Assietta (2)"
    When Marco dismisses the warning of "Colle della Lombarda"
    Then the details of "Colle della Lombarda" show no warning
    And the route is still up to date
    And dismissing it a second time changes nothing

  @US-14 @J-02 @FR-6.7 @edge
  Scenario: The warnings of a trail out of the plan are not listed
    Given the route lists the warnings of "Colle della Lombarda" and "Strada dell'Assietta (2)"
    And Marco has excluded "Colle della Lombarda"
    When Marco plans the route
    Then the Warnings section of the route lists only "Strada dell'Assietta (2): Possible duplicate of 'Strada dell'Assietta'"

  # D467 (slice 06b DISTILL, 2026-12-05): reworded to the Check dialog (D441) in the owner's words (D453). The planner
  # gives each row to check its words; the box "N roads to check on the ground" is the browser's (compromise-legs.spec.ts).
  @US-14 @US-10b @J-02 @FR-5.8 @FR-6.7 @D457 @D460 @edge @slice-06b @pending
  Scenario: Check before you go lists the roads to check on the ground, retraces included
    Given a route of "Alpi Occidentali giugno 2027" drives "Colle del Sommeiller" back the way it came
    And then it reaches "Rifugio Barbara" only by a road closed to traffic
    When Marco opens that route
    Then the roads to check on the ground are "Colle del Sommeiller" with "Drives the trail back the way it came. Check it can be driven in reverse." and "Rifugio Barbara" with "Uses a road closed to traffic (no access, closed or restricted).", in route order
    And no other stop of the route is tagged

  @US-14 @J-02 @FR-2.6 @FR-8.3 @ui
  Scenario: A warning shows as the row's status icon and in the details with Dismiss
    Given the trip "Alpi Occidentali giugno 2027" with "Colle della Lombarda" is open in Marco's desktop browser
    When he points at the status icon of "Colle della Lombarda"
    Then it says "Check this: jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import"
    And after "Dismiss" in its details the row shows no warning icon and keeps one line

  @US-14 @J-02 @FR-8.3 @edge @ui
  Scenario: A place added next to another closes the Add dialog and its row shows the warning
    Given the trip "Alpi Occidentali giugno 2027" with "Briancon" is open in Marco's desktop browser
    When he adds "Briancon centro" 30 m north of "Briancon" with "Enter coordinates"
    Then the Add dialog closes
    And the row "Briancon centro" shows the warning icon "Check this: Possible duplicate of 'Briancon' (30 m away)"

  @US-14 @J-02 @FR-6.7 @ui
  Scenario: Your route lists its warnings, and shows no Warnings section when there are none
    Given the day trip "Alpi Occidentali giugno 2027" with "Colle della Lombarda" has an up-to-date route in Marco's desktop browser
    When he reads Your route
    Then the Warnings section shows "Colle della Lombarda: jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import"
    And a route of a trip without warnings shows no Warnings section
