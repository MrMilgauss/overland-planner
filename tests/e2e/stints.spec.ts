// Slice stints, see the time to each stop and split the route into stints (US-32, US-33): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-stints-split-into-stints.feature, one test per scenario, named
// after it (DISTILL D430-D436). Every test is `test.fixme` until DELIVER step 17-05 writes its body and turns it into
// `test`; the Gherkin lines are kept in each body as the plan.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test) and webkit-iphone14 (390 px) against the
// packaged planner on PLANNER_URL, as gpx-import.spec.ts. A test meant for one width skips itself on the other.
//
// The screens (owner sketch v5 approved, D423; DESIGN D428): each itinerary card has a figure block on the right,
// "total Xh" in bold and "this stop Yh" below (none on the Start, none for a run without per-stop times), wrapping
// under the name at 390 px; with stints, a heading per stint "{name} · N stops · stint total Xh" (N counts every row,
// the Start and the End included); under the itinerary one button "Split into stints" (no stints) or "Edit stints";
// the modal `StintsDialog` titled "Split into stints" with the same cards (never a table), "+ Start new stint here"
// between two rows but not between the Start and the first stop (D427), "New stint starts here · ✕ join back" on a cut
// (the ✕ named "Join back stint {n}"), a name input per stint (label "Name of stint n", placeholder "Stint n") and
// "stint total Xh", live; Cancel / "Save stints"; RouteCard "· N stints"; "Your N stints will be cleared." beside both
// "Plan the route" buttons and "Re-optimise".
//
// Figures: CI job 7 plans on the offline road map (straight line x 1.3), which cannot give the owner's 3h00 / 1h00 /
// 8h00 / 2h00. DELIVER seeds the trip through `page.request` (as slices0708.ts) and, for the figures, rewrites the
// run detail's per-stop times (`leg_s`, `offroad_s`, `visit_s`, `cumulative_s`) to the owner's example inside
// Playwright (waiver W4, as slice 04 and 05: the real answer read once with `page.request`, the handler fulfills the
// copy). The same W4 rewrite gives "a route stored before the per-stop times" (those fields null). Saving stints and
// "Your N stints will be cleared." go to the real planner.
//
// Buttons other specs count (DELIVER checks these stay true):
// - trip-workflow.spec.ts:180 and ui-foundation.spec.ts:397 count one `button.primary` on the page: "Split into stints"
//   and "Edit stints" are not primary buttons; "Save stints" is primary only inside the open dialog.
// - trip-workflow.spec.ts:451 counts no button named /^Add/: no stints control is named "Add ..." ("+ Start new stint
//   here" begins with "+"), and no test leaves the stints dialog open beside the Add dialog, so two "Add" buttons are
//   never visible at once.
// - trip-workflow.spec.ts:292-293 count the buttons of a trip row: the trip rows do not change (D343, D421).
import { expect, test } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import { AT_LAPTOP, AT_PHONE, ROW_HEIGHT_PX, TRIP } from "./slices0708";

// Referenced by the bodies DELIVER writes; kept so the widths and words are decided once.
void AT_LAPTOP;
void AT_PHONE;
void ROW_HEIGHT_PX;
void TRIP;
void expect;
void serveTheBaseMap;

// ----------------------------------------------------------------------------------------- US-32
test.fixme("Each stop shows its time and the total", async () => {
  // Given the route of TRIP goes from "Casa Marco, Torino" to "Briancon" in 3h00, then to "Lago del Moncenisio" in
  //   1h00, then drives "Via del Sale" in 8h00 including the road to it, then home in 2h00
  // When Marco plans the route
  // Then the itinerary shows "Briancon" this stop 3h00 total 3h00, "Lago del Moncenisio" this stop 1h00 total 4h00,
  //   "Via del Sale" this stop 8h00 total 12h00 and "Casa Marco, Torino" this stop 2h00 total 14h00
  // And the Start shows no figures
  // And the figures are on each stop itself, not only when the pointer rests on it
});

test.fixme("A visit counts in its stop and in the total", async () => {
  // Given Marco has set a visit of 1h00 at "Briancon"
  // When Marco plans the route
  // Then "Briancon" shows this stop 4h00 and total 4h00
  // And "Lago del Moncenisio" shows total 5h00
});

