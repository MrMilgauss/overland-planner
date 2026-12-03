// Slice 07, real GPX import with trustworthy stats (US-11a, US-11b, US-12): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-07-real-gpx-import.feature, one test per scenario, named after it
// (DISTILL D403-D410). DELIVER step 16-07 wrote the bodies of the screens' tests; 16-08 those of Merge, the trip settings, own durations and visits;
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
// toolbar's settings button opens `TripSettingsDialog` (off-road speed, loop distance, gap warning); the itinerary
// counted an own duration and a visit in each stop's "this stop" (its "set by you" and "visit 2h00" line went with
// the detail line, D444), Your route's parts line "· stops 2h00".
//
// Files: the synthetic corpus of slices 07/08 (`steps/gpx_corpus.py`, D403), never the owner's files. DELIVER writes
// them for the browser from the same builders (or commits the few the specs need under tests/e2e/fixtures/) and seeds
// the trip through `page.request`, as trip-grid.spec.ts.
import { expect, test, type Locator, type Page } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import {
  AT_LAPTOP,
  AT_PHONE,
  ROW_HEIGHT_PX,
  anchorAt,
  gpxPath,
  openDetails,
  openRoute,
  openTrip,
  planFromPage,
  planOnce,
  rowHeights,
  seedTrip,
  tripList,
} from "./slices0708";

const ASSIETTA = "Strada dell'Assietta";
const SALE_1 = "Via del Sale · part 1";
const SALE_2 = "Via del Sale · part 2";
const HOME = "Casa Marco, Torino";
const tools = (page: Page): Locator =>
  page.getByRole("group", { name: "Trip list tools" });
const LOMBARDA_JUMP =
  "jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import";

test("The Add dialog shows what each GPX file brought", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP is open in Marco's desktop browser
  const trip = await seedTrip(page, testInfo, []);
  await openTrip(page, trip);
  // When he adds "assietta.gpx", "lombarda-glitch.gpx" and "notes.gpx" with "Add a GPX file"
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await page.getByRole("button", { name: /^Add a GPX file/ }).click();
  const dialog = page.getByRole("dialog");
  await dialog
    .getByLabel("GPX files")
    .setInputFiles(
      ["assietta.gpx", "lombarda-glitch.gpx", "notes.gpx"].map((file) =>
        gpxPath(testInfo, file),
      ),
    );
  await dialog.getByRole("button", { name: "Add 3 files" }).click();
  await expect(dialog).toHaveAccessibleName("Added 2 trails from 3 files");
  // Then the dialog lists "Strada dell'Assietta" with 34.2 km, +441 / -558 m and 2h17
  const entry = (name: string) =>
    dialog.getByRole("listitem").filter({ hasText: name });
  await expect(entry(ASSIETTA)).toContainText("34.2 km");
  await expect(entry(ASSIETTA)).toContainText("+441 / -558 m");
  await expect(entry(ASSIETTA)).toContainText("2h17");
  // And it lists "Colle della Lombarda" with the warning "lombarda-glitch.gpx: jump of 14.8 km between points 214 and
  //   215 - length includes this jump; fix the file and re-import"
  await expect(entry("Colle della Lombarda")).toContainText(
    `lombarda-glitch.gpx: ${LOMBARDA_JUMP}`,
  );
  // And it names "notes.gpx" with "notes.gpx is not a valid GPX file"
  await expect(entry("notes.gpx")).toContainText("Not added");
  await expect(entry("notes.gpx")).toContainText(
    "notes.gpx is not a valid GPX file",
  );
  // And its only button is "Done" (beside the dialog's Close)
  const buttons = await dialog.getByRole("button").allTextContents();
  expect(buttons.filter((text) => text !== "×")).toEqual(["Done"]);
  await dialog.getByRole("button", { name: "Done" }).click();
  await expect(dialog).toBeHidden();
  await expect(
    page.getByRole("button", { name: ASSIETTA, exact: true }),
  ).toBeVisible();
});

