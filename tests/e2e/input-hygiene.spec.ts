// Slice 08, backwards and broken trail data fixed or flagged (US-13, US-14): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-08-input-data-hygiene.feature, one test per scenario, named after
// it (DISTILL D403-D410). DELIVER step 16-07 wrote the bodies of the screens' tests; 16-08 that of Your route's Warnings (in the Check dialog since D441);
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
// or Coordinates closes the Add dialog as today (D375), its near-place warning on the row icon only. `CheckDialog`
// (D441, was RunWarnings): the box "Import warnings" of "Check before you go", one line "{name}: {text}".
//
// Files: the synthetic corpus of slices 07/08 (`steps/gpx_corpus.py`, D403), never the owner's files.
import { expect, test, type Page } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import {
  ROW_HEIGHT_PX,
  anchorAt,
  openDetails,
  openReverse,
  openRoute,
  openTrip,
  planOnce,
  rowOf,
  seedTrip,
} from "./slices0708";

const LOMBARDA_JUMP =
  "jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import";
const DESCENT = "Colle del Jafferau descent";

/** Every reverse request the page sends, counted from now. */
function reverseRequests(page: Page): string[] {
  const sent: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().endsWith("/reverse"))
      sent.push(request.url());
  });
  return sent;
}

test("The reverse dialog says which way the trail will be driven", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with "Colle del Jafferau descent" is open in Marco's desktop browser
  const trip = await seedTrip(page, testInfo, ["jafferau-descent.gpx"]);
  await openTrip(page, trip);
  // When he chooses "Reverse direction" in the details of "Colle del Jafferau descent"
  const reverse = await openReverse(page, DESCENT);
  // Then the dialog says "Colle del Jafferau descent will be driven FROM the west end (2,800 m) TO the east end
  //   (1,030 m). Your route will be out of date."
  await expect(reverse).toContainText(
    `${DESCENT} will be driven FROM the west end (2,800 m) TO the east end (1,030 m). Your route will be out of date.`,
  );
  // And after "Reverse" the details say "FROM the west end (2,800 m) TO the east end (1,030 m)" and the history shows
  //   "Reversed on"
  await reverse.getByRole("button", { name: "Reverse", exact: true }).click();
  await expect(reverse).toBeHidden();
  const details = page.getByRole("dialog", { name: DESCENT });
  await expect(details).toContainText(
    "FROM the west end (2,800 m) TO the east end (1,030 m)",
  );
  await details.getByRole("tab", { name: "History" }).click();
  await expect(details.getByRole("tabpanel")).toContainText("Reversed on");
});

test("Cancelling the reverse dialog changes nothing", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with "Colle del Jafferau descent" is open in Marco's desktop browser
  const trip = await seedTrip(page, testInfo, ["jafferau-descent.gpx"]);
  await openTrip(page, trip);
  const sent = reverseRequests(page);
  // When he chooses "Reverse direction" in the details of "Colle del Jafferau descent" and then "Cancel"
  const reverse = await openReverse(page, DESCENT);
  await reverse.getByRole("button", { name: "Cancel" }).click();
  await expect(reverse).toBeHidden();
  // Then the details still say "FROM the east end (1,030 m) TO the west end (2,800 m)"
  const details = page.getByRole("dialog", { name: DESCENT });
  await expect(details).toContainText(
    "FROM the east end (1,030 m) TO the west end (2,800 m)",
  );
  // And the history has no new entry and the route is not marked Out of date (no reverse request was sent)
  await details.getByRole("tab", { name: "History" }).click();
  await expect(details.getByRole("tabpanel")).not.toContainText("Reversed on");
  expect(sent).toEqual([]);
  const item = (await (
    await page.request.get(
      `/api/projects/${trip.id}/items/${trip.ids[DESCENT]}`,
    )
  ).json()) as { history: unknown[]; direction_version: number };
  expect(item.history).toEqual([]);
});

test("The reverse dialog of a loop states its new turning", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with "Jafferau loop" is open in Marco's desktop browser
  const trip = await seedTrip(page, testInfo, ["jafferau-loop.gpx"]);
  await openTrip(page, trip);
  // When he chooses "Reverse direction" in the details of "Jafferau loop"
  const reverse = await openReverse(page, "Jafferau loop");
  // Then the dialog says "Jafferau loop will be driven anticlockwise, starting and ending at the north end"
  await expect(reverse).toContainText(
    "Jafferau loop will be driven anticlockwise, starting and ending at the north end",
  );
});

test("An end with no height is named by its compass side only", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with "Maira-Varaita ridge" is open in Marco's desktop browser
  const trip = await seedTrip(page, testInfo, ["maira-varaita.gpx"]);
  await openTrip(page, trip);
  // When he chooses "Reverse direction" in the details of "Maira-Varaita ridge"
  const reverse = await openReverse(page, "Maira-Varaita ridge");
  // Then the dialog says "Maira-Varaita ridge will be driven FROM the east end TO the west end. Your route will be out
  //   of date."
  await expect(reverse).toContainText(
    "Maira-Varaita ridge will be driven FROM the east end TO the west end. Your route will be out of date.",
  );
});

