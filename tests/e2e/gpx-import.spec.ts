// Slice 07, real GPX import with trustworthy stats (US-11a, US-11b, US-12): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-07-real-gpx-import.feature, one test per scenario, named after it
// (DISTILL D403-D410). Every test is `test.fixme` until DELIVER step 16-09 writes its body and turns it into `test`;
// the Gherkin lines are kept in each body as the plan.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test) and webkit-iphone14 (390 px) against the
// packaged planner on PLANNER_URL, as trip-grid.spec.ts. A test meant for one width skips itself on the other.
//
// The screens (D399, owner sketch approved D402): "Add a GPX file" in the Add dialog (D375) ends on a result step
// (`ImportResult`) listing per trail its name, length, climb, duration, Loop and warnings ("{file}: {warning}") and per
// refused file its reason, with "Done" as its only button; the row name is a button opening `TrackDetailsDialog` /
// `PlaceDetailsDialog` (rows stay one 44 px line, D343); "Merge" joins the Select bulk bar for 2 or more trails
// (`MergeDialog`: parts in file order, "One trail, joined in the order of the file", refusals inside it); the trip
// toolbar's settings button opens `TripSettingsDialog` (off-road speed, loop distance, gap warning); the itinerary marks
// an own duration "set by you" and a visit "visit 2h00", the totals line "stops 2h00".
//
// Files: the synthetic corpus of slices 07/08 (`steps/gpx_corpus.py`, D403), never the owner's files. DELIVER writes
// them for the browser from the same builders (or commits the few the specs need under tests/e2e/fixtures/) and seeds
// the trip through `page.request`, as trip-grid.spec.ts.
import { expect, test } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";

const AT_LAPTOP = { width: 1440, height: 900 };
const AT_PHONE = { width: 390, height: 844 };
const ROW_HEIGHT_PX = 44;
const TRIP = "Alpi Occidentali giugno 2027";

// Referenced by the bodies DELIVER writes; kept so the widths and words are decided once.
void AT_LAPTOP;
void AT_PHONE;
void ROW_HEIGHT_PX;
void TRIP;
void expect;
void serveTheBaseMap;

test.fixme("The Add dialog shows what each GPX file brought", async () => {
  // Given the trip TRIP is open in Marco's desktop browser
  // When he adds "assietta.gpx", "lombarda-glitch.gpx" and "notes.gpx" with "Add a GPX file"
  // Then the dialog lists "Strada dell'Assietta" with 34.2 km, +441 / -558 m and 2h17
  // And it lists "Colle della Lombarda" with the warning "lombarda-glitch.gpx: jump of 14.8 km between points 214 and
  //   215 - length includes this jump; fix the file and re-import"
  // And it names "notes.gpx" with "notes.gpx is not a valid GPX file"
  // And its only button is "Done"
});

test.fixme("The name of a trail opens its details", async () => {
  // Given the trip TRIP with "Strada dell'Assietta" is open in Marco's desktop browser
  // When he clicks the name "Strada dell'Assietta" in the trip list
  // Then its details show 34.2 km, FROM the north-east end (1,650 m) TO the south-west end (1,530 m), +441 / -558 m
  //   and "2h17"
  // And the trip list rows keep one line of the same height (ROW_HEIGHT_PX)
});

test.fixme("On a phone the details of a trail fit the screen", async () => {
  // Given Giulia has the trip TRIP with "Strada dell'Assietta" open on her 390 px wide iPhone (AT_PHONE)
  // When she taps the name "Strada dell'Assietta"
  // Then its details fit the screen without sideways scrolling
});

test.fixme("Merge waits in the Select bar and lists the parts in the order of the file", async () => {
  // Given the trip TRIP with the two parts of "via-del-sale.gpx" is open in Marco's desktop browser
  // When he ticks "Via del Sale · part 2" and then "Via del Sale · part 1" and chooses "Merge"
  // Then the dialog lists "Via del Sale · part 1" before "Via del Sale · part 2" and says "One trail, joined in the
  //   order of the file"
  // And after "Merge" the trip list shows one row "Via del Sale"
});

test.fixme("A refused merge is told inside the dialog", async () => {
  // Given the trip TRIP with "Via del Sale · part 1" and "Strada dell'Assietta" is open in Marco's desktop browser
  // When he ticks both and chooses "Merge"
  // Then the dialog says "Only segments of the same file can be merged"
  // And the trip list is unchanged
});

test.fixme("Marco sets the loop distance and the gap warning in the trip settings", async () => {
  // Given the trip TRIP is open in Marco's desktop browser
  // When he opens the trip settings and sets the loop distance to 100 m and the gap warning to 2 km
  // Then the trip settings show off-road speed 15 km/h, loop distance 100 m and gap warning 2 km, each with its
  //   one-line explanation
  // And the route is not marked Out of date
});

test.fixme("Marco edits a trail in its details and the itinerary marks his own duration", async () => {
  // Given the day trip TRIP with "Strada dell'Assietta" has an up-to-date route in Marco's desktop browser
  // When he opens the details of "Strada dell'Assietta", sets difficulty "4 Very hard", the note "ford at km 12" and
  //   the duration "3:00", and saves
  // Then the details read "3h00, set by you; estimate 2h17"
  // And the route is marked Out of date
  // And after he plans the route the itinerary shows "Strada dell'Assietta" with 3h00 marked "set by you"
});

test.fixme("A place's visit time shows on its stop and in the totals", async () => {
  // Given the day trip TRIP with "Briancon" has an up-to-date route in Marco's desktop browser
  // When he sets a visit of "2:00" in the details of "Briancon" and plans the route
  // Then the stop "Briancon" shows "visit 2h00"
  // And the totals line shows "stops 2h00" and a total that includes it
});
