# nwexpress summary

kit: 894584c19b9a3c04bcc6353078e992a46b623719bd4884990b99793e60e48099 commit: none

## Request coverage

- S1: Card: t-1223
  - not-testable (challenge this): the card number of the request
- S2: Owner feedback 2026-12-23 on the deployed town offer in the "Split into stints" dialog (web/src/lib/StintsDialog.svelte), with a screenshot: "I've created a stint, added a city, but now the UI is very ugly.
  - promises: P1, P2
  - tests P1: src/lib/StintsDialog.test.ts::StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing for a stint that already ends in a town the planner added
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box
- S3: It feels I can add it again - it's weird.
  - promises: P2
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing for a stint that already ends in a town the planner added
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box
- S4: I'd like something in this direction: at the end of the stint, I'm asked whether I'd like to add a nearby town.
  - promises: P1
  - tests P1: src/lib/StintsDialog.test.ts::StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint
- S5: If yes, I'm given option to select from.
  - promises: P3
  - tests P3: src/lib/StintsDialog.test.ts::StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing
  - tests P3: src/lib/StintsDialog.test.ts::StintsDialog > sends the pick with the stints it holds and shows the stint ending in the town at once
- S6: If I select one, it's added and I'm no longer asked whether I want to add a city.
  - promises: P2
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing for a stint that already ends in a town the planner added
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box
- S7: Close to the city that was added you add an icon that allows to me to remove it or to pick another one."
  - promises: P5
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > says in plain words when no other town of the road map is near the end of that stint
- S8: Observed today (base d573019): the question "Add the closest town?" with Yes/No sits on the cut line, above the NEXT stint's name, and the answer state lives only in the dialog session, so a stint that already ends with a planner-added town (row with added_by_planner) is asked again when the dialog is reopened.
  - promises: P1, P2
  - tests P1: src/lib/StintsDialog.test.ts::StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing for a stint that already ends in a town the planner added
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box
- S9: The "New stint starts here · × join back" line wraps badly ("× join back" splits, "join back, and Potes goes with it" falls to its own line).
  - promises: P6
  - tests P6: src/lib/StintsDialog.test.ts::StintsDialog > keeps the ✕ and the words "join back" in one control, so the line cannot split them
- S10: Owner choices (AskUserQuestion 2026-12-23): after "No" a small link "Add a nearby town" stays at the end of the stint; next to a planner-added town TWO visible icon buttons, one to pick another town and one to remove it; route Express.
  - promises: P4, P5
  - tests P4: src/lib/StintsDialog.test.ts::StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are
  - tests P4: src/lib/StintsDialog.test.ts::StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > says in plain words when no other town of the road map is near the end of that stint
- S11: Web only: the planner API already has townsOfCut, pickTown and deleteTownOfRun (web/src/lib/api.ts); no server change.
  - not-testable (challenge this): names the calls the change reuses and that the planner itself does not change
- S12: Not given in this request.
  - not-testable (challenge this): the request gives no delivery list of its own
- S13: - Owner chose: small link "Add a nearby town" after No; two visible icons (pick another, remove) beside a planner-added town; Express route; size M.
  - promises: P4, P5
  - tests P4: src/lib/StintsDialog.test.ts::StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are
  - tests P4: src/lib/StintsDialog.test.ts::StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > says in plain words when no other town of the road map is near the end of that stint
- S14: - Remove keeps the cut (the stint ends one stop earlier); join back keeps removing cut and town together.
  - promises: P5, P6
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > says in plain words when no other town of the road map is near the end of that stint
  - tests P6: src/lib/StintsDialog.test.ts::StintsDialog > keeps the ✕ and the words "join back" in one control, so the line cannot split them
- S15: - No server or API change; reuse townsOfCut, pickTown, deleteTownOfRun or the existing dropRow/save path.
  - not-testable (challenge this): names the calls to reuse, a limit on the change rather than an outcome
- S16: - Owner rules: plain words, no jargon; no "this stop" in web source; tests never pin prose except the sentences above that are machine-checked names.
  - promises: P3
  - tests P3: src/lib/StintsDialog.test.ts::StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing
  - tests P3: src/lib/StintsDialog.test.ts::StintsDialog > sends the pick with the stints it holds and shows the stint ending in the town at once
- S17: 1.
  - not-testable (challenge this): the number of an acceptance item
- S18: The offer sits at the end of its own stint: for every cut the dialog shows [domain: the cuts of a trip of three stints in the vitest case; the stint ending at the End and the Start are not cuts and never carry it], the question "Add a nearby town?" with Yes and No is rendered after the last stop row of the stint that ends at that cut and before the cut line of the next stint, not on the cut line.
  - promises: P1
  - tests P1: src/lib/StintsDialog.test.ts::StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint
- S19: Checked by a vitest case in web/src/lib/StintsDialog.test.ts over a trip of three stints.
  - not-testable (challenge this): names the evidence of P1, not an outcome of its own
- S20: 2.
  - not-testable (challenge this): the number of an acceptance item
- S21: A stint that ends with a town the planner added (its last row has added_by_planner) shows no question and no "Add a nearby town" link, both when the dialog opens with that town already saved and right after a pick in the same session.
  - promises: P2
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing for a stint that already ends in a town the planner added
  - tests P2: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box
- S22: Checked by two vitest cases.
  - not-testable (challenge this): names the evidence of P2, not an outcome of its own
- S23: 3.
  - not-testable (challenge this): the number of an acceptance item
- S24: "Yes" shows up to three towns nearest first, each [domain: the up to three towns townsOfCut returns] with name and distance and its own add button; picking one makes it the last row of that stint (existing pickTown behaviour) and the question disappears.
  - promises: P3
  - tests P3: src/lib/StintsDialog.test.ts::StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing
  - tests P3: src/lib/StintsDialog.test.ts::StintsDialog > sends the pick with the stints it holds and shows the stint ending in the town at once
- S25: The no-town sentence "No town of your road map is near the end of this stint." and the refusal sentences are unchanged.
  - promises: P3
  - tests P3: src/lib/StintsDialog.test.ts::StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing
  - tests P3: src/lib/StintsDialog.test.ts::StintsDialog > sends the pick with the stints it holds and shows the stint ending in the town at once
- S26: Checked by the existing and updated vitest cases.
  - not-testable (challenge this): names the evidence of P3, not an outcome of its own
- S27: 4.
  - not-testable (challenge this): the number of an acceptance item
- S28: "No" hides the question and leaves a small link button "Add a nearby town" (accessible name names the stint, e.g.
  - promises: P4
  - tests P4: src/lib/StintsDialog.test.ts::StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are
  - tests P4: src/lib/StintsDialog.test.ts::StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no
- S29: "Add a nearby town to stint 1") at the end of that stint; pressing it shows the question's towns list as "Yes" would.
  - promises: P4
  - tests P4: src/lib/StintsDialog.test.ts::StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are
  - tests P4: src/lib/StintsDialog.test.ts::StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no
- S30: Checked by a vitest case.
  - not-testable (challenge this): names the evidence of P4, not an outcome of its own
- S31: 5.
  - not-testable (challenge this): the number of an acceptance item
