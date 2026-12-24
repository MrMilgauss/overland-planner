# nwexpress summary

kit: 9853a4a0ab9e25ff2767409be333c5b4ca1cc020c81bf9aa9876f61afeede129 commit: none

## Request coverage

- S1: Card: t-1224
  - not-testable (challenge this): the card number names the request and promises no behaviour
- S2: The owner asked (2026-12-24) for a new goal "Most corners" and for a changed workflow: pressing "Plan the route" opens a modal dialog that asks what to optimise for.
  - promises: P5
  - tests P5: asks what to plan for and marks the goal the trip was saved with, Shortest distance
- S3: This request is Release 1 of two: the engine upgrade that "Most corners" needs, and the dialog with today's two goals.
  - not-testable (challenge this): it says which release this is, and promises no behaviour
- S4: "Most corners" itself, its detour limit and its surface choice are Release 2 and must NOT appear in any form here.
  - not-testable (challenge this): an absence of work (no Most corners anywhere), checked by reading the change
- S5: Base c4a4e46.
  - not-testable (challenge this): it names the base commit of the delivery
- S6: Today: `web/src/lib/WorkspacePage.svelte:438` shows a switch group "Plan for" ("Shortest distance", "Shortest time") above the button "Plan the route"; a press on the switch PATCHes the project objective at once (`setObjective`, `web/src/lib/api.ts:523`); the button in `web/src/lib/PlanPanel.svelte` calls `calculate()` and starts the job at once.
  - promises: P5
  - tests P5: asks what to plan for and marks the goal the trip was saved with, Shortest distance
- S7: The engine is pinned to Valhalla 3.9.1 in `deploy/compose.yaml:137,229`, `deploy/scripts/lib.sh:347` and `src/overland_planner/bootstrap/settings.py:109`; the planner refuses any other version.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S8: Host evidence, measured on the Pi on 2026-12-24 with an isolated 3.9.3 container on the live tileset 20261223 (no rebuild was needed): 676 town-to-town `auto` matrix cells identical between 3.9.1 and 3.9.3; the 28 recorded questions of `tests/contract/fixtures/valhalla-3.9.1/` asked of both versions gave the same HTTP status and body, except the version in `/status` and the extra values of `edges[].bounding_circle` in two verbose `/locate` answers, which the planner does not read.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S9: So the recordings stay as they are, with their 3.9.1 provenance.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S10: Image digest read from the registry: `ghcr.io/valhalla/valhalla-scripted:3.9.3-arm64@sha256:691a938491ece288258e005bd017bd88ac54b244c460c72e03cdc850f2840090`.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S11: Two facts found on the way.
  - not-testable (challenge this): it introduces the two facts below and promises nothing itself
- S12: (1) The engine's `motorcycle` table range is the default 200 km while `auto` was raised to 2,000 km; with 200 km the matrix wrongly answers null for about half the pairs.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S13: The overrides file is applied when a map update builds a tileset, and the owner's next map update comes after this release, so the value must be in the file now.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S14: (2) `rollback.sh` changes only the planner image, while the engine image and the compose file stay, so a planner rolled back to an older image would expect 3.9.1, meet 3.9.3 and refuse to plan.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S15: The version pin must therefore also be passed by compose.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S16: Not given in this request.
  - not-testable (challenge this): the request gives no list of deliverables
- S17: - Owner chose: the dialog opens at each plan with the last choice already selected; the "Plan for" switch goes away: one place for the choice.
  - promises: P5, P8
  - tests P5: asks what to plan for and marks the goal the trip was saved with, Shortest distance
  - tests P8: writes nothing when the dialog is left by Cancel, by the Close button or by Escape
- S18: - Owner approved Release 1 (engine 3.9.3 and the dialog with Shortest distance and Shortest time) and its deployment when all checks pass.
  - not-testable (challenge this): it records the owner's approval of the release
- S19: The host merges, pushes and deploys; the executor never touches the Pi, never pushes and never merges.
  - not-testable (challenge this): a limit on the executor (no push, no merge, no Pi), not a behaviour of the product
- S20: - Host decisions: the choice is saved on the trip only when planning is started from the dialog, never on select or on cancel.
  - promises: P6, P8
  - tests P6: saves the chosen goal and only then posts the plan
  - tests P8: writes nothing when the dialog is left by Cancel, by the Close button or by Escape
- S21: The recordings are not relabelled as 3.9.3.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S22: No new objective, API field or migration.
  - not-testable (challenge this): an absence (no new objective, field or migration), checked by reading the change
- S23: - Owner rules: plain words, no jargon; phase-based screens with one main action; light tests, no pinned prose except the names below.
  - not-testable (challenge this): the owner's rules for words and tests, applied while writing
- S24: Size M.
  - not-testable (challenge this): it declares the size of the delivery
- S25: - The Mac has about 12 GB free: chromium-only local Playwright; the rest of the e2e matrix runs in CI.
  - not-testable (challenge this): how the browser tests are run on this Mac, not a behaviour of the product
- S26: 1.
  - not-testable (challenge this): the number of an acceptance item
- S27: The "Plan for" switch group is no longer on the Build the trip screen; pressing "Plan the route" opens a dialog (the existing Modal) named "Plan the route", with a radio group of exactly two options, "Shortest distance" and "Shortest time", the trip's saved objective selected, a main button "Start planning" and a "Cancel" button.
  - promises: P5
  - tests P5: asks what to plan for and marks the goal the trip was saved with, Shortest distance
- S28: No plan starts and no request is written by opening it.
  - promises: P5
  - tests P5: asks what to plan for and marks the goal the trip was saved with, Shortest distance
- S29: Checked by vitest cases for both saved objectives [domain: distance, time].
  - promises: P5
  - tests P5: asks what to plan for and marks the goal the trip was saved with, Shortest distance
- S30: 2.
  - not-testable (challenge this): the number of an acceptance item
- S31: "Start planning" with the saved objective unchanged posts the plan request and no PATCH; with the other objective it PATCHes the objective first and posts the plan only after the PATCH is accepted.
  - promises: P6
  - tests P6: saves the chosen goal and only then posts the plan
- S32: The dialog closes and the planning phase shows.
  - promises: P6
  - tests P6: saves the chosen goal and only then posts the plan
- S33: Checked by two vitest cases that read the ordered list of written requests.
  - promises: P6
  - tests P6: saves the chosen goal and only then posts the plan
- S34: 3.
  - not-testable (challenge this): the number of an acceptance item
- S35: When the PATCH is refused, the planner's own message shows in the dialog, the dialog stays open, no plan is posted and the trip keeps its saved objective.
  - promises: P7
  - tests P7: keeps the dialog open with the planner words when the goal is not taken
- S36: When the plan request is refused, the dialog closes and the message shows where it shows today.
  - promises: P7
  - tests P7: keeps the dialog open with the planner words when the goal is not taken
- S37: Checked by two vitest cases.
  - promises: P7, P12
  - tests P7: keeps the dialog open with the planner words when the goal is not taken
  - tests P12: keeps the dialog until the planner has answered, so a refusal is never lost
- S38: 4.
  - not-testable (challenge this): the number of an acceptance item
- S39: "Cancel", the Close button and Escape [domain: these three] close the dialog with no request written; opening it again shows the saved objective, not the abandoned choice.
  - promises: P8
  - tests P8: writes nothing when the dialog is left by Cancel, by the Close button or by Escape
- S40: Checked by one parametrised vitest case.
  - promises: P8
  - tests P8: writes nothing when the dialog is left by Cancel, by the Close button or by Escape
- S41: 5.
  - not-testable (challenge this): the number of an acceptance item
- S42: A double press on "Start planning" posts one plan request; the button is disabled while its request is under way.
  - promises: P9
  - tests P9: posts one plan when Start planning is pressed twice
- S43: Checked by a vitest case.
  - promises: P9
  - tests P9: posts one plan when Start planning is pressed twice
- S44: 6.
  - not-testable (challenge this): the number of an acceptance item
- S45: "Plan the route" stays disabled with its reason line exactly when it is today, and the line about cleared stints and nights stays beside it.
  - not-testable (challenge this): behaviour this slice keeps; the existing cases of the disabled button and its line stay green and are not rewritten
- S46: The planning phase still shows "Plan for: ..." with the objective of the plan that is running.
  - promises: P10
  - tests P10: tells which goal the plan that is being made was asked for while it is planned
- S47: Checked by the existing vitest cases, kept green, and one case for the line after a changed choice.
  - promises: P10
  - tests P10: tells which goal the plan that is being made was asked for while it is planned
- S48: 7.
  - not-testable (challenge this): the number of an acceptance item
- S49: The dialog works by keyboard and touch: the selected option has the focus on opening, arrow keys move between the options, every control [domain: the two options, Start planning, Cancel, Close] is at least 44 px high at 390 px width, and nothing scrolls sideways at 390 px.
  - promises: P11
  - tests P11: opens with the marked goal focused
- S50: Checked by a Playwright case in tests/e2e/trip-workflow.spec.ts; the arrow keys and the focus by it or a vitest case.
  - promises: P11
  - tests P11: opens with the marked goal focused
- S51: 8.
  - not-testable (challenge this): the number of an acceptance item
- S52: Every e2e spec that starts a plan with "Plan the route" [domain: the specs `git grep -l "Plan the route" -- tests/e2e` lists] goes through the dialog by one shared helper; specs that only assert the button are not changed.
  - promises: P5
  - tests P5: asks what to plan for and marks the goal the trip was saved with, Shortest distance
- S53: Checked by running first-plan.spec.ts and trip-workflow.spec.ts locally on chromium, the rest in CI.
  - not-testable (challenge this): it names the runs that check the specs; the runs are recorded with the craft of this slice
- S54: 9.
  - not-testable (challenge this): the number of an acceptance item
- S55: The engine version 3.9.3 is pinned at every place that pins 3.9.1 today [domain: the two images of deploy/compose.yaml with the digest above, VALHALLA_VERSION_WANTED in deploy/scripts/lib.sh, the default of valhalla_expected_version in settings.py]; both comments and `.env.example` agree.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S56: Checked by the existing tests moved to the new values, and by one test that the version of the compose image, of lib.sh and of settings.py are equal.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S57: 10.
  - not-testable (challenge this): the number of an acceptance item
- S58: compose passes VALHALLA_EXPECTED_VERSION with the default 3.9.3 to the planner and to planner-perf, so that a planner image whose own default is older accepts the engine that compose runs; a value set in .env still wins.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S59: Checked by the compose contract test.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S60: 11.
  - not-testable (challenge this): the number of an acceptance item
- S61: The live contract check accepts an engine version that is the recorded 3.9.1 or listed as verified against the recordings (3.9.3, with the date and the evidence in a comment); any other version [domain: 3.10.0 as the example] still stops the run with a line that names the recorded version and the version found.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S62: The fixture files and MANIFEST.sha256 are unchanged, byte for byte.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S63: Checked by the tests of tests/contract/routing_port [domain: versions 3.9.1, 3.9.3, 3.10.0].
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S64: 12.
  - not-testable (challenge this): the number of an acceptance item
