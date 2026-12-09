// Slice 11, device-ready GPX files and deleting a trip (US-18a, US-18b, FR-10.4, US-34): the Playwright @ui scenarios
// of tests/acceptance/overland_route_planner_mvp/slice-11-device-ready-gpx.feature, one test per scenario, named after
// it (DISTILL D545-D553). The Gherkin lines are kept in each body as its steps. The export tests run since 20-04, the
// delete tests since 20-06.
// "The stint totals add up to the route total" is a Vitest example of web/src/lib/stintLayout.test.ts (20-04).
//
// Runs in CI job 7 on chromium (1440 x 900 set per test) and webkit-iphone14 (390 px) against the packaged planner on
// PLANNER_URL. A test meant for one width skips itself on the other.
//
// The screens (owner sketch, D528; DESIGN D536, D537, D540):
// - "Export GPX" is a button (it was a link): with stints it opens the dialog "Export GPX", whose list holds "Whole
//   trip · N stops · km · time" and one row per stint "<stint name> · N stops · km · time" (plus "N to check" when
//   any), the stint's colour band, its file name under it and its own "Download" button; without stints it downloads
//   the whole-trip file at once, reading "Preparing the file…" while waiting. A refusal is a red line
//   (role="alert") under "Export GPX" or under its row; no file is saved.
// - Each row of the Projects list ends with a bin button named "Delete <trip>" with the tooltip "Delete trip"; the
//   dialog 'Delete "<trip>"?' says what goes and what stays, Cancel has the focus, "Delete trip" is the danger button,
//   and a refusal is a red line inside the dialog.
//
// Data: synthetic places of the persona trip (D380), never the owner's files. Every project is made and deleted by
// ./demoProjects.ts (names "__demo ...", D541), the spec's own projects deleted in afterAll. The refusals the
// offline road map of job 7 cannot give (road shapes missing, road map changed, a plan still running) are rewritten
// inside Playwright (waiver W4): the planner's own answer is replaced for that one address only.
import {
  expect,
  test,
  type Download,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import {
  createDemoProject,
  deleteDemoProject,
  type Project,
} from "./demoProjects";
import { AT_LAPTOP, AT_PHONE, planOnce, type Seeded } from "./slices0708";

const CASA = "Casa Marco, Torino";
const BRIANCON = "Briancon";
const MONCENISIO = "Lago del Moncenisio";
const VIA_DEL_SALE = "Via del Sale";
const PLACES: [string, number, number][] = [
  [CASA, 45.0703, 7.6869],
  [BRIANCON, 44.8986, 6.6435],
  [MONCENISIO, 45.2333, 6.9333],
  [VIA_DEL_SALE, 44.4, 7.55],
];
const ISLAND: [string, number, number] = ["Isola del Giglio", 42.36, 10.901];
const SHAPES_REFUSED =
  "Road shapes could not be fetched from the routing engine - export not possible right now. Try again later.";
const MAP_CHANGED =
  "The road map changed since this plan. Plan the route again to export it.";
const planning = (trip: string): string =>
  `${trip} is planning a route right now. Wait until the plan ends, then delete it.`;

type Run = { id: string; number: number; status: string };
type Listed = { stint: number | null; name: string | null; file_name: string };

const made: string[] = [];
test.afterAll(async ({ request }) => {
  for (const id of made.splice(0)) await deleteDemoProject(request, id);
});

// ============================================================================================ helpers
/** A demo trip holding `places`, Start and End at CASA. */
async function seed(
  page: Page,
  testInfo: TestInfo,
  label: string,
  places = PLACES,
): Promise<Seeded & Project> {
  const project = await createDemoProject(
    page.request,
    `device gpx ${label} (${testInfo.project.name} ${Date.now()})`,
  );
  made.push(project.id);
  const ids: Record<string, string> = {};
  for (const [name, lat, lon] of places) {
    const answer = await page.request.post(`/api/projects/${project.id}/pois`, {
      data: { name, lat, lon },
    });
    expect(answer.status()).toBe(201);
    ids[name] = ((await answer.json()) as { id: string }).id;
  }
  const anchored = await page.request.put(
    `/api/projects/${project.id}/anchors`,
    { data: { start_item_id: ids[CASA], end_item_id: ids[CASA] } },
  );
  expect(anchored.ok()).toBe(true);
  return { ...project, ids };
}

async function latestRun(page: Page, trip: Seeded): Promise<Run> {
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as Run[];
  return runs.reduce((a, b) => (b.number > a.number ? b : a));
}

/** The trip planned once, cut after its third row into "Stint 1" and "Stint 2" (a real PUT). */
async function cutIntoTwoStints(
  page: Page,
  testInfo: TestInfo,
  label: string,
): Promise<{ trip: Seeded & Project; run: Run }> {
  await serveTheBaseMap(page, testInfo);
  const trip = await seed(page, testInfo, label);
  await planOnce(page, trip);
  const run = await latestRun(page, trip);
  const saved = await page.request.put(`/api/plan-runs/${run.id}/stints`, {
    data: {
      expected_version: 0,
      items: [
        { starts_at: 0, name: null },
        { starts_at: 3, name: null },
      ],
    },
  });
  expect(saved.status()).toBe(200);
  return { trip, run };
}

async function openRoute(page: Page, trip: Seeded): Promise<void> {
  await page.goto(`/#/projects/${trip.id}`);
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible();
}

const exportButton = (page: Page): Locator =>
  page.getByRole("button", { name: "Export GPX", exact: true });
const exportDialog = (page: Page): Locator =>
  page.getByRole("dialog", { name: "Export GPX" });
const exportRow = (dialog: Locator, name: string): Locator =>
  dialog.getByRole("listitem").filter({ hasText: name });

async function openExportList(page: Page, trip: Seeded): Promise<Locator> {
  await openRoute(page, trip);
  await exportButton(page).click();
  const dialog = exportDialog(page);
  await expect(dialog).toBeVisible();
  return dialog;
}

async function listedFiles(page: Page, run: Run): Promise<Listed[]> {
  const answer = await page.request.get(`/api/plan-runs/${run.id}/exports`);
  expect(answer.status()).toBe(200);
  return ((await answer.json()) as { files: Listed[] }).files;
}

/** W4: the planner's answer at `address` (GET) replaced by the refusal `code`, `message` with `status`. */
async function refuse(
  page: Page,
  address: RegExp,
  status: number,
  code: string,
  message: string,
): Promise<void> {
  await page.route(address, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ status, json: { code, message } })
      : route.continue(),
  );
}

