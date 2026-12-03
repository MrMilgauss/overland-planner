// Slice 05, the owner's trip-list grid (D343 sketch, D357 structure): the @ui scenarios tagged @D357 of
// tests/acceptance/overland_route_planner_mvp/slice-05-incremental-recalculation.feature, one test per scenario, named
// after it (DISTILL D365-D368). DELIVER step 15-06 wrote the bodies (the Gherkin lines kept in
// each body). The same step changes the slice 04 and 12b checks the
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
// elements shown on hover, focus and tap, never the native title; the name is a button opening the item's details
// (16-07, D399), its full name shown on hover and focus when cut.
//
// Seeding: the 12-item trip through `page.request`, as consideration-list.spec.ts; the long name is the trail
// "Strada dell'Assietta" renamed by its file's <name>, or a place of that name added at Pian dell'Alpe. W4 (D278) only
import { readFileSync } from "node:fs";
import path from "node:path";
import {
  expect,
  test,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";

const AT_LAPTOP = { width: 1440, height: 900 };
const ROW_HEIGHT_PX = 44;
const TOUCH_TARGET = { width: 36, height: 40 };
const ANCHOR_LINE =
  "Start and End are always in the plan. Set another Start or End to exclude this one.";
const LONG_NAME =
  "Strada dell'Assietta, Colle delle Finestre and the Sestriere ridge";
const HOME = "Casa Marco, Torino";
const GPX_DIR = "../acceptance/overland_route_planner_mvp/fixtures/gpx";
const TRAIL_FILES = [
  "via-del-sale.gpx",
  "colle-del-sommeiller.gpx",
  "maira-varaita-ridge.gpx",
  "jafferau-loop.gpx",
  "assietta.gpx",
];
const PLACES: [string, number, number][] = [
  [HOME, 45.0703, 7.6869],
  ["Briancon", 44.899, 6.643],
  ["Lago del Moncenisio", 45.2475, 6.935],
  ["Bardonecchia", 45.078, 6.704],
  ["Cuneo", 44.3845, 7.5427],
  ["Forte di Fenestrelle", 45.0347, 7.0547],
  ["Aosta", 45.737, 7.32],
];

type Seeded = { id: string; ids: Record<string, string> };

// The 12-item trip of the feature, made through the planner's own API: five trails, seven places, HOME Start and End.
async function seedAlpi(
  page: Page,
  testInfo: TestInfo,
  places: [string, number, number][] = PLACES,
  anchored = true,
): Promise<Seeded> {
  const name = `Alpi Occidentali giugno 2027 (${testInfo.project.name} ${Date.now()})`;
  const project = (await (
    await page.request.post("/api/projects", { data: { name } })
  ).json()) as { id: string };
  const ids: Record<string, string> = {};
  for (const file of TRAIL_FILES) {
    const answer = await page.request.post(
      `/api/projects/${project.id}/tracks`,
      {
        multipart: {
          files: {
            name: file,
            mimeType: "application/gpx+xml",
            buffer: readFileSync(
              path.join(testInfo.project.testDir, GPX_DIR, file),
            ),
          },
        },
      },
    );
    for (const item of (
      (await answer.json()) as { added: { id: string; name: string }[] }
    ).added)
      ids[item.name] = item.id;
  }
  for (const [place, lat, lon] of places) {
    const item = (await (
      await page.request.post(`/api/projects/${project.id}/pois`, {
        data: { name: place, lat, lon },
      })
    ).json()) as { id: string };
    ids[place] = item.id;
  }
  if (anchored)
    await page.request.put(`/api/projects/${project.id}/anchors`, {
      data: { start_item_id: ids[HOME], end_item_id: ids[HOME] },
    });
  return { id: project.id, ids };
}

async function runNumbers(page: Page, trip: Seeded): Promise<number[]> {
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as { number: number }[];
  return runs.map((run) => run.number).sort((a, b) => a - b);
}

// One plan run more, made by the planner and waited for (a repeat of an unchanged trip reuses the stored order).
async function planOnce(page: Page, trip: Seeded): Promise<void> {
  const before = (await runNumbers(page, trip)).length;
  const answer = await page.request.post(`/api/projects/${trip.id}/plan-runs`);
  expect(answer.status()).toBe(202);
  await expect
    .poll(async () => (await runNumbers(page, trip)).length, {
      timeout: 120_000,
      message: "the planner's run is stored",
    })
    .toBe(before + 1);
}

// The trip's page at the width of the project; with a ready run it opens on Your route, so the list is not waited for.
async function openTrip(
  page: Page,
  testInfo: TestInfo,
  trip: Seeded,
  listed = true,
): Promise<void> {
  if (testInfo.project.name === "chromium")
    await page.setViewportSize(AT_LAPTOP);
  await page.goto(`/#/projects/${trip.id}`);
  if (listed)
    await expect(tripList(page).getByRole("listitem")).toHaveCount(12);
}

const tripList = (page: Page): Locator =>
  page.getByRole("list", { name: "Your trip" });
const rowOf = (page: Page, name: string): Locator =>
  tripList(page).getByRole("listitem").filter({ hasText: name });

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

// Planning without a real solve: "Plan the route" is accepted and the job stays "solving" (the handler only fulfills).
async function holdPlanning(page: Page): Promise<void> {
  await page.route(/\/api\/projects\/[^/]+\/plan-runs$/, (route) =>
    route.request().method() === "POST"
      ? route.fulfill({
          status: 202,
          json: { job_id: "held-job", notices: [] },
        })
      : route.continue(),
  );
  await page.route(/\/api\/plan-jobs\/held-job$/, (route) =>
    route.fulfill({
      json: {
        state: "solving",
        reason: null,
        message: null,
        plan_run_id: null,
        elapsed_s: 1.5,
        stoppable: true,
      },
    }),
  );
}

// ===================================================================== US-07a Choose what counts (J-03)

const ISLAND = "Isola del Giglio";
const FAILED_NUMBER = 6;

// The 12-item trip plus "Isola del Giglio" (a real place of the trip), and W4: the latest run is #6, Failed
// `unreachable`, naming the island, with a `considered` row for each of the 13 real items. The planner's run list (read
// once, empty) is answered with that run, and with it Stale once the page has changed the trip (a PATCH it sent).
async function failedOnTheIsland(
  page: Page,
  testInfo: TestInfo,
): Promise<Seeded> {
  const trip = await seedAlpi(page, testInfo);
  const island = (await (
    await page.request.post(`/api/projects/${trip.id}/pois`, {
      data: { name: ISLAND, lat: 42.36, lon: 10.901 },
    })
  ).json()) as { id: string };
  trip.ids[ISLAND] = island.id;
  const items = (await (
    await page.request.get(`/api/projects/${trip.id}/items`)
  ).json()) as { id: string; name: string; type: string }[];
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as object[];
  const failed = {
    id: "failed-run-6",
    number: FAILED_NUMBER,
    status: "failed",
    stale: false,
  };
  let changed = false;
  page.on("request", (request) => {
    if (request.method() === "PATCH") changed = true;
  });
  await page.route(/\/api\/projects\/[^/]+\/plan-runs$/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: [...runs, { ...failed, stale: changed }] })
      : route.continue(),
  );
  await page.route(/\/api\/plan-runs\/failed-run-6$/, (route) =>
    route.fulfill({
      json: {
        ...failed,
        project_id: trip.id,
        failure_reason: "unreachable",
        stops: [],
        totals: null,
        estimate: true,
        messages: [
          `Plan run #${FAILED_NUMBER} failed: '${ISLAND}' cannot be connected to any other stop at any confidence level`,
        ],
        report: {
          reason: "unreachable",
          items: [ISLAND],
          unconfirmed_legs: null,
          considered: items.map((item) => ({
            item_id: item.id,
            name: item.name,
            type: item.type,
            status: item.id === island.id ? "failed" : "included",
            positions: [],
            reason: item.id === island.id ? "unreachable" : null,
          })),
        },
      },
    }),
  );
  return trip;
}