- S32: A planner-added town row carries two visible icon buttons with accessible names "Pick another town for stint N" and "Remove Oulx from stint N" (town name and stint number filled in).
  - promises: P5
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > says in plain words when no other town of the road map is near the end of that stint
- S33: Remove takes the town row out and keeps the cut, so the stint ends at the stop before it, and the question "Add a nearby town?" comes back for that stint; the removal is saved with "Save stints" exactly as a join back that drops a town is saved today.
  - promises: P5
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > says in plain words when no other town of the road map is near the end of that stint
- S34: Pick another shows the towns of that cut (the current town is not offered again) and picking one replaces the old town; cancelling leaves the old town.
  - promises: P5
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - tests P5: src/lib/StintsDialog.test.ts::StintsDialog > says in plain words when no other town of the road map is near the end of that stint
- S35: Checked by vitest cases for remove, pick another and cancel.
  - not-testable (challenge this): names the evidence of P5, not an outcome of its own
- S36: 6.
  - not-testable (challenge this): the number of an acceptance item
- S37: The cut line reads "New stint starts here" with the join back control on ONE line at the 390 px phone width and at laptop width; the join-back accessible name stays "Join back stint N" and its effect is unchanged (the town of that cut goes with it).
  - promises: P6
  - tests P6: src/lib/StintsDialog.test.ts::StintsDialog > keeps the ✕ and the words "join back" in one control, so the line cannot split them
- S38: Checked by the existing join-back vitest cases plus the e2e spec at chromium laptop and webkit-iphone14 (no wrap: the control and its label share one line box).
  - not-testable (challenge this): names the evidence of P6, not an outcome of its own
- S39: 7.
  - not-testable (challenge this): the number of an acceptance item
- S40: While the town lookup switch is off, no question, no link and no pick-another icon is shown; the remove icon stays on every planner-added town [domain: the town rows of the vitest case] so a saved town can be removed.
  - promises: P7
  - tests P7: src/lib/StintsDialog.test.ts::StintsDialog with the town lookup switched off > still lets Marco take a town he had added out, and offers him no other one
- S41: Checked by a vitest case.
  - not-testable (challenge this): names the evidence of P7, not an outcome of its own
- S42: 8.
  - not-testable (challenge this): the number of an acceptance item
- S43: tests/e2e/closest-town.spec.ts keeps passing after it is updated to the new names: the cut, "Add a nearby town to stint 1", "Add Oulx to stint 1", the town in the itinerary marked "added by the planner".
  - not-testable (challenge this): names the e2e spec that keeps the journey honest; the junit report of the unit run cannot hold a browser test, so it is run as a command instead
- S44: It runs in CI job 7 (chromium); locally it runs against a planner started with the fixture of .github/scripts/build-road-map-fixture.py as the host did on 2026-12-23.
  - not-testable (challenge this): says where and how the e2e spec runs
- S45: 9.
  - not-testable (challenge this): the number of an acceptance item
- S46: No "this stop" wording in web/src [domain: every file StopRow.test.ts scans] (web/src/lib/StopRow.test.ts stays green); npm run check, eslint, prettier and the vitest suite [domain: every file under web/src matched by vitest] pass.
  - not-testable (challenge this): the standing checks of the repository (the scan of StopRow.test.ts, check, eslint, prettier and the whole vitest suite), run as commands, not a new outcome
- S47: The RED evidence is a JUnit report of a run of the new tests failing on the base commit.
  - not-testable (challenge this): says what the RED evidence is
- S48: Keep it where the executor declares it, in the workspace, not in docs/feature.
  - not-testable (challenge this): says where the evidence is kept
- S49: Name the base commit and the candidate commit beside it in the closing record.
  - not-testable (challenge this): says what the closing record names

## Edge matrix

- I1.empty: a route that is one stint, with no cut at all => no question, no link and no town button anywhere in the box | self-probe: not probed | pre-feature not probed
- I1.unknown: a row the planner added whose place the trip no longer holds => the plain sentence that it is no longer a place of the trip, and the row stays | self-probe: not probed | pre-feature not probed
- I1.malformed: n/a (challenge this): the box takes the rows of the run and the presses of the owner, never typed town data
- I1.dependency-gone: the owner switched the town lookup off => no question, no link and no other town offered; the button that takes a town out stays | self-probe: not probed | pre-feature not probed
- I1.repeated: the same button pressed again while its call is still out => the second press does nothing (the box is busy) and one call leaves the house | self-probe: not probed | pre-feature not probed
- I1.concurrent: n/a (challenge this): one owner presses one button of one box; the box has no second writer
- I1.crash: n/a (challenge this): the box keeps nothing of its own over a reload; what the planner stored is what opening it again reads
- I2.empty: the towns of a cut answer an empty list => the sentence that no town of the road map is near the end of this stint, and nothing of the route changes | self-probe: not probed | pre-feature not probed
- I2.unknown: a delete of a place this run holds no town for (404) => the planner own sentence in the box, the rows unchanged | self-probe: not probed | pre-feature not probed
- I2.malformed: the places of the trip answer something that is not a list => "Could not load the trails and places." and no delete is sent | self-probe: not probed | pre-feature not probed
- I2.dependency-gone: the planner cannot look towns up now (503) => its own sentence, and no stop is added | self-probe: not probed | pre-feature not probed
- I2.repeated: the same pick sent twice => n/a: the box sends one while it is busy, and the planner version check refuses a stale second | self-probe: not probed | pre-feature not probed
- I2.concurrent: the stints were changed elsewhere (409) => the refusal sentence stays in the box and the stints stored are read again | self-probe: not probed | pre-feature not probed
- I2.crash: n/a (challenge this): a pick and a delete are each one planner transaction, which the box cannot split

## Definition of done

- SC1 (P1): not-held (no held self-probe case)
  - GIVEN a route of 5 stops cut into 3 stints
  - WHEN Marco opens "Split into stints"
  - THEN 2 questions "Add a nearby town?" stand, each under the last stop of its own stint and above the line of the next stint, and the stint ending at the End has none
  - test: src/lib/StintsDialog.test.ts::StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint
- SC2 (P2): not-held (no held self-probe case)
  - GIVEN a stint of 6 rows ending in "Potes", the town the planner added
  - WHEN Marco opens "Edit stints"
  - THEN no question and no link stand for stint 1, and the button "Remove Potes from stint 1" does
  - test: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing for a stint that already ends in a town the planner added
- SC3 (P2): not-held (no held self-probe case)
  - GIVEN the towns of the cut offer "Potes" at 12 km
  - WHEN Marco adds it to stint 1
  - THEN the 6 rows end stint 1 in "Potes" and no question stands for stint 1
  - test: src/lib/StintsDialog.test.ts::StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box
- SC4 (P3): not-held (no held self-probe case)
  - GIVEN the planner offers 3 towns of that cut
  - WHEN Marco answers yes for stint 1
  - THEN the list reads "Potes - 12 km", "Espinama - 18 km", "Fuente De - 25 km" and the 5 rows are unchanged
  - test: src/lib/StintsDialog.test.ts::StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing
- SC5 (P4): not-held (no held self-probe case)
  - GIVEN a cut above row 3
  - WHEN Marco answers "No town for stint 1"
  - THEN the question is gone, the link "Add a nearby town" stands under the last stop of stint 1 and 0 calls left the house
  - test: src/lib/StintsDialog.test.ts::StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are
- SC6 (P4): not-held (no held self-probe case)
  - GIVEN Marco answered no for stint 1
  - WHEN he presses that link
  - THEN the towns of that cut are listed as a yes lists them ("Potes - 12 km")
  - test: src/lib/StintsDialog.test.ts::StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no
- SC7 (P5): not-held (no held self-probe case)
  - GIVEN stint 1 of 6 rows ends in "Potes" and the trip holds its place "t1"
  - WHEN Marco presses "Remove Potes from stint 1"
  - THEN the planner deletes that place, 5 rows are left, 1 cut line stays and the question "Add a nearby town?" stands for stint 1 again
  - test: src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