/** W4, as consideration-list.spec.ts and compromise-legs.spec.ts: the offline road map of job 7 reaches the island
 * (CI run 48191635370 planned it "ready"), so the trip's only run is answered Failed `unreachable`, naming it. The trip
 * is never planned for real: it has no earlier route. */
async function failedOnTheIsland(page: Page, trip: Seeded): Promise<void> {
  const items = (await (
    await page.request.get(`/api/projects/${trip.id}/items`)
  ).json()) as { id: string; name: string; type: string }[];
  const failed = {
    id: "failed-run",
    number: 1,
    status: "failed",
    created_at: "2026-12-09T08:15:00+00:00",
    stale: false,
  };
  const island = ISLAND[0];
  await page.route(/\/api\/projects\/[^/]+\/plan-runs$/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: [failed] })
      : route.continue(),
  );
  await page.route(/\/api\/plan-runs\/failed-run$/, (route) =>
    route.fulfill({
      json: {
        ...failed,
        project_id: trip.id,
        failure_reason: "unreachable",
        stops: [],
        totals: null,
        estimate: true,
        messages: [`'${island}' cannot be connected to any other stop.`],
        report: {
          reason: "unreachable",
          items: [island],
          unconfirmed_legs: null,
          considered: items.map((item) => ({
            item_id: item.id,
            name: item.name,
            type: item.type,
            status: item.name === island ? "failed" : "included",
            positions: [],
            reason: item.name === island ? "unreachable" : null,
          })),
        },
      },
    }),
  );
}