const inOut = (page: Page, name: string): Locator =>
  tripList(page).getByRole("button", { name: `In plan: ${name}`, exact: true });
const lockOf = (page: Page, name: string): Locator =>
  tripList(page).getByRole("button", {
    name: `${name}: always in the plan`,
    exact: true,
  });
const disc = (page: Page, role: "Start" | "End", name: string): Locator =>
  tripList(page).getByRole("button", { name: `${role}: ${name}`, exact: true });
const bin = (page: Page, name: string): Locator =>
  tripList(page).getByRole("button", { name: `Remove ${name}`, exact: true });
const nameOf = (row: Locator): Locator => row.locator(".cut-name");
const toolbar = (page: Page): Locator =>
  page.getByRole("group", { name: "Trip list tools" });

async function heights(rows: Locator): Promise<number[]> {
  const boxes = await Promise.all(
    (await rows.all()).map((r) => r.boundingBox()),
  );
  return boxes.map((box) => Math.round(box!.height));
}

// The 12-item trip with LONG_NAME in place of "Aosta" (at Pian dell'Alpe), so one name is cut on a laptop.
async function seedWithLongName(
  page: Page,
  testInfo: TestInfo,
): Promise<Seeded> {
  return seedAlpi(page, testInfo, [
    ...PLACES.filter(([name]) => name !== "Aosta"),
    [LONG_NAME, 45.0428, 7.0108],
  ]);
}

