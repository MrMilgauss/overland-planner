# Slice 12d - change the road map as one clear workflow. US-27, US-30, US-31 reworked (J-06). Executable SSOT (D140).
# Source: slices/slice-12d-road-map-workflow.md and the owner's approval of the sketch "Road map workflow - proposal"
# (D559). DISTILL decisions D560-D569. The slice 12c scenarios this slice changes or retires are listed in
# feature-delta.md (DISTILL "Slice 12d scenarios", table "Slice 12c scenarios after 12d").
#
# Checking tool per scenario:
#  - @ui: Playwright, tests/e2e/road-map-workflow.spec.ts (one `test.fixme` per scenario, one per outline row, until
#    DELIVER), on chromium (1440 x 900 set per test) and webkit-iphone14 (390 px), CI job 7, against the packaged
#    planner with the fixture volume of slice 12c; the helper's notes are written into its changes folder by the test,
#    and states the packaged planner cannot reach are rewritten inside Playwright (waiver W4, as 12c).
#    @ui @vitest: Vitest examples of web/src/lib/roadMapDraft.test.ts (`it.skip` until DELIVER) on the scaffold
#    web/src/lib/roadMapDraft.ts. @ui @manual: the screenshots spec web review (tests/e2e/slice-12d-screenshots.spec.ts,
#    skipped unless SLICE_12D_SCREENSHOTS is set), looked at by the orchestrator against the sketch.
#  - @driving_port: pytest-bdd (test_slice_12d.py, steps/road_map_workflow_steps.py with the slice 12c steps): the real
#    app from the composition root, driven through its HTTP API in-process, with the fixture volume and changes folder
#    under tmp_path; @real-io @adapter-integration read the helper's files as the helper writes them.
#  - @script @offline: pytest-bdd on the real shell scripts under the tests/deploy seams, as slice 12c.
#  - Tags: @US-n traces the story; @D559-@D579 the decision checked; @error / @edge / @infrastructure-failure mark error
#    and edge cases.
#
# Business language: the helper's notes, the files and the codes live in the step bodies. Figures are the fixture's
# (slice 12c): the eight regions are 6.4 GB, Portugal 0.4 GB, France 3.5 GB, the four French regions 1.6 GB together;
# so France in place of the four makes 8.3 GB. The planner has no maximum download size (D574, superseding D566 and
# D571): only the Pi's disk check before a rebuild refuses a change, ending Not applied with the free and needed GB and
# the old map served (covered by 12c and by "A failed rebuild says the change was not applied, why, and keeps it" below).
# "Today" is 28 November 2026 at 21:00 UTC and the served map was built on 27 November 2026, unless a scenario says so.
# The sketch's own figures ("6.7 GB -> 9.9 GB", "2.1 of 5.1 GB") are used where the test writes the figure itself.

