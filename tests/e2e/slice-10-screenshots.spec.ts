// Evidence for the orchestrator's Pi gate (slice 10, US-17): full-page screenshots of Your route with the change box
// after planning again ("Since your route of ..."), the "Plan history" dialog, an earlier plan opened read-only with
// its map and "Back to your route", and an earlier failed plan ("Couldn't plan" and what it considered), at 1440, 768
// and 390 px (chromium; 390 px also on webkit-iphone14), light and dark, saved under .data/e2e/slice-10/ (gitignored).
// Unlike the CI tests the real base map loads. Never compared, never run by CI: it skips itself unless
// SLICE_10_SCREENSHOTS is set.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It makes one project of its own ("__demo screenshots slice 10 ...") and plans it for real four times; the project is deleted afterwards (test.afterAll,
// ./demoProjects.ts). It changes nothing outside that project. The places are synthetic
// places of the persona trip (D380) and an island no road reaches, never the owner's data.
//
// The screenshots follow the real planner's answer (D341): the trip is planned, a place excluded and planned again (the
// change box), the island added and planned (the failed plan, shot only when the plan really fails), the island
// excluded and planned again. Nothing is rewritten in the browser.
import { mkdirSync } from "node:fs";
import path from "node:path";
import {
  expect,
  test,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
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
const MONCENISIO = "Lago del Moncenisio";
const PLACES: [string, number, number][] = [
  [HOME, 45.0703, 7.6869],
  ["Briancon", 44.8986, 6.6419],
  [MONCENISIO, 45.2333, 6.9333],
  ["Forte di Fenestrelle", 45.0353, 7.0506],
];
const ISLAND: [string, number, number] = ["Isola del Giglio", 42.36, 10.901];

const WIDTHS: Record<string, number[]> = {
  chromium: [1440, 768, 390],
  "webkit-iphone14": [390],
};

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

test("Screenshots of what changed since the last route and of every earlier plan", async ({
  page,
}, testInfo) => {
  test.skip(!process.env.SLICE_10_SCREENSHOTS, "Pi gate evidence only");
  const widths = WIDTHS[testInfo.project.name];
  test.skip(!widths, "chromium and webkit-iphone14 only");
  test.setTimeout(1_800_000);

  const { projectId, ids } = await seed(page, testInfo);
  const address = `/?e2e=1#/projects/${projectId}`;

  // The real plans (D341): planned, a place excluded and planned again, the island added and planned, then without it
  const first = await planOnce(page, projectId);
  expect(first.status, about(first)).toBe("ready");
  await exclude(page, projectId, [ids[MONCENISIO]]);
  const second = await planOnce(page, projectId);
  expect(second.status, about(second)).toBe("ready");
  ids[ISLAND[0]] = await addPlace(page, projectId, ISLAND);
  const withIsland = await planOnce(page, projectId);
  const failed = withIsland.status === "failed";
  if (!failed) console.log(`no failed plan to shoot: ${about(withIsland)}`);
  await exclude(page, projectId, [ids[ISLAND[0]]]);
  const latest = await planOnce(page, projectId);
  expect(latest.status, about(latest)).toBe("ready");
  const runs = (await listRuns(page, projectId)).sort(
    (a, b) => b.number - a.number,
  ); // newest first, as the history lists them

  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });

    // Your route with the change box
    await openRoute(page, address);
    await expect(
      page.getByRole("group", { name: "What changed" }),
    ).toBeVisible();
    await shootBoth(page, testInfo, "change-box", width, true);

    // The plan history
    await openHistory(page);
    await shootBoth(page, testInfo, "history-dialog", width);
    await page.keyboard.press("Escape");

    // An earlier plan, read-only: the first one
    await openPlan(
      page,
      runs.findIndex((run) => run.id === first.id),
    );
    await expect(
      page.getByRole("button", { name: "Back to your route", exact: true }),
    ).toBeVisible();
    await shootBoth(page, testInfo, "earlier-plan", width, true);

    // An earlier failed plan, when the real planner failed on the island
    if (failed) {
      await openRoute(page, address);
      await openPlan(
        page,
        runs.findIndex((run) => run.id === withIsland.id),
      );
      await expect(
        page.getByText("Couldn't plan", { exact: true }),
      ).toBeVisible();
      await shootBoth(page, testInfo, "earlier-failed-plan", width);
    }
  }

  console.log(`saved screenshots:\n${saved.join("\n")}`);
});

const about = (run: Run) =>
  `plan run #${run.number} is ${run.status}, reason ${run.failure_reason ?? "none"}: ${(run.messages ?? []).join(" ")}`;

const historyDialog = (page: Page): Locator =>
  page.getByRole("dialog", { name: "Plan history" });

// A page read afresh from the planner: a goto to the hash route already open would keep the answers read before.
async function openRoute(page: Page, address: string): Promise<void> {
  await page.goto("about:blank");
  await page.goto(address);
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible({ timeout: 60_000 });
  await expect(
    page.getByRole("list", { name: "Itinerary" }).getByRole("listitem").first(),
  ).toBeVisible();
}

async function openHistory(page: Page): Promise<void> {
  await page.getByRole("button", { name: "History", exact: true }).click();
  await expect(historyDialog(page)).toBeVisible();
}

/** Opens the plan of the `index`th row of the history (0 = the newest). */
async function openPlan(page: Page, index: number): Promise<void> {
  expect(index, "the plan is in the history").toBeGreaterThanOrEqual(0);
  await openHistory(page);
  const row = historyDialog(page).getByRole("listitem").nth(index);
  const when = (await row.locator(".when").textContent()) ?? "";
  await row.getByRole("button").click();
  await expect(historyDialog(page)).toHaveCount(0);
  await expect(
    page.getByRole("heading", { name: `Plan of ${when}`, exact: true }),
  ).toBeVisible();
}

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

// One screenshot; `withMap` waits for the route's map first, otherwise for the network to rest.
async function shoot(
  page: Page,
  testInfo: TestInfo,
  phase: string,
  width: number,
  scheme: "light" | "dark",
  withMap: boolean,
): Promise<void> {
  const folder = path.resolve(
    testInfo.project.testDir,
    "../../.data/e2e/slice-10",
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
  withMap = false,
): Promise<void> {
  for (const scheme of ["light", "dark"] as const)
    await shoot(page, testInfo, phase, width, scheme, withMap);
}

// A project of its own holding the places, HOME Start and End; returns its id and the items' ids by name.
async function seed(
  page: Page,
  testInfo: TestInfo,
): Promise<{ projectId: string; ids: Record<string, string> }> {
  const project = await createDemoProject(
    page.request,
    `screenshots slice 10 (${testInfo.project.name} ${Date.now()})`,
  );
  made.push(project.id);
  const ids: Record<string, string> = {};
  for (const place of PLACES)
    ids[place[0]] = await addPlace(page, project.id, place);
  await page.request.put(`/api/projects/${project.id}/anchors`, {
    data: { start_item_id: ids[HOME], end_item_id: ids[HOME] },
  });
  return { projectId: project.id, ids };
}

async function addPlace(
  page: Page,
  projectId: string,
  [name, lat, lon]: [string, number, number],
): Promise<string> {
  const answer = await page.request.post(`/api/projects/${projectId}/pois`, {
    data: { name, lat, lon },
  });
  expect(answer.ok(), await answer.text()).toBe(true);
  return ((await answer.json()) as { id: string }).id;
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
