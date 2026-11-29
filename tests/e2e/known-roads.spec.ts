// Slice 05 known roads (US-09a, US-09b) and two of the owner's D343 additions (D359, D360): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-05-incremental-recalculation.feature, one test per scenario,
// named after it (DISTILL D365-D368). Every test is `test.fixme` until the DELIVER step that builds its behaviour
// writes its body and turns it into `test` (15-05); the Gherkin lines are kept in each body as the plan. The trip-list
// grid (D357) is in trip-grid.spec.ts.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test with `page.setViewportSize`) and
// webkit-iphone14 (390 px) against the packaged planner on PLANNER_URL, which plans on the offline road map, as
// consideration-list.spec.ts (slice 04). A test meant for one width skips itself on the other project.
//
// Words are the owner's (D363): the planning line "Looking up roads: {done} of {new} new, {known} already known",
// then "Looking up roads: {new} new, {known} already known"; the Details row "Roads" with "{new} looked up, {known}
// already known"; the Road map screen box "Roads the planner remembers" with its sub line, one row per trip with
// "{n} roads" and a bin ("Forget the roads of {trip}", then "Forget?" with "Yes, forget the roads of {trip}" and
// "Keep them"), "Forget all" then "Forget all {total} roads?", "Forgot {n} roads of {trip}" / "Forgot every road";
// the diagnostics section "Planning again"; the card after a plan with no run (D359); the unreachable lines (D360).
// Numbers use en-GB thousands separators (4,210).
//
// Seeding: as consideration-list.spec.ts, each test makes its own projects through `page.request` to the planner's
// own API: the 12-item trip "Alpi Occidentali giugno 2027" and, where named, "Valle di Susa weekend" (Casa Marco,
// Bardonecchia, Forte di Fenestrelle, Rifugio III Alpini). The counts in the words (90, 110, 116, 22; D369: no identical-point pair counted, remembered roads of every road map) are the
// feature's (D365); a test on a planner whose store already holds other trips' roads reads the totals from
// `GET /api/known-roads` at setup rather than assuming an empty store.
//
// States the packaged planner cannot reach on its own are set by rewriting its answer in this browser (policy waiver
// W4, D278): the real answer is read ONCE with `page.request` at setup and the route handler only fulfills the
// rewritten copy (`answerWith`); a handler never calls `route.fetch`. Used for: a plan job in the middle of its
// look-up, a run with no job line (made before slice 05), a forget refused with 409 `plan_job_active` (the one W4
// use that answers a DELETE, D367), a plan job that ended without a run over an Out of date route, an `unreachable`
// run naming an item inside or outside the served map, and unknown coverage.
import { expect, test, type Page } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";

const AT_LAPTOP = { width: 1440, height: 900 };
const AT_PHONE = { width: 390, height: 844 };
const FORGET_REFUSED =
  "A plan is being made. Forget the roads when it has finished.";
const NO_RUN_CARD =
  "The plan stopped before a new route was found. Your route below is from before the last changes.";
const INSIDE_LINE =
  "No road reaches these from your other stops, though they are inside the road map. Exclude them, or check where they start and end.";
const FIRST_SENTENCE = "No road reaches these from your other stops.";

// Referenced by the bodies DELIVER writes; kept so the widths and words are decided once.
void AT_LAPTOP;
void AT_PHONE;
void FORGET_REFUSED;
void NO_RUN_CARD;
void INSIDE_LINE;
void FIRST_SENTENCE;
void expect;
void serveTheBaseMap;

// W4 without a race (as consideration-list.spec.ts): the planner's real answer at `address` is read once now,
// changed, and every later request of `method` matching `pattern` is fulfilled with that copy; the handler never
// fetches.
async function answerWith<T>(
  page: Page,
  pattern: RegExp,
  address: string,
  change: (real: T) => T,
  method: "GET" | "DELETE" = "GET",
): Promise<void> {
  const real = (await (await page.request.get(address)).json()) as T;
  const rewritten = change(real);
  await page.route(pattern, (route) =>
    route.request().method() === method
      ? route.fulfill({ json: rewritten })
      : route.continue(),
  );
}
void answerWith;

// ===================================================================== US-09a Plan again without looking up known roads

test.fixme("Planning again says that no road needs looking up", async () => {
  // Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
  // When Marco excludes "Via del Sale" and presses "Plan the route"
  // Then the planning line reads "Looking up roads: 0 new, 90 already known" (in place of "Computing legs")
});

test.fixme("The planning line counts the new roads as they are found", async () => {
  // W4: the plan job answers state "computing_legs" with legs_total 132, legs_cached 110, legs_new 5, then 22
  // Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
  // And Marco has added the place "Rifugio III Alpini"
  // When he presses "Plan the route" and 5 of the new roads have been found
  // Then the planning line reads "Looking up roads: 5 of 22 new, 110 already known"
  // And once all are found it reads "Looking up roads: 22 new, 110 already known"
});

test.fixme("The route's details say how its roads were found", async () => {
  // Given plan run #5 of "Alpi Occidentali giugno 2027" looked up 22 new roads and knew 110
  // When Marco opens the details of "Your route" (RunDetails)
  // Then the row "Roads" reads "22 looked up, 110 already known"
});

test.fixme("A route made before the planner counted its roads has no Roads row", async () => {
  // W4: the run detail carries no job counts (a run made before slice 05)
  // Given plan run #1 of "Alpi Occidentali giugno 2027" was made before the planner counted its roads
  // When Marco opens the details of "Your route"
  // Then the details show no "Roads" row
});

