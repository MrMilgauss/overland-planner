# Slice 11 - device-ready GPX files of the whole trip and of each stint, and deleting a trip. US-18a, US-18b (J-04),
# FR-10.4 per-stint GPX (D422, D524), US-34 "Delete a trip I no longer need" (J-01, D526).
# Executable SSOT (D140). DISCUSS "Slice 11 gap check and stories" (D524-D531), DESIGN "Slice 11 device GPX, stint
# files and deleting a trip" with its Revision 1 (D532-D544), DISTILL D545-D554. ADR-007 Amendment 4, ADR-010
# Amendment 3, ADR-018 Amendment 4. FR-5.8 (GPX marks), FR-6.3, FR-9.1, FR-9.3, FR-10.4, A-5.
#
# Restated in the owner's words (D542): plans are named by the date and time they were made, never by a number (D491,
# D514); "out of date", not "stale"; the one device check is GPX Viewer 2 on the owner's iPhone, optional and @manual
# (D527), in place of the OsmAnd, Locus and Garmin checks. Every file the planner gives is checked against the vendored
# GPX 1.1 XSD and read back: waypoint order, track order, trail direction and point count, the UNCONFIRMED marks (D527).
#
# Bound at the planner: test_slice_11.py with steps/device_gpx_steps.py and the shared steps of slices 06b, 07, 10 and
# stints. @ui scenarios: tests/e2e/device-gpx.spec.ts (Playwright, test.fixme until DELIVER), the stint totals as
# Vitest examples of web/src/lib/stintLayout.test.ts (20-04). The K1 scenario stays @pending (D529).

