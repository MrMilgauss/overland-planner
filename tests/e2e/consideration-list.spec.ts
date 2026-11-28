// Slice 04 the consideration list (US-07a, US-07b, US-08): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-04-consideration-list.feature, one test per scenario, named after
// it (DISTILL D335). Every test is `test.fixme` until the DELIVER step that builds its behaviour writes its body and
// turns it into `test`; the Gherkin lines are kept in each body as the plan.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test with `page.setViewportSize`) and
// webkit-iphone14 (390 px) against the packaged planner on PLANNER_URL, which plans on the offline road map, as
// trip-workflow.spec.ts (slice 12b). A test meant for one width skips itself on the other project.
//
// Words are the owner's (D329): the switch "In plan" / "Excluded", "Select", "Exclude", "Include", "Done", the bar's
// "N excluded" / "N included", the anchor line, the filter "All N" / "Trails N" / "Places N", "N of M in the plan",
// "What this plan included" / "What plan #N considered", "Unconfirmed roads: N", "Find an item", "Not reached" with
// "Exclude it", "Stop <n>" as the map's discs (D332).
//
// Seeding: each test makes its own project through the page and `page.request` to the planner's own API (the 12-item
// trip of the feature: the five trail files of tests/acceptance/overland_route_planner_mvp/fixtures/gpx and seven
// places, "Casa Marco, Torino" Start and End), and excludes with the slice 04 routes once they exist
// (`PATCH /api/projects/{id}/items/{item_id}`, `PATCH /api/projects/{id}/items`).
//
// States the packaged planner cannot reach on its own are set by rewriting its answer in this browser (policy waiver
// W4, the rule learned in slice 12, D278): the real answer is read ONCE with `page.request` at setup and the route
// handler only fulfills the rewritten copy (`answerWith`); a handler never calls `route.fetch`. Used for: a failed run
// naming "Isola del Giglio" (CI has no island off the offline road map), a run with 2 Unconfirmed roads, a run stored
// before slice 04 (`report.considered` null), and a plan still being made.
import { expect, test, type Page } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";

const AT_LAPTOP = { width: 1440, height: 900 };
const AT_PHONE = { width: 390, height: 844 };
const ANCHOR_LINE =
  "Start and End are always in the plan. Set another Start or End to exclude this one.";

// Referenced by the bodies DELIVER writes; kept so the widths and words are decided once.
void AT_LAPTOP;
void AT_PHONE;
void ANCHOR_LINE;
void expect;
void serveTheBaseMap;

// W4 without a race (as trip-workflow.spec.ts): the planner's real answer at `address` is read once now, changed, and
// every later GET matching `pattern` is fulfilled with that copy; the handler never fetches.
async function answerWith<T>(
  page: Page,
  pattern: RegExp,
  address: string,
  change: (real: T) => T,
): Promise<void> {
  const real = (await (await page.request.get(address)).json()) as T;
  const rewritten = change(real);
  await page.route(pattern, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: rewritten })
      : route.continue(),
  );
}
void answerWith;

// ===================================================================== US-07a Choose what counts (J-03)

test.fixme("Start and End cannot be excluded", async () => {
  // Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
  // When Marco looks at the row "Casa Marco, Torino"
  // Then it has no "In plan" switch
  // And he sees ANCHOR_LINE on that row
});

test.fixme("Marco filters the list to tracks only", async () => {
  // Given project "Alpi Occidentali giugno 2027" has 5 tracks and 7 POIs
  // When Marco filters the item list by Trails
  // Then he sees the 5 tracks and no POI
});

test.fixme("The filter and the count line say how many are in the plan", async () => {
  // Given "Via del Sale" and "Colle del Sommeiller" are Excluded
  // When Marco opens "Build the trip"
  // Then the filter reads "All 12", "Trails 5" and "Places 7"
  // And the count line reads "10 of 12 in the plan"
  // And with Trails chosen it reads "3 of 5 trails in the plan"
});

test.fixme("The switch takes an item out of the plan and back", async () => {
  // Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
  // When Marco turns the "In plan" switch of "Via del Sale" off (role="switch", aria-checked, 44 px target)
  // Then the row of "Via del Sale" reads "Excluded"
  // And turning it on again reads "In plan"
});