/** The browser saves the file under the planner's name; Playwright's WebKit on Linux turns its spaces into "_" in
 * `suggestedFilename` (CI run 48191635370), so on webkit only the name is compared with that rule, as
 * `expectSavedAs` of trip-workflow.spec.ts. */
function expectSavedAs(
  download: Download,
  served: string | undefined,
  testInfo: TestInfo,
): void {
  expect(served, "the file name the planner lists").toBeDefined();
  const onWebkit = testInfo.project.name.startsWith("webkit");
  expect(download.suggestedFilename()).toBe(
    onWebkit ? served!.replaceAll(" ", "_") : served,
  );
}

/** Fails the test if a download starts while `act` runs. */
async function noDownloadDuring(
  page: Page,
  act: () => Promise<void>,
): Promise<void> {
  const saved: Download[] = [];
  const onDownload = (d: Download): void => void saved.push(d);
  page.on("download", onDownload);
  await act();
  await page.waitForTimeout(1_000);
  page.off("download", onDownload);
  expect(saved.map((d) => d.suggestedFilename())).toEqual([]);
}

const tripRow = (page: Page, name: string): Locator =>
  page
    .getByRole("listitem")
    .filter({ has: page.getByRole("link", { name, exact: true }) });

async function openTrips(page: Page): Promise<void> {
  await page.setViewportSize(AT_LAPTOP);
  await page.goto("/#/");
  await expect(
    page.getByRole("heading", { name: "Projects", exact: true }),
  ).toBeVisible();
}

async function openDeleteDialog(page: Page, name: string): Promise<Locator> {
  await openTrips(page);
  await tripRow(page, name)
    .getByRole("button", { name: `Delete ${name}` })
    .click();
  const dialog = page.getByRole("dialog", { name: `Delete "${name}"?` });
  await expect(dialog).toBeVisible();
  return dialog;
}

function laptopOnly(testInfo: TestInfo): void {
  test.skip(testInfo.project.name !== "chromium", "laptop width only");
}

// ============================================================================================ the export list
test("The export list shows the whole trip and each stint with its file", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco has cut his route into two stints
  const { trip, run } = await cutIntoTwoStints(page, testInfo, "list");
  // When Marco presses "Export GPX"
  const dialog = await openExportList(page, trip);
  // Then a list titled "Export GPX" shows "Whole trip · 5 stops · km · time" and one row per stint,
  // "Stint 1 · 3 stops · km · time" and "Stint 2 · 2 stops · km · time"
  const rows = dialog.getByRole("listitem");
  await expect(rows).toHaveCount(3);
  await expect(rows.nth(0)).toContainText(
    /Whole trip · 5 stops · [\d.]+ km · \d+h\d\d/,
  );
  await expect(rows.nth(1)).toContainText(
    /Stint 1 · 3 stops · [\d.]+ km · \d+h\d\d/,
  );
  await expect(rows.nth(2)).toContainText(
    /Stint 2 · 2 stops · [\d.]+ km · \d+h\d\d/,
  );
  // And each stint row has the colour band of its stint on Your route and its file name under it
  const files = await listedFiles(page, run);
  for (const [index, file] of files.entries())
    await expect(rows.nth(index)).toContainText(file.file_name);
  for (const k of [1, 2]) {
    const band = rows.nth(k).locator(".band");
    await expect(band).toBeVisible();
    const inList = await band.evaluate(
      (e) => getComputedStyle(e).backgroundColor,
    );
    await page.keyboard.press("Escape");
    // the k-th stint of Your route: the band is the stint's own list item (Itinerary.svelte), whose stops are
    // nested list items too, so it is found by its class rather than as the k-th list item
    const onRoute = await page
      .getByRole("list", { name: "Itinerary" })
      .locator(":scope > li.band")
      .nth(k - 1)
      .evaluate((e) => getComputedStyle(e).backgroundColor);
    expect(inList).toBe(onRoute);
    await exportButton(page).click();
  }
  // And each row has its own Download button
  for (const index of [0, 1, 2])
    await expect(
      rows.nth(index).getByRole("button", { name: "Download" }),
    ).toHaveCount(1);
});