test("Every row of the trip list is one line of the same height", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedWithLongName(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given project "Alpi Occidentali giugno 2027" has 12 items, one named LONG_NAME
  // When Marco opens "Build the trip"
  // Then every row is one line ROW_HEIGHT_PX high (bounding boxes equal, before and after a resize)
  // And each row shows a type tag, the name, a status slot, the in/out circle, the S and E discs and the bin
  //   (the toolbar is one 40 px line: All / Trails / Places with counts, "N of M in plan", Select)
  const rows = tripList(page).getByRole("listitem");
  expect(await heights(rows)).toEqual(Array(12).fill(ROW_HEIGHT_PX));
  await page.setViewportSize({ width: 1100, height: 800 });
  expect(await heights(rows)).toEqual(Array(12).fill(ROW_HEIGHT_PX));
  for (const [name] of PLACES.filter(([n]) => n !== "Aosta" && n !== HOME)) {
    const row = rowOf(page, name);
    await expect(row.getByRole("img", { name: "Place" })).toHaveCount(1);
    await expect(row.locator("[data-cell='status']")).toHaveCount(1);
    await expect(inOut(page, name)).toHaveCount(1);
    await expect(disc(page, "Start", name)).toHaveCount(1);
    await expect(disc(page, "End", name)).toHaveCount(1);
    await expect(bin(page, name)).toHaveCount(1);
  }
  await expect(
    rowOf(page, "Via del Sale").getByRole("img", { name: "Trail" }),
  ).toHaveCount(1);
  await expect(lockOf(page, HOME)).toHaveCount(1);
  const tools = toolbar(page);
  expect(Math.round((await tools.boundingBox())!.height)).toBe(40);
  await expect(tools.getByRole("radio", { name: "All 12" })).toBeChecked();
  await expect(tools.getByRole("radio", { name: "Trails 5" })).toHaveCount(1);
  await expect(tools.getByRole("radio", { name: "Places 7" })).toHaveCount(1);
  await expect(tools).toContainText("12 of 12 in plan");
  await expect(
    tools.getByRole("button", { name: "Select", exact: true }),
  ).toBeVisible();
});