test.fixme("The diagnostics page shows how planning again went", async () => {
  // Given Marco excluded and included "Via del Sale" three times this week, planning the route after each change
  // When Marco opens the diagnostics page (filtered to the trip)
  // Then the section "Planning again" reads "Switch-only plans that asked the routing engine: 0 % (0 of 6)"
  // And it reads "Roads already known when planning: 85 % (600 of 710)"
});

// ===================================================================== US-09b Make the planner forget known roads

test.fixme("The Road map screen lists the roads the planner remembers", async () => {
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  // When Marco opens the Road map screen
  // Then the box "Roads the planner remembers" (under the regions) reads "116 roads between stops, kept so that
  //   planning again is quick. Forget them if a route looks wrong after the roads changed."
  // And it has a row "Alpi Occidentali giugno 2027" with "110 roads" and a row "Valle di Susa weekend" with
  //   "12 roads" (trip-name order, names cut with CutName and their tooltip)
});

test.fixme("Marco forgets the roads of one trip from its row", async () => {
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  // When Marco presses "Forget the roads of Alpi Occidentali giugno 2027" (the bin turns into "Forget?" in the same
  //   footprint) and then "Yes, forget the roads of Alpi Occidentali giugno 2027"
  // Then the box says "Forgot 110 roads of Alpi Occidentali giugno 2027"
  // And the only row left is "Valle di Susa weekend" with "6 roads" (the shared ones went too, D351)
});

test.fixme("Keeping the roads leaves the row as it was", async () => {
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  // When Marco presses "Forget the roads of Alpi Occidentali giugno 2027" and then "Keep them"
  // Then the row "Alpi Occidentali giugno 2027" still reads "110 roads"
  // And nothing was forgotten (GET /api/known-roads, read with page.request, answers the same)
});

test.fixme("Marco forgets every road from the box", async () => {
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  // When Marco presses "Forget all" (danger style)
  // Then the button turns into "Forget all 116 roads?" with yes and no, in place
  // And choosing yes makes the box say "Forgot every road" and shows no row
});

test.fixme("The box refuses to forget while a plan is being made", async () => {
  // W4 (D367): DELETE /api/known-roads answers 409 {code: "plan_job_active", message: FORGET_REFUSED}
  // Given a plan of "Valle di Susa weekend" is being made
  // When Marco presses "Forget all" and then yes
  // Then the box shows FORGET_REFUSED
  // And the rows still read as before
});

test.fixme("On a phone the box rows stay one line", async () => {
  // webkit-iphone14 only (390 px); chromium skips
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  // When Giulia opens the Road map screen on her phone
  // Then each trip row of the box is one line 44 px high with a cut name, its count and its bin
  // And the page does not scroll sideways (document scrollWidth <= viewport width)
});

// ===================================================================== D343 additions: the card (D359), the line (D360)

test.fixme("A plan that stopped without a new route offers to plan again", async () => {
  // W4: the plan job answers "failed" (routing_engine_unreachable) with no plan_run_id; the latest run is Stale
  // Given plan run #4 of "Alpi Occidentali giugno 2027" is Out of date
  // And the last plan stopped before a new route was found
  // When Marco looks at the route card
  // Then it reads "Out of date" with NO_RUN_CARD
  // And "Plan the route" is its main action (Export GPX secondary, Edit trip as under Out of date)
});

test.fixme("A plan that stopped without a new route over an up-to-date route keeps the card as it was", async () => {
  // W4: as above, but the latest run is up to date
  // Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
  // And the last plan stopped before a new route was found
  // When Marco looks at the route card
  // Then it reads as an up-to-date route with "Export GPX" as its main action (Re-optimise stays in Details)
});

test.fixme("A place inside the road map that no road reaches is not told to move inside it", async () => {
  // W4: the latest run is Failed `unreachable`, its report naming "Rifugio III Alpini" failed; coverage known, the
  // item inside
  // Given plan run #6 failed because no road reaches "Rifugio III Alpini", which is inside the road map
  // When Marco opens "Couldn't plan"
  // Then he reads INSIDE_LINE
});

test.fixme("A place outside the road map that no road reaches is named with the regions", async () => {
  // W4: as above, "Isola del Giglio" failed and listed as outside by GET /api/projects/{id}/coverage; the served
  // regions answer "Rhône-Alpes"
  // Given plan run #6 failed because no road reaches "Isola del Giglio", which is outside the road map of "Rhône-Alpes"
  // When Marco opens "Couldn't plan"
  // Then he reads "No road reaches these from your other stops. Isola del Giglio is outside the road map
  //   (Rhône-Alpes): add its region on the Road map screen, or exclude it."
});

test.fixme("Two places outside the road map are named together", async () => {
  // W4: as above with "Isola del Giglio" and "Isola di Capraia"
  // Given plan run #6 failed because no road reaches "Isola del Giglio" and "Isola di Capraia", both outside the road
  //   map of "Rhône-Alpes"
  // When Marco opens "Couldn't plan"
  // Then he reads "No road reaches these from your other stops. Isola del Giglio and Isola di Capraia are outside the
  //   road map (Rhône-Alpes): add their region on the Road map screen, or exclude them."
});

test.fixme("Without knowing the road map the line makes no claim about it", async () => {
  // W4: coverage answers unknown (or the run has no report, stored before slice 04)
  // Given plan run #6 failed because no road reaches "Isola del Giglio"
  // And the planner cannot say which places its road map covers
  // When Marco opens "Couldn't plan"
  // Then he reads only FIRST_SENTENCE
});