- S65: deploy/valhalla/valhalla.overrides.json also raises `service_limits.motorcycle.max_matrix_distance` to 2000000 and changes nothing else.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S66: Checked by the exact-equality test of the compose contract, moved to the new value and renamed.
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S67: 13.
  - not-testable (challenge this): the number of an acceptance item
- S68: REQUIREMENTS.md FR-5.1 says that the goal is asked in the dialog at each plan [domain: a press on Plan the route], with the last choice preselected, and ADR-013 gains a short amendment with the upgrade, its evidence and the two facts above.
  - not-testable (challenge this): the words of REQUIREMENTS FR-5.1 and of the ADR amendment, checked by reading (no prose is pinned by a test)
- S69: The user guide describes the dialog.
  - not-testable (challenge this): the words of the user guide, checked by reading
- S70: Checked by reading.
  - not-testable (challenge this): it names reading as the check of the two documents
- S71: 14.
  - not-testable (challenge this): the number of an acceptance item
- S72: `npm run check`, eslint, prettier, the vitest suite, ruff, mypy, the import contracts and the fast Python suite [domain: what the pre-commit and pre-push hooks run] pass on the candidate.
  - not-testable (challenge this): the hooks own these checks; they run on the candidate and are recorded with the commits
- S73: 1.
  - not-testable (challenge this): the number of a slice
- S74: The planner plans with the engine 3.9.3: every place that pins the version names 3.9.3 and they agree, compose passes the expected version to the planner, the motorcycle table range is 2,000 km, the live check accepts a version verified against the recordings, and ADR-013 carries the evidence (acceptance 9 to 12, and ADR-013 of 13).
  - not-testable (challenge this): slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
- S75: 2.
  - not-testable (challenge this): the number of a slice
- S76: Pressing "Plan the route" asks the goal in a dialog and starts the plan from it: the switch goes away, the saved goal is preselected, the goal is saved only when planning starts, a refusal keeps the dialog open, Cancel and Escape write nothing, a double press posts one plan, the dialog works by keyboard and at 390 px, every e2e spec goes through one helper, and REQUIREMENTS FR-5.1 and the user guide describe it (acceptance 1 to 8, and FR-5.1 and the guide of 13).
  - promises: P5, P6, P7, P8, P9, P10, P11
  - tests P5: asks what to plan for and marks the goal the trip was saved with, Shortest distance
  - tests P6: saves the chosen goal and only then posts the plan
  - tests P7: keeps the dialog open with the planner words when the goal is not taken
  - tests P8: writes nothing when the dialog is left by Cancel, by the Close button or by Escape
  - tests P9: posts one plan when Start planning is pressed twice
  - tests P10: tells which goal the plan that is being made was asked for while it is planned
  - tests P11: opens with the marked goal focused
- S77: The RED evidence is a JUnit report of a run of the new tests failing on the base commit.
  - not-testable (challenge this): it says what the RED evidence is, and this record is that evidence
- S78: Keep it where the executor declares it, in the workspace, not in docs/feature.
  - not-testable (challenge this): it says where the evidence is kept
- S79: Name the base commit and the candidate commit beside it in the closing record.
  - not-testable (challenge this): it says which commits the closing record names

## Edge matrix

- I4.empty: a trip with no stops => unchanged: the button stays disabled with its reason line, so the dialog never opens | self-probe: not probed | pre-feature not probed
- I4.unknown: a project the planner does not know => unchanged: the page shows the planner's refusal and offers no panel, so there is no button to press | self-probe: not probed | pre-feature not probed
- I4.malformed: a project answer without an objective => the dialog marks Shortest distance, the default the page already reads for a trip saved before the goal | self-probe: not probed | pre-feature not probed
- I4.dependency-gone: the planner is unreachable when Start planning is pressed => the dialog shows the connection message and stays open; no plan is posted | self-probe: not probed | pre-feature not probed
- I4.repeated: Start planning pressed twice => one plan is posted; the button is disabled while its request is under way | self-probe: not probed | pre-feature not probed
- I4.concurrent: the dialog open while a plan of another tab is already being made => the plan is refused and the panel shows the planner's own message, as it does today | self-probe: not probed | pre-feature not probed
- I4.crash: the browser tab is closed while the dialog is open => n/a: nothing is written before Start planning, so the trip keeps the goal it had | self-probe: not probed | pre-feature not probed
- I5.empty: no goal change (the saved goal stays) => only the plan is posted; no PATCH is written | self-probe: not probed | pre-feature not probed
- I5.unknown: the planner refuses the goal as unknown (422) => the dialog shows 'Unknown objective' and the trip keeps its goal | self-probe: not probed | pre-feature not probed
- I5.malformed: an answer that is not the project => the page shows the planner's failure text and the dialog stays open | self-probe: not probed | pre-feature not probed
- I5.dependency-gone: the planner answers 503 to the PATCH => the dialog stays open with the message and no plan is posted | self-probe: not probed | pre-feature not probed
- I5.repeated: the same goal PATCHed twice => n/a: the page sends the PATCH only when the chosen goal is another one | self-probe: not probed | pre-feature not probed
- I5.concurrent: a plan already being made when the plan is posted => the planner refuses with 409 and the panel shows it | self-probe: not probed | pre-feature not probed
- I5.crash: the page is left between the PATCH and the plan => the trip keeps the goal the planner accepted and no plan was asked for; the next press asks again | self-probe: not probed | pre-feature not probed

## Definition of done

- SC5 (P5): not-held (no held self-probe case)
  - GIVEN a trip saved with the goal 'distance' and 0 requests written
  - WHEN 'Plan the route' is pressed
  - THEN a dialog named 'Plan the route' shows 2 goals with 'Shortest distance' marked, 'Start planning' and 'Cancel', no 'Plan for' switch is on the screen and 0 requests were written
  - test: asks what to plan for and marks the goal the trip was saved with, Shortest distance
- SC6 (P5): not-held (no held self-probe case)
  - GIVEN a trip saved with the goal 'time'
  - WHEN 'Plan the route' is pressed
  - THEN 'Shortest time' is the marked one of the 2 goals and 0 requests were written
  - test: asks what to plan for and marks the goal the trip was saved with, Shortest time
- SC7 (P6): not-held (no held self-probe case)
  - GIVEN a trip saved with 'distance' and the dialog open on 'Shortest distance'
  - WHEN 'Start planning' is pressed
  - THEN the only request written is POST /api/projects/p1/plan-runs, the dialog is gone and 'Stop and use best so far' is offered
  - test: posts the plan alone when the goal stays the saved one
- SC8 (P6): not-held (no held self-probe case)
  - GIVEN a trip saved with 'distance' and 'Shortest time' chosen in the dialog
  - WHEN 'Start planning' is pressed
  - THEN the 2 requests written are PATCH {objective: time} then POST /api/projects/p1/plan-runs, in that order, and the dialog is gone
  - test: saves the chosen goal and only then posts the plan
- SC9 (P7): not-held (no held self-probe case)
  - GIVEN a planner that answers the PATCH with 422 'Unknown objective'
  - WHEN 'Shortest time' is chosen and 'Start planning' is pressed
  - THEN the dialog still shows, with 'Unknown objective' in it, and the 1 request written is the PATCH
  - test: keeps the dialog open with the planner words when the goal is not taken
- SC10 (P7): not-held (no held self-probe case)
  - GIVEN a planner that answers the plan with 409 'A plan is already being made.'
  - WHEN 'Start planning' is pressed
  - THEN the dialog is gone and the panel shows 'A plan is already being made.'
  - test: closes the dialog and shows a refused plan in the panel
- SC11 (P8): not-held (no held self-probe case)
  - GIVEN the dialog open with 'Shortest time' chosen on a trip saved with 'distance'
  - WHEN it is left by 'Cancel', by 'Close' or by Escape and opened again
  - THEN each of the 3 ways leaves no dialog, the next opening marks 'Shortest distance' and 0 requests were written
  - test: writes nothing when the dialog is left by Cancel, by the Close button or by Escape
- SC12 (P9): not-held (no held self-probe case)
  - GIVEN the dialog open on a trip saved with 'distance' and 'Shortest time' chosen
  - WHEN 'Start planning' is pressed twice
  - THEN the requests written are 1 PATCH and 1 POST of the plan
  - test: posts one plan when Start planning is pressed twice
- SC13 (P10): not-held (no held self-probe case)
  - GIVEN a trip saved with 'distance' and 'Shortest time' chosen in the dialog
  - WHEN the plan is started
  - THEN the panel reads 'Plan for: Shortest time' while the plan is being made
  - test: tells which goal the plan that is being made was asked for while it is planned
- SC14 (P11): not-held (no held self-probe case)
  - GIVEN a trip saved with the goal 'time'
  - WHEN the dialog opens
  - THEN the radio 'Shortest time' holds the focus, and at 390 px every control is at least 44 px high with no sideways scrolling
  - test: opens with the marked goal focused
- SC15 (P11): not-held (no held self-probe case)
  - GIVEN a trip saved with 'distance' and the dialog open in a real browser at 390 px
  - WHEN ArrowDown and then ArrowUp are pressed and each of the 5 controls is measured
  - THEN the choice moves to 'Shortest time' and back to 'Shortest distance', every control is at least 44 px high and in view, and nothing scrolls sideways
  - test: The dialog that asks what to plan for is answered by keyboard and fits a phone
- SC16 (P12): not-held (no held self-probe case)
  - GIVEN a trip saved with 'distance', the dialog with 'Shortest time' chosen, 'Start planning' pressed and the planner not answering yet
  - WHEN Escape, Cancel and the Close button are pressed and the planner then refuses the goal with 422 'Unknown objective'
  - THEN the dialog is still there and shows 'Unknown objective', exactly 1 write was sent, and Cancel then leaves it
  - test: keeps the dialog until the planner has answered, so a refusal is never lost

## Questions for the owner

- S20: the dialog must keep the goal only when planning starts: may the page's chooseObjective reject its refusal to the dialog instead of showing it on the page?
  - existing behaviour: the switch PATCHes the goal on every press, so today the trip keeps a goal nobody planned with
  - status: ANSWERED
  - answer: the page keeps the goal with the trip only inside the dialog's start, and its refusal is rejected to the dialog, which shows it and stays open; the page no longer shows a goal refusal of its own, because the switch that produced one is gone
- S27: the dialog belongs to the page: may the panel ask the page what to plan for and the page then ask the panel for the plan, so that the panel on its own still plans at once?
  - existing behaviour: PlanPanel owns the button and calculate(), while the page owns the project, the goal and setObjective; 83 KB of PlanPanel tests press the button and expect a plan at once
  - status: ANSWERED
  - answer: the panel asks the page what to plan for (onplanpressed) and the page asks the panel for the plan (plan()), so the one dialog belongs to the page that owns the trip and its goal; a panel rendered without a page keeps planning at once, which leaves every existing panel test green and adds no test-only seam