test("A warning shows as the row's status icon and in the details with Dismiss", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with "Colle della Lombarda" is open in Marco's desktop browser
  const trip = await seedTrip(page, testInfo, ["lombarda-glitch.gpx"]);
  await openTrip(page, trip);
  // When he points at the status icon of "Colle della Lombarda"
  const row = rowOf(page, "Colle della Lombarda");
  const icon = row.getByRole("img", { name: /^Check this: / });
  await icon.hover();
  // Then it says "Check this: " + LOMBARDA_JUMP
  await expect(icon).toHaveAccessibleName(`Check this: ${LOMBARDA_JUMP}`);
  await expect(row.locator("[data-cell='status'] [role='tooltip']")).toHaveText(
    `Check this: ${LOMBARDA_JUMP}`,
  );
  // And after "Dismiss" in its details the row shows no warning icon and keeps one line (ROW_HEIGHT_PX)
  const details = await openDetails(page, "Colle della Lombarda");
  await details.getByRole("tab", { name: "Warnings" }).click();
  const panel = details.getByRole("tabpanel");
  await expect(panel).toContainText(LOMBARDA_JUMP);
  await panel.getByRole("button", { name: "Dismiss" }).click();
  await expect(panel).not.toContainText(LOMBARDA_JUMP);
  await details.getByRole("button", { name: "Cancel" }).click();
  await expect(details).toBeHidden();
  await expect(icon).toHaveCount(0);
  expect(Math.round((await row.boundingBox())!.height)).toBe(ROW_HEIGHT_PX);
});

test("A place added next to another closes the Add dialog and its row shows the warning", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the trip TRIP with "Briancon" is open in Marco's desktop browser
  const trip = await seedTrip(
    page,
    testInfo,
    [],
    [["Briancon", 44.899, 6.643]],
  );
  await openTrip(page, trip);
  // When he adds "Briancon centro" 30 m north of "Briancon" with "Enter coordinates"
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await page.getByRole("button", { name: /^Enter coordinates/ }).click();
  const form = page.getByRole("form", { name: "Enter coordinates" });
  await form.getByLabel("Name").fill("Briancon centro");
  await form.getByLabel("Latitude").fill("44.89927");
  await form.getByLabel("Longitude").fill("6.643");
  await form.getByRole("button", { name: "Add" }).click();
  // Then the Add dialog closes
  await expect(page.getByRole("dialog")).toBeHidden();
  // And the row "Briancon centro" shows the warning icon "Check this: Possible duplicate of 'Briancon' (30 m away)"
  await expect(
    rowOf(page, "Briancon centro").getByRole("img", {
      name: "Check this: Possible duplicate of 'Briancon' (30 m away)",
    }),
  ).toBeVisible();
});

test("Your route lists its warnings in the Check dialog, and a clean plan has no Check button", async ({
  page,
}, testInfo) => {
  test.setTimeout(240_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  // Given the day trip TRIP with "Colle della Lombarda" has an up-to-date route in Marco's desktop browser
  const home: [string, number, number][] = [
    ["Casa Marco, Torino", 45.0703, 7.6869],
  ];
  const trip = await seedTrip(page, testInfo, ["lombarda-glitch.gpx"], home);
  await anchorAt(page, trip, "Casa Marco, Torino");
  await planOnce(page, trip);
  await openRoute(page, trip);
  // When he presses "⚠ N" on Your route's title row (D441, D444)
  const check = page.getByRole("button", {
    name: /^Check before you go, \d+$/,
  });
  expect((await check.boundingBox())!.height).toBeGreaterThanOrEqual(44);
  await check.click();
  // Then "Check before you go" has the box "Import warnings" with "Colle della Lombarda: " + LOMBARDA_JUMP
  const dialog = page.getByRole("dialog", { name: "Check before you go" });
  await expect(dialog.getByRole("button", { name: "Close" })).toBeFocused();
  const warnings = dialog.getByRole("group", { name: "Import warnings" });
  await expect(warnings.getByRole("listitem")).toHaveText([
    `Colle della Lombarda: ${LOMBARDA_JUMP}`,
  ]);
  await expect(check).toContainText(
    String(await dialog.getByRole("group").count()),
  );
  await dialog.getByRole("button", { name: "Close" }).click();
  await expect(page.getByText("Warnings", { exact: true })).toHaveCount(0);
  // (a retrace on the route adds the box "1 road to check on the ground", counted too: slice 06b, D460)
  // And a clean route of a trip without warnings (on real roads, W4: its detail read once and rewritten, nothing to
  //   check on the ground on any stop) has no Check
  const clean = await seedTrip(page, testInfo, ["assietta.gpx"], home);
  await anchorAt(page, clean, "Casa Marco, Torino");
  await planOnce(page, clean);
  const [run] = (await (
    await page.request.get(`/api/projects/${clean.id}/plan-runs`)
  ).json()) as { id: string }[];
  const real = (await (
    await page.request.get(`/api/plan-runs/${run.id}`)
  ).json()) as Record<string, unknown> & { stops: object[] };
  const stops = real.stops.map((stop) => ({ ...stop, check: null }));
  await page.route(new RegExp(`/api/plan-runs/${run.id}$`), (route) =>
    route.fulfill({ json: { ...real, stops, estimate: false } }),
  );
  await openRoute(page, clean);
  await expect(page.getByLabel("Totals")).toBeVisible();
  await expect(check).toHaveCount(0);
});
