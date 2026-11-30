# Slice 07 - import real, messy GPX collections with trustworthy stats. US-11a, US-11b (J-02), US-12 (J-01).
# Executable SSOT (D140), restated by DISTILL on 2026-11-30 (D403-D410) from the DISCUSS gap check and DESIGN D385-D402.
# FR-2.1-2.5, 2.8, 3.2. Fixtures are synthetic, built in test code (steps/gpx_corpus.py, D403): the owner's own files
# and any coordinate taken from them never enter the repository (D380). Marco adds files with the Add dialog's
# "Add a GPX file"; trip rows stay one line (D343), so stats, merge and edits are read in dialogs (D399, D402).
# Recorded exception to "Then asserts outcomes, not storage" (review H-06, D186): FR-2.3 promises the original file is
# kept unmodified, so "The original file is kept unmodified" reads the kept original.
# Non-@ui scenarios are checked at the planner (test_slice_07.py); @ui ones in tests/e2e/gpx-import.spec.ts.

@slice-07 @pending
Feature: Real GPX collections import cleanly
  As Marco, I want to add my whole folder of trails at once and get correct stats for each,
  so that I never clean files by hand before planning.

  # ===================== US-11a Import real GPX files with stats (J-02) =====================

  @US-11a @J-02 @FR-2.1 @FR-2.4 @driving_port @real-io @adapter-integration
  Scenario: Several files are imported at once with their stats
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX files "assietta.gpx", "jafferau-loop.gpx" and "maira-varaita.gpx" in one go
    Then 3 trails are added: "Strada dell'Assietta", "Jafferau loop" and "Maira-Varaita ridge"
    And the details of "Strada dell'Assietta" show 34.2 km, a climb of +441 / -558 m and an estimated 2h17
    And the details of "Strada dell'Assietta" say it is driven FROM the north-east end (1,650 m) TO the south-west end (1,530 m)

  @US-11a @J-02 @D149 @error @edge
  Scenario: One bad file among several does not stop the others
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX files "assietta.gpx", "notes.gpx" and "jafferau-loop.gpx" in one go
    Then 2 trails are added: "Strada dell'Assietta" and "Jafferau loop"
    And he is told "notes.gpx is not a valid GPX file"

  @US-11a @J-02 @FR-2.2 @edge
  Scenario: A file with two segments becomes two trails
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX file "via-del-sale.gpx", which holds 2 segments of one track
    Then 2 trails are added: "Via del Sale · part 1" and "Via del Sale · part 2"
    And "Via del Sale · part 1" is 9.3 km long and "Via del Sale · part 2" is 9.6 km long

  @US-11a @J-02 @FR-2.3 @real-io @adapter-integration
  Scenario: The original file is kept unmodified
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX file "via-del-sale.gpx", which holds 2 segments of one track
    Then the original of "via-del-sale.gpx" kept by the planner is byte-identical to the file he chose
    And the details of both parts name "via-del-sale.gpx" as their source

  @US-11a @J-02 @FR-2.4 @edge
  Scenario: A file without elevation still imports
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX file "maira-varaita.gpx", which has no elevation
    Then the details of "Maira-Varaita ridge" show 69.5 km and a climb of "n/a"

  @US-11a @J-02 @HC-1
  Scenario: Entry and exit are the first and last recorded points
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds the GPX file "jafferau-descent.gpx"
    Then "Colle del Jafferau descent" starts at the first point of the file and ends at its last
    And the details of "Colle del Jafferau descent" say it is driven FROM the east end (1,030 m) TO the west end (2,800 m)

  @US-11a @J-02 @technical @error @edge @security
  Scenario: More files than the upload limit at once are refused
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco adds 51 GPX files in one go
    Then he is told "At most 50 files can be imported at once"
    And no track is added

  @US-11a @J-02 @FR-2.1 @ui
  Scenario: The Add dialog shows what each GPX file brought
    Given the trip "Alpi Occidentali giugno 2027" is open in Marco's desktop browser
    When he adds "assietta.gpx", "lombarda-glitch.gpx" and "notes.gpx" with "Add a GPX file"
    Then the dialog lists "Strada dell'Assietta" with 34.2 km, +441 / -558 m and 2h17
    And it lists "Colle della Lombarda" with the warning "lombarda-glitch.gpx: jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import"
    And it names "notes.gpx" with "notes.gpx is not a valid GPX file"
    And its only button is "Done"

  @US-11a @J-02 @D343 @ui
  Scenario: The name of a trail opens its details
    Given the trip "Alpi Occidentali giugno 2027" with "Strada dell'Assietta" is open in Marco's desktop browser
    When he clicks the name "Strada dell'Assietta" in the trip list
    Then its details show 34.2 km, FROM the north-east end (1,650 m) TO the south-west end (1,530 m), +441 / -558 m and "2h17"
    And the trip list rows keep one line of the same height

  @US-11a @J-02 @D343 @phone @edge @ui
  Scenario: On a phone the details of a trail fit the screen
    Given Giulia has the trip "Alpi Occidentali giugno 2027" with "Strada dell'Assietta" open on her 390 px wide iPhone
    When she taps the name "Strada dell'Assietta"
    Then its details fit the screen without sideways scrolling

  # ===================== US-11b Merge segments and recognise loops (J-02) =====================

  @US-11b @J-02 @FR-2.2 @driving_port
  Scenario: Two segments of one trail are merged
    Given Marco has added the GPX file "via-del-sale.gpx"
    When Marco merges "Via del Sale · part 1" and "Via del Sale · part 2"
    Then one trail "Via del Sale" of 19.8 km takes the place of the two parts
    And "Via del Sale" runs from Limone Piemonte to Monesi
    And the history of "Via del Sale" says "Made from 2 parts of via-del-sale.gpx"

  @US-11b @J-02 @HC-1 @edge
  Scenario: Merged segments follow the order of the file
    Given Marco has added the GPX file "via-del-sale.gpx"
    When Marco merges "Via del Sale · part 2" and "Via del Sale · part 1", ticked in that order
    Then "Via del Sale" runs from Limone Piemonte to Monesi

  @US-11b @J-02 @HC-1 @D396 @edge
  Scenario: A part Marco reversed keeps its direction in the merged trail
    Given Marco has added the GPX file "via-del-sale.gpx"
    And Marco has reversed the direction of "Via del Sale · part 2"
    When Marco merges "Via del Sale · part 1" and "Via del Sale · part 2"
    Then "Via del Sale" starts at Limone Piemonte and ends where "Via del Sale · part 2" was recorded to begin

  @US-11b @J-02 @error
  Scenario: Trails from different files cannot be merged
    Given Marco has added the GPX files "via-del-sale.gpx" and "assietta.gpx"
    When Marco merges "Via del Sale · part 1" and "Strada dell'Assietta"
    Then he is told "Only segments of the same file can be merged"
    And the trip's trails are unchanged

  @US-11b @J-02 @error
  Scenario: A trail and a place cannot be merged
    Given Marco has added the GPX file "via-del-sale.gpx" and the place "Briancon"
    When Marco merges "Via del Sale · part 1" and "Briancon"
    Then he is told "Only trails can be merged"
    And the trip's trails are unchanged

  @US-11b @J-02 @error @edge
  Scenario: The same part of a file cannot be merged twice
    Given Marco has added the GPX file "via-del-sale.gpx" twice
    When Marco merges "Via del Sale · part 1" and "Via del Sale · part 1 (2)"
    Then he is told "These include the same part of the file twice"
    And the trip's trails are unchanged

  @US-11b @J-02 @FR-2.5 @HC-1 @edge
  Scenario: A loop trail is labelled and keeps its direction
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    And the trip's loop distance is the default 200 m
    When Marco adds the GPX file "jafferau-loop.gpx", whose first and last points are 120 m apart
    Then "Jafferau loop" is labelled "Loop"
    And "Jafferau loop" is driven clockwise, as it was recorded, from Bardonecchia

  @US-11b @J-02 @FR-2.5 @edge
  Scenario: A stricter loop distance changes the label
    Given Marco has added the GPX file "jafferau-loop.gpx"
    When Marco sets the trip's loop distance to 100 m
    Then "Jafferau loop" is no longer labelled "Loop"
    And the trip needs no new route for it

  @US-11b @J-02 @FR-2.5 @error
  Scenario Outline: A loop distance outside 10 to 2,000 m is refused
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    When Marco sets the trip's loop distance to <metres> m
    Then he is told "Loop distance must be 10 to 2,000 m"
    And the trip's loop distance is still 200 m

    Examples:
      | metres |
      | 5      |
      | 2500   |

  @US-11b @J-02 @D389 @D401 @edge
  Scenario: The trip's own loop distance and gap warning survive an import
    Given the trip "Alpi Occidentali giugno 2027" holds no trails yet
    And Marco has set the trip's loop distance to 100 m and its gap warning to 2 km
    When Marco adds the GPX file "assietta.gpx"
    Then the trip's loop distance is still 100 m and its gap warning 2 km

  @US-11b @J-02 @FR-2.2 @ui
  Scenario: Merge waits in the Select bar and lists the parts in the order of the file
    Given the trip "Alpi Occidentali giugno 2027" with the two parts of "via-del-sale.gpx" is open in Marco's desktop browser
    When he ticks "Via del Sale · part 2" and then "Via del Sale · part 1" and chooses "Merge"
    Then the dialog lists "Via del Sale · part 1" before "Via del Sale · part 2" and says "One trail, joined in the order of the file"
    And after "Merge" the trip list shows one row "Via del Sale"

  @US-11b @J-02 @error @ui
  Scenario: A refused merge is told inside the dialog
    Given the trip "Alpi Occidentali giugno 2027" with "Via del Sale · part 1" and "Strada dell'Assietta" is open in Marco's desktop browser
    When he ticks both and chooses "Merge"
    Then the dialog says "Only segments of the same file can be merged"
    And the trip list is unchanged

  @US-11b @J-02 @D389 @ui
  Scenario: Marco sets the loop distance and the gap warning in the trip settings
    Given the trip "Alpi Occidentali giugno 2027" is open in Marco's desktop browser
    When he opens the trip settings and sets the loop distance to 100 m and the gap warning to 2 km
    Then the trip settings show off-road speed 15 km/h, loop distance 100 m and gap warning 2 km, each with its one-line explanation
    And the route is not marked Out of date

  # ===================== US-12 Edit item details (J-01) =====================

  @US-12 @J-01 @FR-4.6 @D392
  Scenario: A duration of his own replaces the estimate in the totals
    Given the route of the day trip over "Strada dell'Assietta" and "Briancon" is up to date
    And the details of "Strada dell'Assietta" show an estimated 2h17
    And Marco has set the duration of "Strada dell'Assietta" to 3h00
    When Marco plans the route
    Then the itinerary shows "Strada dell'Assietta" taking 3h00
    And the off-road total is 3h00

  @US-12 @J-01 @FR-3.2 @D392
  Scenario: A place's visit time counts in the trip time
    Given the route of the day trip over "Strada dell'Assietta" and "Briancon" is up to date
    And Marco has set a visit of 120 minutes at "Briancon"
    When Marco plans the route
    Then the itinerary shows a visit of 2h00 at "Briancon"
    And the totals show 2h00 of stops within the total time
    And the road time is unchanged

  @US-12 @J-01 @D392 @edge
  Scenario: A visit at the Start and End is not counted
    Given the route of the day trip over "Strada dell'Assietta" and "Briancon" is up to date
    And Marco has set a visit of 60 minutes at "Casa Marco, Torino"
    When Marco plans the route
    Then the totals show no time for stops

  @US-12 @J-01 @HC-4 @D392
  Scenario: Editing details needs no road to be looked up
    Given the route of the day trip over "Strada dell'Assietta" and "Briancon" is up to date
    And Marco has set the duration of "Strada dell'Assietta" to 3h00, which made the route out of date
    When Marco plans the route
    Then no road was looked up and the order was not searched again
    And the off-road total is 3h00

  @US-12 @J-01 @HC-1 @D392 @D401 @edge
  Scenario: A retraced trail keeps the time of its length on the way back
    Given a plan of "Alpi Occidentali giugno 2027" retraces "Colle del Sommeiller" (12.4 km)
    And Marco has set the duration of "Colle del Sommeiller" to 2h00
    When Marco plans the route
    Then the itinerary shows "Colle del Sommeiller" taking 2h00
    And its retrace takes 0h50, the time of its 12.4 km

  @US-12 @J-01 @D391 @edge
  Scenario Outline: Only the details the route uses make it out of date
    Given the route of the day trip over "Strada dell'Assietta" and "Briancon" is up to date
    When Marco changes the <detail> of "<item>" to "<value>"
    Then the details of "<item>" show the <detail> "<value>"
    And the route is <state>

    Examples:
      | detail     | item                 | value              | state              |
      | name       | Strada dell'Assietta | Assietta high road | still up to date   |
      | notes      | Strada dell'Assietta | ford at km 12      | still up to date   |
      | difficulty | Strada dell'Assietta | 4                  | still up to date   |
      | category   | Briancon             | city               | still up to date   |
      | duration   | Strada dell'Assietta | 3h00               | out of date        |
      | visit      | Briancon             | 0h30               | out of date        |

  @US-12 @J-01 @FR-2.8 @driving_port
  Scenario: Marco records difficulty and notes for a trail
    Given Marco has added the GPX file "assietta.gpx"
    When Marco saves difficulty 4 with the note "ford at km 12" on "Strada dell'Assietta"
    Then the details of "Strada dell'Assietta" show difficulty 4 and the note "ford at km 12"

  @US-12 @J-01 @FR-2.8 @error @edge
  Scenario Outline: A difficulty outside 1 to 5 is refused
    Given Marco has added the GPX file "assietta.gpx"
    And Marco has saved difficulty 3 on "Strada dell'Assietta"
    When Marco saves difficulty <difficulty> on "Strada dell'Assietta"
    Then he is told "Difficulty is a whole number from 1 to 5"
    And the details of "Strada dell'Assietta" still show difficulty 3

    Examples:
      | difficulty |
      | 0          |
      | 6          |

  @US-12 @J-01 @error
  Scenario: A trail cannot be left without a name
    Given Marco has added the GPX file "assietta.gpx"
    When Marco renames "Strada dell'Assietta" to "   "
    Then he is told "Give the item a name"
    And "Strada dell'Assietta" keeps its name

  @US-12 @J-01 @FR-3.2
  Scenario: Marco categorises a place
    Given Marco has added the place "Camping Gran Bosco" to the trip "Alpi Occidentali giugno 2027"
    When Marco sets the category of "Camping Gran Bosco" to "campsite"
    Then the details of "Camping Gran Bosco" show the category "campsite"

  @US-12 @J-01 @FR-2.8 @ui
  Scenario: Marco edits a trail in its details and the itinerary marks his own duration
    Given the day trip "Alpi Occidentali giugno 2027" with "Strada dell'Assietta" has an up-to-date route in Marco's desktop browser
    When he opens the details of "Strada dell'Assietta", sets difficulty "4 Very hard", the note "ford at km 12" and the duration "3:00", and saves
    Then the details read "3h00, set by you; estimate 2h17"
    And the route is marked Out of date
    And after he plans the route the itinerary shows "Strada dell'Assietta" with 3h00 marked "set by you"

  @US-12 @J-01 @FR-3.2 @ui
  Scenario: A place's visit time shows on its stop and in the totals
    Given the day trip "Alpi Occidentali giugno 2027" with "Briancon" has an up-to-date route in Marco's desktop browser
    When he sets a visit of "2:00" in the details of "Briancon" and plans the route
    Then the stop "Briancon" shows "visit 2h00"
    And the totals line shows "stops 2h00" and a total that includes it