- SC8 (P5): not-held (no held self-probe case)
  - GIVEN the towns of that cut are "Potes" at 0 km and "Espinama" at 18 km
  - WHEN Marco picks another town for stint 1 and adds "Espinama"
  - THEN "Potes" is not offered again and row 4 of 6 reads "Espinama"
  - test: src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
- SC9 (P5): not-held (no held self-probe case)
  - GIVEN the 2 towns of that cut are open for another pick
  - WHEN Marco closes them
  - THEN the 6 rows still end stint 1 in "Potes" and the planner was told nothing
  - test: src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
- SC10 (P6): not-held (no held self-probe case)
  - GIVEN a cut whose night is "Potes"
  - WHEN Marco reads the cut line
  - THEN the control named "Join back stint 2" itself reads "✕ join back" and the line names "Potes"
  - test: src/lib/StintsDialog.test.ts::StintsDialog > keeps the ✕ and the words "join back" in one control, so the line cannot split them
- SC11 (P7): not-held (no held self-probe case)
  - GIVEN the town lookup is off and stint 1 of 6 rows ends in "Potes"
  - WHEN Marco opens "Edit stints"
  - THEN no question, no link and no "Pick another town for stint 1" stand, and "Remove Potes from stint 1" does
  - test: src/lib/StintsDialog.test.ts::StintsDialog with the town lookup switched off > still lets Marco take a town he had added out, and offers him no other one

## Questions for the owner

- S33: Shall the Remove button press the planner delete at once, as a pick writes at once, instead of waiting for "Save stints"?
  - existing behaviour: the stints save keeps the town of every cut it keeps (RunStintsService.save asks PlannedTowns.kept_by, which loses only the towns of cuts the split no longer holds), and both rows that could carry such a cut map to the same stored row, so "the town out, the cut kept" cannot be saved by a stints save at all; the planner has its own delete for it (ClosestTownService.delete_town, which leaves the stints alone because the cut stays)
  - status: ANSWERED
  - answer: the Remove button presses the planner own delete of the town (deleteTownOfRun) at once, as a pick writes at once, and the cut stays the cut Marco made; "Save stints" keeps saving the split alone. Owner decision, author owner (Lorenzo), 2026-12-23, asked by the host and answered verbatim "Remove at once (Recommended)" against the two other options, wait for "Save stints" with a small planner change, or no remove icon; it replaces the earlier producer decision on this sentence.

## Observed side effects (git, BASE to HEAD)

- A docs/feature/town-offer-ui/nwexpress/REQUEST.md (+65 -0 lines)
- A docs/feature/town-offer-ui/nwexpress/summary.md (+561 -0 lines)
- M tests/e2e/closest-town.spec.ts (+2 -2 lines)
- M tests/e2e/stints.spec.ts (+26 -0 lines)
- M web/src/lib/PlanPanel.svelte (+1 -0 lines)
- M web/src/lib/PlanPanel.test.ts (+2 -2 lines)
- M web/src/lib/StintsDialog.svelte (+203 -74 lines)
- M web/src/lib/StintsDialog.test.ts (+359 -12 lines)
- M web/src/lib/WorkspacePage.test.ts (+2 -2 lines)
- A web/src/lib/townPlaces.test.ts (+35 -0 lines)
- A web/src/lib/townPlaces.ts (+29 -0 lines)

## Commits (git log, BASE to HEAD)

- 4191d1a feat(town-offer-ui): the town offer sits at the end of its stint, with its own buttons
- 8e6bec1 docs(town-offer-ui): the request of card t-1223 as the host wrote it
- a89cda0 docs(town-offer-ui): the brief of the delivery, sentence by sentence
- e3c7658 fix(town-offer-ui): the words of a town offered are the button that adds it

## Review

- candidate frozen: commit:8e6bec122b6fa2845c73ab902d9d23b38ffac500 (recorded 2026-12-23T18:39:30+00:00)
- candidate frozen: commit:9708c77b5d15661e13e420875af9882a80c70d2b (recorded 2026-12-23T19:00:08+00:00)
- candidate frozen: commit:a89cda0d5cf50266b20779048de9f24e503cc783 (recorded 2026-12-23T19:08:44+00:00)
- candidate frozen: commit:e3c7658c960fd8592bd53095fb25cd747b331fd7 (recorded 2026-12-23T19:33:34+00:00)
- verdict: rejected by independent-reviewer-opus5 for commit:8e6bec122b6fa2845c73ab902d9d23b38ffac500 (recorded 2026-12-23T18:54:53+00:00); it holds for that identity only
- verdict: rejected by independent-reviewer-opus5 for commit:9708c77b5d15661e13e420875af9882a80c70d2b (recorded 2026-12-23T19:06:53+00:00); it holds for that identity only
- verdict: accepted by independent-reviewer-opus5 for commit:a89cda0d5cf50266b20779048de9f24e503cc783 (recorded 2026-12-23T19:11:56+00:00); it holds for that identity only
- verdict: accepted by independent-reviewer-opus5 for commit:e3c7658c960fd8592bd53095fb25cd747b331fd7 (recorded 2026-12-23T19:38:06+00:00); it holds for that identity only

- handoff claims: all 15 checked sentences are backed by the diff
## 9. oracle: Frame the work and write the oracle (revision 3)

- **request**:
  - docs/feature/town-offer-ui/nwexpress/REQUEST.md
- **promises**:
  - P1: The question for a nearby town stands at the end of the stint it belongs to, under its last stop and above the line of the stint after it, and only for a stint that ends at a cut.
  - P2: A stint that already ends in a town the planner added asks nothing more about towns, when the box opens with that town and right after Marco picked it.
  - P3: A yes lists the towns of that cut, at most three, nearest first, each with its distance and its own add button, and picking one ends the stint in it.
  - P4: A no leaves a small link at the end of that stint, and the link asks the planner for the towns as the yes does.
  - P5: A town the planner added carries two buttons of its own: one picks another town for that stint, the other takes this town out again, which keeps the cut Marco made and brings the question back; closing the offered towns leaves the town where it is.
  - P6: The cut line keeps the mark and the words join back in one control, and joining back still takes the town of that cut with it.
  - P7: While the town lookup is off no question, no link and no other town is offered, and a town already added can still be taken out.
- **sentence_map**:
  - S1 => not-testable: the card number of the request
  - S2 => P1,P2
  - S3 => P2
  - S4 => P1
  - S5 => P3
  - S6 => P2
  - S7 => P5
  - S8 => P1,P2
  - S9 => P6
  - S10 => P4,P5
  - S11 => not-testable: names the calls the change reuses and that the planner itself does not change
  - S12 => not-testable: the request gives no delivery list of its own
  - S13 => P4,P5
  - S14 => P5,P6
  - S15 => not-testable: names the calls to reuse, a limit on the change rather than an outcome
  - S16 => P3
  - S17 => not-testable: the number of an acceptance item
  - S18 => P1
  - S19 => not-testable: names the evidence of P1, not an outcome of its own
  - S20 => not-testable: the number of an acceptance item
  - S21 => P2
  - S22 => not-testable: names the evidence of P2, not an outcome of its own
  - S23 => not-testable: the number of an acceptance item
  - S24 => P3
  - S25 => P3
  - S26 => not-testable: names the evidence of P3, not an outcome of its own
  - S27 => not-testable: the number of an acceptance item
  - S28 => P4
  - S29 => P4
  - S30 => not-testable: names the evidence of P4, not an outcome of its own
  - S31 => not-testable: the number of an acceptance item
  - S32 => P5
  - S33 => P5
  - S34 => P5
  - S35 => not-testable: names the evidence of P5, not an outcome of its own
  - S36 => not-testable: the number of an acceptance item
  - S37 => P6
  - S38 => not-testable: names the evidence of P6, not an outcome of its own
  - S39 => not-testable: the number of an acceptance item
  - S40 => P7
  - S41 => not-testable: names the evidence of P7, not an outcome of its own
  - S42 => not-testable: the number of an acceptance item
  - S43 => not-testable: names the e2e spec that keeps the journey honest; the junit report of the unit run cannot hold a browser test, so it is run as a command instead
  - S44 => not-testable: says where and how the e2e spec runs
  - S45 => not-testable: the number of an acceptance item
  - S46 => not-testable: the standing checks of the repository (the scan of StopRow.test.ts, check, eslint, prettier and the whole vitest suite), run as commands, not a new outcome
  - S47 => not-testable: says what the RED evidence is
  - S48 => not-testable: says where the evidence is kept
  - S49 => not-testable: says what the closing record names