test("Each row of the export list downloads its own file", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco has opened the export list of a route cut into two stints
  const { trip, run } = await cutIntoTwoStints(page, testInfo, "download");
  const dialog = await openExportList(page, trip);
  // When Marco presses Download on "Stint 2"
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    exportRow(dialog, "Stint 2")
      .getByRole("button", { name: "Download" })
      .click(),
  ]);
  // Then the browser saves the file named as listed under "Stint 2"
  const listed = (await listedFiles(page, run)).find((f) => f.stint === 2);
  expectSavedAs(download, listed?.file_name, testInfo);
  // And the list stays open for the next file
  await expect(dialog).toBeVisible();
  await expect(
    exportRow(dialog, "Stint 1").getByRole("button", { name: "Download" }),
  ).toBeEnabled();
});

test("A route without stints downloads the whole trip at once", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco's route has no stints
  await serveTheBaseMap(page, testInfo);
  const trip = await seed(page, testInfo, "no stints");
  await planOnce(page, trip);
  await openRoute(page, trip);
  // When Marco presses "Export GPX"
  await page.route(/\/api\/plan-runs\/[^/]+\/export\.gpx$/, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1_500));
    await route.continue();
  });
  const downloading = page.waitForEvent("download");
  await exportButton(page).click();
  // Then "Export GPX" reads "Preparing the file…" until the file is ready
  await expect(page.getByText("Preparing the file…")).toBeVisible();
  // And the browser saves the whole-trip file, with no list in between
  const download = await downloading;
  const whole = (await listedFiles(page, await latestRun(page, trip))).find(
    (f) => f.stint === null,
  );
  expectSavedAs(download, whole?.file_name, testInfo);
  // the trip's own name holds "no stints": only a stint suffix would mean a stint file
  expect(download.suggestedFilename()).not.toMatch(/[ _]stint[ _]\d+/);
  await expect(exportDialog(page)).toHaveCount(0);
  await expect(page.getByText("Preparing the file…")).toHaveCount(0);
});

test("A refused export shows a red line and saves no file", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco's route has no stints and the road shapes cannot be fetched
  await serveTheBaseMap(page, testInfo);
  const trip = await seed(page, testInfo, "shapes refused");
  await planOnce(page, trip);
  await refuse(
    page,
    /\/api\/plan-runs\/[^/]+\/export\.gpx$/,
    503,
    "road_shapes_unavailable",
    SHAPES_REFUSED,
  );
  await openRoute(page, trip);
  await noDownloadDuring(page, async () => {
    // When Marco presses "Export GPX"
    await exportButton(page).click();
    // Then a red line under "Export GPX" reads "Road shapes could not be fetched ..."
    await expect(page.getByRole("alert")).toHaveText(SHAPES_REFUSED);
  });
  // And no file is saved (checked by noDownloadDuring)
});

test("A refused stint file shows its red line under its own row", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco has opened the export list of a route cut into two stints
  const { trip, run } = await cutIntoTwoStints(page, testInfo, "stint refused");
  // And the planner refuses the file of stint 2 because the road map changed
  await refuse(
    page,
    new RegExp(`/api/plan-runs/${run.id}/stints/2/export\\.gpx$`),
    409,
    "road_map_changed",
    MAP_CHANGED,
  );
  const dialog = await openExportList(page, trip);
  await noDownloadDuring(page, async () => {
    // When Marco presses Download on "Stint 2"
    await exportRow(dialog, "Stint 2")
      .getByRole("button", { name: "Download" })
      .click();
    // Then a red line under the row of "Stint 2" reads "The road map changed since this plan. ..."
    await expect(exportRow(dialog, "Stint 2").getByRole("alert")).toHaveText(
      MAP_CHANGED,
    );
  });
  // And no file is saved, and the other rows can still be downloaded
  await expect(exportRow(dialog, "Stint 1").getByRole("alert")).toHaveCount(0);
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    exportRow(dialog, "Stint 1")
      .getByRole("button", { name: "Download" })
      .click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/stint 1/);
});