@slice-11 @pending
Feature: Device-ready GPX files that say what to trust, and deleting a trip
  As Marco, I want one standard GPX file of the whole trip and one for each stint, with the real roads and every mark,
  so that Giulia and I can load them on the phone and know what to check on the ground;
  and I want to delete a trip I no longer need, without losing the roads the planner already knows.

  # ===================== US-18a The whole-trip file (J-04, A-5) =====================

  @US-18a @J-04 @A-5 @FR-9.1 @FR-9.3 @K6 @D527 @D532 @driving_port @real-io @adapter-integration
  Scenario: The whole-trip file is standard GPX and its roads follow the road
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    When Marco exports his route as a GPX file
    Then the file is standard GPX 1.1 without proprietary extensions
    And each road in the file follows the real road, not a straight line between its ends
    And nothing changed in his trip or its plans

  @US-18a @J-04 @A-5 @D-10 @D527
  Scenario: The whole-trip file holds the trip in the order of the itinerary
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    When Marco exports his route as a GPX file
    Then the waypoints are the places of the itinerary in its order, "Casa Marco, Torino (S/E)" first and only once
    And the roads and trails come in the order of the itinerary, each trail right after the road into it
    And each road is named by its number from 1 and the places it joins, as "Leg 1: Casa Marco, Torino -> Strada dell'Assietta"

  @US-18a @J-04 @HC-1 @HC-5 @D527
  Scenario: A trail keeps every point and the direction the plan drives it
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    When Marco exports his route as a GPX file
    Then "Strada dell'Assietta" in the file has as many points as "assietta.gpx"
    And it runs from the end where the plan enters it to the end where the plan leaves it

  @US-18b @J-04 @HC-3 @FR-6.3 @D534
  Scenario: The file says what the plan considered
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    When Marco exports his route as a GPX file
    Then the file's description starts "What this plan considered (5):"
    And it lists "Casa Marco, Torino - Included - stops 1 and 5" and each other included place or trail with its stop
    And the line of "Via del Sale" reads "Via del Sale - Excluded"
    And it has no line about roads to check on the ground
    And nothing in the file says the plan is out of date

  @US-18b @J-04 @D534
  Scenario: Each place in the file says where it is in the route
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    When Marco exports his route as a GPX file
    Then the waypoint "Casa Marco, Torino (S/E)" is described "Stops 1 and 5 - Included"
    And every other waypoint is described "Stop N - Included", N its place in the itinerary

  # ===================== US-18b What the file tells me to trust (J-04) =====================

  @US-18b @J-04 @D534 @D542 @edge
  Scenario: A plan made before the trip changed is labelled out of date in the file
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    And Marco has since added "Forte di Fenestrelle" to the trip
    When Marco exports his route as a GPX file
    Then the trip name inside the file ends with "(out of date)"
    And the file's description starts "The trip changed since this plan."
    And the file name says nothing about the plan being out of date

  @US-18b @J-04 @FR-10.4 @D534 @D535 @edge
  Scenario: A stint file of a plan made before the trip changed is labelled out of date too
    Given Marco has started a new stint at "Via del Sale"
    And Marco has since added "Forte di Fenestrelle" to the trip
    When Marco downloads the file of each stint
    Then the trip name inside the file of stint 2 ends with "(out of date)"
    And the description of that file starts "The trip changed since this plan."

  # D467 (slice 06b DISTILL): the marks in the owner's words (D453, D457), on the compromise road of slice 06b.
  @US-18b @J-04 @FR-5.8 @D453 @D457 @D467 @edge
  Scenario: Roads to check and trails driven back are marked in the file
    Given the trip "Alpi Occidentali giugno 2027" goes from "Casa Marco, Torino" over the trail "Colle del Sommeiller" and back
    And no road leaves the end of "Colle del Sommeiller" at any level
    And the trail "Colle del Sommeiller" starts 600 m from the nearest road
    And Marco has planned the route
    When Marco exports the route as GPX
    Then the name of the road back to "Casa Marco, Torino" ends with "[UNCONFIRMED - The trail starts 0.6 km from the nearest road. The first part is a straight line.]"
    And "Colle del Sommeiller" driven back is its own track right after the trail, its name ending with "[UNCONFIRMED - Drives the trail back the way it came. Check it can be driven in reverse.]"
    And the file's description says "Roads to check on the ground: 3"

  @US-18b @J-04 @HC-1 @D542 @edge @real-io @adapter-integration
  Scenario: An earlier plan keeps the direction it was planned with after the trail is reversed
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And Marco has reversed the direction of "Via del Sale"
    When Marco exports his route as a GPX file
    Then "Via del Sale" in the file still runs the way that plan drove it
    And the trip name inside the file ends with "(out of date)"

  # ===================== When there is no file (D533, D543, D544) =====================

  @US-18b @J-04 @D533 @D542 @error
  Scenario: A failed plan has no file
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And Marco has added "Isola del Giglio", which no road reaches, and the next plan failed
    When Marco asks for the file of the failed plan
    Then he is refused the file with "This plan run failed"
    And the planner lists no file to download for that plan
    And nothing changed in his trip or its plans

  @US-18b @J-04 @D532 @D533 @error @infrastructure-failure
  Scenario: No file while the road shapes cannot be fetched
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    And the routing engine cannot be reached
    When Marco exports his route as a GPX file
    Then he is refused the file with "Road shapes could not be fetched from the routing engine - export not possible right now. Try again later."
    And no file is downloaded
    And nothing changed in his trip or its plans

  @US-18b @J-04 @D544 @error @infrastructure-failure
  Scenario: A routing engine that cannot say which road map it serves means try again later, not plan again
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    And the planner has restarted while the routing engine cannot say which road map it serves
    When Marco exports his route as a GPX file
    Then he is refused the file with "Road shapes could not be fetched from the routing engine - export not possible right now. Try again later."
    And no file is downloaded

  @US-18b @J-04 @D533 @D543 @error
  Scenario: A plan made on an earlier road map is refused until the route is planned again
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    And the road map has been rebuilt since that plan
    When Marco exports his route as a GPX file
    Then he is refused the file with "The road map changed since this plan. Plan the route again to export it."
    And no file is downloaded
    And nothing changed in his trip or its plans

  @US-18b @J-04 @D533 @D544 @error @infrastructure-failure
  Scenario: A road the routing engine no longer finds is refused until the route is planned again
    Given Marco has planned "Alpi Occidentali giugno 2027" on the routing engine, with "Via del Sale" excluded
    And the routing engine no longer finds a road between the places of that plan
    When Marco exports his route as a GPX file
    Then he is refused the file with "The road map changed since this plan. Plan the route again to export it."
    And no file is downloaded
    And nothing changed in his trip or its plans

  @US-18b @J-04 @D533 @error
  Scenario Outline: A plan that no longer exists has no file
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco asks for <what> of a plan that no longer exists
    Then he is refused it with "Plan run not found"
    And nothing changed in his trip or its plans

    Examples:
      | what                  |
      | the whole-trip file   |
      | the export list       |
      | the file of stint 1   |

  @US-18b @J-04 @HC-1 @HC-5 @technical @error @infrastructure-failure @real-io @adapter-integration
  Scenario: Trail points that no longer match the plan refuse the file
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And the stored points of "Via del Sale" were damaged on disk
    When Marco exports his route as a GPX file
    Then he is refused the file with "Track data for this run is inconsistent - recalculate"
    And no file is downloaded

  # ===================== FR-10.4 One file per stint (D524, D528, D535, D536) =====================

  @US-18a @J-04 @FR-10.4 @D524 @D535 @D536 @driving_port
  Scenario: A route cut into two stints offers the whole trip and one file per stint
    Given the planner runs on Rome time
    And Marco has started a new stint at "Via del Sale"
    When Marco opens the export list of his route
    Then it lists the whole trip, then "Stint 1" and "Stint 2"
    And their files are "alpi-occidentali-giugno-2027 2026-11-02 2030 estimate.gpx", "alpi-occidentali-giugno-2027 2026-11-02 2030 stint 1 estimate.gpx" and "alpi-occidentali-giugno-2027 2026-11-02 2030 stint 2 estimate.gpx"
    And nothing changed in his trip, its plans or their stints

  @US-18a @J-04 @FR-10.4 @D527 @D528 @D535 @real-io @adapter-integration
  Scenario: Each stint file is standard GPX and holds its own part of the route
    Given Marco has started a new stint at "Via del Sale"
    When Marco downloads the file of each stint
    Then each stint file is standard GPX 1.1 without proprietary extensions
    And the file of stint 1 holds the waypoints "Casa Marco, Torino (S/E)", "Briancon" and "Lago del Moncenisio", and the roads into "Briancon" and "Lago del Moncenisio"
    And the file of stint 2 starts at "Lago del Moncenisio", where stint 1 ended, and holds the road into "Via del Sale", the trail "Via del Sale" and the road into "Casa Marco, Torino"
    And nothing changed in his trip, its plans or their stints

  @US-18b @J-04 @FR-10.4 @D528 @D535
  Scenario: A stint file says which stint it is
    Given the planner runs on Rome time
    And Marco has started a new stint at "Via del Sale"
    When Marco downloads the file of each stint
    Then the trip name inside the file of stint 2 is "Alpi Occidentali giugno 2027, plan of 2 Nov 2026 20:30, Stint 2 (stint 2 of 2) (estimate)"
    And its description reads "Stint 2 of 2: stops 4 to 5 of 5", then "Stop 4 - Via del Sale - Included" and "Stop 5 - Casa Marco, Torino - Included"
    And its first waypoint is described "Start of this stint - end of Stint 1"

  @US-18a @J-04 @FR-10.4 @D535
  Scenario: A road reads the same in a stint file as in the whole-trip file
    Given Marco has started a new stint at "Via del Sale"
    And Marco has downloaded the whole-trip file of his route
    When Marco downloads the file of each stint
    Then every track of each stint file is in the whole-trip file, with the same name and the same points
    And together the stint files hold every track of the whole-trip file exactly once

  @US-18a @J-04 @FR-10.4 @D535 @edge
  Scenario: A stint of an earlier plan is exported as it was saved
    Given Marco has started a new stint at "Via del Sale" and then planned the route again
    When Marco downloads the file of stint 2 of the earlier route
    Then that file holds the trail "Via del Sale" and the road into "Casa Marco, Torino"
    And its trip name says "(stint 2 of 2)"

  @US-18a @J-04 @FR-10.4 @D524 @D535 @edge
  Scenario: A route with no stints offers only the whole-trip file
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco opens the export list of his route
    Then it lists only the whole trip
    And nothing changed in his trip, its plans or their stints

  @US-18a @J-04 @FR-10.4 @D533 @D535 @error
  Scenario Outline: A stint the route does not have is refused
    Given Marco has started a new stint at "Via del Sale"
    When Marco asks for the file of stint <k> of his route
    Then he is refused the file with "Stint not found"
    And no file is downloaded

    Examples:
      | k |
      | 3 |
      | 0 |

  @US-18a @J-04 @FR-10.4 @D533 @D535 @error
  Scenario: A route with no stints has no stint file
    Given the route of "Alpi Occidentali giugno 2027" is planned
    When Marco asks for the file of stint 1 of his route
    Then he is refused the file with "Stint not found"
    And no file is downloaded

  # ===================== The browser (D528, D537, D538) =====================

  @US-18a @J-04 @FR-10.4 @D524 @D528 @D536 @D537 @ui
  Scenario: The export list shows the whole trip and each stint with its file
    Given Marco has cut his route into two stints
    When Marco presses "Export GPX"
    Then a list titled "Export GPX" shows "Whole trip · 5 stops · km · time" and one row per stint, "Stint 1 · 3 stops · km · time" and "Stint 2 · 2 stops · km · time"
    And each stint row has the colour band of its stint on Your route and its file name under it
    And each row has its own Download button

  @US-18a @J-04 @FR-10.4 @D524 @D537 @ui
  Scenario: Each row of the export list downloads its own file
    Given Marco has opened the export list of a route cut into two stints
    When Marco presses Download on "Stint 2"
    Then the browser saves the file named as listed under "Stint 2"
    And the list stays open for the next file

  @US-18a @J-04 @D524 @D537 @ui @edge
  Scenario: A route without stints downloads the whole trip at once
    Given Marco's route has no stints
    When Marco presses "Export GPX"
    Then "Export GPX" reads "Preparing the file…" until the file is ready
    And the browser saves the whole-trip file, with no list in between

  @US-18b @J-04 @D528 @D537 @ui @error
  Scenario: A refused export shows a red line and saves no file
    Given Marco's route has no stints and the road shapes cannot be fetched
    When Marco presses "Export GPX"
    Then a red line under "Export GPX" reads "Road shapes could not be fetched from the routing engine - export not possible right now. Try again later."
    And no file is saved

  @US-18b @J-04 @D528 @D537 @ui @error
  Scenario: A refused stint file shows its red line under its own row
    Given Marco has opened the export list of a route cut into two stints
    And the planner refuses the file of stint 2 because the road map changed
    When Marco presses Download on "Stint 2"
    Then a red line under the row of "Stint 2" reads "The road map changed since this plan. Plan the route again to export it."
    And no file is saved, and the other rows can still be downloaded

  @US-18b @J-04 @D542 @ui @error
  Scenario: A failed plan offers no Export GPX
    Given the latest plan of Marco's trip failed and the trip has no earlier route
    When Marco looks at Couldn't plan
    Then no "Export GPX" is offered there

  @US-18a @J-04 @FR-10.4 @D535 @D537 @ui @edge
  Scenario: An earlier plan exports its own stint files
    Given an earlier plan of Marco's trip was cut into two stints and the trip has been planned again since
    And Marco has opened that plan from History
    When Marco presses "Export GPX"
    Then the list shows that plan's two stints, with its own file names

  @US-18a @J-04 @FR-10.4 @D537 @phone @ui
  Scenario: Giulia downloads a stint file on her phone
    Given Giulia has opened the export list of the route cut into two stints on her phone
    When Giulia presses Download on "Stint 2"
    Then her phone saves the stint file under its listed name
    And nothing on the export list is wider than her screen

  @US-33 @J-04 @D530 @D538 @ui
  Scenario: The stint totals add up to the route total
    Given a route of 14h01m20s and 300.04 km cut into two stints, the first ending at 4h00m40s and 120.06 km
    When Marco looks at the stint totals on Your route and on the export list
    Then the stints read "4h01" and "10h00", and the route "14h01"
    And the stints read "120.1 km" and "179.9 km", and the route "300.0 km"

  # ===================== US-34 Delete a trip I no longer need (J-01, D526, D539) =====================

  @US-34 @J-01 @D526 @D539 @driving_port @real-io @adapter-integration
  Scenario: Marco deletes a trip he no longer needs
    Given Marco has started a new stint at "Via del Sale"
    And Marco also has the trip "Giro corto" with "Casa Marco, Torino" and "Briancon"
    When Marco deletes the trip "Alpi Occidentali giugno 2027"
    Then "Alpi Occidentali giugno 2027" is no longer in his list of trips
    And none of its places, trails, plans or stints opens any more
    And nothing of its trails is kept
    And the files he imported stay until the planner tidies up files no trip uses
    And "Giro corto" is as it was, and the planner knows as many roads as before

  @US-34 @J-01 @D526 @D539
  Scenario: The roads the planner already knows stay when a trip is deleted
    Given Marco has deleted the trip "Alpi Occidentali giugno 2027" and kept "Giro corto"
    When Marco plans the route of "Giro corto"
    Then the planner looks up no road

  @US-34 @J-01 @D539 @error
  Scenario: A trip that no longer exists cannot be deleted
    Given Marco has deleted the trip "Alpi Occidentali giugno 2027" and kept "Giro corto"
    When Marco deletes the trip "Alpi Occidentali giugno 2027" again, from a window he left open
    Then the planner answers that it does not know that trip
    And nothing changed in his trips

  @US-34 @J-01 @D526 @D539 @error
  Scenario: A trip whose route is being planned cannot be deleted
    Given a plan of "Alpi Occidentali giugno 2027" is being made, with its stops and its trail
    When Marco deletes the trip "Alpi Occidentali giugno 2027"
    Then he is told "Alpi Occidentali giugno 2027 is planning a route right now. Wait until the plan ends, then delete it."
    And nothing changed in his trips

  @US-34 @J-01 @D526 @D539 @edge
  Scenario: Once the plan has ended the trip can be deleted
    Given Marco was told that "Alpi Occidentali giugno 2027" is planning a route right now
    And that plan has ended
    When Marco deletes the trip "Alpi Occidentali giugno 2027" again
    Then "Alpi Occidentali giugno 2027" is no longer in his list of trips

  @US-34 @J-01 @D526 @D540 @ui
  Scenario: Each trip in the list has a bin to delete it
    Given Marco has two trips
    When Marco looks at the list of his trips
    Then each row ends with a bin button named "Delete <trip>" with the tooltip "Delete trip"

  @US-34 @J-01 @D526 @D540 @D543 @ui
  Scenario: The delete dialog says what goes and what stays, with Cancel first
    Given Marco has a trip with 4 places and 1 plan cut into two stints
    When Marco presses the bin of that trip
    Then a dialog titled 'Delete "<trip>"?' says its 4 places, its trails and its 1 plan go, with their History and stints
    And it says "Roads the planner already knows stay: other trips use them too." and "This cannot be undone."
    And Cancel has the focus, and "Delete trip" is the danger button

  @US-34 @J-01 @D526 @D540 @ui @edge
  Scenario: Cancel keeps the trip
    Given Marco has opened the delete dialog of a trip
    When Marco presses Cancel
    Then the dialog closes and the trip is still in the list

  @US-34 @J-01 @D526 @D539 @D540 @ui
  Scenario: Deleting removes the trip from the list
    Given Marco has opened the delete dialog of a trip
    When Marco presses "Delete trip"
    Then the dialog closes and the trip's row is gone from the list
    And the other trips are still there

  @US-34 @J-01 @D526 @D540 @ui @error
  Scenario: A trip being planned is not deleted, and the dialog says why
    Given Marco has opened the delete dialog of a trip whose route is being planned
    When Marco presses "Delete trip"
    Then a red line inside the dialog reads "<trip> is planning a route right now. Wait until the plan ends, then delete it."
    And the dialog stays open and the trip stays in the list

  # ===================== The device check and the backlog =====================

  @US-18a @J-04 @A-5 @K6 @D527 @manual
  Scenario: A stint file opens in GPX Viewer 2 on Marco's iPhone
    Given Marco has downloaded the file of stint 2 of his route on his iPhone
    When he opens it in GPX Viewer 2
    Then GPX Viewer 2 shows the stint's waypoints, its roads and its trail in route order, with no import error

  # D529: the K1 first-export timing goes to the backlog with the K1 North Star measurement (a new stored time and a
  # diagnostics line, no screen value for the owner now). Stays @pending; not bound by test_slice_11.py.
  @US-18a @J-04 @K1 @kpi @technical @pending
  Scenario: The first export of a big trip records how long planning took
    Given Marco started the trip "Alpi Occidentali giugno 2027" this evening and it now has 20 places and trails
    When he exports its route for the first time
    Then the diagnostics page shows the active planning time from the first place to that export