test("A cut name shows in full on hover, focus and tap", async ({
  page,
  browser,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(
    testInfo.project.name !== "chromium",
    "the laptop width cuts the name",
  );
  await serveTheBaseMap(page, testInfo);
  const trip = await seedWithLongName(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given the name LONG_NAME is too long for its row
  // When Marco points at it or moves the focus to it (Escape closes)
  // Then its full name shows as a tooltip (role="tooltip", aria-hidden, the full text also in the DOM)
  // And a name that fits shows no tooltip; a tap opens the details, whose title is the full name (16-07, D399: the
  //   name is the button that opens the details, so the tap tooltip of D357 goes)
  const long = nameOf(rowOf(page, LONG_NAME));
  const tip = rowOf(page, LONG_NAME).locator(".cut [role='tooltip']");
  await expect(long).toHaveText(LONG_NAME);
  await expect(long).toHaveRole("button");
  await expect(tip).toHaveCount(0);
  await long.hover();
  await expect(tip).toBeVisible();
  await expect(tip).toHaveText(LONG_NAME);
  await expect(tip).toHaveAttribute("aria-hidden", "true");
  await page.mouse.move(0, 0);
  await expect(tip).toHaveCount(0);
  await long.focus();
  await expect(tip).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(tip).toHaveCount(0);

  const fits = nameOf(rowOf(page, "Cuneo"));
  await fits.hover();
  await expect(
    rowOf(page, "Cuneo").locator(".cut [role='tooltip']"),
  ).toHaveCount(0);

  const touch = await browser.newContext({
    hasTouch: true,
    viewport: AT_LAPTOP,
    baseURL: testInfo.project.use.baseURL,
  });
  const phone = await touch.newPage();
  await serveTheBaseMap(phone, testInfo);
  await phone.goto(`/#/projects/${trip.id}`);
  await expect(tripList(phone).getByRole("listitem")).toHaveCount(12);
  const tapped = nameOf(rowOf(phone, LONG_NAME));
  const tapTip = rowOf(phone, LONG_NAME).locator(".cut [role='tooltip']");
  await tapped.tap();
  await expect(phone.getByRole("dialog", { name: LONG_NAME })).toBeVisible();
  await expect(tapTip).toHaveCount(0);
  await touch.close();
});

test("The in/out circle takes an item out of the plan and back", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await planOnce(page, trip);
  await openTrip(page, testInfo, trip, false);

  // Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date (here run #1: one up-to-date run is the state)
  // When Marco presses "In plan: Via del Sale"
  // Then the circle of "Via del Sale" is dashed (aria-pressed false), its name grey and its tooltip
  //   "Include in the plan"
  // And the route reads "Out of date"
  // And pressing it again fills the circle with the tooltip "Exclude from the plan"
  await page.getByRole("button", { name: "Build the trip" }).click();
  await expect(tripList(page).getByRole("listitem")).toHaveCount(12);
  const circle = inOut(page, "Via del Sale");
  await expect(circle).toHaveAttribute("aria-pressed", "true");
  await expect(circle).toHaveAccessibleDescription("Exclude from the plan");
  await circle.click();
  await expect(circle).toHaveAttribute("aria-pressed", "false");
  await expect(circle).toHaveAccessibleDescription("Include in the plan");
  await expect(nameOf(rowOf(page, "Via del Sale"))).toHaveCSS(
    "font-weight",
    "400",
  );
  await circle.hover();
  await expect(rowOf(page, "Via del Sale").getByRole("tooltip")).toHaveText(
    "Include in the plan",
  );
  await expect(page.locator("[data-plan-state]")).toHaveText(/Out of date/);
  await circle.click();
  await expect(circle).toHaveAttribute("aria-pressed", "true");
  await expect(circle).toHaveAccessibleDescription("Exclude from the plan");
  await expect(nameOf(rowOf(page, "Via del Sale"))).not.toHaveCSS(
    "font-weight",
    "400",
  );
});

test("Start and End carry a lock instead of the circle", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
  // When Marco moves the focus to "Casa Marco, Torino: always in the plan" (aria-disabled, focusable)
  // Then its tooltip reads ANCHOR_LINE
  // And pressing it changes nothing (the planner's items, read with page.request, are unchanged)
  const items = async (): Promise<unknown> =>
    (await page.request.get(`/api/projects/${trip.id}/items`)).json();
  const before = await items();
  const lock = lockOf(page, HOME);
  await expect(lock).toHaveAttribute("aria-disabled", "true");
  await expect(inOut(page, HOME)).toHaveCount(0);
  await lock.focus();
  await expect(lock).toBeFocused();
  await expect(rowOf(page, HOME).getByRole("tooltip")).toHaveText(ANCHOR_LINE);
  await expect(lock).toHaveAccessibleDescription(ANCHOR_LINE);
  await lock.press("Enter"); // aria-disabled: focusable, and pressing it does nothing
  await expect(tripList(page).getByRole("alert")).toHaveCount(0);
  expect(await items()).toEqual(before);
});

