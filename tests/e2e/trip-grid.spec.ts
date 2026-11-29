// Slice 05, the owner's trip-list grid (D343 sketch, D357 structure): the @ui scenarios tagged @D357 of
// tests/acceptance/overland_route_planner_mvp/slice-05-incremental-recalculation.feature, one test per scenario, named
// after it (DISTILL D365-D368). Every test is `test.fixme` until DELIVER step 15-06 writes its body and turns it into
// `test`; the Gherkin lines are kept in each body as the plan. The same step changes the slice 04 and 12b checks the
// grid replaces (D358; list in feature-delta.md, "Wave: DISTILL / [REF] Slice 05 scenarios").
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test) and webkit-iphone14 (390 px) against the
// packaged planner on PLANNER_URL, as consideration-list.spec.ts. A test meant for one width skips itself on the other.
//
// The grid (D357): `TripList` (data, toolbar, Select, calls), `TripRow`, `CutName`, `TripIcons`; one row is a CSS grid
// [type 32px] [name 1fr] [status 28px] [in/out] [S] [E] [bin], 44 px high, nothing wraps or opens below it. Accessible
// names: "In plan: <name>" (aria-pressed; tooltip "Exclude from the plan" / "Include in the plan"), the anchor's lock
// "<name>: always in the plan" (aria-disabled, tooltip the D329 anchor line), "Start: <name>" / "End: <name>"
// (aria-pressed; half filled with "Start, not saved yet: choose an End too"; on a trail aria-disabled with "Only a place
// can be the start" / "Only a place can be the end"), "Remove <name>" (tooltip "Remove from the trip"; then "Remove
// <name>: yes" and "Keep <name>"), "Select <name>" tick boxes in the type slot; the status icon "Not reached" (wins)
// or "Outside the road map"; refusals in one role="alert" line under the toolbar. Tooltips are role="tooltip"
// elements shown on hover, focus and tap, never the native title; a name is focusable only when cut.
//
// Seeding: the 12-item trip through `page.request`, as consideration-list.spec.ts; the long name is the trail
// "Strada dell'Assietta" renamed by its file's <name>, or a place of that name added at Pian dell'Alpe. W4 (D278) only
// for the plan still being made and for a run Failed `unreachable` naming "Isola del Giglio".
import { expect, test, type Page } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";

const AT_LAPTOP = { width: 1440, height: 900 };
const AT_PHONE = { width: 390, height: 844 };
const ROW_HEIGHT_PX = 44;
const TOUCH_TARGET = { width: 36, height: 40 };
const ANCHOR_LINE =
  "Start and End are always in the plan. Set another Start or End to exclude this one.";
const LONG_NAME =
  "Strada dell'Assietta, Colle delle Finestre and the Sestriere ridge";

// Referenced by the bodies DELIVER writes; kept so the widths and words are decided once.
void AT_LAPTOP;
void AT_PHONE;
void ROW_HEIGHT_PX;
void TOUCH_TARGET;
void ANCHOR_LINE;
void LONG_NAME;
void expect;
void serveTheBaseMap;

// W4 without a race (as consideration-list.spec.ts).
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

test.fixme("Every row of the trip list is one line of the same height", async () => {
  // Given project "Alpi Occidentali giugno 2027" has 12 items, one named LONG_NAME
  // When Marco opens "Build the trip"
  // Then every row is one line ROW_HEIGHT_PX high (bounding boxes equal, before and after a resize)
  // And each row shows a type tag, the name, a status slot, the in/out circle, the S and E discs and the bin
  //   (the toolbar is one 40 px line: All / Trails / Places with counts, "N of M in plan", Select)
});

test.fixme("A cut name shows in full on hover, focus and tap", async () => {
  // Given the name LONG_NAME is too long for its row
  // When Marco points at it, moves the focus to it or taps it (tap toggles; a tap elsewhere or Escape closes)
  // Then its full name shows as a tooltip (role="tooltip", aria-hidden, the full text also in the DOM)
  // And a name that fits is neither focusable nor shown as a tooltip
});

