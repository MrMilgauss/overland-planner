// Evidence for the orchestrator's Pi gate (slice 05): full-page screenshots of the trip grid (at rest, a cut name's
// tooltip, Select mode, a "Remove?" asked in place), the planning line while roads are looked up (when the real plan
// is slow enough to catch it), the route's Details with its Roads row, the Road map screen's "Roads the planner
// remembers" box with a "Forget?" asked in place, and the diagnostics' "Planning again" section, at 1440, 768 and
// 390 px (chromium; 390 px also on webkit-iphone14), light and dark, saved under .data/e2e/slice-05/ (gitignored).
// Unlike the CI tests the real base map loads. Never compared, never run by CI: it skips itself unless
// SLICE_05_SCREENSHOTS is set.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It makes one project of its own ("__demo screenshots slice 05 ...", the 12-item trip of the feature) and plans it
// for real; the project is deleted afterwards (test.afterAll,
// ./demoProjects.ts). It never forgets a road: the "Forget?" it opens
// is always answered "Keep them", as the planner it runs against is the household's.
//
// The screenshots follow the real planner's answer (D341): the synthetic fixture trails may be away from real roads,
// so when a plan fails `unreachable` its failed items are excluded and the trip is planned again (at most 3 more
// times) until a run is ready. Then one item is excluded and the trip planned again from the page, so the route's
// Details read the roads looked up and already known of a plan made again; the trip is read afresh after it.
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page, type TestInfo } from "@playwright/test";
import { createDemoProject, deleteDemoProject } from "./demoProjects";
import { planTheRoute } from "./planning";

const username = process.env.PLANNER_BASIC_AUTH_USER;
const password = process.env.PLANNER_BASIC_AUTH_PASSWORD;
if (username && password) test.use({ httpCredentials: { username, password } });

// The project this spec makes, deleted afterwards through the app (./demoProjects.ts, D541).
const made: string[] = [];
test.afterAll(async ({ request }) => {
  for (const id of made.splice(0)) await deleteDemoProject(request, id);
});

const HOME = "Casa Marco, Torino";
const AGAIN = "Aosta"; // excluded before the plan made again from the page
const BOX = "Roads the planner remembers";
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
  [AGAIN, 45.737, 7.32],
];

const WIDTHS: Record<string, number[]> = {
  chromium: [1440, 768, 390],
  "webkit-iphone14": [390],
};

type Seeded = { id: string; name: string; ids: Record<string, string> };
type Run = {
  id: string;
  number: number;
  status: string;
  failure_reason?: string | null;
  messages?: string[];
  report?: {
    considered?: { item_id: string; name: string; status: string }[];
  } | null;
};
type DrawnMap = {
  loaded(): boolean;
  isMoving(): boolean;
  once(e: string, f: () => void): void;
};

const saved: string[] = [];

