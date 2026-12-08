// Evidence for the orchestrator's Pi gate (slice 04): full-page screenshots of Build the trip with an Excluded item and
// the filter, the Select bar, Your route (no "What this plan included" since D442), and Couldn't plan with a Not reached row, at
// 1440, 768 and 390 px (chromium; 390 px also on webkit-iphone14), light and dark, saved under .data/e2e/slice-04/
// (gitignored). Unlike the CI tests the real base map loads. Never compared, never run by CI: it skips itself unless
// SLICE_04_SCREENSHOTS is set.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It makes one project of its own ("__demo screenshots slice 04 ...", the 12-item trip of the feature) and plans it for
// real; the project is deleted afterwards (test.afterAll,
// ./demoProjects.ts). The screenshots follow the real planner's answer
// (D341): when the first plan fails `unreachable`, Couldn't plan is shot from that real run, its failed items are
// excluded and the trip is planned again (at most 3 more times) until a run is ready. Only when the first plan is
// ready is the failed run this browser's rewrite of the planner's answer (waiver W4, as consideration-list.spec.ts).
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page, type TestInfo } from "@playwright/test";
import { createDemoProject, deleteDemoProject } from "./demoProjects";

const username = process.env.PLANNER_BASIC_AUTH_USER;
const password = process.env.PLANNER_BASIC_AUTH_PASSWORD;
if (username && password) test.use({ httpCredentials: { username, password } });

// The project this spec makes, deleted afterwards through the app (./demoProjects.ts, D541).
const made: string[] = [];
test.afterAll(async ({ request }) => {
  for (const id of made.splice(0)) await deleteDemoProject(request, id);
});

const HOME = "Casa Marco, Torino";
const ISLAND = "Isola del Giglio";
const EXCLUDED = ["Via del Sale", "Colle del Sommeiller"];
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

const WIDTHS: Record<string, number[]> = {
  chromium: [1440, 768, 390],
  "webkit-iphone14": [390],
};

type Seeded = { id: string; ids: Record<string, string> };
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

test("Screenshots of the consideration list", async ({ page }, testInfo) => {
  test.skip(!process.env.SLICE_04_SCREENSHOTS, "Pi gate evidence only");
  const widths = WIDTHS[testInfo.project.name];
  test.skip(!widths, "chromium and webkit-iphone14 only");
  test.setTimeout(900_000);

  const trip = await seed(page, testInfo);
  await exclude(
    page,
    trip.id,
    EXCLUDED.map((name) => trip.ids[name]),
  );
  const address = `/?e2e=1#/projects/${trip.id}`;

  let run = await planOnce(page, trip.id);
  const firstReady = run.status === "ready";
  if (!firstReady) {
    expectUnreachable(run);
    await shootCouldntPlan(page, testInfo, address, widths, failedNames(run));
    for (let again = 1; run.status !== "ready"; again++) {
      expect(
        again,
        `still unreachable after 3 more plans: ${about(run)}`,
      ).toBeLessThanOrEqual(3);
      await exclude(page, trip.id, failedIds(run));
      run = await planOnce(page, trip.id);
      if (run.status !== "ready") expectUnreachable(run);
    }
  }

  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await openTrip(page, address);
    await expect(page.getByRole("list", { name: "Itinerary" })).toBeVisible({
      timeout: 60_000,
    });
    await shootBoth(page, testInfo, "your-route", width);

    await page.getByRole("button", { name: "Build the trip" }).click();
    await page.getByRole("radio", { name: "Trails 5" }).check();
    await expect(
      page.getByRole("button", {
        name: `In plan: ${EXCLUDED[0]}`,
        exact: true,
      }),
    ).toHaveAttribute("aria-pressed", "false"); // the grid's dashed circle (D357)
    await shootBoth(page, testInfo, "build-the-trip", width);

    await page.getByRole("radio", { name: "All 12" }).check();
    await page.getByRole("button", { name: "Select", exact: true }).click();
    for (const name of ["Jafferau loop", "Aosta"])
      await rowOf(page, name).getByRole("checkbox").check();
    await expect(
      page.getByRole("button", { name: "Exclude", exact: true }),
    ).toBeVisible();
    await shootBoth(page, testInfo, "select-bar", width);
    await page.getByRole("button", { name: "Done", exact: true }).click();
  }

  if (firstReady) {
    await failOnTheIsland(page, trip);
    await shootCouldntPlan(page, testInfo, address, widths, [ISLAND]);
  }

  console.log(`saved screenshots:\n${saved.join("\n")}`);
});