- **scenarios**:
  - SC1 | P1 | GIVEN a route of 5 stops cut into 3 stints | WHEN Marco opens "Split into stints" | THEN 2 questions "Add a nearby town?" stand, each under the last stop of its own stint and above the line of the next stint, and the stint ending at the End has none
  - SC2 | P2 | GIVEN a stint of 6 rows ending in "Potes", the town the planner added | WHEN Marco opens "Edit stints" | THEN no question and no link stand for stint 1, and the button "Remove Potes from stint 1" does
  - SC3 | P2 | GIVEN the towns of the cut offer "Potes" at 12 km | WHEN Marco adds it to stint 1 | THEN the 6 rows end stint 1 in "Potes" and no question stands for stint 1
  - SC4 | P3 | GIVEN the planner offers 3 towns of that cut | WHEN Marco answers yes for stint 1 | THEN the list reads "Potes - 12 km", "Espinama - 18 km", "Fuente De - 25 km" and the 5 rows are unchanged
  - SC5 | P4 | GIVEN a cut above row 3 | WHEN Marco answers "No town for stint 1" | THEN the question is gone, the link "Add a nearby town" stands under the last stop of stint 1 and 0 calls left the house
  - SC6 | P4 | GIVEN Marco answered no for stint 1 | WHEN he presses that link | THEN the towns of that cut are listed as a yes lists them ("Potes - 12 km")
  - SC7 | P5 | GIVEN stint 1 of 6 rows ends in "Potes" and the trip holds its place "t1" | WHEN Marco presses "Remove Potes from stint 1" | THEN the planner deletes that place, 5 rows are left, 1 cut line stays and the question "Add a nearby town?" stands for stint 1 again
  - SC8 | P5 | GIVEN the towns of that cut are "Potes" at 0 km and "Espinama" at 18 km | WHEN Marco picks another town for stint 1 and adds "Espinama" | THEN "Potes" is not offered again and row 4 of 6 reads "Espinama"
  - SC9 | P5 | GIVEN the 2 towns of that cut are open for another pick | WHEN Marco closes them | THEN the 6 rows still end stint 1 in "Potes" and the planner was told nothing
  - SC10 | P6 | GIVEN a cut whose night is "Potes" | WHEN Marco reads the cut line | THEN the control named "Join back stint 2" itself reads "✕ join back" and the line names "Potes"
  - SC11 | P7 | GIVEN the town lookup is off and stint 1 of 6 rows ends in "Potes" | WHEN Marco opens "Edit stints" | THEN no question, no link and no "Pick another town for stint 1" stand, and "Remove Potes from stint 1" does
- **conflicts**:
  - S1 | NONE | the card number names no behaviour; checked that no test or code reads it
  - S2 | NONE | read StintsDialog.svelte: the question does sit on the cut line of the next stint, which is what the owner calls ugly
  - S3 | NONE | read the question block: it is keyed on the answers of the session only, so a saved town is asked about again
  - S4 | NONE | the bands of the dialog already hold every stint; moving the block to the end of a band breaks no rule of StintLayout
  - S5 | NONE | townsOfCut already answers at most three towns with their distance
  - S6 | NONE | the rows carry added_by_planner, so the dialog can read that a stint ends in a town
  - S7 | NONE | the row of a town is drawn by StopRow inside the dialog, which can carry buttons beside it without touching the itinerary
  - S8 | NONE | confirmed on the base commit: the question is drawn above the next stint name and answers live in the session
  - S9 | NONE | read the cut paragraph: the ✕ is its own control and the words sit beside it, so the line splits them
  - S10 | NONE | both are new controls of the dialog; no existing control carries those names
  - S11 | NONE | townsOfCut, pickTown and deleteTownOfRun are exported by api.ts and need no planner change
  - S12 | NONE | nothing to check: the request gives no list of deliverables
  - S13 | NONE | the names chosen are free; no button of the dialog carries them today
  - S14 | NONE | the planner delete keeps the cut (PlannedTowns.without, delete_town of the town service), and a join back still drops cut and town together
  - S15 | NONE | deleteTownOfRun is one of the calls the owner names, so taking a town out needs no planner change
  - S16 | NONE | read StopRow.test.ts: it scans web/src for "this stop"; the words added here avoid it
  - S17 | NONE | an item number names no behaviour
  - S18 | NONE | read StintLayout.groups: the stint that ends at the End has no cut after it, so it carries nothing
  - S19 | NONE | the vitest case lives in the file named; no other file holds the dialog cases
  - S20 | NONE | an item number names no behaviour
  - S21 | NONE | the rows of a saved run carry added_by_planner, so the same reading answers both the saved town and the one just picked
  - S22 | NONE | two cases are free to add to the dialog file
  - S23 | NONE | an item number names no behaviour
  - S24 | NONE | read pickTown and the pick cases: the town already becomes the last row of its stint
  - S25 | NONE | read StintsDialog.svelte: NO_TOWN_NEAR and the planner sentences are untouched by this change
  - S26 | NONE | the existing cases cover the yes and the pick; only their names change
  - S27 | NONE | an item number names no behaviour
  - S28 | NONE | nothing in the dialog carries that name today
  - S29 | NONE | askTowns can be called from a link as well as from the yes
  - S30 | NONE | one case is free to add
  - S31 | NONE | an item number names no behaviour
  - S32 | NONE | TripIcons holds a bin and a place mark, so two icon buttons need no new drawing
  - S33 | CONFLICT | the stints save keeps the town of every cut it keeps (RunStintsService.save asks PlannedTowns.kept_by, which loses only the towns of cuts the split no longer holds), and both rows that could carry such a cut map to the same stored row, so "the town out, the cut kept" cannot be saved by a stints save at all; the planner has its own delete for it (ClosestTownService.delete_town, which leaves the stints alone because the cut stays) | Shall the Remove button press the planner delete at once, as a pick writes at once, instead of waiting for "Save stints"?
  - S34 | NONE | pickTown replaces the town of a cut (PlannedTowns.with_town), so another pick at the same cut is a replacement already
  - S35 | NONE | three cases are free to add
  - S36 | NONE | an item number names no behaviour
  - S37 | NONE | read the join back control and its existing cases: the accessible name is built from the stint number and the effect is joinBack, neither of which this change touches
  - S38 | NONE | the e2e spec of the stints dialog runs at both widths, so the line can be read there
  - S39 | NONE | an item number names no behaviour
  - S40 | NONE | the lookup switch reaches the dialog as a prop already, and the delete of a town asks the towns service nothing
  - S41 | NONE | one case is free to add
  - S42 | NONE | an item number names no behaviour
  - S43 | NONE | read closest-town.spec.ts: only the name of the yes button changes; the other names are already the new ones
  - S44 | NONE | the spec is in the chromium job and needs the planner with its road map fixture, which this machine does not serve now
  - S45 | NONE | an item number names no behaviour
  - S46 | NONE | ran the scan of StopRow.test.ts, check, eslint, prettier and the whole suite on the lane
  - S47 | NONE | the RED is a junit report of the new cases on the base tree
  - S48 | NONE | the report is written where this record declares it, outside docs/feature
  - S49 | NONE | the closing record names both commits