test("A failed plan offers no Export GPX", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  await page.setViewportSize(AT_LAPTOP);
  // Given the latest plan of Marco's trip failed and the trip has no earlier route
  await serveTheBaseMap(page, testInfo);
  const trip = await seed(page, testInfo, "failed", [PLACES[0], ISLAND]);
  await failedOnTheIsland(page, trip);
  // When Marco looks at Couldn't plan
  await page.goto(`/#/projects/${trip.id}`);
  await expect(page.locator("[data-plan-state]")).toHaveText(/Couldn't plan/);
  // Then no "Export GPX" is offered there
  await expect(page.getByRole("button", { name: "Export GPX" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Export GPX" })).toHaveCount(0);
});

test("An earlier plan exports its own stint files", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  await page.setViewportSize(AT_LAPTOP);
  // Given an earlier plan of Marco's trip was cut into two stints and the trip has been planned again since
  const { trip, run: earlier } = await cutIntoTwoStints(
    page,
    testInfo,
    "earlier",
  );
  const planAgain = await page.request.post(
    `/api/projects/${trip.id}/plan-runs?ignore_memo=true`,
  );
  expect(planAgain.status()).toBe(202);
  await expect
    .poll(async () => (await latestRun(page, trip)).number, {
      timeout: 120_000,
    })
    .toBeGreaterThan(earlier.number);
  // And Marco has opened that plan from History (rows newest first: the earlier plan is the second; selected by its
  // date-time label, never by a number, D491)
  await openRoute(page, trip);
  await page.getByRole("button", { name: "History", exact: true }).click();
  const history = page.getByRole("dialog", { name: "Plan history" });
  const row = history.getByRole("listitem").nth(1);
  const when = ((await row.locator(".when").textContent()) ?? "").trim();
  expect(when, "the earlier plan's date and time").not.toBe("");
  await row.getByRole("button").click();
  await expect(
    page.getByRole("heading", { name: `Plan of ${when}`, exact: true }),
  ).toBeVisible();
  // When Marco presses "Export GPX"
  await exportButton(page).click();
  // Then the list shows that plan's two stints, with its own file names
  const dialog = exportDialog(page);
  for (const file of await listedFiles(page, earlier))
    await expect(dialog).toContainText(file.file_name);
  await expect(dialog.getByRole("listitem")).toHaveCount(3);
});

test("Giulia downloads a stint file on her phone", async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== "webkit-iphone14", "phone width only");
  await page.setViewportSize(AT_PHONE);
  // Given Giulia has opened the export list of the route cut into two stints on her phone
  const { trip, run } = await cutIntoTwoStints(page, testInfo, "phone");
  const dialog = await openExportList(page, trip);
  // When Giulia presses Download on "Stint 2"
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    exportRow(dialog, "Stint 2")
      .getByRole("button", { name: "Download" })
      .click(),
  ]);
  // Then her phone saves the stint file under its listed name
  const listed = (await listedFiles(page, run)).find((f) => f.stint === 2);
  expectSavedAs(download, listed?.file_name, testInfo);
  // And nothing on the export list is wider than her screen
  const widest = await dialog.evaluate((root) =>
    Math.max(
      ...[root, ...root.querySelectorAll("*")].map(
        (e) => e.getBoundingClientRect().right,
      ),
    ),
  );
  expect(widest).toBeLessThanOrEqual(AT_PHONE.width);
});