test("The name of a trail opens its details", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with "Strada dell'Assietta" is open in Marco's desktop browser
  const trip = await seedTrip(
    page,
    testInfo,
    ["assietta.gpx"],
    [["Briancon", 44.899, 6.643]],
  );
  await openTrip(page, trip);
  // When he clicks the name "Strada dell'Assietta" in the trip list
  const details = await openDetails(page, ASSIETTA);
  // Then its details show 34.2 km, FROM the north-east end (1,650 m) TO the south-west end (1,530 m), +441 / -558 m
  //   and "2h17"
  await expect(details).toContainText("34.2 km");
  await expect(details).toContainText(
    "FROM the north-east end (1,650 m) TO the south-west end (1,530 m)",
  );
  await expect(details).toContainText("+441 / -558 m");
  await expect(details).toContainText("2h17");
  // And the trip list rows keep one line of the same height (ROW_HEIGHT_PX)
  expect(await rowHeights(page)).toEqual([ROW_HEIGHT_PX, ROW_HEIGHT_PX]);
});

test("On a phone the details of a trail fit the screen", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  // Given Giulia has the trip TRIP with "Strada dell'Assietta" open on her 390 px wide iPhone (AT_PHONE)
  const trip = await seedTrip(page, testInfo, ["assietta.gpx"]);
  await openTrip(page, trip, AT_PHONE);
  // When she taps the name "Strada dell'Assietta"
  const details = await openDetails(page, ASSIETTA);
  // Then its details fit the screen without sideways scrolling
  const box = (await details.boundingBox())!;
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(AT_PHONE.width);
  const sideways = await details.evaluate((el) => [
    el.scrollWidth - el.clientWidth,
    document.documentElement.scrollWidth - document.documentElement.clientWidth,
  ]);
  expect(sideways).toEqual([0, 0]);
});

test("Merge waits in the Select bar and lists the parts in the order of the file", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with the two parts of "via-del-sale.gpx" is open in Marco's desktop browser
  const trip = await seedTrip(page, testInfo, ["via-del-sale.gpx"]);
  await openTrip(page, trip);
  // When he ticks "Via del Sale · part 2" and then "Via del Sale · part 1" and chooses "Merge"
  await page.getByRole("button", { name: "Select" }).click();
  const merge = tools(page).getByRole("button", { name: "Merge" });
  await expect(merge).toBeDisabled();
  await page.getByRole("checkbox", { name: `Select ${SALE_2}` }).check();
  await expect(merge).toBeDisabled();
  await page.getByRole("checkbox", { name: `Select ${SALE_1}` }).check();
  // (the bulk bar with Merge and the header with the settings button each stay one line at 390 px, no sideways scroll)
  await page.setViewportSize(AT_PHONE);
  expect(Math.round((await tools(page).boundingBox())!.height)).toBe(40);
  for (const control of [merge, page.getByRole("button", { name: "Done" })])
    await expect(control).toBeInViewport();
  const settings = page.getByRole("button", { name: "Trip settings" });
  const add = page.getByRole("button", { name: "Add", exact: true });
  expect(Math.round((await settings.boundingBox())!.y)).toBe(
    Math.round((await add.boundingBox())!.y),
  );
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
  await page.setViewportSize(AT_LAPTOP);
  await merge.click();
  // Then the dialog lists "Via del Sale · part 1" before "Via del Sale · part 2" and says "One trail, joined in the
  //   order of the file"
  const dialog = page.getByRole("dialog", {
    name: "Merge 2 parts into one trail",
  });
  await expect(dialog.getByRole("listitem")).toHaveText([
    new RegExp(`^${SALE_1}`),
    new RegExp(`^${SALE_2}`),
  ]);
  await expect(dialog).toContainText(
    "One trail, joined in the order of the file",
  );
  // And after "Merge" the trip list shows one row "Via del Sale"
  await dialog.getByRole("button", { name: "Merge" }).click();
  await expect(dialog).toBeHidden();
  await expect(tripList(page).getByRole("listitem")).toHaveCount(1);
  await expect(
    tripList(page).getByRole("button", { name: "Via del Sale", exact: true }),
  ).toBeVisible();
});