- **decisions**:
  - S33: the Remove button presses the planner own delete of the town (deleteTownOfRun) at once, as a pick writes at once, and the cut stays the cut Marco made; "Save stints" keeps saving the split alone. Owner decision, author owner (Lorenzo), 2026-12-23, asked by the host and answered verbatim "Remove at once (Recommended)" against the two other options, wait for "Save stints" with a small planner change, or no remove icon; it replaces the earlier producer decision on this sentence.
  - DEC1: the planner names a town place by its id, which no itinerary row carries, so the dialog reads the places of the trip (listItems) and TownPlaces answers which place that row is; two places of one name are refused in plain words instead of taking the wrong night out.
  - DEC2: the yes and the link a no leaves carry one accessible name, "Add a nearby town to stint N", because both ask the planner the same thing and the owner reaches the towns the same way after either answer.
  - DEC3: a pick of another town whose only answer is the town already there says "No other town of your road map is near the end of this stint.", a sentence beside the unchanged one, because saying that no town is near while the stint ends in one would be untrue.
  - DEC4: the mark and the words "join back" became one control and the night that goes with the cut its own unbreakable piece, so the line can only move whole pieces and never splits the control.
  - DEC5: no formal model (Quint): the change adds no protocol, no concurrency and no new state machine; the dialog holds one answer per cut, which examples cover.
- **mapping**:
  - P1 => src/lib/StintsDialog.test.ts::StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint
  - P2 => src/lib/StintsDialog.test.ts::StintsDialog > asks nothing for a stint that already ends in a town the planner added
  - P2 => src/lib/StintsDialog.test.ts::StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box
  - P3 => src/lib/StintsDialog.test.ts::StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing
  - P3 => src/lib/StintsDialog.test.ts::StintsDialog > sends the pick with the stints it holds and shows the stint ending in the town at once
  - P4 => src/lib/StintsDialog.test.ts::StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are
  - P4 => src/lib/StintsDialog.test.ts::StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no
  - P5 => src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - P5 => src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - P5 => src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - P5 => src/lib/StintsDialog.test.ts::StintsDialog > says in plain words when no other town of the road map is near the end of that stint
  - P6 => src/lib/StintsDialog.test.ts::StintsDialog > keeps the ✕ and the words "join back" in one control, so the line cannot split them
  - P7 => src/lib/StintsDialog.test.ts::StintsDialog with the town lookup switched off > still lets Marco take a town he had added out, and offers him no other one
- **covers_scenarios**:
  - SC1 => src/lib/StintsDialog.test.ts::StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint
  - SC2 => src/lib/StintsDialog.test.ts::StintsDialog > asks nothing for a stint that already ends in a town the planner added
  - SC3 => src/lib/StintsDialog.test.ts::StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box
  - SC4 => src/lib/StintsDialog.test.ts::StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing
  - SC5 => src/lib/StintsDialog.test.ts::StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are
  - SC6 => src/lib/StintsDialog.test.ts::StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no
  - SC7 => src/lib/StintsDialog.test.ts::StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more
  - SC8 => src/lib/StintsDialog.test.ts::StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old
  - SC9 => src/lib/StintsDialog.test.ts::StintsDialog > leaves the town where it is when Marco closes the towns again
  - SC10 => src/lib/StintsDialog.test.ts::StintsDialog > keeps the ✕ and the words "join back" in one control, so the line cannot split them
  - SC11 => src/lib/StintsDialog.test.ts::StintsDialog with the town lookup switched off > still lets Marco take a town he had added out, and offers him no other one
- **predictions**:
  - SC1 => base differs
  - SC2 => base differs
  - SC3 => base differs
  - SC4 => base held
  - SC5 => base differs
  - SC6 => base differs
  - SC7 => base differs
  - SC8 => base differs
  - SC9 => base differs
  - SC10 => base differs
  - SC11 => base differs
- **interfaces**:
  - I1: The "Split into stints" box of the web: the rows it shows, the question at the end of a stint, the link a no leaves and the buttons of a town the planner added.
  - I2: The planner HTTP calls the box makes: the towns of a cut, a pick at a cut, the delete of a town of the run, the places of the trip and the save of the stints.
- **matrix**:
  - I1.empty => a route that is one stint, with no cut at all => no question, no link and no town button anywhere in the box
  - I1.unknown => a row the planner added whose place the trip no longer holds => the plain sentence that it is no longer a place of the trip, and the row stays
  - I1.malformed => n/a: the box takes the rows of the run and the presses of the owner, never typed town data
  - I1.dependency-gone => the owner switched the town lookup off => no question, no link and no other town offered; the button that takes a town out stays
  - I1.repeated => the same button pressed again while its call is still out => the second press does nothing (the box is busy) and one call leaves the house
  - I1.concurrent => n/a: one owner presses one button of one box; the box has no second writer
  - I1.crash => n/a: the box keeps nothing of its own over a reload; what the planner stored is what opening it again reads
  - I2.empty => the towns of a cut answer an empty list => the sentence that no town of the road map is near the end of this stint, and nothing of the route changes
  - I2.unknown => a delete of a place this run holds no town for (404) => the planner own sentence in the box, the rows unchanged
  - I2.malformed => the places of the trip answer something that is not a list => "Could not load the trails and places." and no delete is sent
  - I2.dependency-gone => the planner cannot look towns up now (503) => its own sentence, and no stop is added
  - I2.repeated => the same pick sent twice => n/a: the box sends one while it is busy, and the planner version check refuses a stale second
  - I2.concurrent => the stints were changed elsewhere (409) => the refusal sentence stays in the box and the stints stored are read again
  - I2.crash => n/a: a pick and a delete are each one planner transaction, which the box cannot split
- **laws**:
  - LAW0 | none: the web of this planner has no generator framework (no fast-check, no Hypothesis), and this change adds none; the three laws of the box (a stint that ends in a town asks nothing, taking a town out keeps the cut, a town already there is never offered again) are each held by one named example of the box itself, recorded in the design step
- **messages**:
  - MSG1 | the row of a town whose place the trip no longer holds | the planner cannot take that night out | the place it became is gone from the trip | close the box and open it again | test=StintsDialog
  - MSG2 | two places of the trip carrying the town name | the planner cannot tell which night to take out | both places carry that name | remove the one he means in the list of his trip | test=StintsDialog
  - MSG3 | a pick of another town whose only answer is the town already there | no other town of the road map is near the end of this stint | the town the stint ends in is never offered again | keep it, or take it out with its own button | test=StintsDialog
- **tests**:
  - web/src/lib/StintsDialog.test.ts