// ============================================================================================ deleting a trip
test("Each trip in the list has a bin to delete it", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco has two trips
  const first = await seed(page, testInfo, "bin one", [PLACES[0]]);
  const second = await seed(page, testInfo, "bin two", [PLACES[0]]);
  // When Marco looks at the list of his trips
  await openTrips(page);
  // Then each row ends with a bin button named "Delete <trip>" with the tooltip "Delete trip"
  for (const trip of [first, second]) {
    const bin = tripRow(page, trip.name).getByRole("button", {
      name: `Delete ${trip.name}`,
    });
    await expect(bin).toHaveCount(1);
    await expect(bin).toHaveAttribute("title", "Delete trip");
  }
});

test("The delete dialog says what goes and what stays, with Cancel first", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco has a trip with 4 places and 1 plan cut into two stints
  const { trip } = await cutIntoTwoStints(page, testInfo, "dialog");
  // When Marco presses the bin of that trip
  const dialog = await openDeleteDialog(page, trip.name);
  // Then a dialog titled 'Delete "<trip>"?' says its 4 places, its trails and its 1 plan go, with their History and
  // stints
  await expect(dialog).toContainText("4 places");
  await expect(dialog).toContainText("trails");
  await expect(dialog).toContainText("1 plan");
  await expect(dialog).toContainText("History");
  await expect(dialog).toContainText("stints");
  // And it says "Roads the planner already knows stay: other trips use them too." and "This cannot be undone."
  await expect(dialog).toContainText(
    "Roads the planner already knows stay: other trips use them too.",
  );
  await expect(dialog).toContainText("This cannot be undone.");
  // And Cancel has the focus, and "Delete trip" is the danger button
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();
  await expect(dialog.getByRole("button", { name: "Delete trip" })).toHaveClass(
    /danger/,
  );
});

test("Cancel keeps the trip", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco has opened the delete dialog of a trip
  const trip = await seed(page, testInfo, "cancel", [PLACES[0]]);
  const dialog = await openDeleteDialog(page, trip.name);
  // When Marco presses Cancel
  await dialog.getByRole("button", { name: "Cancel" }).click();
  // Then the dialog closes and the trip is still in the list
  await expect(dialog).toHaveCount(0);
  await expect(tripRow(page, trip.name)).toHaveCount(1);
  expect((await page.request.get(`/api/projects/${trip.id}`)).status()).toBe(
    200,
  );
});

test("Deleting removes the trip from the list", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco has opened the delete dialog of a trip
  const other = await seed(page, testInfo, "kept", [PLACES[0]]);
  const trip = await seed(page, testInfo, "deleted", [PLACES[0]]);
  const dialog = await openDeleteDialog(page, trip.name);
  // When Marco presses "Delete trip"
  await dialog.getByRole("button", { name: "Delete trip" }).click();
  // Then the dialog closes and the trip's row is gone from the list
  await expect(dialog).toHaveCount(0);
  await expect(tripRow(page, trip.name)).toHaveCount(0);
  expect((await page.request.get(`/api/projects/${trip.id}`)).status()).toBe(
    404,
  );
  // And the other trips are still there
  await expect(tripRow(page, other.name)).toHaveCount(1);
});

test("A trip being planned is not deleted, and the dialog says why", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco has opened the delete dialog of a trip whose route is being planned
  const trip = await seed(page, testInfo, "planning", [PLACES[0]]);
  await page.route(new RegExp(`/api/projects/${trip.id}$`), (route) =>
    route.request().method() === "DELETE"
      ? route.fulfill({
          status: 409,
          json: { code: "plan_job_active", message: planning(trip.name) },
        })
      : route.continue(),
  );
  const dialog = await openDeleteDialog(page, trip.name);
  // When Marco presses "Delete trip"
  await dialog.getByRole("button", { name: "Delete trip" }).click();
  // Then a red line inside the dialog reads "<trip> is planning a route right now. Wait until the plan ends, then
  // delete it."
  await expect(dialog.getByRole("alert")).toHaveText(planning(trip.name));
  // And the dialog stays open and the trip stays in the list
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(tripRow(page, trip.name)).toHaveCount(1);
});