test("The S and E discs of a place set the Start and the End", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  // A trip with no Start or End saved yet: with "Casa Marco, Torino" saved as both, the first disc already sends
  // the pair (the pending-anchor rule), so the half-filled state is seen on a trip without anchors.
  const trip = await seedAlpi(page, testInfo, PLACES, false);
  await openTrip(page, testInfo, trip);

  // Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027" (here: no Start or End yet)
  // When Marco presses "Start: Cuneo"
  // Then the disc is half filled with the tooltip "Start, not saved yet: choose an End too"
  // And pressing "End: Cuneo" makes "Cuneo" the Start and End, both discs filled (aria-pressed true)
  const start = disc(page, "Start", "Cuneo");
  const end = disc(page, "End", "Cuneo");
  await expect(start).toHaveAttribute("aria-pressed", "false");
  await start.click();
  await expect(start).toHaveAttribute("data-pending", "true");
  await expect(start).toHaveAccessibleDescription(
    "Start, not saved yet: choose an End too",
  );
  await end.click();
  await expect(start).toHaveAttribute("aria-pressed", "true");
  await expect(end).toHaveAttribute("aria-pressed", "true");
  await expect(start).not.toHaveAttribute("data-pending", "true");
  await expect(lockOf(page, "Cuneo")).toHaveCount(1);
  const anchors = (
    (await (
      await page.request.get(`/api/projects/${trip.id}/items`)
    ).json()) as { id: string; anchor: string | null }[]
  ).filter((i) => i.anchor !== null);
  expect(anchors).toEqual([
    expect.objectContaining({ id: trip.ids.Cuneo, anchor: "start_end" }),
  ]);
});

test("A trail cannot be the Start or the End", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given "Via del Sale" is in the item list of "Alpi Occidentali giugno 2027"
  // When Marco moves the focus to "Start: Via del Sale" (aria-disabled)
  // Then its tooltip reads "Only a place can be the start"
  // And the "End: Via del Sale" disc's tooltip reads "Only a place can be the end"
  const start = disc(page, "Start", "Via del Sale");
  await expect(start).toHaveAttribute("aria-disabled", "true");
  await start.focus();
  await expect(rowOf(page, "Via del Sale").getByRole("tooltip")).toHaveText(
    "Only a place can be the start",
  );
  const end = disc(page, "End", "Via del Sale");
  await expect(end).toHaveAttribute("aria-disabled", "true");
  await expect(end).toHaveAccessibleDescription("Only a place can be the end");
  await start.press("Enter");
  await expect(start).toHaveAttribute("aria-pressed", "false");
});

test("The bin asks in place and Keep leaves the item", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
  // When Marco presses "Remove Colle del Sommeiller" ("Remove?" in the same footprint) and then
  //   "Keep Colle del Sommeiller" (Escape does the same)
  // Then "Colle del Sommeiller" is still in the item list
  // And its row never grew while it asked (bounding box height ROW_HEIGHT_PX throughout)
  const name = "Colle del Sommeiller";
  const row = rowOf(page, name);
  await expect(bin(page, name)).toHaveAccessibleDescription(
    "Remove from the trip",
  );
  await bin(page, name).click();
  await expect(row).toContainText("Remove?");
  expect(Math.round((await row.boundingBox())!.height)).toBe(ROW_HEIGHT_PX);
  await row.getByRole("button", { name: `Keep ${name}` }).click();
  await expect(row).not.toContainText("Remove?");
  await expect(bin(page, name)).toBeFocused();
  await bin(page, name).click();
  await expect(
    row.getByRole("button", { name: `Remove ${name}: yes` }),
  ).toBeVisible();
  expect(Math.round((await row.boundingBox())!.height)).toBe(ROW_HEIGHT_PX);
  await page.keyboard.press("Escape");
  await expect(row).not.toContainText("Remove?");
  await expect(tripList(page).getByRole("listitem")).toHaveCount(12);
  expect(Math.round((await row.boundingBox())!.height)).toBe(ROW_HEIGHT_PX);
});