test("Screenshots of planning again with the roads the planner knows", async ({
  page,
}, testInfo) => {
  test.skip(!process.env.SLICE_05_SCREENSHOTS, "Pi gate evidence only");
  const widths = WIDTHS[testInfo.project.name];
  test.skip(!widths, "chromium and webkit-iphone14 only");
  test.setTimeout(1_200_000);

  const trip = await seed(page, testInfo);
  const address = `/?e2e=1#/projects/${trip.id}`;

  let run = await planOnce(page, trip.id);
  for (let again = 1; run.status !== "ready"; again++) {
    expectUnreachable(run);
    expect(
      again,
      `still unreachable after 3 more plans: ${about(run)}`,
    ).toBeLessThanOrEqual(3);
    await exclude(page, trip.id, failedIds(run));
    run = await planOnce(page, trip.id);
  }

  // The plan made again from the page: the planning line is shot if the look-up lasts long enough to catch it.
  await exclude(page, trip.id, [trip.ids[AGAIN]]);
  await page.setViewportSize({ width: widths[0], height: 900 });
  await openTrip(page, address);
  const runsBefore = (await listRuns(page, trip.id)).length;
  await pressPlan(page);
  const line = page
    .getByRole("region", { name: "Planning" })
    .getByRole("status");
  const caught = await line
    .filter({ hasText: /Looking up roads/ })
    .waitFor({ timeout: 15_000 })
    .then(() => true)
    .catch(() => false);
  if (caught)
    await shoot(page, testInfo, "planning-line", widths[0], "light", false);
  else
    console.log(
      "the planning line ended before it could be shot: the Details' Roads row shows the counts",
    );
  await expect
    .poll(async () => (await listRuns(page, trip.id)).length, {
      timeout: 600_000,
      message: "the plan made again is stored",
    })
    .toBeGreaterThan(runsBefore);
  const latest = await latestRun(page, trip.id);
  expect(latest.status, `the plan made again: ${about(latest)}`).toBe("ready");

  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });

    // Your route read afresh after the plan made again (no Details since D442)
    await openTrip(page, address);
    await expect(page.getByRole("button", { name: "Export GPX" })).toBeVisible({
      timeout: 60_000,
    });
    await shootBoth(page, testInfo, "route-card", width);

    // The trip grid: at rest, a cut name's tooltip, a Remove? asked in place, Select mode
    await page.getByRole("button", { name: "Build the trip" }).click();
    await expect(tripList(page).getByRole("listitem")).toHaveCount(12);
    await shootBoth(page, testInfo, "trip-grid", width);

    const cut = tripList(page).locator('.cut-name[tabindex="0"]').first();
    if ((await cut.count()) > 0) {
      await cut.focus();
      await shootBoth(page, testInfo, "trip-grid-cut-name", width);
      await page.keyboard.press("Escape");
    } else console.log(`no item name is cut at ${width} px`);

    const asked = rowOf(page, "Jafferau loop");
    await tripList(page)
      .getByRole("button", { name: "Remove Jafferau loop", exact: true })
      .click();
    await expect(asked).toContainText("Remove?");
    await shootBoth(page, testInfo, "trip-grid-remove", width);
    await asked.getByRole("button", { name: "Keep Jafferau loop" }).click();
    await expect(asked).not.toContainText("Remove?");

    await page.getByRole("button", { name: "Select", exact: true }).click();
    for (const name of ["Colle del Sommeiller", "Bardonecchia"])
      await page.getByRole("checkbox", { name: `Select ${name}` }).check();
    await expect(
      page.getByRole("button", { name: "Exclude", exact: true }),
    ).toBeVisible();
    await shootBoth(page, testInfo, "trip-grid-select", width);
    await page.getByRole("button", { name: "Done", exact: true }).click();

    // The Road map screen's box, with a Forget? asked in place and answered "Keep them"
    await openPage(page, "/?e2e=1#/road-map");
    const box = page.getByRole("region", { name: BOX });
    await box.locator("summary").click(); // a closed panel since slice 12d (step 21-06)
    const row = box.getByRole("listitem").filter({ hasText: trip.name });
    await expect(row).toContainText(/\d+ roads?/, { timeout: 60_000 });
    await shootBoth(page, testInfo, "road-map-box", width, false);
    const forget = row.getByRole("button", {
      name: `Forget the roads of ${trip.name}`,
    });
    await forget.click();
    await shootBoth(page, testInfo, "road-map-forget", width, false);
    await row.getByRole("button", { name: "Keep them" }).click();
    await expect(forget).toBeVisible();

    // The diagnostics' Planning again section
    await openPage(page, "/?e2e=1#/diagnostics");
    await expect(
      page.getByRole("region", { name: "Planning again" }),
    ).toBeVisible({ timeout: 60_000 });
    await shootBoth(page, testInfo, "diagnostics-planning-again", width, false);
  }

  console.log(`saved screenshots:\n${saved.join("\n")}`);
});

const failedRows = (run: Run) =>
  (run.report?.considered ?? []).filter((row) => row.status === "failed");
const failedIds = (run: Run) => failedRows(run).map((row) => row.item_id);
const about = (run: Run) =>
  `plan run #${run.number} is ${run.status}, reason ${run.failure_reason ?? "none"}: ${(run.messages ?? []).join(" ")}`;

// A failed run this spec can go on from: `unreachable`, naming at least one failed item; anything else ends the test.
function expectUnreachable(run: Run): void {
  expect(
    run.status,
    `the plan is neither ready nor failed: ${about(run)}`,
  ).toBe("failed");
  expect(
    run.failure_reason,
    `the plan failed for another reason: ${about(run)}`,
  ).toBe("unreachable");
  expect(
    failedIds(run).length,
    `the failed plan names no failed item: ${about(run)}`,
  ).toBeGreaterThan(0);
}

// A page read afresh from the planner: the address is a hash route, so a goto to the page already open would only
// change the hash and keep the answers read before the spec changed the trip through page.request.
async function openPage(page: Page, address: string): Promise<void> {
  await page.goto("about:blank");
  await page.goto(address);
}
const openTrip = openPage;