- **red**: `sh -c 'set -e; S=<scratch>/scratchpad/red; rm -rf $S; mkdir -p $S; cp -Rc web $S/web; rm -rf $S/web/node_modules; cp -Rc ~/Developer/TravellingOffroaderProblem/lanes/town-offer-ui/web/node_modules $S/web/node_modules; mkdir -p .data/red; R=$PWD/.data/red/junit.xml; cd $S; npm --prefix web test -- --reporter=junit --outputFile=$R src/lib/StintsDialog.test.ts'` exited 1 in 8.388s
  - failing on the pre-feature tree (13): StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint, StintsDialog > asks nothing for a stint that already ends in a town the planner added, StintsDialog > asks nothing more for the stint once Marco picked a town for it in the same box, StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing, StintsDialog > sends the pick with the stints it holds and shows the stint ending in the town at once, StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are, StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no, StintsDialog > takes the town out again, keeps the cut Marco made and asks that stint once more, StintsDialog > offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old, StintsDialog > leaves the town where it is when Marco closes the towns again, StintsDialog > says in plain words when no other town of the road map is near the end of that stint, StintsDialog > keeps the ✕ and the words "join back" in one control, so the line cannot split them, StintsDialog with the town lookup switched off > still lets Marco take a town he had added out, and offers him no other one
  - tests (read from the run): 0 errors, 20 failures, 17 passed, 0 skipped, 37 tests in 0.44s
  - slowest: 0.08s call StintsDialog > offers no new stint right after the Start, one between every two later rows, and adds and joins a cut
  - slowest: 0.02s call StintsDialog > lists at most three towns with their distance when Marco answers yes, and changes nothing
  - slowest: 0.02s call StintsDialog > bands the stints alternately once the route is cut, the cut line opening the new band (D448)
  - slowest: 0.01s call StintsDialog > asks the planner for the towns of that stint when Marco presses the link after a no
  - slowest: 0.01s call StintsDialog > leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are
  - slowest: 0.01s call StintsDialog > keeps the ✕ and the words "join back" in one control, so the line cannot split them
  - slowest: 0.01s call StintsDialog > on stints_changed reads the run again and shows the stints stored
  - slowest: 0.01s call StintsDialog > asks each stint that ends at a cut at its own end, under its last stop and above the next stint
  - slowest: 0.01s call StintsDialog with the town lookup switched off > still lets Marco take a town he had added out, and offers him no other one
  - slowest: 0.01s call StintsDialog > asks nothing for a stint that already ends in a town the planner added
  ```text

  > overland-route-planner-web@0.0.0 test
  > vitest run --reporter=junit --outputFile=~/Developer/TravellingOffroaderProblem/.git/worktrees/town-offer-ui/nwdes/nwexpress/town-offer-ui/red-tree/.data/red/junit.xml src/lib/StintsDialog.test.ts

  JUNIT report written to ~/Developer/TravellingOffroaderProblem/.git/worktrees/town-offer-ui/nwdes/nwexpress/town-offer-ui/red-tree/.data/red/junit.xml
  ```
- **results**:
  - .data/red/junit.xml

## 10. design: Find the owners and design the change (revision 3)

- **owners**:
  - where a stint asks about a town and what it shows after an answer => web/src/lib/StintsDialog.svelte
  - which rows a stint holds, and which row the next stint starts at => web/src/lib/stintLayout.ts (StintLayout.groups), read, not changed
  - whether a row is a town the planner added => web/src/lib/api.ts (PlanStop.added_by_planner), read, not changed
  - the towns of a cut, a pick at a cut and the delete of a town of a run => web/src/lib/api.ts (townsOfCut, pickTown, deleteTownOfRun), reused unchanged
  - which place of the trip a town the planner added became => new: web/src/lib/townPlaces.ts, because no row of the itinerary carries the id the planner names a town place by, and the trip list is the only list that does
  - the trip the run belongs to, handed to the box => web/src/lib/PlanPanel.svelte (it already holds projectId)
  - how a stop row is drawn => web/src/lib/StopRow.svelte, untouched: the two buttons of a town belong to the box, not to the row the itinerary also draws
- **reuse_decision**: Reused: StintLayout for the groups of a stint (the end of a stint is the row before the first row of the next group), added_by_planner on the rows for a town the planner added, townsOfCut and pickTown for the offer and the pick (a pick at a cut that already holds a town replaces it, PlannedTowns.with_town), deleteTownOfRun for taking a town out (it keeps the cut, PlannedTowns.without and ClosestTownService.delete_town), listItems for the places of the trip, TripIcons for the bin and the place mark, and the busy and asking guards the box already holds. Created new: web/src/lib/townPlaces.ts with the type TownPlaces, because the planner names a town place by its id, the rows of the itinerary carry no id at all, and no existing unit answers which place of the trip a row is; WorkspacePage chooses between the two deletes by the mark on an item it already holds, which is a different question (which delete a place needs) from this one (which place a row is), so it is no owner for it. Nothing of the planner changes.
- **paradigm**: oo
- **boundaries**:
  - the owner and the box: the presses of the buttons at the end of a stint and on the row of a town, owned by StintsDialog
  - the box and the planner: the HTTP calls of api.ts, which own the sentences of a refusal (failureText); no transport detail reaches the box
  - the box and the page: onstints, onrun and onnewer, unchanged, which is how the places list and the itinerary follow a town picked or taken out
  - the box and the trip list: the places of the trip, read through listItems and read by TownPlaces only
- **domain_types**:
  - TownPlaces (web/src/lib/townPlaces.ts): the places of the trip the planner added, which answers the id of the place a town of a row became, or refuses in plain words when the trip holds none or two of that name
  - no change to Town, PlanStop, RunStints or StintLayout: the box reads them as they are
- **invariants**:
  - INV1 | A stint that ends in a town the planner added is asked nothing about towns, whether the town was saved before or picked in this box | witness=web/src/lib/StintsDialog.svelte:townOf | bypass=none
  - INV2 | The place of a town is named by one place of the trip, or no place is deleted at all | witness=web/src/lib/townPlaces.ts:TownPlaces | bypass=none: a trip that holds two places of one name is refused in plain words, so the wrong night is never taken out
  - INV3 | Taking a town out leaves the cut Marco made and the stint names he has not saved; only the rows after the town read one row lower | witness=web/src/lib/StintsDialog.svelte:removeTown | bypass=none
- **prefactoring**: no
- **prefactoring_reason**: The box already holds every piece the change needs: the groups of StintLayout, the mark on a row, the per-cut answers and the busy guard. The question block moves from the cut line of the next band to the end of its own band, which is a change of behaviour the oracle states, not a refactor; the only shared file touched beside it, PlanPanel, gains one prop it already holds. No type rule is broken by the code touched: the box is an adapter of the web, it takes no primitive into a domain type, and the one new type (TownPlaces) takes the places of the trip in its constructor and answers an id.

## 18. craft: Craft the change (revision 4)

- **green**: `sh -c 'set -e; mkdir -p .data/green; npm --prefix web test -- --reporter=junit --outputFile=../.data/green/junit.xml'` exited 0 in 8.997s
  - tests (read from the run): 0 errors, 0 failures, 986 passed, 0 skipped, 986 tests in 15.79s
  - slowest: 0.56s call Workspace page: the places of a trip the planner added a town to > takes the town the planner added out of the list when the owner plans the route again
  - slowest: 0.29s call Workspace page > removes an item on confirm: one DELETE, then the list and the map are read again
  - slowest: 0.21s call app.css tokens > leaves no hex colour in a component but the map overlays
  - slowest: 0.18s call Workspace page: a stop selected on the itinerary or on the map (D286) > hands the map the stop of the step pressed, and the step the stop picked on the map
  - slowest: 0.16s call Workspace page: coverage > keeps a dismissed warning dismissed when a later reading fails and the next one still has the item outside
  - slowest: 0.15s call Place details > shows its warning with Dismiss, which dismisses it and reads the details again
  - slowest: 0.14s call Plan panel: when the trip is not ready to plan > disables Plan the route and says why when the trip is empty
  - slowest: 0.13s call Reverse dialog: what it says > both heights
  - slowest: 0.13s call Trip list > the bin > after a removal the focus goes to the bin of the next row
  - slowest: 0.12s call Done and Not applied > says the road map is updated with the regions, the size, the new map date and how long it took
  ```text

  > overland-route-planner-web@0.0.0 test
  > vitest run --reporter=junit --outputFile=../.data/green/junit.xml

  JUNIT report written to ~/Developer/TravellingOffroaderProblem/lanes/town-offer-ui/.data/green/junit.xml
  ```