- S39: an abandoned choice must not survive: is unmounting the dialog (so the next opening reads the trip's goal again) the way, rather than keeping the choice on the page?
  - existing behaviour: Modal closes on Escape and on its Close button by calling onclose, which the existing dialogs use to drop their own state
  - status: ANSWERED
  - answer: the dialog holds the choice and is unmounted when it closes, so an abandoned choice cannot survive; the next opening reads the trip's goal again
- S52: the press now opens a dialog: do every one of those presses go through one shared helper, and the specs that only assert the button stay as they are?
  - existing behaviour: 16 e2e specs press 'Plan the route' and 18 of those presses expect the plan to start at once
  - status: ANSWERED
  - answer: one helper, tests/e2e/planning.ts planTheRoute(page), presses the button and answers the dialog; every spec that starts a plan calls it, and the specs that only assert the button are untouched

## Observed side effects (git, BASE to HEAD)

- M .env.example (+3 -3 lines)
- M REQUIREMENTS.md (+1 -0 lines)
- M deploy/compose.yaml (+5 -3 lines)
- M deploy/scripts/lib.sh (+1 -1 lines)
- M deploy/scripts/tiles-refresh.sh (+1 -1 lines)
- M deploy/scripts/tiles-rollback.sh (+1 -1 lines)
- M deploy/scripts/tiles-seed.sh (+1 -1 lines)
- M deploy/valhalla/valhalla.overrides.json (+3 -0 lines)
- A docs/feature/plan-dialog/nwexpress/REQUEST.md (+78 -0 lines)
- A docs/feature/plan-dialog/nwexpress/summary.md (+860 -0 lines)
- M docs/product/architecture/adr-013-routing-valhalla-self-hosted-mvp.md (+10 -0 lines)
- M docs/product/architecture/brief.md (+1 -1 lines)
- M docs/user-guide.md (+5 -0 lines)
- M src/overland_planner/bootstrap/settings.py (+1 -1 lines)
- M tests/acceptance/overland_route_planner_mvp/slice-06a-valhalla-on-the-pi.feature (+1 -1 lines)
- M tests/acceptance/overland_route_planner_mvp/steps/device_gpx_steps.py (+1 -0 lines)
- M tests/acceptance/overland_route_planner_mvp/steps/routing_steps.py (+16 -8 lines)
- M tests/contract/routing_port/test_engine_recordings.py (+13 -3 lines)
- A tests/contract/routing_port/test_engine_version_acceptance.py (+50 -0 lines)
- M tests/deploy/shims/_shim.py (+1 -1 lines)
- M tests/deploy/test_compose_contract.py (+46 -5 lines)
- M tests/deploy/test_spike_cleanup_script.py (+1 -1 lines)
- M tests/deploy/test_tiles_refresh_script.py (+2 -2 lines)
- M tests/deploy/test_tiles_rollback_script.py (+1 -1 lines)
- M tests/deploy/test_tiles_seed_script.py (+3 -3 lines)
- M tests/e2e/consideration-list.spec.ts (+2 -1 lines)
- M tests/e2e/first-plan.spec.ts (+2 -3 lines)
- M tests/e2e/known-roads.spec.ts (+3 -2 lines)
- M tests/e2e/plan-history.spec.ts (+2 -1 lines)
- A tests/e2e/planning.ts (+20 -0 lines)
- M tests/e2e/road-map.spec.ts (+10 -7 lines)
- M tests/e2e/run-map.spec.ts (+2 -1 lines)
- M tests/e2e/slice-05-screenshots.spec.ts (+2 -1 lines)
- M tests/e2e/slice-12b-screenshots.spec.ts (+2 -1 lines)
- M tests/e2e/slices0708.ts (+2 -1 lines)
- M tests/e2e/stints.spec.ts (+2 -1 lines)
- M tests/e2e/trip-grid.spec.ts (+2 -1 lines)
- M tests/e2e/trip-workflow.spec.ts (+79 -16 lines)
- M tests/e2e/ui-foundation.spec.ts (+4 -3 lines)
- M tests/integration/bootstrap/test_routing_provider_wiring.py (+10 -1 lines)
- M tests/unit/bootstrap/test_settings.py (+1 -1 lines)
- A web/src/lib/PlanDialog.svelte (+102 -0 lines)
- M web/src/lib/PlanPanel.svelte (+20 -2 lines)
- M web/src/lib/WorkspacePage.svelte (+23 -36 lines)
- M web/src/lib/WorkspacePage.test.ts (+241 -24 lines)
- A web/src/lib/objectives.ts (+17 -0 lines)

## Commits (git log, BASE to HEAD)

- bb588e4 fix(engine): the planner runs the checked Valhalla 3.9.3 and both matrix tables reach a day of driving
- 22cb93b feat(plan): Plan the route asks what to plan for in a dialog
- 73b9af3 fix(plan): the dialog waits for the planner before it is left
- ade1a24 docs(plan-dialog): the request of the delivery, as the card gave it
- 2fb00a0 fix(plan): one owner of the goal words, and every browser test starts a plan through the dialog
- 9c02331 test(plan): the dialog that waits for the planner is observed through the page
- c96c8b5 fix(plan): the plan history spec parses again
- c71dae7 docs(plan-dialog): the record of the delivery, its review and its examination
- c873a41 test(plan): the fake routing engine reports the version the planner expects
- 7f2257c chore(plan): the example env names the engine version the planner expects
- 69851de test(plan): the synthetic engine keeps no mode nothing reads
- 25be323 docs(plan): the brief names 3.9.3 as the engine version the planner expects

## Review

- candidate frozen: commit:ade1a2469a7e40412df59bdeae35e111389b6685 (recorded 2026-12-24T11:01:59+00:00)
- candidate frozen: commit:c96c8b5e7fd2a0b3080b565f1937c2930a1ff860 (recorded 2026-12-24T12:15:56+00:00)
- candidate frozen: commit:c873a41cabe0ed35a53059dee1ea49f1b7e52027 (recorded 2026-12-24T13:22:54+00:00)
- candidate frozen: commit:25be323f31ccb7d564b7ff4b0bb6a51005ba68e1 (recorded 2026-12-24T16:55:44+00:00)
- verdict: rejected by independent-reviewer-opus5 for commit:ade1a2469a7e40412df59bdeae35e111389b6685 (recorded 2026-12-24T11:39:10+00:00); it holds for that identity only
- verdict: accepted by independent-reviewer-opus5 for commit:c96c8b5e7fd2a0b3080b565f1937c2930a1ff860 (recorded 2026-12-24T12:21:55+00:00); it holds for that identity only
- verdict: rejected by independent-reviewer-opus5 for commit:c873a41cabe0ed35a53059dee1ea49f1b7e52027 (recorded 2026-12-24T16:42:07+00:00); it holds for that identity only
- verdict: accepted by independent-reviewer-opus5 for commit:25be323f31ccb7d564b7ff4b0bb6a51005ba68e1 (recorded 2026-12-24T17:00:48+00:00); it holds for that identity only

- handoff claims: 17 of 42 checked sentences are not backed by the diff and are left out of the summary
## 12. oracle: Frame the work and write the oracle (revision 3)

- **request**:
  - docs/feature/plan-dialog/nwexpress/REQUEST.md
- **promises**:
  - P5: A press on 'Plan the route' asks what to plan for: a dialog named 'Plan the route' with the two goals, the goal the trip holds already marked, 'Start planning' and 'Cancel'; opening it writes nothing and starts no plan, and the 'Plan for' switch is gone from the Build the trip screen.
  - P6: 'Start planning' posts the plan; a goal other than the saved one is kept with the trip first and the plan is posted only after the planner accepted it; then the dialog goes and the planning phase shows.
  - P7: A refused goal keeps the dialog open with the planner's own words, posts no plan and leaves the trip's goal as it was; a refused plan closes the dialog and shows the message where the panel shows it.
  - P8: 'Cancel', the Close button and the Escape key leave the dialog with nothing written, and the next opening marks the goal the trip holds, not the choice that was left.
  - P9: Two presses of 'Start planning' post one plan.
  - P10: While the plan is being made, the panel names the goal it is being made for.
  - P11: The dialog opens with the marked goal focused, and every control is a touch target of at least 44 px at 390 px width.
  - P12: A refusal of the planner always reaches the reader: while a plan is starting the dialog cannot be left, so the words of a refused goal are read in the dialog, which is still there.
- **sentence_map**:
  - S7 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S9 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S10 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S12 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S13 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S14 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S15 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S21 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S55 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S56 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S58 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S59 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S61 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S62 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S63 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S65 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S66 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S74 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S1 => not-testable: the card number names the request and promises no behaviour
  - S2 => P5
  - S3 => not-testable: it says which release this is, and promises no behaviour
  - S4 => not-testable: an absence of work (no Most corners anywhere), checked by reading the change
  - S5 => not-testable: it names the base commit of the delivery
  - S6 => P5
  - S8 => not-testable: slice 1 of this request (the engine and its pins); its promises, scenarios and tests are recorded in revision 1 of this step, with its own RED on the base commit
  - S11 => not-testable: it introduces the two facts below and promises nothing itself
  - S16 => not-testable: the request gives no list of deliverables
  - S17 => P5,P8
  - S18 => not-testable: it records the owner's approval of the release
  - S19 => not-testable: a limit on the executor (no push, no merge, no Pi), not a behaviour of the product
  - S20 => P6,P8
  - S22 => not-testable: an absence (no new objective, field or migration), checked by reading the change
  - S23 => not-testable: the owner's rules for words and tests, applied while writing
  - S24 => not-testable: it declares the size of the delivery
  - S25 => not-testable: how the browser tests are run on this Mac, not a behaviour of the product
  - S26 => not-testable: the number of an acceptance item
  - S27 => P5
  - S28 => P5
  - S29 => P5
  - S30 => not-testable: the number of an acceptance item
  - S31 => P6
  - S32 => P6
  - S33 => P6
  - S34 => not-testable: the number of an acceptance item
  - S35 => P7
  - S36 => P7
  - S37 => P7,P12
  - S38 => not-testable: the number of an acceptance item
  - S39 => P8
  - S40 => P8
  - S41 => not-testable: the number of an acceptance item
  - S42 => P9
  - S43 => P9
  - S44 => not-testable: the number of an acceptance item
  - S45 => not-testable: behaviour this slice keeps; the existing cases of the disabled button and its line stay green and are not rewritten
  - S46 => P10
  - S47 => P10
  - S48 => not-testable: the number of an acceptance item
  - S49 => P11
  - S50 => P11
  - S51 => not-testable: the number of an acceptance item
  - S52 => P5
  - S53 => not-testable: it names the runs that check the specs; the runs are recorded with the craft of this slice
  - S54 => not-testable: the number of an acceptance item
  - S57 => not-testable: the number of an acceptance item
  - S60 => not-testable: the number of an acceptance item
  - S64 => not-testable: the number of an acceptance item
  - S67 => not-testable: the number of an acceptance item
  - S68 => not-testable: the words of REQUIREMENTS FR-5.1 and of the ADR amendment, checked by reading (no prose is pinned by a test)
  - S69 => not-testable: the words of the user guide, checked by reading
  - S70 => not-testable: it names reading as the check of the two documents
  - S71 => not-testable: the number of an acceptance item
  - S72 => not-testable: the hooks own these checks; they run on the candidate and are recorded with the commits
  - S73 => not-testable: the number of a slice
  - S75 => not-testable: the number of a slice
  - S76 => P5,P6,P7,P8,P9,P10,P11
  - S77 => not-testable: it says what the RED evidence is, and this record is that evidence
  - S78 => not-testable: it says where the evidence is kept
  - S79 => not-testable: it says which commits the closing record names
- **scenarios**:
  - SC5 | P5 | GIVEN a trip saved with the goal 'distance' and 0 requests written | WHEN 'Plan the route' is pressed | THEN a dialog named 'Plan the route' shows 2 goals with 'Shortest distance' marked, 'Start planning' and 'Cancel', no 'Plan for' switch is on the screen and 0 requests were written
  - SC6 | P5 | GIVEN a trip saved with the goal 'time' | WHEN 'Plan the route' is pressed | THEN 'Shortest time' is the marked one of the 2 goals and 0 requests were written
  - SC7 | P6 | GIVEN a trip saved with 'distance' and the dialog open on 'Shortest distance' | WHEN 'Start planning' is pressed | THEN the only request written is POST /api/projects/p1/plan-runs, the dialog is gone and 'Stop and use best so far' is offered
  - SC8 | P6 | GIVEN a trip saved with 'distance' and 'Shortest time' chosen in the dialog | WHEN 'Start planning' is pressed | THEN the 2 requests written are PATCH {objective: time} then POST /api/projects/p1/plan-runs, in that order, and the dialog is gone
  - SC9 | P7 | GIVEN a planner that answers the PATCH with 422 'Unknown objective' | WHEN 'Shortest time' is chosen and 'Start planning' is pressed | THEN the dialog still shows, with 'Unknown objective' in it, and the 1 request written is the PATCH
  - SC10 | P7 | GIVEN a planner that answers the plan with 409 'A plan is already being made.' | WHEN 'Start planning' is pressed | THEN the dialog is gone and the panel shows 'A plan is already being made.'
  - SC11 | P8 | GIVEN the dialog open with 'Shortest time' chosen on a trip saved with 'distance' | WHEN it is left by 'Cancel', by 'Close' or by Escape and opened again | THEN each of the 3 ways leaves no dialog, the next opening marks 'Shortest distance' and 0 requests were written
  - SC12 | P9 | GIVEN the dialog open on a trip saved with 'distance' and 'Shortest time' chosen | WHEN 'Start planning' is pressed twice | THEN the requests written are 1 PATCH and 1 POST of the plan
  - SC13 | P10 | GIVEN a trip saved with 'distance' and 'Shortest time' chosen in the dialog | WHEN the plan is started | THEN the panel reads 'Plan for: Shortest time' while the plan is being made
  - SC14 | P11 | GIVEN a trip saved with the goal 'time' | WHEN the dialog opens | THEN the radio 'Shortest time' holds the focus, and at 390 px every control is at least 44 px high with no sideways scrolling
  - SC15 | P11 | GIVEN a trip saved with 'distance' and the dialog open in a real browser at 390 px | WHEN ArrowDown and then ArrowUp are pressed and each of the 5 controls is measured | THEN the choice moves to 'Shortest time' and back to 'Shortest distance', every control is at least 44 px high and in view, and nothing scrolls sideways
  - SC16 | P12 | GIVEN a trip saved with 'distance', the dialog with 'Shortest time' chosen, 'Start planning' pressed and the planner not answering yet | WHEN Escape, Cancel and the Close button are pressed and the planner then refuses the goal with 422 'Unknown objective' | THEN the dialog is still there and shows 'Unknown objective', exactly 1 write was sent, and Cancel then leaves it
- **conflicts**:
  - S1 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S3 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S5 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S11 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S16 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S18 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S24 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S26 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S30 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S34 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S38 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S41 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S44 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S48 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S51 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S54 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S57 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S60 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S64 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S67 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S70 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S71 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S73 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S75 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S77 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S78 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S79 | NONE | read as a sentence of the request itself (a number, a heading or a statement about the delivery); no behaviour of the system is named, so nothing can contradict it
  - S7 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S8 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S9 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S10 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S12 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S13 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S14 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S15 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S21 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S55 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S56 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S58 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S59 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S61 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S62 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S63 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S65 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S66 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S74 | NONE | slice 1 of this request; the conflicts of these sentences were read against compose, lib.sh, settings.py, the overrides file and the live check in revision 1 of this step
  - S2 | NONE | read WorkspacePage.svelte and PlanPanel.svelte: the goal is a switch above the button today and the press starts the plan at once, which is what the sentence asks to change
  - S4 | NONE | searched the web sources for corner and curvy: no goal, label or request field of Most corners exists, and this slice adds none
  - S6 | NONE | read the three places the sentence names: the switch group at WorkspacePage.svelte, setObjective in api.ts and calculate() in PlanPanel.svelte; all three are as described
  - S17 | NONE | the switch is the only other place the goal is chosen; removing it leaves the dialog as the one place, with no second owner of the choice
  - S20 | CONFLICT | the switch PATCHes the goal on every press, so today the trip keeps a goal nobody planned with | the dialog must keep the goal only when planning starts: may the page's chooseObjective reject its refusal to the dialog instead of showing it on the page?
  - S19 | NONE | the lane holds the change only; no push, merge or Pi access is part of it
  - S22 | NONE | the objective stays distance or time in api.ts, in the planner's schema and in the database; the dialog sends the same PATCH the switch sent
  - S23 | NONE | the words of the dialog are the owner's words of the request, and no prose is pinned by a test
  - S25 | NONE | web/playwright.config.ts runs chromium with the other browsers in CI, so a local chromium-only run needs no change
  - S27 | CONFLICT | PlanPanel owns the button and calculate(), while the page owns the project, the goal and setObjective; 83 KB of PlanPanel tests press the button and expect a plan at once | the dialog belongs to the page: may the panel ask the page what to plan for and the page then ask the panel for the plan, so that the panel on its own still plans at once?
  - S28 | NONE | the dialog of this page shell (Modal) writes nothing when it opens; only its buttons call the planner
  - S29 | NONE | WorkspacePage.test.ts already renders the page against a fetch stub for both saved goals, so both can be observed there
  - S31 | NONE | setObjective PATCHes the project and startPlan posts the plan run; the order of the two is the page's to decide and nothing fixes it today
  - S32 | NONE | the planning phase is the panel's, chosen from the runs and the job; it shows once the plan is accepted, unchanged by this slice
  - S33 | NONE | the fetch stub of WorkspacePage.test.ts records every call in order, so the ordered list is already observable
  - S35 | NONE | setObjective rejects with the planner's message (PlannerError) and the page shows it with failureText; nothing swallows it
  - S36 | NONE | the panel shows the refusal of a plan in its own alert today, and this slice leaves that where it is
  - S37 | NONE | both refusals are observable through the page's fetch stub with no new seam
  - S39 | CONFLICT | Modal closes on Escape and on its Close button by calling onclose, which the existing dialogs use to drop their own state | an abandoned choice must not survive: is unmounting the dialog (so the next opening reads the trip's goal again) the way, rather than keeping the choice on the page?
  - S40 | NONE | the three ways out are one law, and the test can take the three in one case; nothing in the page makes them differ
  - S42 | NONE | nothing in the page guards a second press today, because the switch and the button each wrote at once
  - S43 | NONE | the fetch stub counts the requests, so one plan for two presses is observable
  - S45 | NONE | read PlanPanel: notReady and the cleared-stints line are derived from the trip and the runs, not from the goal, so they do not move with this slice
  - S46 | NONE | the planned phase shows 'Plan for: ...' from the page's objective, which is the project's value once the PATCH is accepted
  - S47 | NONE | the existing cases of the disabled button and its reason line are untouched by this slice, so keeping them green is enough
  - S49 | NONE | Modal focuses [data-autofocus] or the first control and keeps Tab inside; the radio group and the 44 px targets are this slice's to add
  - S50 | NONE | tests/e2e/trip-workflow.spec.ts already shoots and checks the workspace at 390 px, so the dialog fits there
  - S52 | CONFLICT | 16 e2e specs press 'Plan the route' and 18 of those presses expect the plan to start at once | the press now opens a dialog: do every one of those presses go through one shared helper, and the specs that only assert the button stay as they are?
  - S53 | NONE | first-plan.spec.ts and trip-workflow.spec.ts run on chromium on this Mac; the other browsers are CI's, as the config says
  - S68 | NONE | FR-5.1 says the objective is selectable per project and says nothing about where it is chosen; the ADR amendment of slice 1 is already recorded
  - S69 | NONE | docs/user-guide.md describes the workspace and its dialogs but says nothing yet about what a plan is made for
  - S72 | NONE | the hooks run svelte-check, eslint, prettier and vitest on the candidate; nothing in the slice changes what they run
  - S76 | NONE | this slice is the dialog; it is the one whose promises are recorded here
- **decisions**:
  - S20: the page keeps the goal with the trip only inside the dialog's start, and its refusal is rejected to the dialog, which shows it and stays open; the page no longer shows a goal refusal of its own, because the switch that produced one is gone
  - S27: the panel asks the page what to plan for (onplanpressed) and the page asks the panel for the plan (plan()), so the one dialog belongs to the page that owns the trip and its goal; a panel rendered without a page keeps planning at once, which leaves every existing panel test green and adds no test-only seam
  - S39: the dialog holds the choice and is unmounted when it closes, so an abandoned choice cannot survive; the next opening reads the trip's goal again
  - S52: one helper, tests/e2e/planning.ts planTheRoute(page), presses the button and answers the dialog; every spec that starts a plan calls it, and the specs that only assert the button are untouched
  - DEC4: the two 'Plan the route' buttons (Build the trip and an out-of-date route) go through the same press, so neither starts a plan without asking; 'Search again' in the Check dialog keeps starting at once, because it re-asks the same question of the same plan and a dialog over a dialog would hide it
  - DEC5: the goals are native radios in a radio group, so the arrow keys are the browser's own; the vitest case observes the focus on opening and the Playwright case of trip-workflow.spec.ts observes the arrow keys and the 44 px targets at 390 px, which no jsdom run can observe
  - DEC6: typesafe: refused: the run's JEV CONSENT is unauthorized and .nwave/config.json of this project sets jev unauthorized, so no question was sent and every judgment here is local
- **mapping**:
  - P5 => asks what to plan for and marks the goal the trip was saved with, Shortest distance
  - P6 => saves the chosen goal and only then posts the plan
  - P7 => keeps the dialog open with the planner words when the goal is not taken
  - P8 => writes nothing when the dialog is left by Cancel, by the Close button or by Escape
  - P9 => posts one plan when Start planning is pressed twice
  - P10 => tells which goal the plan that is being made was asked for while it is planned
  - P11 => opens with the marked goal focused
  - P12 => keeps the dialog until the planner has answered, so a refusal is never lost
- **covers_scenarios**:
  - SC5 => asks what to plan for and marks the goal the trip was saved with, Shortest distance
  - SC6 => asks what to plan for and marks the goal the trip was saved with, Shortest time
  - SC7 => posts the plan alone when the goal stays the saved one
  - SC8 => saves the chosen goal and only then posts the plan
  - SC9 => keeps the dialog open with the planner words when the goal is not taken
  - SC10 => closes the dialog and shows a refused plan in the panel
  - SC11 => writes nothing when the dialog is left by Cancel, by the Close button or by Escape
  - SC12 => posts one plan when Start planning is pressed twice
  - SC13 => tells which goal the plan that is being made was asked for while it is planned
  - SC14 => opens with the marked goal focused
  - SC15 => The dialog that asks what to plan for is answered by keyboard and fits a phone
  - SC16 => keeps the dialog until the planner has answered, so a refusal is never lost
- **interfaces**:
  - I4: the trip's workspace in the browser, its 'Plan the route' button and the dialog that asks what to plan for
  - I5: the planner's HTTP API as the page uses it: PATCH /api/projects/{id} for the goal and POST /api/projects/{id}/plan-runs for the plan
- **matrix**:
  - I4.empty => a trip with no stops => unchanged: the button stays disabled with its reason line, so the dialog never opens
  - I4.unknown => a project the planner does not know => unchanged: the page shows the planner's refusal and offers no panel, so there is no button to press
  - I4.malformed => a project answer without an objective => the dialog marks Shortest distance, the default the page already reads for a trip saved before the goal
  - I4.dependency-gone => the planner is unreachable when Start planning is pressed => the dialog shows the connection message and stays open; no plan is posted
  - I4.repeated => Start planning pressed twice => one plan is posted; the button is disabled while its request is under way
  - I4.concurrent => the dialog open while a plan of another tab is already being made => the plan is refused and the panel shows the planner's own message, as it does today
  - I4.crash => the browser tab is closed while the dialog is open => n/a: nothing is written before Start planning, so the trip keeps the goal it had
  - I5.empty => no goal change (the saved goal stays) => only the plan is posted; no PATCH is written
  - I5.unknown => the planner refuses the goal as unknown (422) => the dialog shows 'Unknown objective' and the trip keeps its goal
  - I5.malformed => an answer that is not the project => the page shows the planner's failure text and the dialog stays open
  - I5.dependency-gone => the planner answers 503 to the PATCH => the dialog stays open with the message and no plan is posted
  - I5.repeated => the same goal PATCHed twice => n/a: the page sends the PATCH only when the chosen goal is another one
  - I5.concurrent => a plan already being made when the plan is posted => the planner refuses with 409 and the panel shows it
  - I5.crash => the page is left between the PATCH and the plan => the trip keeps the goal the planner accepted and no plan was asked for; the next press asks again
- **laws**:
  - LAW0 | none: the goal is a closed set of two values and the ways out of the dialog are three, so the cases are exhaustive examples; a generated property would add no case (nw-property-based-testing section 2.2)
- **messages**:
  - MSG0 | none: this slice writes no message of its own; what the dialog shows when a goal or a plan is refused is the planner's own message, verbatim, and the page already shows it that way
- **tests**:
  - web/src/lib/WorkspacePage.test.ts
  - tests/e2e/trip-workflow.spec.ts
  - tests/e2e/planning.ts
- **red**: `~/.local/share/uv/tools/nwave-ai/bin/nwave-ai tests run --timeout 1800 -- bash -c 'rm -rf /private/tmp/claude-502/s/056999812381/scratchpad/red3 && mkdir -p /private/tmp/claude-502/s/056999812381/scratchpad/red3 && cp -R web/. /private/tmp/claude-502/s/056999812381/scratchpad/red3/ && cp -R ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/node_modules /private/tmp/claude-502/s/056999812381/scratchpad/red3/node_modules && cp -R ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/node_modules web/node_modules && mkdir -p .scratch ; (cd /private/tmp/claude-502/s/056999812381/scratchpad/red3 && npx --no-install vitest run src/lib/WorkspacePage.test.ts --reporter=junit --outputFile=red-web.xml) ; (cd web && npx --no-install vite build && rm -rf ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/dist && cp -R dist ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/dist) ; (cd ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web && NODE_PATH=~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/node_modules PLANNER_URL=http://127.0.0.1:8099 PLAYWRIGHT_JUNIT_OUTPUT_NAME=/private/tmp/claude-502/s/056999812381/scratchpad/red3/red-e2e.xml npx --no-install playwright test --project=chromium --workers=1 --reporter=junit -g '"'"'answered by keyboard and fits a phone'"'"' trip-workflow) ; python3 /private/tmp/claude-502/s/056999812381/scratchpad/merge-red.py /private/tmp/claude-502/s/056999812381/scratchpad/red3/red-web.xml /private/tmp/claude-502/s/056999812381/scratchpad/red3/red-e2e.xml .scratch/red-dialog.xml ; ! grep -q '"'"'<failure'"'"' .scratch/red-dialog.xml'` exited 1 in 27.702s
  - failing on the pre-feature tree (12): Workspace page: the dialog that asks what to plan for > asks what to plan for and marks the goal the trip was saved with, Shortest distance, Workspace page: the dialog that asks what to plan for > saves the chosen goal and only then posts the plan, Workspace page: the dialog that asks what to plan for > keeps the dialog open with the planner words when the goal is not taken, Workspace page: the dialog that asks what to plan for > writes nothing when the dialog is left by Cancel, by the Close button or by Escape, Workspace page: the dialog that asks what to plan for > posts one plan when Start planning is pressed twice, Workspace page: the dialog that asks what to plan for > tells which goal the plan that is being made was asked for while it is planned, Workspace page: the dialog that asks what to plan for > opens with the marked goal focused, Workspace page: the dialog that asks what to plan for > keeps the dialog until the planner has answered, so a refusal is never lost, Workspace page: the dialog that asks what to plan for > asks what to plan for and marks the goal the trip was saved with, Shortest time, Workspace page: the dialog that asks what to plan for > posts the plan alone when the goal stays the saved one, Workspace page: the dialog that asks what to plan for > closes the dialog and shows a refused plan in the panel, The dialog that asks what to plan for is answered by keyboard and fits a phone
  - tests (read from the run): 0 errors, 13 failures, 41 passed, 0 skipped, 54 tests in 15.24s
  - slowest: 6.42s call The dialog that asks what to plan for is answered by keyboard and fits a phone
  - slowest: 1.03s call Workspace page: the dialog that asks what to plan for > posts the plan alone when the goal stays the saved one
  - slowest: 1.03s call Workspace page: the dialog that asks what to plan for > keeps the dialog until the planner has answered, so a refusal is never lost
  - slowest: 1.03s call Workspace page: the dialog that asks what to plan for > asks what to plan for and marks the goal the trip was saved with, Shortest distance
  - slowest: 1.03s call Workspace page: the places of a trip the planner added a town to > takes the town the planner added out of the list when the owner plans the route again
  - slowest: 1.02s call Workspace page: the dialog that asks what to plan for > asks what to plan for and marks the goal the trip was saved with, Shortest time
  - slowest: 1.02s call Workspace page: the dialog that asks what to plan for > closes the dialog and shows a refused plan in the panel
  - slowest: 1.01s call Workspace page: the dialog that asks what to plan for > opens with the marked goal focused
  - slowest: 0.18s call Workspace page: a stop selected on the itinerary or on the map (D286) > hands the map the stop of the step pressed, and the step the stop picked on the map
  - slowest: 0.16s call Workspace page > removes an item on confirm: one DELETE, then the list and the map are read again
  ```text

  [1/1] [chromium] › ../tests/e2e/trip-workflow.spec.ts:346:1 › The dialog that asks what to plan for is answered by keyboard and fits a phone
    1) [chromium] › ../tests/e2e/trip-workflow.spec.ts:346:1 › The dialog that asks what to plan for is answered by keyboard and fits a phone

      Error: expect(locator).toBeFocused() failed

      Locator: getByRole('dialog', { name: 'Plan the route' }).getByRole('radio', { name: 'Shortest distance' })
      Expected: focused
      Timeout: 5000ms
      Error: element(s) not found

      Call log:
        - Expect "toBeFocused" getByRole('dialog', { name: 'Plan the route' }).getByRole('radio', { name: 'Shortest distance' }) with timeout 5000ms
        - waiting for getByRole('dialog', { name: 'Plan the route' }).getByRole('radio', { name: 'Shortest distance' })


        358 |   const distance = dialog.getByRole("radio", { name: "Shortest distance" });
        359 |   const time = dialog.getByRole("radio", { name: "Shortest time" });
      > 360 |   await expect(distance).toBeFocused();
            |                          ^
        361 |   await page.keyboard.press("ArrowDown");
        362 |   await expect(time).toBeChecked();
        363 |   await expect(time).toBeFocused();
          at ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/tests/e2e/trip-workflow.spec.ts:360:26

      Error Context: ../.data/e2e/test-results/trip-workflow-The-dialog-t-5e8a7-y-keyboard-and-fits-a-phone-chromium/error-context.md

      attachment #2: trace (application/zip) ─────────────────────────────────────────────────────────
      ../.data/e2e/test-results/trip-workflow-The-dialog-t-5e8a7-y-keyboard-and-fits-a-phone-chromium/trace.zip
      Usage:

          npx playwright show-trace ../.data/e2e/test-results/trip-workflow-The-dialog-t-5e8a7-y-keyboard-and-fits-a-phone-chromium/trace.zip

      ────────────────────────────────────────────────────────────────────────────────────────────────


    1 failed
      [chromium] › ../tests/e2e/trip-workflow.spec.ts:346:1 › The dialog that asks what to plan for is answered by keyboard and fits a phone
  merged 2 reports into .scratch/red-dialog.xml
  [nwave tests] receipt: {"candidate": {}, "class": "long", "command": ["bash", "-c", "rm -rf /private/tmp/claude-502/s/056999812381/scratchpad/red3 && mkdir -p /private/tmp/claude-502/s/056999812381/scratchpad/red3 && cp -R web/. /private/tmp/claude-502/s/056999812381/scratchpad/red3/ && cp -R ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/node_modules /private/tmp/claude-502/s/056999812381/scratchpad/red3/node_modules && cp -R ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/node_modules web/node_modules && mkdir -p .scratch ; (cd /private/tmp/claude-502/s/056999812381/scratchpad/red3 && npx --no-install vitest run src/lib/WorkspacePage.test.ts --reporter=junit --outputFile=red-web.xml) ; (cd web && npx --no-install vite build && rm -rf ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/dist && cp -R dist ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/dist) ; (cd ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web && NODE_PATH=~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/node_modules PLANNER_URL=http://127.0.0.1:8099 PLAYWRIGHT_JUNIT_OUTPUT_NAME=/private/tmp/claude-502/s/056999812381/scratchpad/red3/red-e2e.xml npx --no-install playwright test --project=chromium --workers=1 --reporter=junit -g 'answered by keyboard and fits a phone' trip-workflow) ; python3 /private/tmp/claude-502/s/056999812381/scratchpad/merge-red.py /private/tmp/claude-502/s/056999812381/scratchpad/red3/red-web.xml /private/tmp/claude-502/s/056999812381/scratchpad/red3/red-e2e.xml .scratch/red-dialog.xml ; ! grep -q '<failure' .scratch/red-dialog.xml"], "concurrency": null, "duration_seconds": 27.5, "events": null, "exit": 1, "nested": true, "outcome": "completed", "peak_memory_kb": 341840, "peak_memory_note": null, "refusal": null, "root": "~/Developer/TravellingOffroaderProblem/.git/worktrees/plan-dialog/nwdes/nwexpress/plan-dialog/red-tree", "schema": 1, "ticket": 311, "time_limit_seconds": 1800.0, "wait_seconds": 0.0}
  ```
- **results**:
  - .scratch/red-dialog.xml

## 13. design: Find the owners and design the change (revision 4)

- **owners**:
  - slice 2: what a plan is made for, in the owner's words => web/src/lib/objectives.ts (WORDS, OBJECTIVES, objectiveWords), read by the dialog and by the line of a trip being planned
  - slice 2: the dialog that asks what to plan for => web/src/lib/PlanDialog.svelte, which owns the choice while it is open, the 'a plan is starting' state and the planner's refusal shown in it; it writes nothing itself
  - slice 2: the trip, its saved goal and the start of a plan => web/src/lib/WorkspacePage.svelte (planAsked, startPlanning), the only caller of setObjective; it keeps the goal with the trip and then asks the panel for the plan
  - slice 2: the 'Plan the route' button and the plan itself => web/src/lib/PlanPanel.svelte, which asks the page what to plan for (onplanpressed) and exposes plan() for the page to call; without that prop it plans at once, as before
  - slice 2: how a browser test starts a plan => tests/e2e/planning.ts (planTheRoute), the one helper every spec that starts a plan calls
  - slice 1: the version the engine must answer on the Pi => deploy/scripts/lib.sh (VALHALLA_VERSION_WANTED), read by tiles-seed.sh, tiles-refresh.sh and tiles-rollback.sh
  - slice 1: the engine image each service runs => deploy/compose.yaml (the valhalla and valhalla-build images)
  - slice 1: the version the planner expects of the engine it talks to => src/overland_planner/bootstrap/settings.py (valhalla_expected_version), with compose naming the value it runs
  - slice 1: the engine configuration a map update applies => deploy/valhalla/valhalla.overrides.json
  - slice 1: which engine versions the recorded answers were checked against => tests/contract/routing_port/test_engine_recordings.py (require_recorded_engine)
  - slice 1: the deployment contract that the pinned values agree => tests/deploy/test_compose_contract.py; the engine's /status in the script tests => tests/deploy/shims/_shim.py
- **reuse_decision**: Reused: the Modal of the app (web/src/lib/Modal.svelte) gives the dialog its title, its ✕, Escape and the kept focus; the page's existing refusal line and failureText show the planner's words; setObjective and the plan-run API are the calls the page already made; the panel's plan() is its existing planning path, now called by the page. Created, each because no owner existed: web/src/lib/PlanDialog.svelte (the question itself), web/src/lib/objectives.ts (the words of the goals, which were written twice) and tests/e2e/planning.ts (how a browser test starts a plan, which was pressed by hand in thirteen specs). The 'Plan for' switch is deleted, not kept beside the dialog
- **paradigm**: oo
- **boundaries**:
  - slice 2, the driving port => the trip's workspace in the browser: the 'Plan the route' button, the dialog named 'Plan the route' with its two goals, 'Start planning' and 'Cancel', and the ways out (Cancel, the ✕, Escape). Every test reaches the slice through that screen, in jsdom (web/src/lib/WorkspacePage.test.ts, web/src/lib/PlanDialog.test.ts) or in a real browser (tests/e2e/trip-workflow.spec.ts)
  - slice 2, the driven port => the planner's HTTP API as the page already uses it: PATCH /api/projects/{id} for the goal and POST /api/projects/{id}/plan-runs for the plan. No field, no endpoint and no migration is added; the fetch stub of the page tests captures both calls
  - slice 2, the observation => what the reader sees and what was written: the dialog and its marked goal, the planning phase of the panel, the planner's message where it is shown, and the exact list of writes the page sent
  - slice 2, page and panel => the panel keeps no goal and makes no choice; it asks the page (onplanpressed) and the page calls back into plan(). The dialog is unmounted when it closes, so no choice survives it
  - slice 1, the deployment boundary (compose and .env) => deploy/compose.yaml owns it; the planner reads its environment through Settings and nothing else changes
  - slice 1, the Pi's shell scripts to the engine's /status => deploy/scripts/lib.sh owns the wanted version; the script tests observe it through the shims
  - slice 1, the recorded answers to the live engine => tests/contract/routing_port owns the comparison; the fixtures and their manifest stay byte for byte as they are
- **domain_types**:
  - none is added: the goal is the existing Objective of web/src/lib/api.ts, a closed union of two values, and web/src/lib/objectives.ts gives it its words as Record<Objective, string>, so a goal with no words cannot be built. The planner's objective, its legs and its runs are untouched, and slice 1 changes pinned values only
- **invariants**:
  - INV1 | Every place that pins the routing engine names the one version the delivery runs, and the two images carry its digest | witness=tests/deploy/test_compose_contract.py:ENGINE_VERSION | bypass=a .env that sets VALHALLA_IMAGE or VALHALLA_EXPECTED_VERSION by hand, which the owner may do on purpose
  - INV2 | The live check goes on only for an engine version somebody checked against the recorded answers, and the recordings keep the provenance of the engine they were captured from | witness=tests/contract/routing_port/test_engine_recordings.py:CHECKED_VERSIONS | bypass=none
  - INV3 | The trip's goal is written only when a plan is started from the dialog, never by opening it, choosing in it or leaving it | witness=web/src/lib/WorkspacePage.svelte:startPlanning | bypass=none: setObjective has one caller, that function
  - INV4 | A plan is posted only after the planner has taken the goal it is made for, and one press of Start planning posts at most one plan | witness=web/src/lib/PlanDialog.svelte:start | bypass=none
  - INV5 | A refusal of the planner always reaches the reader: while a plan is starting the dialog cannot be left, and the message is shown in the dialog when the goal is refused and in the panel when the plan is | witness=web/src/lib/PlanDialog.svelte:leave | bypass=none
  - INV6 | The two goals and their words are defined in one place, and a goal without words is a type error | witness=web/src/lib/objectives.ts:WORDS | bypass=none
  - INV7 | Every browser test that starts a plan starts it through tests/e2e/planning.ts | witness=tests/e2e/planning.ts:planTheRoute | bypass=a spec that clicks the button only to assert it is there, which starts no plan
- **prefactoring**: no
- **prefactoring_reason**: Slice 2 needs no preparation of existing code: the page already owned the trip, its goal and the call to setObjective, and the panel already owned the button, so the change moves the question into a dialog of its own and leaves both owners where they are. The one duplication the change itself would have created, the goal words in the dialog beside the page's copy, is removed by giving them their own owner (web/src/lib/objectives.ts) in the same change, with no behaviour of its own to preserve. Slice 1 changes a value inside each existing owner

## 21. craft: Craft the change (revision 8)

- **green**: `~/.local/share/uv/tools/nwave-ai/bin/nwave-ai tests run --timeout 1800 -- bash -c 'cd web && npm run --silent check && npx --no-install eslint src --max-warnings=0 && npx --no-install prettier --check src && npx --no-install vitest run src/lib/WorkspacePage.test.ts --reporter=junit --outputFile=../.scratch/green-web.xml && npx --no-install vite build && NODE_PATH=~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/node_modules PLANNER_URL=http://127.0.0.1:8099 PLAYWRIGHT_JUNIT_OUTPUT_NAME=/private/tmp/claude-502/s/056999812381/scratchpad/green-e2e.xml npx --no-install playwright test --project=chromium --workers=2 --reporter=junit first-plan trip-workflow && cd .. && .venv/bin/python -m pytest tests/deploy/test_compose_contract.py tests/ci/test_ci_workflow.py tests/contract/routing_port tests/unit/bootstrap/test_settings.py tests/integration/bootstrap/test_routing_provider_wiring.py tests/acceptance/overland_route_planner_mvp/test_slice_06a.py tests/acceptance/overland_route_planner_mvp/test_slice_09.py tests/acceptance/overland_route_planner_mvp/test_slice_11.py tests/acceptance/overland_route_planner_mvp/test_slice_12.py -q && python3 /private/tmp/claude-502/s/056999812381/scratchpad/merge-red.py .scratch/green-web.xml /private/tmp/claude-502/s/056999812381/scratchpad/green-e2e.xml .scratch/green-dialog.xml'` exited 0 in 185.753s
  - tests (read from the run): 0 errors, 0 failures, 93 passed, 3 skipped, 96 tests in 51.92s
  - slowest: 2.51s call Stopping shows the best route found so far
  - slowest: 2.17s call While planning, the trip is read-only and nothing is exported
  - slowest: 2.03s call A refusal keeps Marco on Build the trip with the planner's own words
  - slowest: 1.77s call Couldn't plan without an earlier route keeps Marco on Build the trip
  - slowest: 1.71s call A retrace is its own step, linked to its own line
  - slowest: 1.61s call The route still shows when the base map does not load
  - slowest: 1.51s call An out-of-date route asks to be planned again and can still be exported
  - slowest: 1.50s call Selecting a step moves the map to it
  - slowest: 1.50s call A project without a route opens on Build the trip
  - slowest: 1.39s call Selecting a stop on the map highlights its step
  ```text
  [27/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1300:1 › A reused plan shows none of the engine's details (D442)
  [28/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1346:1 › Couldn't plan keeps the previous route and its export
  [29/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1427:1 › Couldn't plan without an earlier route keeps Marco on Build the trip
  [30/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1471:1 › An out-of-date route asks to be planned again and can still be exported
  [31/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1505:1 › Planning an unchanged trip with a retrace reuses the route and keeps each stop once
  [32/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1583:1 › The planner's notices stay in view
  [33/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1811:1 › The map opens on a calm base map with its credit
  [34/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1828:1 › Terrain switches to the topographic map and back
  [35/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1875:1 › The pressed Terrain button keeps its text readable, hovered or not
  [36/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1908:1 › In dark mode the map's credit stays readable on its light background
  [37/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1925:1 › The light map's credit names OpenFreeMap once
  [38/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1998:3 › The route stands out on both base maps: light base
  [39/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:1998:3 › The route stands out on both base maps: topographic
  [40/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:2044:1 › Road, trail and retrace stay apart on both base maps
  [41/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:2066:1 › An estimate says so on the map on both base maps
  [42/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:2079:1 › On a phone the map controls fit and can be tapped
  [43/43] [chromium] › ../tests/e2e/trip-workflow.spec.ts:2121:1 › The route still shows when the base map does not load
    3 skipped
    40 passed (51.0s)
  ....................sss................................................. [ 26%]
  ...............................s................ssssssss................ [ 52%]
  .......................s................................................ [ 79%]
  .......sss...........................................s...                [100%]
  =============================== warnings summary ===============================
  .venv/lib/python3.12/site-packages/fastapi/testclient.py:1
    ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
      from starlette.testclient import TestClient as TestClient  # noqa

  -- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
  =========================== short test summary info ============================
  SKIPPED [1] tests/deploy/test_compose_contract.py:454: Docker is not available on this host
  SKIPPED [1] tests/deploy/test_compose_contract.py:472: Docker is not available on this host
  SKIPPED [1] tests/deploy/test_compose_contract.py:489: Docker is not available on this host
  SKIPPED [1] tests/contract/routing_port/test_engine_recordings.py: requires_external: run with --run-external on the right host
  SKIPPED [8] tests/contract/routing_port/test_engine_recordings.py:292: requires_external: run with --run-external on the right host
  SKIPPED [4] .venv/lib/python3.12/site-packages/pytest_bdd/scenario.py:303: requires_external: run with --run-external on the right host
  SKIPPED [1] .venv/lib/python3.12/site-packages/pytest_bdd/scenario.py:303: manual check: evidence is logged by hand (docs/demo/)
  256 passed, 17 skipped, 1 warning in 116.02s (0:01:56)
  merged 2 reports into .scratch/green-dialog.xml
  [nwave tests] receipt: {"candidate": {}, "class": "long", "command": ["bash", "-c", "cd web && npm run --silent check && npx --no-install eslint src --max-warnings=0 && npx --no-install prettier --check src && npx --no-install vitest run src/lib/WorkspacePage.test.ts --reporter=junit --outputFile=../.scratch/green-web.xml && npx --no-install vite build && NODE_PATH=~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/web/node_modules PLANNER_URL=http://127.0.0.1:8099 PLAYWRIGHT_JUNIT_OUTPUT_NAME=/private/tmp/claude-502/s/056999812381/scratchpad/green-e2e.xml npx --no-install playwright test --project=chromium --workers=2 --reporter=junit first-plan trip-workflow && cd .. && .venv/bin/python -m pytest tests/deploy/test_compose_contract.py tests/ci/test_ci_workflow.py tests/contract/routing_port tests/unit/bootstrap/test_settings.py tests/integration/bootstrap/test_routing_provider_wiring.py tests/acceptance/overland_route_planner_mvp/test_slice_06a.py tests/acceptance/overland_route_planner_mvp/test_slice_09.py tests/acceptance/overland_route_planner_mvp/test_slice_11.py tests/acceptance/overland_route_planner_mvp/test_slice_12.py -q && python3 /private/tmp/claude-502/s/056999812381/scratchpad/merge-red.py .scratch/green-web.xml /private/tmp/claude-502/s/056999812381/scratchpad/green-e2e.xml .scratch/green-dialog.xml"], "concurrency": null, "duration_seconds": 185.423, "events": null, "exit": 0, "nested": true, "outcome": "completed", "peak_memory_kb": 563696, "peak_memory_note": null, "refusal": null, "root": "~/Developer/TravellingOffroaderProblem/lanes/plan-dialog", "schema": 1, "ticket": 425, "time_limit_seconds": 1800.0, "wait_seconds": 0.0}
  ```
- **results**:
  - .scratch/green-dialog.xml
- **scorecard**: `bash -c '~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/.venv/bin/ruff check --force-exclude . && ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/.venv/bin/ruff format --check --force-exclude . && ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/.venv/bin/mypy && ~/Developer/TravellingOffroaderProblem/lanes/plan-dialog/.venv/bin/lint-imports --config pyproject.toml'` exited 0 in 1.514s
  ```text
  All checks passed!
  622 files already formatted
  Success: no issues found in 189 source files
  DeprecationWarning: The option 'config' is deprecated. Pass the config file as a positional argument instead.

  ╔══╗─────────▶╔╗ ╔╗      ╔╗◀───┐
  ╚╣╠╝◀─────┐  ╔╝╚╗║║────▶╔╝╚╗   │
   ║║   ╔══╦══╦╩╗╔╝║║  ╔╦═╩╗╔╝╔═╦══╗
   ║║╔══╣╔╗║╔╗║╔╣║ ║║ ╔╬╣╔╗║║ ║│║╔═╝
  ╔╣╠╣║║║╚╝║╚╝║║║╚╗║╚═╝║║║║║╚╗║═╣║
  ╚══╩╩╩╣╔═╩══╩╝╚═╝╚═══╩╩╝╚╩═╩╩═╩╝
    └──▶║║                    ▲
        ╚╝────────────────────┘


  ---------
  Contracts
  ---------

  Analyzed 244 files, 1271 dependencies.
  --------------------------------------

  Layers: bootstrap > adapters > application > domain KEPT
  Domain forbidden: frameworks, I/O and logging KEPT
  Application forbidden: infrastructure frameworks (logging via EventLog port) KEPT
  Adapter independence KEPT
  Domain catalog does not import planning, export or routing KEPT
  Domain routing does not import planning or export KEPT
  Domain planning does not import export KEPT
  Application facades: other modules reach platform only through its facade KEPT (7 ignored imports)
  Application facades: other modules reach catalog only through its facade KEPT (9 ignored imports)
  Application facades: other modules reach planning only through its facade KEPT (5 ignored imports)
  Application facades: other modules reach routing only through its facade KEPT (8 ignored imports)
  Application facades: other modules reach export only through its facade KEPT (3 ignored imports)
  Domain roadmap imports nothing from application or other domain modules except
  catalog.coordinate KEPT
  Application facades: other modules reach roadmap only through its facade KEPT (4 ignored imports)
  ortools only in adapters.solver KEPT

  Contracts: 15 kept, 0 broken.
  ```
- **typesafe**: refused: the run's JEV CONSENT is unauthorized and .nwave/config.json of this project sets jev unauthorized, so no question was sent and every judgment of this craft is local

## 22. selfreview: Self-review (revision 5)

- **answers**:
  - ARCH-A1: yes - the law of the layers holds on the candidate: the craft scorecard ran .venv/bin/lint-imports --config pyproject.toml and it prints 'Contracts: 15 kept, 0 broken', and the green run of the candidate ran tests/ci/test_ci_workflow.py with its folder law (the deep-profile folder assertion of test_weekly_workflow_rescans_audits_and_reports_without_gating_deploys) and its e2e-file law (test_every_spec_that_makes_a_demo_project_makes_it_through_the_helper_and_deletes_it_afterwards), the four acceptance files of the engine-version fix among them. The one costly boundary the change adds, four places pinning the engine version, is a row of the existing general law, tests/deploy/test_compose_contract.py:393, with its second row at tests/deploy/test_compose_contract.py:413; no law file was created. The acceptance fakes now read the same pin instead of a literal of their own: tests/acceptance/overland_route_planner_mvp/steps/routing_steps.py:72.
  - TEST-A1: yes - the layout the change keeps is held by existing structure tests that both pass in the green run of the candidate: the folder law of tests/ci/test_ci_workflow.py asks that every tests/ folder holding test_*.py is run by the deep profile, which covers the new module tests/contract/routing_port/test_engine_version_acceptance.py:35, and its e2e-file law reads every tests/e2e/*.ts, so the new helper tests/e2e/planning.ts:7 is in its scope. One type per file is kept: web/src/lib/PlanDialog.svelte:32 is the dialog alone and web/src/lib/objectives.ts:6 the words of the goals alone, each in its own file beside the components of web/src/lib.
  - TEST-A2: yes - every new test meets its tier budget on the per-test receipts of the candidate's own runs. Unit, at most 10 ms: the two rows of tests/contract/routing_port/test_engine_version_acceptance.py:35 and :47 and the two of tests/deploy/test_compose_contract.py:393 and :413 are at or under 10 ms with --durations=0 (ticket 231; the two engine-version rows in the hidden <0.005s group, the compose rows 0.01s). Integration, within seconds: the junit report of the green run (.scratch/green-dialog.xml) gives the eleven new component cases of web/src/lib/WorkspacePage.test.ts 6, 6, 7, 7, 7, 8, 9, 11, 16, 59 and 59 ms. The browser case tests/e2e/trip-workflow.spec.ts:346 is the e2e tier and ran on chromium in that same green run against the planner of this lane; no Docker is needed for it. The acceptance file of the engine version, tests/acceptance/overland_route_planner_mvp/test_slice_06a.py, ran on this candidate with no marker filter: 10 passed, 3 skipped (requires_external only) in 7.42 s.
  - CODE-A1: yes - no line the change adds reads the process environment, and after the corrections of this candidate one place alone states the version the planner expects: the default of src/overland_planner/bootstrap/settings.py, whose env binding Field(validation_alias='VALHALLA_EXPECTED_VERSION') was already there. Every reader of that pin now derives it: tests/acceptance/overland_route_planner_mvp/steps/routing_steps.py:72 reads the settings default, :108 gives it to the synthetic engine and :115 answers it on /status. The two stale statements the third review found are corrected: .env.example:52 and docs/product/architecture/brief.md:381 both say 3.9.3. A full search of the repository (git grep -n -F '3.9.1', outside docs/feature, docs/evolution and tests/contract/fixtures) leaves these hits, none of which states the present pin. (a) The provenance of the recorded answers, which keep their 3.9.1 label by the owner's decision and by ADR-013 Amendment 8: README.md:78; docs/architecture/atdd-infrastructure-policy.md:35; tests/contract/routing_port/recordings.py:1, :20, :91; tests/contract/routing_port/test_fixture_manifest.py:1, :11, :36; tests/contract/routing_port/test_routing_engine_contract.py:3, :8; tests/contract/routing_port/routing-engine-contract.feature:5, :48, :49, :51; tests/contract/routing_port/test_engine_recordings.py:1, :3, :69, :224, :250; tests/contract/routing_port/test_engine_version_acceptance.py:3, :18, :44; and the fixture path at tests/acceptance/overland_route_planner_mvp/steps/routing_steps.py:74. (b) The expected version of an adapter that talks to those replayed recordings, where 3.9.1 is what the engine under test truly is: tests/contract/routing_port/contract_steps.py:2, :128, :653; tests/contract/routing_port/compromise_contract_steps.py:2, :46; tests/integration/adapters/routing/test_valhalla_routing_provider.py:1, :52, :88, :109, :118, :119, :121, :315, :321, :332, :337, :342, :349, :407; tests/integration/adapters/routing/test_valhalla_fault_catalogue.py:32, :83, :103, :120, :144; tests/integration/adapters/routing/test_valhalla_route_shape.py:1; tests/integration/bootstrap/test_routing_provider_wiring.py:25, :96. (c) Self-contained fakes, provider identity strings and road-map keys, which name no pin at all: tests/unit/adapters/routing/test_served_epoch.py:17, :35, :47, :51; tests/unit/application/planning/test_plan_request_refusals.py:48; tests/unit/application/planning/test_plan_run_queries.py:203; tests/unit/application/routing/test_known_roads_service.py:35; tests/unit/application/routing/test_leg_resolver_equivalence.py:37; tests/unit/application/routing/test_leg_store_contract.py:31; tests/unit/domain/routing/test_leg_key.py:18, :57; tests/unit/domain/routing/test_provider_label.py:33; tests/integration/migrations/test_alembic_round_trip.py:546, :818. (d) The dated body of ADR-013, sections 1, 3, 6 and 9 (docs/product/architecture/adr-013-routing-valhalla-self-hosted-mvp.md:18, :37, :40, :81, :90, :105), which records the decision as it was taken and is superseded by Amendment 8 of the same file, where the present pin and its four places are written; an ADR body is not rewritten.
  - CODE-A2: yes - every refusal the change touches was executed and read as the user reads it. The engine check: .venv/bin/python -c calling the helper of tests/contract/routing_port/test_engine_version_acceptance.py printed 'recorded for Valhalla 3.9.1, found 3.10.0 - re-record the answers' (what: the engine is not one checked against the recordings; why: it names the recorded version and the one found; how: re-record the answers), the line asserted at tests/contract/routing_port/test_engine_version_acceptance.py:35. The dialog writes no words of its own and shows the planner's verbatim: executed at web/src/lib/WorkspacePage.test.ts:493 ('Unknown objective' kept in the dialog), :516 ('A plan is already being made.' shown where the panel shows it) and :603 (the same words read after Cancel, Close and Escape were pressed while the plan was starting). The planner's refusal of a mismatched engine is observed end to end by the scenario of slice-06a-valhalla-on-the-pi.feature:63, which names 3.9.3 as the version the planner expects and whose step asserts that this equals the planner's own expectation (tests/acceptance/overland_route_planner_mvp/steps/routing_steps.py:267).
  - CODE-A3: yes - the replaced routes are deleted, not hidden. The 'Plan for' switch (a div with class switch, role group and aria-label 'Plan for'), its .switch and .label CSS and the chooseObjective function are gone from web/src/lib/WorkspacePage.svelte, whose only caller of setObjective is now web/src/lib/WorkspacePage.svelte:281; a grep over web/src finds setObjective at that one line and chooseObjective nowhere. Its falsifier is web/src/lib/WorkspacePage.test.ts:443, which asks that queryByRole('group', { name: 'Plan for' }) finds nothing, exactly the role and name the deleted markup had. The second copy of the goal words is gone too: web/src/lib/objectives.ts:6 is the one owner, read at web/src/lib/PlanDialog.svelte:54 and web/src/lib/WorkspacePage.svelte:368, and the two browser tests that pressed 'Plan the route' to start a plan now call the one helper, tests/e2e/planning.ts:7. In the acceptance fakes the dead engine mode 'newer' is deleted with it: nothing reads it any more, the step sets the reported version alone (tests/acceptance/overland_route_planner_mvp/steps/routing_steps.py:271), and the class docstring at :100 to :103 names the three modes that are left.
  - TEST-A3: yes - every promise of the request has a scenario in a test of the committed change, and each test ran green on this candidate. P1 tests/deploy/test_compose_contract.py:393; P2 tests/deploy/test_compose_contract.py:413; P3 tests/deploy/test_compose_contract.py:379; P4 tests/contract/routing_port/test_engine_version_acceptance.py:35 and :47; P5 web/src/lib/WorkspacePage.test.ts:429 and :447, with the switch absent at :443; P6 web/src/lib/WorkspacePage.test.ts:474 and :461; P7 web/src/lib/WorkspacePage.test.ts:493 and :516; P8 web/src/lib/WorkspacePage.test.ts:528; P9 web/src/lib/WorkspacePage.test.ts:561; P10 web/src/lib/WorkspacePage.test.ts:580; P11 web/src/lib/WorkspacePage.test.ts:593 in jsdom and the browser case tests/e2e/trip-workflow.spec.ts:346 for the arrow keys, the 44 px targets and the sideways scrolling at 390 px; P12 web/src/lib/WorkspacePage.test.ts:603.

## 23. handoff: Hand off (revision 2)

- **summary** (sentences the diff backs):
  - Release 1 of card t-1224, in two slices.
  - Slice 1, the engine.
  - Compose also tells the planner and planner-perf which engine it runs, so a planner rolled back to an older image still accepts 3.9.3, while a value set in .env still wins.
  - The overrides a map update applies raise the motorcycle matrix range to 2,000 km beside auto, because the engine's own 200 km answered null for about half of a town-to-town matrix.
  - ADR-013 carries the amendment with the Pi evidence the host measured.
  - Slice 2, the dialog.
  - The 'Plan for' switch above the button is gone.
  - Opening it writes nothing.
  - 'Start planning' keeps a goal other than the saved one with the trip first and posts the plan only once the planner has taken it; a refused goal keeps the dialog open with the planner's own words and leaves the trip as it was, a refused plan closes the dialog and shows the message where the panel always shows it.
  - Cancel, the Close button and Escape write nothing, and the next opening marks the trip's goal, never the choice that was left.
  - Two presses post one plan.
  - While a plan is starting the dialog cannot be left, so a refusal of the planner always reaches the reader.
  - The page owns the trip and its goal, the panel owns the button and the plan, and web/src/lib/objectives.ts owns the words of the goals, which the dialog and the line of a trip being planned both read.
  - Every browser test that starts a plan starts it through one helper, tests/e2e/planning.ts.
  - Why CI was red before this candidate, and what closed it.
  - They are green as well in the independent reviewer's own runs R1, R2 and R4 of the accepted round.
  - How it was checked.
  - Each slice was shown red on the pre-feature commit before the code: the page oracle in jsdom and, for the browser case, the planner serving the app built from the pre-feature tree, where the case fails at the focused goal because no dialog opens.
  - On this candidate the recorded run gives svelte-check with no error, eslint and prettier clean on web/src, the page oracle green, the app built, the two chromium specs (first-plan, trip-workflow) green, and the Python selection 256 passed and 17 skipped; the scorecard adds ruff, ruff format, mypy (189 source files) and the import contracts (15 kept, 0 broken).
  - The engine refusal was executed and read as the user reads it.
  - The whole Vitest suite is green as a whole (995 cases); two cases of web/src/lib/ExportDialog.test.ts fail when that file runs alone or lands first in a shard, and the same two fail the same way on the pre-feature commit c4a4e46, so they are a pre-existing order dependence, untouched here.
  - The recordings were not relabelled.
  - Nothing was pushed, merged or deployed, and the Pi was not touched.
  - One record is behind the code: design revision 4 still names web/src/lib/PlanDialog.test.ts among the observation paths of slice 2, a file this candidate deletes; its case now lives in web/src/lib/WorkspacePage.test.ts, where it can be red on the pre-feature commit for a reason of behaviour.
  - The words of REQUIREMENTS FR-5.1, of the ADR-013 amendment and of the user guide paragraph were read against the code and are pinned by no test, and no screenshot of the dialog was taken.
- **not_verified**:
  - The webkit-iphone14 project was not run here; CI runs webkit.
  - The *-screenshots specs were not run here; they run only when asked for.
  - The four script modules of tests/deploy (tiles seed, tiles refresh, tiles rollback, spike cleanup), which the review read, were collected but not run to an end on this Mac: their interruption cases expect the shim to be stopped with return code 143 and this sandbox delivers no SIGTERM to it, which was proven to be no fault of this change by reverting the version pins and seeing the same failures; CI judges them.
  - make contract-live against a running engine was not run: the evidence that 3.9.3 answers the recordings alike is the host's own measurement, recorded in ADR-013.
  - The Pi was not touched with this release: no deployment, no map update and no check on the device was made from this lane, so the dialog and the 3.9.3 pin are unproven on the Pi itself.
- **pre-review receipt** (run by the tool when this record was written):
  - candidate: commit 25be323f31ccb7d564b7ff4b0bb6a51005ba68e1
  - no checks declared

## 24. examine: Examine the handed-off change as a user (revision 2)

- **examiner**: nw-user-examiner
- **rows**:
  - X1 | pass | observation=No 'Plan for' switch is on the Build the trip screen any more; the press on 'Plan the route' opens a dialog of that name with the two choices and nothing else to choose from. [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
  - X2 | pass | observation=The dialog opens with the choice last used for that trip already selected, after a reload of the page as well, and each trip keeps its own. [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
  - X3 | pass | observation=The goal shown while the plan is made is the goal that was chosen in the dialog. [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
  - X4 | pass | observation=Cancel, the Close button and the Escape key each leave the dialog with no plan asked for (0 POSTs seen) and the choice that was left behind is forgotten: the next opening marks the trip's own goal again. [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
  - X5 | pass | observation=An out-of-date route asks the same question through the same dialog before it plans again. [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
  - X6 | pass | observation=HTTP 500, HTTP 503 and a lost connection each end in a clear message, and three presses of 'Start planning' in one tick make one plan. Noted for a later change, blocking nothing (F6): after a refused attempt the goal that was refused stays selected in the dialog. The refusals were simulated in the browser, not by the planner itself. [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
  - X7 | pass | observation=The dialog is answered with the keyboard alone, at 390 px, by touch and in dark mode: nothing scrolls sideways and every target is at least 44 px. Noted for a later change, blocking nothing: a tap beside the dialog moves the focus out of it and Escape then does nothing until Tab brings the focus back (F2), and the dialog shows no question in words above its two choices (F3). Chromium only, on a desktop browser emulating the phone: no real phone was used. [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
  - X8 | pass | observation='Plan the route' is disabled while the trip cannot be planned, with the reason under it. Noted for a later change, blocking nothing: with only a Start set the reason still reads 'Set a Start' (F1), and the disabled button is skipped by the Tab key (F5). [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
  - X9 | pass | observation=The planning flow offers no dead option and uses no technical word. Noted for a later change, blocking nothing: the Diagnostics screen still speaks in jargon (F4). The routes examined are straight-line estimates, not engine routes. [carried over from the examination of commit:c96c8b5 (no file under web/src or src changed since: git diff --name-only c96c8b5 HEAD -- web/src src is empty, and the whole diff is .env.example, two documents and three test files)]