test("Confirming the bin removes the item", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
  // When Marco presses "Remove Colle del Sommeiller" and then "Remove Colle del Sommeiller: yes"
  // Then "Colle del Sommeiller" is no longer in the item list
  // And the focus is on the bin of the next row (else the previous, else the heading)
  const name = "Colle del Sommeiller";
  const names = await tripList(page).locator(".cut-name").allTextContents();
  const next = names[names.indexOf(name) + 1];
  await bin(page, name).click();
  await rowOf(page, name)
    .getByRole("button", { name: `Remove ${name}: yes` })
    .click();
  await expect(tripList(page).getByRole("listitem")).toHaveCount(11);
  await expect(rowOf(page, name)).toHaveCount(0);
  await expect(bin(page, next)).toBeFocused();
});

test("Select turns the type tags into tick boxes and the bulk bar takes the toolbar's place", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given Marco has chosen "Select"
  // When he ticks "Colle del Sommeiller", "Maira-Varaita ridge" and "Jafferau loop" and chooses "Exclude"
  // Then the toolbar line reads "3 excluded" with Exclude, Include and Done, at the same height (40 px)
  // And "Casa Marco, Torino" keeps its type tag and has no tick box
  await page.getByRole("button", { name: "Select", exact: true }).click();
  const ticked = [
    "Colle del Sommeiller",
    "Maira-Varaita ridge",
    "Jafferau loop",
  ];
  for (const name of ticked) {
    await expect(
      rowOf(page, name).getByRole("img", { name: "Trail" }),
    ).toHaveCount(0);
    await page.getByRole("checkbox", { name: `Select ${name}` }).check();
  }
  const tools = toolbar(page);
  await expect(tools).toContainText("3 selected");
  await tools.getByRole("button", { name: "Exclude", exact: true }).click();
  await expect(tools).toContainText("3 excluded");
  for (const action of ["Exclude", "Include", "Done"])
    await expect(
      tools.getByRole("button", { name: action, exact: true }),
    ).toBeVisible();
  expect(Math.round((await tools.boundingBox())!.height)).toBe(40);
  for (const name of ticked)
    await expect(inOut(page, name)).toHaveAttribute("aria-pressed", "false");
  await expect(
    rowOf(page, HOME).getByRole("img", { name: "Place" }),
  ).toHaveCount(1);
  await expect(rowOf(page, HOME).getByRole("checkbox")).toHaveCount(0);
});

test("One status icon says what the last plan found, and the circle excludes it", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await failedOnTheIsland(page, testInfo);
  await openTrip(page, testInfo, trip, false);

  // W4: the latest run is Failed `unreachable`, naming "Isola del Giglio"
  // Given plan run #6 failed because of "Isola del Giglio"
  // When Marco opens "Build the trip"
  // Then the row of "Isola del Giglio" shows the status icon "Not reached" (it wins over "Outside the road map") and
  //   no "Exclude it" button
  // And pressing "In plan: Isola del Giglio" excludes it and the route reads "Out of date"
  await expect(tripList(page).getByRole("listitem")).toHaveCount(13);
  const island = rowOf(page, ISLAND);
  await expect(island.getByRole("img", { name: "Not reached" })).toHaveCount(1);
  await expect(
    island.getByRole("img", { name: "Outside the road map" }),
  ).toHaveCount(0);
  await expect(
    tripList(page).getByRole("img", { name: "Not reached" }),
  ).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Exclude it" })).toHaveCount(0);
  // And the icon tells its meaning on hover and on focus (on tap: the TripRow vitest cases), the row still 44 px
  const statusIcon = island.getByRole("img", { name: "Not reached" });
  const statusTip = island.locator("[data-cell='status'] [role='tooltip']");
  await expect(statusTip).toHaveCount(0);
  await statusIcon.hover();
  await expect(statusTip).toBeVisible();
  await expect(statusTip).toHaveText("Not reached");
  await page.mouse.move(0, 0);
  await expect(statusTip).toHaveCount(0);
  await statusIcon.focus();
  await expect(statusTip).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(statusTip).toHaveCount(0);
  expect(Math.round((await island.boundingBox())!.height)).toBe(44);
  await inOut(page, ISLAND).click();
  await expect(inOut(page, ISLAND)).toHaveAttribute("aria-pressed", "false");
  await expect(island.getByRole("img", { name: "Not reached" })).toHaveCount(0);
  await expect(page.locator("[data-plan-state]")).toHaveText(/Out of date/);
});