- **results**:
  - .data/green/junit.xml
- **scorecard**: `sh -c 'set -e; S=<scratch>/scratchpad/score; rm -rf $S; mkdir -p $S; cp -Rc web $S/web; [ -d $S/web/node_modules ] || cp -Rc ~/Developer/TravellingOffroaderProblem/lanes/town-offer-ui/web/node_modules $S/web/node_modules; cd $S/web; npx --no-install svelte-check --tsconfig ./tsconfig.json --fail-on-warnings; npx --no-install eslint .; npx --no-install prettier --check .'` exited 0 in 14.376s
  ```text
  1798054336082 START "<scratch>/scratchpad/score/web"
  1798054336084 COMPLETED 431 FILES 0 ERRORS 0 WARNINGS 0 FILES_WITH_PROBLEMS
  Checking formatting...
  All matched files use Prettier code style!
  ```
- **typesafe**: refused: .nwave/config.json of this repository sets "jev": "unauthorized" and the run prompt refuses it; nothing was sent and the work was done locally

## 19. selfreview: Self-review (revision 5)

- **answers**:
  - ARCH-A1: yes - the general laws of the web run over every file of web/src and both pass in the green run of this commit: tokens.test.ts ("leaves no hex colour in a component but the map overlays") and StopRow.test.ts ("leaves the retired wording of the second figure line in no file of the web source"). The added style lines keep the first law, for example web/src/lib/StintsDialog.svelte:578 (color: var(--color-accent)), and the added words keep the second. No costly boundary is uncovered: the box reaches the planner only through web/src/lib/api.ts, as every other screen does, so no guard row is added and no law file is created.
  - TEST-A1: yes - the structure the change keeps is held by the two scans named by their locators, web/src/lib/tokens.test.ts and web/src/lib/StopRow.test.ts, which read every file of web/src and so take the added file web/src/lib/townPlaces.ts:1 and the added style line web/src/lib/StintsDialog.svelte:578 in without an edit; both are green in the run of the committed change and neither is weakened by it.
  - TEST-A2: yes - from the per-test times of .data/green/junit.xml of this commit: the three TownPlaces cases are unit, 1.8 ms, 0.6 ms and 0.3 ms, each under 10 ms; the fourteen cases of the box render the box itself with the planner stubbed, so they are the integration tier, 5.6 ms to 29.6 ms each, 26.1 ms for the case added for the examination finding X10 and 7.9 ms and 26.4 ms for the two refusals read in the box, every one far within seconds (the whole file 0.9 s, and the whole suite of this candidate 986 cases, the number its report records).
  - CODE-A1: yes - the change reads no environment variable: grep over web/src/lib/StintsDialog.svelte, web/src/lib/townPlaces.ts and web/src/lib/PlanPanel.svelte for process.env and import.meta.env finds nothing, and every value the box uses arrives as a prop or as an answer of the planner (web/src/lib/StintsDialog.svelte:218 takes the trip from the projectId prop).
  - CODE-A2: yes - both refusals of TownPlaces were executed through the real type in a copy of the web outside the lane and printed as the owner reads them: "REFUSAL 1: Briancon is no longer a place of your trip, so the planner cannot take it out. Close this box and open it again." and "REFUSAL 2: Your trip holds 2 places named Potes, so the planner cannot tell which night to take out. Remove the one you mean in the list of your trip." (each names what failed, why, and what to do). The third added sentence, "No other town of your road map is near the end of this stint.", is read in the box itself by the case at web/src/lib/StintsDialog.test.ts:770, which finds it on the screen.
  - CODE-A3: yes - the old question is gone: the words "closest town" and the name "Add the closest town to stint N" occur in no file of web/src any more (grep over StintsDialog.svelte, PlanPanel.svelte and WorkspacePage.svelte finds none; only the switch of the Road map screen keeps its own wording), the block that stood on the cut line is deleted with it, and the only question of the box is the one at the end of a stint (web/src/lib/StintsDialog.svelte:415 holds the link the no leaves).
  - TEST-A3: yes - every promise has its case in web/src/lib/StintsDialog.test.ts of this commit: P1 web/src/lib/StintsDialog.test.ts:351, P2 web/src/lib/StintsDialog.test.ts:672 and web/src/lib/StintsDialog.test.ts:685, P3 web/src/lib/StintsDialog.test.ts:388 and web/src/lib/StintsDialog.test.ts:536, and the words of a town offered now read as the button that adds it at web/src/lib/StintsDialog.test.ts:573, the case the examination finding X10 asked for, P4 web/src/lib/StintsDialog.test.ts:417 and web/src/lib/StintsDialog.test.ts:440, P5 web/src/lib/StintsDialog.test.ts:703, web/src/lib/StintsDialog.test.ts:738, web/src/lib/StintsDialog.test.ts:818 and web/src/lib/StintsDialog.test.ts:837, P6 web/src/lib/StintsDialog.test.ts:138, P7 web/src/lib/StintsDialog.test.ts:959; the places rule of P5 is held in the box by web/src/lib/StintsDialog.test.ts:738 and under it by web/src/lib/townPlaces.test.ts:22 and web/src/lib/townPlaces.test.ts:28.

## 21. examine: Examine the handed-off change as a user (revision 3, STALE: an earlier step was recorded again after it; record it again or say why it still holds)