const failedRows = (run: Run) =>
  (run.report?.considered ?? []).filter((row) => row.status === "failed");
const failedNames = (run: Run) => failedRows(run).map((row) => row.name);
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

// Couldn't plan with the report's "Not reached" and the trip list's "Not reached" row of each named item.
async function shootCouldntPlan(
  page: Page,
  testInfo: TestInfo,
  address: string,
  widths: number[],
  names: string[],
): Promise<void> {
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await openTrip(page, address);
    await expect(page.locator("[data-plan-state]")).toHaveText(
      /Couldn't plan/,
      { timeout: 60_000 },
    );
    for (const name of names) {
      await expect(
        page.getByRole("region", { name: "Not reached" }),
      ).toContainText(name);
      await expect(
        rowOf(page, name).getByRole("img", { name: "Not reached" }),
      ).toHaveCount(1); // the grid's status icon (D357)
    }
    await shootBoth(page, testInfo, "couldnt-plan", width);
  }
}

// The trip read afresh from the planner: the address is a hash route, so a goto to the page already open would only
// change the hash and keep the answers read before the spec changed the trip through page.request.
async function openTrip(page: Page, address: string): Promise<void> {
  await page.goto("about:blank");
  await page.goto(address);
}

const rowOf = (page: Page, name: string) =>
  page
    .getByRole("list", { name: "Your trip" })
    .getByRole("listitem")
    .filter({ hasText: name });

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

async function shootBoth(
  page: Page,
  testInfo: TestInfo,
  phase: string,
  width: number,
): Promise<void> {
  const folder = path.resolve(
    testInfo.project.testDir,
    "../../.data/e2e/slice-04",
  );
  mkdirSync(folder, { recursive: true });
  for (const scheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    await drawn(page);
    const file = path.join(
      folder,
      `${phase}-${width}px-${scheme}-${testInfo.project.name}.png`,
    );
    await page.screenshot({ path: file, fullPage: true });
    saved.push(file);
  }
}

// The 12-item trip of the feature in a project of its own: five trails, seven places, HOME Start and End.
async function seed(page: Page, testInfo: TestInfo): Promise<Seeded> {
  const project = await createDemoProject(
    page.request,
    `screenshots slice 04 (${testInfo.project.name} ${Date.now()})`,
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
  return { id: project.id, ids };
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
  const runs = await listRuns(page, projectId);
  const latest = runs.reduce((a, b) => (b.number > a.number ? b : a));
  return (await (
    await page.request.get(`/api/plan-runs/${latest.id}`)
  ).json()) as Run;
}

// W4: "Isola del Giglio" joins the trip and this browser answers a latest run that failed `unreachable` naming it, with
// a `considered` row for each real item; the planner's real answers are read once and the handlers only fulfill.
async function failOnTheIsland(page: Page, trip: Seeded): Promise<void> {
  const island = (await (
    await page.request.post(`/api/projects/${trip.id}/pois`, {
      data: { name: ISLAND, lat: 42.36, lon: 10.901 },
    })
  ).json()) as { id: string };
  const items = (await (
    await page.request.get(`/api/projects/${trip.id}/items`)
  ).json()) as { id: string; name: string; type: string; included: boolean }[];
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as { number: number }[];
  const failed = {
    id: "failed-run",
    number: Math.max(...runs.map((run) => run.number)) + 1,
    status: "failed",
    stale: false,
  };
  await page.route(/\/api\/projects\/[^/]+\/plan-runs$/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: [...runs, failed] })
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
        messages: [`'${ISLAND}' cannot be connected to any other stop.`],
        report: {
          reason: "unreachable",
          items: [ISLAND],
          unconfirmed_legs: null,
          considered: items.map((item) => ({
            item_id: item.id,
            name: item.name,
            type: item.type,
            status:
              item.id === island.id
                ? "failed"
                : item.included
                  ? "included"
                  : "excluded",
            positions: [],
            reason: item.id === island.id ? "unreachable" : null,
          })),
        },
      },
    }),
  );
}