test("A refusal is told on one line under the toolbar", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given "Via del Sale" was removed from the trip in another window (page.request DELETE)
  // When Marco presses "In plan: Via del Sale"
  // Then one role="alert" line under the toolbar names "Via del Sale" and says why nothing changed
  // And no row grew
  const gone = await page.request.delete(
    `/api/projects/${trip.id}/items/${trip.ids["Via del Sale"]}`,
  );
  expect(gone.ok()).toBe(true);
  await inOut(page, "Via del Sale").click();
  const alert = page.locator("[data-trip-alert]");
  await expect(alert).toHaveAttribute("role", "alert");
  await expect(alert).toContainText("Via del Sale");
  const alertBox = (await alert.boundingBox())!;
  const toolsBox = (await toolbar(page).boundingBox())!;
  expect(alertBox.y).toBeGreaterThanOrEqual(toolsBox.y + toolsBox.height - 1);
  const rows = tripList(page).getByRole("listitem");
  expect(new Set(await heights(rows))).toEqual(new Set([ROW_HEIGHT_PX]));
});

test("While a plan is being made the row buttons are not drawn", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await holdPlanning(page);
  await openTrip(page, testInfo, trip);

  // W4: the plan job answers "solving" (read once, rewritten, fulfilled)
  // Given Marco has pressed "Plan the route" and the plan is still being made
  // When he looks at the item list
  // Then no row has an in/out circle, S or E disc or bin, and the columns have not moved (name cells keep their x)
  // And "Select" is not offered
  const offsets = async (): Promise<number[]> => {
    const rows = await tripList(page).getByRole("listitem").all();
    return Promise.all(
      rows.map(async (row) => {
        const [r, n] = [
          await row.boundingBox(),
          await nameOf(row).boundingBox(),
        ];
        return Math.round(n!.x - r!.x);
      }),
    );
  };
  const before = await offsets();
  await page.getByRole("button", { name: "Plan the route" }).click();
  await expect(page.getByRole("region", { name: "Planning" })).toBeVisible();
  await expect(tripList(page).getByRole("listitem")).toHaveCount(12);
  await expect(tripList(page).getByRole("button")).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Select", exact: true }),
  ).toHaveCount(0);
  expect(await offsets()).toEqual(before);
  expect(await heights(tripList(page).getByRole("listitem"))).toEqual(
    Array(12).fill(ROW_HEIGHT_PX),
  );
});

test("On a phone every row keeps its four buttons", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(
    testInfo.project.name === "chromium",
    "webkit-iphone14 only (390 px)",
  );
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // webkit-iphone14 only (390 px); chromium skips
  // Given project "Alpi Occidentali giugno 2027" has 12 items
  // When Giulia opens "Build the trip" on her phone
  // Then every row shows its in/out circle, S and E discs and bin, each at least TOUCH_TARGET
  // And the page does not scroll sideways (document scrollWidth <= viewport width)
  for (const row of await tripList(page).getByRole("listitem").all()) {
    // The four icon buttons; the name is a button too since slices 07-08 (D399), checked for view below.
    const buttons = await row.locator("button.icon-button").all();
    expect(buttons).toHaveLength(4);
    await expect(row.locator("button.cut-name")).toHaveCount(1);
    // Rows below the fold: scroll down to the row (toBeInViewport does not scroll); sideways is checked below.
    await row.evaluate((el) =>
      window.scrollBy(0, el.getBoundingClientRect().top - innerHeight / 2),
    );
    for (const button of buttons) {
      await expect(button).toBeInViewport();
      const box = (await button.boundingBox())!;
      expect(Math.round(box.width)).toBeGreaterThanOrEqual(TOUCH_TARGET.width);
      expect(Math.round(box.height)).toBeGreaterThanOrEqual(
        TOUCH_TARGET.height,
      );
    }
  }
  const sideways = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(sideways).toBeLessThanOrEqual(0);
});