test("A refused merge is told inside the dialog", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with "Via del Sale · part 1" and "Strada dell'Assietta" is open in Marco's desktop browser
  const trip = await seedTrip(page, testInfo, [
    "via-del-sale.gpx",
    "assietta.gpx",
  ]);
  await openTrip(page, trip);
  const before = await tripList(page).getByRole("listitem").allTextContents();
  // When he ticks both and chooses "Merge"
  await page.getByRole("button", { name: "Select" }).click();
  await page.getByRole("checkbox", { name: `Select ${SALE_1}` }).check();
  await page.getByRole("checkbox", { name: `Select ${ASSIETTA}` }).check();
  await tools(page).getByRole("button", { name: "Merge" }).click();
  // Then the dialog says "Only segments of the same file can be merged"
  const dialog = page.getByRole("dialog", { name: "Can't merge these" });
  await expect(dialog).toContainText(
    "Only segments of the same file can be merged",
  );
  // And the trip list is unchanged
  await dialog.getByRole("button", { name: "OK" }).click();
  await expect(dialog).toBeHidden();
  expect(await tripList(page).getByRole("listitem").allTextContents()).toEqual(
    before,
  );
});

test("Marco sets the loop distance and the gap warning in the trip settings", async ({
  page,
}, testInfo) => {
  test.setTimeout(180_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP is open in Marco's desktop browser (with an up-to-date route)
  const trip = await seedTrip(
    page,
    testInfo,
    ["assietta.gpx"],
    [[HOME, 45.0703, 7.6869]],
  );
  await anchorAt(page, trip, HOME);
  await planOnce(page, trip);
  await openRoute(page, trip);
  await page.getByRole("button", { name: "Build the trip" }).click();
  // When he opens the trip settings and sets the loop distance to 100 m and the gap warning to 2 km
  await page.getByRole("button", { name: "Trip settings" }).click();
  let settings = page.getByRole("dialog", { name: "Trip settings" });
  await settings
    .getByLabel(/^A trail is a loop when its ends are within/)
    .fill("100");
  await settings
    .getByLabel(/^Warn about a gap between points longer than/)
    .fill("2");
  await settings.getByRole("button", { name: "Save" }).click();
  await expect(settings).toBeHidden();
  // Then the trip settings show off-road speed 15 km/h, loop distance 100 m and gap warning 2 km, each with its
  //   one-line explanation
  await page.getByRole("button", { name: "Trip settings" }).click();
  settings = page.getByRole("dialog", { name: "Trip settings" });
  const speed = settings.getByLabel(/^Off-road speed/);
  const loop = settings.getByLabel(
    /^A trail is a loop when its ends are within/,
  );
  const gap = settings.getByLabel(
    /^Warn about a gap between points longer than/,
  );
  await expect(speed).toHaveValue("15");
  await expect(loop).toHaveValue("100");
  await expect(gap).toHaveValue("2");
  await expect(speed).toHaveAccessibleDescription(
    "Default 15 km/h. Sets the estimate of every trail.",
  );
  await expect(loop).toHaveAccessibleDescription(
    "Default 200 m. 0 trails are loops now.",
  );
  await expect(gap).toHaveAccessibleDescription(
    "Default 5 km. Checked when a file is added.",
  );
  await settings.getByRole("button", { name: "Cancel" }).click();
  // And the route is not marked Out of date
  await expect(page.locator("[data-plan-state]")).not.toHaveText(/Out of date/);
});

test("Marco edits a trail in its details and the itinerary marks his own duration", async ({
  page,
}, testInfo) => {
  test.setTimeout(240_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the day trip TRIP with "Strada dell'Assietta" has an up-to-date route in Marco's desktop browser
  const trip = await seedTrip(
    page,
    testInfo,
    ["assietta.gpx"],
    [[HOME, 45.0703, 7.6869]],
  );
  await anchorAt(page, trip, HOME);
  await planOnce(page, trip);
  await openRoute(page, trip);
  await page.getByRole("button", { name: "Build the trip" }).click();
  // When he opens the details of "Strada dell'Assietta", sets difficulty "4 Very hard", the note "ford at km 12" and
  //   the duration "3:00", and saves
  let details = await openDetails(page, ASSIETTA);
  await details.getByLabel("Difficulty").selectOption({ label: "4 Very hard" });
  await details.getByLabel("Notes").fill("ford at km 12");
  await details.getByLabel("My duration").fill("3:00");
  await details.getByRole("button", { name: "Save" }).click();
  await expect(details).toBeHidden();
  // Then the details read "3h00, set by you; estimate 2h17"
  details = await openDetails(page, ASSIETTA);
  await expect(details).toContainText("3h00, set by you; estimate 2h17");
  await details.getByRole("button", { name: "Cancel" }).click();
  await expect(details).toBeHidden();
  // And the route is marked Out of date
  await expect(page.locator("[data-plan-state]")).toHaveText(/Out of date/);
  // And after he plans the route the itinerary counts his 3h00 in "Strada dell'Assietta"'s own time (D444: the line
  //   "3h00 off-road, set by you" under the name is gone with the detail line; the details say "set by you")
  await planFromPage(page);
  const ownTime = page
    .getByRole("list", { name: "Itinerary" })
    .getByRole("listitem")
    .filter({ hasText: ASSIETTA })
    .locator(".this-stop");
  await expect(ownTime).toHaveText(/^this stop \d+h\d\d$/);
  const [h, m] = (await ownTime.innerText())
    .replace("this stop ", "")
    .split("h")
    .map(Number);
  expect(h * 60 + m).toBeGreaterThanOrEqual(180);
});

test("A place's visit time shows on its stop and in the totals", async ({
  page,
}, testInfo) => {
  test.setTimeout(240_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the day trip TRIP with "Briancon" has an up-to-date route in Marco's desktop browser
  const trip = await seedTrip(
    page,
    testInfo,
    [],
    [
      [HOME, 45.0703, 7.6869],
      ["Briancon", 44.899, 6.643],
    ],
  );
  await anchorAt(page, trip, HOME);
  await planOnce(page, trip);
  await openRoute(page, trip);
  const totals = page.getByLabel("Totals");
  /** The total time of Your route's summary "{km} · {time}" (D444). */
  const totalTime = async (): Promise<string> =>
    (await totals.locator("strong").innerText()).split(" · ")[1];
  const before = await totalTime();
  // When he sets a visit of "2:00" in the details of "Briancon" and plans the route
  await page.getByRole("button", { name: "Build the trip" }).click();
  const details = await openDetails(page, "Briancon");
  await details.getByLabel("Visit time").fill("2:00");
  await details.getByRole("button", { name: "Save" }).click();
  await expect(details).toBeHidden();
  await planFromPage(page);
  // Then the stop "Briancon" counts the visit in its own time (D444: no "visit 2h00" line under the name)
  const ownTime = page
    .getByRole("list", { name: "Itinerary" })
    .getByRole("listitem")
    .filter({ hasText: "Briancon" })
    .locator(".this-stop");
  await expect(ownTime).toHaveText(/^this stop \d+h\d\d$/);
  const [h, m] = (await ownTime.innerText())
    .replace("this stop ", "")
    .split("h")
    .map(Number);
  expect(h * 60 + m).toBeGreaterThanOrEqual(120);
  // And the totals line shows "stops 2h00" and a total that includes it
  await expect(totals).toContainText("· stops 2h00");
  const minutes = (text: string | null): number => {
    const [h, m] = (text ?? "").split("h").map(Number);
    return h * 60 + m;
  };
  await expect
    .poll(async () => minutes(await totalTime()))
    .toBe(minutes(before) + 120);
});
