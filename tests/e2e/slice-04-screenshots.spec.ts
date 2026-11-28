// Evidence for the orchestrator's Pi gate (slice 04): full-page screenshots of Build the trip with an Excluded item and
// the filter, the Select bar, Your route with "What this plan included", and Couldn't plan with a Not reached row, at
// 1440, 768 and 390 px (chromium; 390 px also on webkit-iphone14), light and dark, saved under .data/e2e/slice-04/
// (gitignored). Unlike the CI tests the real base map loads. Never compared, never run by CI: it skips itself unless
// SLICE_04_SCREENSHOTS is set.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It makes one project of its own ("__screenshots slice 04 ...", the 12-item trip of the feature) and plans it once for
// real; the planner has no way to delete a project, so it stays. The failed run is this browser's rewrite of the
// planner's answer (waiver W4, as consideration-list.spec.ts), so the planner stores no failed run.
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page, type TestInfo } from "@playwright/test";

const username = process.env.PLANNER_BASIC_AUTH_USER;
const password = process.env.PLANNER_BASIC_AUTH_PASSWORD;
if (username && password) test.use({ httpCredentials: { username, password } });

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
  await exclude(page, trip, EXCLUDED);
  await planOnce(page, trip);
  const address = `/?e2e=1#/projects/${trip.id}`;

  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(address);
    await expect(
      page.getByRole("region", {
        name: "What this plan included",
        exact: true,
      }),
    ).toBeVisible({ timeout: 60_000 });
    await shootBoth(page, testInfo, "your-route", width);

    await page.getByRole("button", { name: "Edit trip" }).click();
    await page.getByRole("radio", { name: "Trails 5" }).check();
    await expect(rowOf(page, EXCLUDED[0])).toContainText("Excluded");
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

  await failOnTheIsland(page, trip);
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(address);
    await expect(page.locator("[data-plan-state]")).toHaveText(
      /Couldn't plan/,
      { timeout: 60_000 },
    );
    await expect(
      page.getByRole("region", { name: "Not reached" }),
    ).toContainText(ISLAND);
    await shootBoth(page, testInfo, "couldnt-plan", width);
  }

  console.log(`saved screenshots:\n${saved.join("\n")}`);
});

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
  const name = `__screenshots slice 04 (${testInfo.project.name} ${Date.now()})`;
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
    for (const item of (await answer.json()) as { id: string; name: string }[])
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
  trip: Seeded,
  names: string[],
): Promise<void> {
  const answer = await page.request.patch(`/api/projects/${trip.id}/items`, {
    data: { item_ids: names.map((n) => trip.ids[n]), included: false },
  });
  expect(answer.status()).toBe(200);
}

// One real plan, waited for until it is ready.
async function planOnce(page: Page, trip: Seeded): Promise<void> {
  const answer = await page.request.post(`/api/projects/${trip.id}/plan-runs`);
  expect(answer.status()).toBe(202);
  await expect
    .poll(
      async () =>
        (
          (await (
            await page.request.get(`/api/projects/${trip.id}/plan-runs`)
          ).json()) as { status: string }[]
        ).filter((run) => run.status === "ready").length,
      { timeout: 600_000, message: "the planner's run is ready" },
    )
    .toBe(1);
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
        messages: [
          `Plan run #${failed.number} failed: '${ISLAND}' cannot be connected to any other stop at any confidence level`,
        ],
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