- **examiner**: blind-examiner
- **rows**:
  - X1 | pass | observation=Re-read on the rebuilt page of commit e3c7658. A trip of 7 places round Briancon, planned (Route ready, 88.8 km 1h29); Split into stints and the third + Start new stint here cut the route into stint 1 (Briancon..Sestriere, 0h26) and stint 2 (Oulx area..Susa, 1h03).
  - X2 | pass | observation=Still holds on e3c7658 at 1440 px and at 390 px: the block Add a nearby town? Yes No sits at y 460 to 504, under stint 1 last stop Sestriere and above the cut line New stint starts here, join back (y 524 to 568) that opens stint 2. The buttons are named Add a nearby town to stint 1 and No town for stint 1.
  - X3 | pass | observation=Still holds on e3c7658 at both widths: after No one small underlined blue link Add a nearby town stays in that place (14 px type, rgb(29,78,216), target 128x44) and pressing it offers the town with a Close named Close the towns of stint 1. The full question does not come back.
  - X4 | pass | observation=Still holds on e3c7658: choosing the town adds Oulx, added by the planner as the last stop of stint 1 (stint total 0h26 to 0h38), the stint asks nothing more, and the pick is written at once. The choice is now made by pressing the town line itself, see X10.
  - X5 | pass | observation=Still holds on e3c7658: with the town saved, a fresh page load and a reopened box show stint 1 ending in Oulx, added by the planner, with no question, no Yes, no No and no link, only the two icon buttons; stint 2, which ends at the End, asks nothing either.
  - X6 | pass | observation=Still holds on e3c7658 at 1440 px and 390 px: two visible icon buttons of 44x44 named Pick another town for stint 1 and Remove Oulx from stint 1, no sideways scrolling. Pick another leaves out the town already there (with the one-town fixture map it says, No other town of your road map is near the end of this stint). Remove takes the night away at once, the cut stays and stint 1 asks Add a nearby town? again.
  - X7 | pass | observation=Still holds on e3c7658. At 1440 px and 390 px the mark and the words join back are one single text rectangle (button 99x44) and the phrase and Oulx goes with it is one single rectangle too; at 390 px it moves whole to a second line (y 580) and never breaks mid-phrase. No sideways scrolling in the box at 390 px.
  - X8 | pass | observation=Still holds on e3c7658: plain words throughout (Add a nearby town?, Yes, No, Add a nearby town, added by the planner, New stint starts here, join back, and Oulx goes with it, No other town of your road map is near the end of this stint). I searched the whole box text for the retired words this stop and found none, at both widths.
  - X9 | not-examined | observation=Replace on a pick still cannot be tried: the fixture road map holds one town, Oulx, so once Oulx is the night of the stint the Pick another list is empty by design and offers nothing to replace it with. The same limit makes the pick-another list unreachable for the X10 reading. A map with two towns near one cut is needed.
  - X10 | pass | observation=Repaired on e3c7658. The offered town is now one single button that holds its own name: the line reads Oulx - 9 km inside a button named Add Oulx to stint 1, measured 143x44 at 1440 px and 143x44 at 390 px, tick icon and name together. I pressed the words Oulx - 9 km themselves at both widths and the town was added each time (Oulx, added by the planner became the last stop of stint 1 and the stint stopped asking). The 32x32 icon-only control of the earlier candidate is gone. The pick-another list could not be read the same way, since with the one-town map it is empty (X9).
  - X11 | pass | observation=Re-read on e3c7658: with two stops named Oulx in the route (my own place and the planner town), pressing Remove Oulx from stint 1 showed no refusal and took away the planner town only, leaving my own place named Oulx. The case of two planner towns of one name stays unread, since the fixture map holds one town.

## 22. handoff: Hand off (revision 4)

- **summary** (sentences the diff backs):
  - The "Split into stints" box now asks "Add a nearby town?" at the end of the stint it belongs to, under its last stop and above the line of the stint that follows, and a stint that already ends in a town the planner added asks nothing at all, whether the town was saved before or picked in the same box.
  - A no leaves the small link "Add a nearby town" at the end of that stint, which asks again; the yes and that link carry one accessible name, "Add a nearby town to stint N", which is also the name the e2e spec presses.
  - The row of a town the planner added carries two buttons: "Pick another town for stint N", which offers the towns of that cut with the town already there left out and replaces it on a pick, and "Remove {town} from stint N", which takes the night out.
  - The cut line keeps the mark and the words "join back" in one control and the night that goes with the cut in its own piece, so the line can only move whole pieces.
  - Taking a town out is the planner own delete of the town, pressed at once as a pick writes at once, because the stints save cannot express it: the save keeps the town of every cut it keeps, and both rows that could carry such a cut read as the same stored row, so the sentence of the request that the removal is saved with "Save stints" is not something the planner can do.
  - The owner decided it on 2026-12-23, asked by the host and answered "Remove at once", against waiting for "Save stints" with a small planner change or dropping the remove button (oracle S33).
  - The planner names a town place by its id, which no row of the itinerary carries, so the box reads the places of the trip and the new type TownPlaces answers which place the row is; a trip that holds two places of that name is refused in plain words and nothing is deleted.
  - The blind examination of 2026-12-23 passed X1-X8 and X11, left X9 not-examined (its fixture holds one town, so there was nothing to replace with) and failed X10, and its re-check of the repaired candidate passes X10 as well, reading one button "Add Oulx to stint 1" that holds the words "Oulx - 9 km", 143 by 44 px at 1440 px and at 390 px, which adds the town when the words are pressed.
  - The finding read: in the offer list the words of a town were not the control, an empty 32 px tick beside them carried the name "Add {town} to stint N", and pressing the words did nothing.
  - The repair, the one round the standard level allows, makes each offered line one button holding the tick, the name and the distance, with the accessible name unchanged and the target height of every other control of the box (--target-min, 44 px); the same block draws the pick-another list, so both lists read the same way.
  - The case the repair needed reads the words as the text of the button that adds the town and presses them; it fails on the pre-repair component with "Expected element to have text content: Potes - 12 km" and passes on the candidate.
  - The host decided the order of the last two steps on 2026-12-23: the examination runs first on the accepted candidate a89cda0 and the brief commit follows it, scrubbed and with the grep of the staged files shown, with no further review round, because the brief is docs only, web and tests stay byte-identical to a89cda0, and the host integrates by git merge after checking that git diff a89cda0..HEAD touches only docs/feature/town-offer-ui; the reviewer had argued the other order, since an accepted verdict binds to one candidate identity.
  - Checked: the whole web suite, the type check, eslint and prettier through the scorecard, and the two scans that hold the web laws (no hex colour in a component, no retired wording in web/src).
  - Both refusals of TownPlaces were executed and printed as the owner reads them.
  - The unit cases of TownPlaces are under 2 ms; the cases of the box are component tests of the integration tier, each far within seconds.
- **not_verified**:
  - The 44 px target of the offered town lines, of the two icon buttons and of the link is set in the style with the box own token (--target-min) but was not measured in a rendered browser; jsdom has no layout, so the check of this candidate is a reading of the source.
  - Label in Name (WCAG 2.5.3) is not met by the offered town line: the words a person reads, "{town} - {km} km", are not contained in the name the screen reader and a speech command use, "Add {town} to stint N", although the town name itself is. The repository declares no accessibility standard and renaming the control would rename what the e2e specs and the owner sentences press, so it is an owner question for a later card, raised by the independent reviewer of round 4.
  - The two e2e specs were run by the host, not by me: closest-town.spec.ts and stints.spec.ts on 2026-12-23 against a local planner with the CI fixture, chromium and webkit-iphone14, workers 1, first at a89cda0 (21 passed, 13 skipped as width-specific, 0 failed) and again at this candidate e3c7658 (21 passed, 0 failed). Acceptance 6 is executed by that run: joinBackReadsOnOneLine runs inside "The dialog offers no new stint right after the Start", which passed on both projects, at 390 px and at laptop width.
  - The 44 px target of the offered town lines is read in the style and in the e2e only where that spec measures controls; the e2e case that measures every control of the box runs on a trip without a town the planner added, so the rendered height of the offer list and of the two icon buttons was not measured in a browser.
  - The trip the box reads its places from is wired from the panel (the projectId prop); that wiring is held by the type check of svelte-check, not by a test of its own.
  - No screenshot and no reading by a person: the owner has not seen the new end-of-stint question, the small link or the two buttons on the Pi.
  - The 44 px target of the two new icon buttons and of the link is set in the style (height of the control and the min-height of every button of the web) but was not measured in a browser, because the e2e case that measures every control of the box runs on a trip without a town the planner added.
  - Mutation testing was not run: this delivery is web only and the project mutation gate (mutmut) covers the Python source.
  - A trip that holds two planner towns of one name was tested through the box and through TownPlaces, but never against the real planner, so the refusal was not read end to end.
  - The swap offers the towns the planner answers for that cut, which it works out from the town already there rather than from the last stop the owner entered; this was not compared against the towns of the stop itself, because the planner has no call for that.
- **pre-review receipt** (run by the tool when this record was written):
  - candidate: commit e3c7658c960fd8592bd53095fb25cd747b331fd7
  - no checks declared