@slice-12d
Feature: Change the road map as one clear workflow
  As the owner, Marco wants the Road map screen to show one thing at a time - his map, the changes he is choosing,
  their cost, the rebuild under way, and how it ended - so that he never has to untangle a list, Remove buttons,
  a running rebuild and a refusal on one scroll.

  # ===================================== Your map (idle) =====================================

  @US-27 @ui @D559 @D563
  Scenario: Your map shows what is loaded, how old it is and the last change
    Given the served map holds the eight regions, 6.4 GB, with map data of 27 November 2026
    And the last change was a refresh of the map data that ended on 27 November 2026 after 88 minutes
    And today is 12 December 2026
    When Marco opens "Road map"
    Then the step bar marks "Your map"
    And he reads "8 regions · 6.4 GB" and "Map data: 27 November 2026 · 15 days old"
    And he reads "Last change: refreshed on 27 Nov, took 88 min"
    And the eight regions are listed with no Remove button
    And the main action is "Change regions", with "Refresh map data" beside it

  @US-27 @ui @edge @D559
  Scenario: The roads the planner remembers are in their own closed panel below the regions
    Given the planner remembers roads from earlier plans
    When Marco opens "Road map"
    Then a closed panel "Roads the planner remembers" with their number sits below the regions
    And opening it shows the roads and "Forget" as before

  @US-27 @driving_port @D563
  Scenario: The planner names the last change that ended well, when it ended and how long it took
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And a refresh of the map data began on 27 November 2026 at 00:00 UTC and ended well at 01:28 UTC
    When Marco asks the planner what road map it serves
    Then the last change is a refresh of the map data that ended on 27 November 2026 at 01:28 UTC and took 88 minutes

  @US-27 @driving_port @D563
  Scenario: A change of regions that ended well is the last change, with what it added
    Given today is 29 November 2026 at 08:00 UTC
    And the Pi holds the maps of 1 November and 27 November, each with its regions
    And the Pi reports its map data is of 27 November
    And a rebuild adding Portugal began on 29 November 2026 at 01:00 UTC and ended well at 02:04 UTC, making the map of 29 November
    And the Pi now serves the map of 29 November, whose regions are the eight and Portugal
    When Marco asks the planner what road map it serves
    Then the last change added Portugal, removed nothing and took 64 minutes

  @US-27 @driving_port @edge @D563
  Scenario: A rebuild recorded before the planner kept start times is named without how long it took
    Given the Pi holds the maps of 1 November and 27 November, each with its regions
    And the Pi reports its map data is of 27 November
    And a rebuild adding Portugal ended well, making the map of 29 November
    And the Pi now serves the map of 29 November, whose regions are the eight and Portugal
    When Marco asks the planner what road map it serves
    Then the last change added Portugal and removed nothing, with no time taken

  @US-27 @driving_port @edge @D563
  Scenario: A map never changed from the app has no last change
    Given the served map was built on 26 November 2026, before the app kept the regions of a map
    When Marco asks the planner what road map it serves
    Then the planner names no last change

  @US-27 @driving_port @error @D563
  Scenario: A change that was not applied does not replace the last change
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And a refresh of the map data began on 27 November 2026 at 00:00 UTC and ended well at 01:28 UTC
    And a rebuild adding Portugal ended because the disk was too small
    When Marco asks the planner what road map it serves
    Then the change has failed and the words shown hold no code name
    And the last change is still the refresh of the map data that took 88 minutes

  @US-27 @driving_port @error @edge @D563
  Scenario: Two tries that were not applied in a row still leave the last change that ended well
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And a refresh of the map data began on 27 November 2026 at 00:00 UTC and ended well at 01:28 UTC
    And a rebuild adding Portugal ended because the disk was too small
    And Marco tried again and that rebuild ended because the memory was too small
    When Marco asks the planner what road map it serves
    Then the last change is still the refresh of the map data that took 88 minutes

  # ===================================== Choose changes (draft) =====================================

  @US-27 @ui @D559
  Scenario: Choose changes lists the regions after the change, with nothing changed yet
    Given Marco is on "Your map" with the eight regions loaded
    When he presses "Change regions"
    Then the step bar marks "Choose changes"
    And each of the eight regions is marked "Kept" with a Remove button
    And "Add a region" is beside the list
    And the change bar reads "No changes · 6.4 GB" and "Review changes" cannot be pressed

  @US-27 @ui @D559
  Scenario: Removing a region marks it and the change bar counts it
    Given Marco is choosing changes to the eight regions
    When he removes Austria
    Then Austria is marked "Removing" with an Undo button
    And the change bar reads "1 change · 6.4 GB → 5.7 GB" and "Review changes" can be pressed
    And nothing has been sent to the Pi

  @US-27 @ui @edge @D559
  Scenario: The last region cannot be removed
    Given Marco is choosing changes and has removed every region but Italy
    When he looks at the row of Italy
    Then Italy has no Remove button

  @US-27 @ui @edge @D559
  Scenario: Discard drops the changes and the map is as it was
    Given Marco has removed Austria from the changes
    When he presses "Discard"
    Then the step bar marks "Your map" with the eight regions loaded
    And nothing has been sent to the Pi

  @US-27 @ui @phone @edge @D559
  Scenario: On a phone the change bar stays in view
    Given Marco is choosing changes on his phone with Portugal added
    When he scrolls to the end of the list
    Then the change bar is still in view, nothing scrolls sideways and every button is at least 44 px high

  @US-27 @ui @vitest @D559
  Scenario Outline: The change bar counts the changes and the size before and after
    Given the eight regions are loaded, 6.4 GB
    When the changes are <changes>
    Then the change bar reads "<bar>"

    Examples:
      | changes                                    | bar                          |
      | none                                       | No changes · 6.4 GB          |
      | Austria removed                            | 1 change · 6.4 GB → 5.7 GB   |
      | France added in place of the four French   | 5 changes · 6.4 GB → 8.3 GB  |
      | Portugal added and Austria removed         | 2 changes · 6.4 GB → 6.1 GB  |

  # ===================================== Containment handled for the owner =====================================

  @US-27 @ui @D559 @D561
  Scenario: Adding France replaces the four French regions and says why
    Given Marco is choosing changes to the eight regions
    When he adds France from "Add a region"
    Then France is marked "Adding"
    And Rhone-Alpes, Provence Alpes-Cote-d'Azur, Languedoc-Roussillon and Midi-Pyrenees are each marked "Replaced by France"
    And one line says France contains them, so they are replaced
    And the change bar reads "5 changes · 6.4 GB → 8.3 GB"

  @US-27 @ui @edge @D561
  Scenario: Undoing France brings the four French regions back
    Given Marco has added France in place of the four French regions
    When he undoes France
    Then the four French regions are marked "Kept" again
    And the change bar reads "No changes · 6.4 GB"

  @US-27 @ui @edge @D561
  Scenario: A region inside a region of the changes shows where it is and cannot be added
    Given Marco has added France in place of the four French regions
    When he searches "Rhone" in "Add a region"
    Then "Rhone-Alpes" shows "In France" and has no Add button

  @US-27 @ui @error @D561
  Scenario: The cost of France asked of the planner holds France and not the four French regions
    Given Marco has added France in place of the four French regions
    When he presses "Review changes"
    Then the regions the planner was asked about are Italy, Spain, Switzerland, Austria and France
    And Review lists "+ France" and, for each of the four French regions, "− <region> (inside France)"

  @US-27 @driving_port @D561
  Scenario: A region that contains regions of the changes is offered in place of them
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    When the owner searches the catalogue for "France" with the changes holding the eight regions
    Then France can be added in place of Languedoc-Roussillon, Midi-Pyrenees, Provence Alpes-Cote-d'Azur and Rhone-Alpes

  @US-27 @driving_port @edge @D561
  Scenario: A region two levels above the regions of the changes replaces them all
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    When the owner searches the catalogue for "Europe" with the changes holding the eight regions
    Then Europe can be added in place of all eight regions

  @US-27 @driving_port @edge @D561
  Scenario: A region inside a region the changes add is part of it and cannot be added
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    When the owner searches the catalogue for "Rhone" with the changes holding Italy, Spain, Switzerland, Austria and France
    Then Rhone-Alpes is part of France and cannot be added

  @US-27 @driving_port @edge @D561
  Scenario: A region inside a loaded region is part of it and cannot be added
    Given the road map was rebuilt from the app and the served map holds Italy, Spain, Switzerland, Austria and France, with map data of 27 November 2026
    When the owner searches the catalogue for "Rhone" with the changes holding Italy, Spain, Switzerland, Austria and France
    Then Rhone-Alpes is part of France and cannot be added

  @US-27 @driving_port @edge @D561
  Scenario: A region inside a loaded region the changes remove can be added
    Given the road map was rebuilt from the app and the served map holds Italy, Spain, Switzerland, Austria and France, with map data of 27 November 2026
    When the owner searches the catalogue for "Rhone" with the changes holding Italy, Spain, Switzerland and Austria
    Then Rhone-Alpes can be added in place of no region

  @US-27 @driving_port @error @D561
  Scenario: A search beside changes that name a region the list does not hold is refused
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    When the owner searches the catalogue for "France" with the changes holding Italy and Atlantis
    Then the planner refuses the search and says Atlantis is not a known region

  @US-27 @driving_port @D561 @D578 @D579
  Scenario: Replacing the four French regions with France costs France's download
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the Pi keeps the downloads of the eight regions
    When the owner asks what the regions Italy, Spain, Switzerland, Austria and France would cost
    Then the summary adds France and removes Languedoc-Roussillon, Midi-Pyrenees, Provence Alpes-Cote-d'Azur and Rhone-Alpes
    And the summary says 3.5 GB to download for a map of 8.3 GB, planning paused about 50 minutes and the rebuild about 145 minutes

  @US-27 @driving_port @real-io @adapter-integration @D561 @D574
  Scenario: The change kept for the helper holds France and not the four French regions
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    When the owner plans the regions Italy, Spain, Switzerland, Austria and France to start now
    Then the planner keeps it pending
    And the change kept for the helper names France and none of the four French regions

  # ===================================== Review =====================================

  @US-27 @US-31 @ui @D559
  Scenario: Review shows the planner's size and time for exactly the changes
    Given Marco has added Portugal to the changes
    When he presses "Review changes"
    Then the step bar marks "Review"
    And Review lists "+ Portugal" and the result "9 regions, 6.8 GB"
    And it shows the download size, "Takes about 58 minutes" and that planning is paused about 41 minutes near the end only
    And it says the current map keeps working until the switch
    And When offers "Now" or "Tonight" at a time, with "Apply now" as the main action and "Back to changes"

  @US-27 @ui @edge @D559
  Scenario: Back to changes keeps the changes
    Given Marco is on Review with Portugal added
    When he presses "Back to changes"
    Then Portugal is still marked "Adding" and the change bar reads "1 change · 6.4 GB → 6.8 GB"

  @US-31 @ui @D559
  Scenario: Refresh map data goes straight to Review
    Given Marco is on "Your map" with the eight regions loaded
    When he presses "Refresh map data"
    Then Review reads "Same 8 regions, fresh map data" with its size and time
    And "Cancel" brings him back to "Your map"

  @US-31 @ui @D559
  Scenario: Scheduling for tonight shows the planned change with its start time and Cancel
    Given Marco is on Review with Portugal added
    When he chooses "Tonight" at 02:00 and presses "Schedule for 02:00"
    Then the step bar marks "Applying" and the panel says the change starts at 02:00
    And it offers "Cancel" and no way to change regions

  @US-31 @ui @edge @D559
  Scenario: Cancelling a planned change returns to Your map with nothing changed
    Given Marco has scheduled Portugal for tonight at 02:00
    When he presses "Cancel"
    Then the step bar marks "Your map" with the eight regions loaded and nothing is planned

  # ===================================== Applying (locked) =====================================

  @US-30 @ui @D559 @D562
  Scenario: Apply now locks the screen and shows the applying panel
    Given Marco is on Review with Portugal added
    When he presses "Apply now"
    Then the step bar marks "Applying"
    And the panel says when it started and when it should be ready, what is being applied, and "You can close this page; the Pi carries on"
    And it lists four steps: check room, download 6.8 GB, build with planning paused, and switch
    And it says "Region changes are locked until this finishes." with "Cancel" and "Cancelling keeps your current map"

  @US-30 @ui @D559 @D562
  Scenario: A running download shows how much has arrived of how much is expected
    Given the Pi is downloading the change adding Portugal and 2.1 GB of 5.1 GB have arrived
    When Marco opens "Road map"
    Then the download step reads "2.1 of 5.1 GB · 41 %" with a bar at 41 %
    And the check step shows the time it ended

  @US-30 @ui @edge @D562
  Scenario: During the build the current step shows the minutes left
    Given the Pi is building the change adding Portugal and planning is back in about 31 minutes
    When Marco opens "Road map"
    Then the build step reads "about 31 minutes left"
    And the check and download steps show the times they ended

  @US-30 @ui @edge @D562
  Scenario: Closing the page and coming back shows the same applying panel
    Given the Pi is downloading the change adding Portugal and 2.1 GB of 5.1 GB have arrived
    And Marco has closed the page
    When he opens "Road map" again on his phone
    Then the applying panel shows the download's progress

  @US-30 @US-31 @ui @error @D559
  Scenario Outline: Nothing can be edited while a change is <state>
    Given a change adding Portugal is <state>
    When Marco opens "Road map"
    Then there is no "Change regions", "Refresh map data", Remove or "Add a region" on the screen

    Examples:
      | state                |
      | planned for tonight  |
      | running              |

  @US-30 @ui @edge @D565
  Scenario: Cancelling while applying keeps the current map
    Given the Pi is downloading the change adding Portugal and 2.1 GB of 5.1 GB have arrived
    When Marco presses "Cancel"
    Then the panel says the rebuild is being stopped, and that a new map already being switched in will finish

  @US-30 @ui @vitest @D562
  Scenario Outline: The download reads what has arrived of what is expected
    Given a download of <expected> bytes
    When <arrived> bytes have arrived
    Then the download step reads "<text>"

    Examples:
      | expected       | arrived        | text                     |
      | 5100000000     | 2100000000     | 2.1 of 5.1 GB · 41 %     |
      | 5100000000     | 0              | 0.0 of 5.1 GB · 0 %      |
      | 5100000000     | 5100000000     | 5.1 of 5.1 GB · 100 %    |
      | 400000000      | 50000000       | 0.1 of 0.4 GB · 13 %     |
      | unknown        | unknown        | Downloading              |

  @US-30 @driving_port @real-io @adapter-integration @D562
  Scenario: A running download says how much has arrived of how much is expected
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the helper has started a rebuild adding Portugal and is downloading
    And the helper notes 2.8 GB of the 6.8 GB download have arrived
    When Marco asks the planner what road map it serves
    Then the change is running and its step is "downloading"
    And the download has 2.8 GB of 6.8 GB

  @US-30 @driving_port @real-io @adapter-integration @edge @D562
  Scenario: A download past its expected size never counts more than all of it
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the helper has started a rebuild adding Portugal and is downloading
    And the helper notes 6.9 GB of the 6.8 GB download have arrived
    When Marco asks the planner what road map it serves
    Then the download has 6.8 GB of 6.8 GB

  @US-30 @driving_port @real-io @adapter-integration @error @infrastructure-failure @D562
  Scenario: A download note that cannot be read shows the step without its figures
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the helper has started a rebuild adding Portugal and is downloading
    And the helper's note of the download is garbled
    When Marco asks the planner what road map it serves
    Then the change is running and its step is "downloading"
    And the download has no figures

  @US-30 @driving_port @real-io @adapter-integration @edge @D562
  Scenario Outline: Outside the download no download figures are given
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the helper has started a rebuild adding Portugal and is <step>
    And the helper notes 6.8 GB of the 6.8 GB download have arrived
    When Marco asks the planner what road map it serves
    Then the download has no figures

    Examples:
      | step      |
      | checking  |
      | building  |

  @US-30 @driving_port @real-io @adapter-integration @D562
  Scenario: Each step that has ended says when, and the change says when it should be ready
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the helper has started a rebuild adding Portugal and is building
    And the rebuild began at 21:00 UTC, checked until 21:01 UTC and downloaded until 21:40 UTC
    When Marco asks the planner what road map it serves
    Then checking ended at 21:01 UTC and downloading at 21:40 UTC, and building and switching have not ended
    And the change began at 21:00 UTC and should be ready about 22:21 UTC

  @US-30 @driving_port @real-io @adapter-integration @D579
  Scenario Outline: The time to ready follows the measured download speed
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the Pi keeps the downloads of the eight regions and last downloaded at 1 MB/s
    And the helper has started a rebuild adding Portugal and is downloading
    And the rebuild began at 20:30 UTC and checked until 20:31 UTC
    And the helper notes <arrived> GB of the 0.4 GB download have arrived
    When Marco asks the planner what road map it serves
    Then the change began at 20:30 UTC and should be ready about <ready> UTC

    # The rest of the rebuild of the 6.8 GB map is 7.1 x 6.8 + 2.5 = 51 minutes. Before any byte arrives, Portugal's
    # 0.4 GB at the last measured 1 MB/s is 7 minutes after the start; once bytes arrive, what is left of it goes at the
    # speed it has had since downloading began (0.2 GB in the 29 minutes to now, 21:00: 29 minutes more).
    Examples:
      | arrived | ready |
      | 0       | 21:27 |
      | 0.2     | 22:20 |

  @US-30 @driving_port @real-io @adapter-integration @edge @D562
  Scenario: A note from before the step times gives the step without its times
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the helper has started a rebuild adding Portugal and is downloading
    When Marco asks the planner what road map it serves
    Then the change is running and its step is "downloading"
    And no step says when it ended and the change gives no time it should be ready

  @US-30 @driving_port @real-io @adapter-integration @edge @D565
  Scenario: A running rebuild can be stopped, and the current map stays
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And the helper has started a rebuild adding Portugal and is downloading
    When the owner cancels it
    Then the helper is asked to stop the rebuild
    And the regions served are still the eight

  # ===================================== Done / Not applied =====================================

  @US-30 @ui @D559 @D563
  Scenario: Done says the road map is updated
    Given the rebuild adding Portugal ended well after 64 minutes
    When Marco opens "Road map"
    Then the step bar marks "Done" and he reads "Road map updated"
    And he reads the nine regions, 6.8 GB, the new map date and "took 64 min"
    And "See road map" opens "Your map" with the nine regions

  @US-30 @ui @error @D559
  Scenario: A failed rebuild says the change was not applied, why, and keeps it
    Given the rebuild adding Portugal failed because the disk had 18 GB free and needed 25 GB
    When Marco opens "Road map"
    Then he reads "Changes not applied", the reason in words with the two figures, and "Your current map is untouched"
    And the change adding Portugal is shown with "Try again", "Edit changes" and "Discard changes"

  @US-30 @ui @error @D559
  Scenario: Try again plans the same change again
    Given the rebuild adding Portugal failed because the disk had 18 GB free and needed 25 GB
    When Marco presses "Try again"
    Then the planner is asked for the same regions as before and the applying panel is shown

  @US-30 @ui @edge @D559
  Scenario: Edit changes opens the kept change for choosing
    Given the rebuild adding Portugal failed because the disk had 18 GB free and needed 25 GB
    When Marco presses "Edit changes"
    Then the step bar marks "Choose changes" with Portugal marked "Adding"

  @US-30 @ui @edge @D564
  Scenario: Discard changes returns to Your map with the map untouched
    Given the rebuild adding Portugal failed because the disk had 18 GB free and needed 25 GB
    When Marco presses "Discard changes"
    Then the step bar marks "Your map" with the eight regions and the last change as before
    And opening "Road map" again does not show the failure

  @US-30 @driving_port @error @D564
  Scenario: Try again plans the change that was not applied once more
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And a rebuild adding Portugal ended because the disk was too small
    When the owner plans the change adding Portugal to start now
    Then the planner keeps it pending
    And the pending change still adds Portugal only

  @US-30 @driving_port @error @D564
  Scenario: Discarding a change that was not applied leaves the map as it is
    Given the road map was rebuilt from the app and the served map holds the eight regions, with map data of 27 November 2026
    And a refresh of the map data began on 27 November 2026 at 00:00 UTC and ended well at 01:28 UTC
    And a rebuild adding Portugal ended because the disk was too small
    When the owner discards the change that was not applied
    Then no change is shown and the regions served are still the eight
    And the last change is still the refresh of the map data that took 88 minutes

  @US-30 @driving_port @edge @D564
  Scenario: Once Marco has seen that a rebuild ended well the screen is back to his map
    Given today is 29 November 2026 at 08:00 UTC
    And the Pi holds the maps of 1 November and 27 November, each with its regions
    And the Pi reports its map data is of 27 November
    And a rebuild adding Portugal began on 29 November 2026 at 01:00 UTC and ended well at 02:04 UTC, making the map of 29 November
    And the Pi now serves the map of 29 November, whose regions are the eight and Portugal
    When the owner closes the finished change
    Then no change is shown
    And the last change added Portugal, removed nothing and took 64 minutes

  @US-27 @ui @vitest @D563
  Scenario Outline: The age of the map and the last change are said in days and minutes
    Given the map data is of <map date> and today is 12 December 2026
    And the last change was <last>
    Then the screen reads "<age>" and "<line>"

    Examples:
      | map date          | last                                              | age            | line                                             |
      | 27 November 2026  | a refresh ended on 27 November after 88 minutes   | 15 days old    | Last change: refreshed on 27 Nov, took 88 min    |
      | 11 December 2026  | regions changed on 11 December after 64 minutes   | 1 day old      | Last change: regions changed on 11 Dec, took 64 min |
      | 12 December 2026  | regions changed on 12 December, time not kept     | from today     | Last change: regions changed on 12 Dec           |

  # ===================================== The Pi side =====================================

  @US-30 @script @offline @D562
  Scenario: The rebuild notes when each step began
    Given a Pi serving the map of 1 November and a list of regions
    When the rebuild runs with progress reporting on
    Then the progress note says when checking, downloading, building and switching began, in that order

  @US-30 @script @offline @D562
  Scenario: The rebuild notes the download's expected size from its list and how much has arrived
    Given a Pi serving the map of 1 November and a list of regions
    When the rebuild runs with progress reporting on
    Then the progress note holds the list's total as the download's expected size and how much had arrived

  @US-30 @script @offline @D563
  Scenario: A finished rebuild records when the helper took it
    Given a Pi serving the map of 1 November and a request adding Portugal whose start time has come
    When the helper runs
    Then the request was taken and the rebuild ended well
    And the result says when the rebuild began, no later than when it ended

  @US-30 @script @offline @error @D563
  Scenario: A rebuild that failed records when it began too
    Given a Pi serving the map of 1 November and a request adding Portugal whose start time has come
    And the Pi has 12 GB of free disk
    When the helper runs
    Then the result says the rebuild failed for lack of space, with the free and the needed GB
    And the result says when the rebuild began, no later than when it ended

  @US-30 @script @offline @edge @D565
  Scenario: The rebuild stops when the owner asks and the served map is unchanged
    Given a Pi serving the map of 1 November and a request adding Portugal whose start time has come
    And the owner has asked to stop the rebuild
    When the helper runs
    Then the result says the rebuild was stopped by the owner
    And the Pi still serves the map of 1 November

  @US-30 @script @offline @edge @D565 @D570
  Scenario: The rebuild stops during the build when the owner asks and the served map is unchanged
    Given a Pi serving the map of 1 November and a request adding Portugal whose start time has come
    And the owner asks to stop the rebuild while the map is being built
    When the helper runs
    Then the result says the rebuild was stopped by the owner
    And the build was stopped before it ended and nothing of the new map is left
    And the Pi still serves the map of 1 November

  @US-27 @script @offline @D578
  Scenario: Adding a region downloads only that region
    Given a Pi serving a map of the eight regions made from the app, with their downloads kept
    And the owner's change adding Portugal is due
    When the helper runs
    Then the rebuild ended well and only Portugal was downloaded
    And the Pi keeps the downloads of the nine regions

  @US-31 @script @offline @D578
  Scenario: Refreshing map data downloads every region
    Given a Pi serving a map of the eight regions made from the app, with their downloads kept
    And the owner's refresh of the map data is due
    When the helper runs
    Then the rebuild ended well and every one of the eight regions was downloaded again
    And the Pi keeps the downloads of the eight regions

  # ===================================== The sketch =====================================

  @US-27 @US-30 @ui @manual @D559
  Scenario: Each phase matches the approved sketch at three widths, light and dark
    Given the screens of each phase are photographed at 390, 768 and 1440 px, light and dark
    When the orchestrator compares them with the sketch "Road map workflow - proposal"
    Then each phase shows only its own content and one main action, as in the sketch
