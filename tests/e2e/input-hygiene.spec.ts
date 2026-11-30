// Slice 08, backwards and broken trail data fixed or flagged (US-13, US-14): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-08-input-data-hygiene.feature, one test per scenario, named after
// it (DISTILL D403-D410). Every test is `test.fixme` until DELIVER step 16-09 writes its body and turns it into `test`;
// the Gherkin lines are kept in each body as the plan.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test) and webkit-iphone14 (390 px) against the
// packaged planner on PLANNER_URL, as trip-grid.spec.ts. A test meant for one width skips itself on the other.
//
// The screens (D399, owner sketch approved D402): "Reverse direction" in `TrackDetailsDialog` opens `ReverseDialog`:
// "{name} will be driven FROM the {side} end ({height} m) TO the {side} end ({height} m). Your route will be out of
// date." (the compass side alone when an end has no height; a loop: "{name} will be driven {turning}, starting and
// ending at the {side} end"), Reverse / Cancel, Cancel calls nothing. The history ("Reversed on ...") is in the
// details only, newest first. A warning is the row's status icon ("Check this: {first warning}", only when neither
// "Not reached" nor "Outside the road map" is shown) and a line with "Dismiss" in the details; a place added by Search
// or Coordinates closes the Add dialog as today (D375), its near-place warning on the row icon only. `RunWarnings`:
// the "Warnings" section of Your route, one line "{name}: {text}", hidden when empty or null.
//
// Files: the synthetic corpus of slices 07/08 (`steps/gpx_corpus.py`, D403), never the owner's files.
import { expect, test } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";

const AT_LAPTOP = { width: 1440, height: 900 };
const ROW_HEIGHT_PX = 44;
const TRIP = "Alpi Occidentali giugno 2027";
const LOMBARDA_JUMP =
  "jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import";

// Referenced by the bodies DELIVER writes; kept so the widths and words are decided once.
void AT_LAPTOP;
void ROW_HEIGHT_PX;
void TRIP;
void LOMBARDA_JUMP;
void expect;
void serveTheBaseMap;

test.fixme("The reverse dialog says which way the trail will be driven", async () => {
  // Given the trip TRIP with "Colle del Jafferau descent" is open in Marco's desktop browser
  // When he chooses "Reverse direction" in the details of "Colle del Jafferau descent"
  // Then the dialog says "Colle del Jafferau descent will be driven FROM the west end (2,800 m) TO the east end
  //   (1,030 m). Your route will be out of date."
  // And after "Reverse" the details say "FROM the west end (2,800 m) TO the east end (1,030 m)" and the history shows
  //   "Reversed on"
});

test.fixme("Cancelling the reverse dialog changes nothing", async () => {
  // Given the trip TRIP with "Colle del Jafferau descent" is open in Marco's desktop browser
  // When he chooses "Reverse direction" in the details of "Colle del Jafferau descent" and then "Cancel"
  // Then the details still say "FROM the east end (1,030 m) TO the west end (2,800 m)"
  // And the history has no new entry and the route is not marked Out of date (no reverse request was sent)
});

test.fixme("The reverse dialog of a loop states its new turning", async () => {
  // Given the trip TRIP with "Jafferau loop" is open in Marco's desktop browser
  // When he chooses "Reverse direction" in the details of "Jafferau loop"
  // Then the dialog says "Jafferau loop will be driven anticlockwise, starting and ending at the north end"
});

test.fixme("An end with no height is named by its compass side only", async () => {
  // Given the trip TRIP with "Maira-Varaita ridge" is open in Marco's desktop browser
  // When he chooses "Reverse direction" in the details of "Maira-Varaita ridge"
  // Then the dialog says "Maira-Varaita ridge will be driven FROM the east end TO the west end. Your route will be out
  //   of date."
});

test.fixme("A warning shows as the row's status icon and in the details with Dismiss", async () => {
  // Given the trip TRIP with "Colle della Lombarda" is open in Marco's desktop browser
  // When he points at the status icon of "Colle della Lombarda"
  // Then it says "Check this: " + LOMBARDA_JUMP
  // And after "Dismiss" in its details the row shows no warning icon and keeps one line (ROW_HEIGHT_PX)
});

test.fixme("A place added next to another closes the Add dialog and its row shows the warning", async () => {
  // Given the trip TRIP with "Briancon" is open in Marco's desktop browser
  // When he adds "Briancon centro" 30 m north of "Briancon" with "Enter coordinates"
  // Then the Add dialog closes
  // And the row "Briancon centro" shows the warning icon "Check this: Possible duplicate of 'Briancon' (30 m away)"
});

test.fixme("Your route lists its warnings, and shows no Warnings section when there are none", async () => {
  // Given the day trip TRIP with "Colle della Lombarda" has an up-to-date route in Marco's desktop browser
  // When he reads Your route
  // Then the Warnings section shows "Colle della Lombarda: " + LOMBARDA_JUMP
  // And a route of a trip without warnings shows no Warnings section
});