async function pressPlan(page: Page): Promise<void> {
  const edit = page.getByRole("button", { name: "Build the trip" });
  await expect(
    page
      .getByRole("button", { name: /^(Plan the route|Build the trip)$/ })
      .first(),
  ).toBeVisible({ timeout: 60_000 });
  if (await edit.isVisible()) await edit.click();
  await planTheRoute(page);
}

const tripList = (page: Page) => page.getByRole("list", { name: "Your trip" });
const rowOf = (page: Page, name: string) =>
  tripList(page).getByRole("listitem").filter({ hasText: name });

// The map has finished drawing: its own 'idle' event (or already idle), never a fixed sleep.
async function drawn(page: Page): Promise<void> {
  await page.waitForFunction(
    () =>
      !!(window as unknown as { __overlandRunMap?: unknown }).__overlandRunMap,
  );
  await page.evaluate(
    () =>
      new Promise<void>((resolve) => {
        const map = (window as unknown as { __overlandRunMap: DrawnMap })
          .__overlandRunMap;
        if (map.loaded() && !map.isMoving()) resolve();
        else map.once("idle", () => resolve());
      }),
  );
}

// One screenshot; `withMap` waits for the trip's map first (the Road map and diagnostics screens have no run map).
async function shoot(
  page: Page,
  testInfo: TestInfo,
  phase: string,
  width: number,
  scheme: "light" | "dark",
  withMap = true,
): Promise<void> {
  const folder = path.resolve(
    testInfo.project.testDir,
    "../../.data/e2e/slice-05",
  );
  mkdirSync(folder, { recursive: true });
  await page.emulateMedia({ colorScheme: scheme });
  if (withMap) await drawn(page);
  else await page.waitForLoadState("networkidle");
  const file = path.join(
    folder,
    `${phase}-${width}px-${scheme}-${testInfo.project.name}.png`,
  );
  await page.screenshot({ path: file, fullPage: true });
  saved.push(file);
}

async function shootBoth(
  page: Page,
  testInfo: TestInfo,
  phase: string,
  width: number,
  withMap = true,
): Promise<void> {
  for (const scheme of ["light", "dark"] as const)
    await shoot(page, testInfo, phase, width, scheme, withMap);
}

// The 12-item trip of the feature in a project of its own: five trails, seven places, HOME Start and End.
async function seed(page: Page, testInfo: TestInfo): Promise<Seeded> {
  const project = await createDemoProject(
    page.request,
    `screenshots slice 05 (${testInfo.project.name} ${Date.now()})`,
  );
  made.push(project.id);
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
  for (const [place, lat, lon] of PLACES) {
    const item = (await (
      await page.request.post(`/api/projects/${project.id}/pois`, {
        data: { name: place, lat, lon },
      })
    ).json()) as { id: string };
    ids[place] = item.id;
  }
  await page.request.put(`/api/projects/${project.id}/anchors`, {
    data: { start_item_id: ids[HOME], end_item_id: ids[HOME] },
  });
  return { id: project.id, name: project.name, ids };
}

async function exclude(
  page: Page,
  projectId: string,
  itemIds: string[],
): Promise<void> {
  const answer = await page.request.patch(`/api/projects/${projectId}/items`, {
    data: { item_ids: itemIds, included: false },
  });
  expect(answer.status(), await answer.text()).toBe(200);
}

const listRuns = async (page: Page, projectId: string): Promise<Run[]> =>
  (await (
    await page.request.get(`/api/projects/${projectId}/plan-runs`)
  ).json()) as Run[];

async function latestRun(page: Page, projectId: string): Promise<Run> {
  const runs = await listRuns(page, projectId);
  const latest = runs.reduce((a, b) => (b.number > a.number ? b : a));
  return (await (
    await page.request.get(`/api/plan-runs/${latest.id}`)
  ).json()) as Run;
}

// One real plan: waits only until its run exists (a running job has none), ready or failed, then reads it whole.
async function planOnce(page: Page, projectId: string): Promise<Run> {
  const before = (await listRuns(page, projectId)).length;
  const answer = await page.request.post(
    `/api/projects/${projectId}/plan-runs`,
  );
  expect(answer.status(), await answer.text()).toBe(202);
  await expect
    .poll(async () => (await listRuns(page, projectId)).length, {
      timeout: 600_000,
      message: "the planner's run is ready or failed",
    })
    .toBeGreaterThan(before);
  return latestRun(page, projectId);
}