test.fixme("Marco excludes three trails at once and the bar says so", async () => {
  // Given Marco has chosen "Select"
  // And he has ticked "Colle del Sommeiller", "Maira-Varaita ridge" and "Jafferau loop" (the ticks survive a filter)
  // When he chooses "Exclude"
  // Then the bar reads "3 excluded" until he chooses "Done"
  // And the three rows read "Excluded"
  // And no other row has changed
});

test.fixme("A change marks the route Out of date and no plan starts", async () => {
  // Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
  // When Marco turns the "In plan" switch of "Via del Sale" off
  // Then the route reads "Out of date" with "Plan the route" as the main action
  // And no plan is being made (the planner's plan runs, read with page.request, are still #1 to #3)
});

test.fixme("While a plan is being made the list cannot be changed", async () => {
  // W4: the plan job answers "solving" (read once, rewritten, fulfilled)
  // Given Marco has pressed "Plan the route" and the plan is still being made
  // When he looks at the item list
  // Then no row has an "In plan" switch
  // And "Select" is not offered
});

test.fixme("Cancelling a removal keeps the item", async () => {
  // Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
  // When Marco cancels the removal of "Colle del Sommeiller" (the row menu's confirmation)
  // Then "Colle del Sommeiller" is still in the item list
});

// ===================================================================== US-07b Consideration report (J-05, HC-3)

test.fixme("Marco finds out whether Via del Sale is in this plan", async () => {
  // Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
  // When Marco types "via del sale" in "Find an item" under "What this plan included"
  // Then the only row left is "Via del Sale" reading "Excluded" (case- and accent-insensitive match)
  // And the report heading line reads "12 items: 10 in the plan, 2 excluded"
});

test.fixme("The report numbers the stops as the map does", async () => {
  // Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
  // When Marco opens "Your route"
  // Then "Casa Marco, Torino" reads "Start and End" in the report
  // And the first stop after the Start reads "Stop 2", as its disc on the map (D332)
});

test.fixme("The report counts the Unconfirmed roads of the route", async () => {
  // W4: the run detail answers `report.unconfirmed_legs` 2 and two stops with `leg_confidence` "unconfirmed"
  // Given a plan run of "Alpi Occidentali giugno 2027" uses 2 Unconfirmed roads
  // When Marco opens "Your route"
  // Then the report header reads "Unconfirmed roads: 2"
});

test.fixme("A plan made before the planner listed what it considered says so on screen", async () => {
  // W4: the run detail answers `report.considered` null (a run stored before slice 04)
  // Given plan run #1 of "Alpi Occidentali giugno 2027" was made before the planner listed what it considered
  // When Marco opens "Your route"
  // Then the report section reads "This plan was made before the planner listed what it considered."
});

test.fixme("On a phone the list and the report fit without sideways scrolling", async () => {
  // webkit-iphone14 only (390 px); chromium skips
  // Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
  // When Giulia opens "Build the trip" and then "Your route" on her 390 px wide iPhone
  // Then neither page scrolls sideways (document scrollWidth <= viewport width)
  // And every "In plan" switch can be tapped (at least 44 x 44 px)
});

// ===================================================================== US-08 Unreachable item named (J-05, HC-3)

test.fixme("A failed plan's report names what was not reached", async () => {
  // W4: the latest run answers Failed `unreachable`, naming "Isola del Giglio", with its `considered` rows
  // Given plan run #6 failed because of "Isola del Giglio"
  // When Marco opens "Couldn't plan"
  // Then the report is headed "What plan #6 considered"
  // And it reads "13 items: 1 not reached, 12 not planned"
  // And "Isola del Giglio" is under "Not reached" reading "No road reaches it"
});

test.fixme("An item the last plan could not reach is tagged and excluded with one click", async () => {
  // W4: as above, the latest run names "Isola del Giglio" as unreachable
  // Given plan run #6 failed because of "Isola del Giglio"
  // When Marco opens "Build the trip"
  // Then the row of "Isola del Giglio" carries "Not reached" and the button "Exclude it"
  // And choosing "Exclude it" makes the row read "Excluded" and the route "Out of date"
});