test.fixme("A trail's time is the road to it and the trail itself", async () => {
  // Given the road to "Via del Sale" takes 1h30 and Marco has set its own time to 6h30
  // When Marco plans the route
  // Then "Via del Sale" shows this stop 8h00
});

test.fixme("The End's total is the route's total", async () => {
  // When Marco plans the route
  // Then the End's total equals the total time on the route card
});

test.fixme("A route planned before per-stop times shows what it has", async () => {
  // Given a route of TRIP stored before the per-stop times (W4: the run detail's per-stop times null)
  // When Marco opens it
  // Then its itinerary shows its stops with no figures, and no error
});

test.fixme("On a phone the figures sit under the stop's name", async () => {
  // Given Giulia has the planned route of TRIP open on her 390 px wide iPhone (AT_PHONE)
  // Then each stop shows its total and its time under its name, without sideways scrolling
  // And tapping a stop still shows it on the map
});

// ----------------------------------------------------------------------------------------- US-33
test.fixme("Each stint shows its own total, and the totals start again in each stint", async () => {
  // Given Marco has set a visit of 1h00 at "Briancon" and planned the route
  // When Marco starts a new stint at "Via del Sale" in "Split into stints" and saves
  // Then "Stint 1" reads "3 stops · stint total 5h00" and "Stint 2" reads "2 stops · stint total 10h00"
  // And "Via del Sale" shows total 8h00 and the End shows total 10h00
  // And the route card adds "· 2 stints"
  // And the trip list rows keep one line of the same height (ROW_HEIGHT_PX)
});

test.fixme("A stint of a single stop shows that stop's time as its total", async () => {
  // When Marco starts a new stint at "Via del Sale" and another at the End in "Split into stints" and saves
  // Then the stint holding only "Via del Sale" reads "1 stop · stint total 8h00"
});

test.fixme("The dialog shows the stops as the itinerary does and updates the totals while Marco edits", async () => {
  // Given the route of TRIP is planned
  // When Marco opens "Split into stints" under the itinerary
  // Then the dialog shows each stop with its total in bold and its time below, not as a table
  // And after he presses "+ Start new stint here" before "Via del Sale", the line "New stint starts here · ✕ join
  //   back" appears and "Stint 2" reads "stint total 10h00"
  // And the name of each stint shows "Stint 1", "Stint 2" until he types one
});

test.fixme("The dialog offers no new stint right after the Start", async () => {
  // Given the route of TRIP is planned
  // When Marco opens "Split into stints" under the itinerary
  // Then there is no "+ Start new stint here" between the Start and "Briancon"
  // And there is one between every two later stops
});

test.fixme("Cancelling the dialog changes nothing", async () => {
  // Given the route of TRIP is split into 2 stints
  // When Marco joins them back in "Split into stints" and presses Cancel
  // Then the itinerary still shows its 2 stints
  // And the button under the itinerary reads "Edit stints"
});

test.fixme("The button under the itinerary says whether the route has stints", async () => {
  // Given the route of TRIP is planned
  // Then the button under the itinerary reads "Split into stints"
  // And after Marco saves 2 stints it reads "Edit stints"
});

test.fixme("Marco is told before planning again that his stints will be cleared", async () => {
  // Given the route of TRIP is split into 2 stints
  // When the route becomes Out of date
  // Then it still shows its 2 stints
  // And beside "Plan the route" it reads "Your 2 stints will be cleared."
  // And no confirmation is asked when he plans the route again
});

test.fixme("Stints changed from another screen are told inside the dialog", async () => {
  // Given Marco has opened "Split into stints" while Giulia saves stints on her phone (a `page.request` PUT)
  // When Marco presses "Save stints"
  // Then the dialog says "The stints were changed elsewhere. Open them again." (role="alert")
  // And it shows the stints Giulia saved
});

test.fixme("Giulia reads the stints on her phone", async () => {
  // Given the route of TRIP is split into 2 stints with the first named "Alps run"
  // When Giulia opens it on her 390 px wide iPhone (AT_PHONE)
  // Then she reads "Alps run · 3 stops · stint total 4h00" and "Stint 2 · 2 stops · stint total 10h00" without
  //   sideways scrolling
});