test.fixme("The in/out circle takes an item out of the plan and back", async () => {
  // Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
  // When Marco presses "In plan: Via del Sale"
  // Then the circle of "Via del Sale" is dashed (aria-pressed false), its name grey and its tooltip
  //   "Include in the plan"
  // And the route reads "Out of date"
  // And pressing it again fills the circle with the tooltip "Exclude from the plan"
});

test.fixme("Start and End carry a lock instead of the circle", async () => {
  // Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
  // When Marco moves the focus to "Casa Marco, Torino: always in the plan" (aria-disabled, focusable)
  // Then its tooltip reads ANCHOR_LINE
  // And pressing it changes nothing (the planner's items, read with page.request, are unchanged)
});

test.fixme("The S and E discs of a place set the Start and the End", async () => {
  // Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
  // When Marco presses "Start: Cuneo"
  // Then the disc is half filled with the tooltip "Start, not saved yet: choose an End too"
  // And pressing "End: Cuneo" makes "Cuneo" the Start and End, both discs filled (aria-pressed true)
});

test.fixme("A trail cannot be the Start or the End", async () => {
  // Given "Via del Sale" is in the item list of "Alpi Occidentali giugno 2027"
  // When Marco moves the focus to "Start: Via del Sale" (aria-disabled)
  // Then its tooltip reads "Only a place can be the start"
  // And the "End: Via del Sale" disc's tooltip reads "Only a place can be the end"
});

test.fixme("The bin asks in place and Keep leaves the item", async () => {
  // Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
  // When Marco presses "Remove Colle del Sommeiller" ("Remove?" in the same footprint) and then
  //   "Keep Colle del Sommeiller" (Escape does the same)
  // Then "Colle del Sommeiller" is still in the item list
  // And its row never grew while it asked (bounding box height ROW_HEIGHT_PX throughout)
});

test.fixme("Confirming the bin removes the item", async () => {
  // Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
  // When Marco presses "Remove Colle del Sommeiller" and then "Remove Colle del Sommeiller: yes"
  // Then "Colle del Sommeiller" is no longer in the item list
  // And the focus is on the bin of the next row (else the previous, else the heading)
});

test.fixme("Select turns the type tags into tick boxes and the bulk bar takes the toolbar's place", async () => {
  // Given Marco has chosen "Select"
  // When he ticks "Colle del Sommeiller", "Maira-Varaita ridge" and "Jafferau loop" and chooses "Exclude"
  // Then the toolbar line reads "3 excluded" with Exclude, Include and Done, at the same height (40 px)
  // And "Casa Marco, Torino" keeps its type tag and has no tick box
});

test.fixme("One status icon says what the last plan found, and the circle excludes it", async () => {
  // W4: the latest run is Failed `unreachable`, naming "Isola del Giglio"
  // Given plan run #6 failed because of "Isola del Giglio"
  // When Marco opens "Build the trip"
  // Then the row of "Isola del Giglio" shows the status icon "Not reached" (it wins over "Outside the road map") and
  //   no "Exclude it" button
  // And pressing "In plan: Isola del Giglio" excludes it and the route reads "Out of date"
});

test.fixme("A refusal is told on one line under the toolbar", async () => {
  // Given "Via del Sale" was removed from the trip in another window (page.request DELETE)
  // When Marco presses "In plan: Via del Sale"
  // Then one role="alert" line under the toolbar names "Via del Sale" and says why nothing changed
  // And no row grew
});

test.fixme("While a plan is being made the row buttons are not drawn", async () => {
  // W4: the plan job answers "solving" (read once, rewritten, fulfilled)
  // Given Marco has pressed "Plan the route" and the plan is still being made
  // When he looks at the item list
  // Then no row has an in/out circle, S or E disc or bin, and the columns have not moved (name cells keep their x)
  // And "Select" is not offered
});

test.fixme("On a phone every row keeps its four buttons", async () => {
  // webkit-iphone14 only (390 px); chromium skips
  // Given project "Alpi Occidentali giugno 2027" has 12 items
  // When Giulia opens "Build the trip" on her phone
  // Then every row shows its in/out circle, S and E discs and bin, each at least TOUCH_TARGET
  // And the page does not scroll sideways (document scrollWidth <= viewport width)
});
