// Evidence for the orchestrator's Pi gate (slice stints, US-32 and US-33): full-page screenshots of the itinerary with
// its figures ("total" and the parts line), the itinerary split into two stints with their headings and the route card's
// "· 2 stints", the "Split into stints" dialog with a cut and a name, and the route once it is out of date with the
// line "Your 2 stints will be cleared.", at 1440, 768 and 390 px (chromium; 390 px also on webkit-iphone14), light and
// dark, saved under .data/e2e/slice-stints/ (gitignored). Unlike the CI tests the real base map loads. Never
// compared, never run by CI: it skips itself unless SLICE_STINTS_SCREENSHOTS is set.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It makes one project of its own ("__demo screenshots slice stints ...") and plans it for real; the project is deleted afterwards (test.afterAll,
// ./demoProjects.ts). It changes nothing outside that project. The places are synthetic towns of
// the persona trip (D380), never the owner's data.
//
// The screenshots follow the real planner's answer (D341): when a plan fails `unreachable` its failed items are
// excluded and the trip is planned again (at most 3 more times) until a run is ready. The figures are the real run's
// per-stop times, so no W4 rewrite is needed: every state shot here is one the real answer reaches (a cut, a name,
// out of date after a place is added).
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
const VISITED = "Briancon";
const PLACES: [string, number, number][] = [
  [HOME, 45.0703, 7.6869],
  [VISITED, 44.8986, 6.6435],
  ["Lago del Moncenisio", 45.2333, 6.9333],
  ["Susa", 45.1376, 7.0485],
];
const ADDED: [string, number, number] = ["Sestriere", 44.958, 6.879];
const FIRST_STINT = "Alps run";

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

test("Screenshots of the itinerary's figures and its stints", async ({
  page,
}, testInfo) => {
  test.skip(!process.env.SLICE_STINTS_SCREENSHOTS, "Pi gate evidence only");
  const widths = WIDTHS[testInfo.project.name];
  test.skip(!widths, "chromium and webkit-iphone14 only");
  test.setTimeout(1_200_000);

  const projectId = await seed(page, testInfo);
  const address = `/?e2e=1#/projects/${projectId}`;
  await page.setViewportSize({ width: widths[0], height: 900 });
  await openPage(page, address);

  // A visit at Briancon, through its details, so its parts line names the drive and the visit
  const details = await openDetails(page, VISITED);
  await details.getByLabel("Visit time").fill("1:00");
  await details.getByRole("button", { name: "Save" }).click();
  await expect(details).toBeHidden();

  // The real plan (D341)
  let run = await planOnce(page, projectId);
  for (let again = 1; run.status !== "ready"; again++) {
    expectUnreachable(run);
    expect(
      again,
      `still unreachable after 3 more plans: ${about(run)}`,
    ).toBeLessThanOrEqual(3);
    await exclude(page, projectId, failedIds(run));
    run = await planOnce(page, projectId);
  }

  // The itinerary with its figures, before any stint
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await openRoute(page, address);
    await expect(
      itinerary(page).locator(".figures").first(),
      `plan run #${run.number} shows no per-stop times: ${about(run)}`,
    ).toBeVisible();
    await shootBoth(page, testInfo, "itinerary-figures", width, true);
  }

  // The dialog with a cut before the second stop and the first stint named, shot at every width, then saved
  await page.setViewportSize({ width: widths[0], height: 900 });
  await openRoute(page, address);
  const rows = await itinerary(page).getByRole("listitem").count();
  expect(
    rows,
    `plan run #${run.number} has no stop to cut at`,
  ).toBeGreaterThanOrEqual(3);
  let dialog = await openStints(page, "Split into stints");
  await startStintBefore(dialog, 2);
  await dialog.getByLabel("Name of stint 1").fill(FIRST_STINT);
  await expect(
    dialog.getByRole("button", { name: "Join back stint 2" }),
  ).toBeVisible();
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await shootBoth(page, testInfo, "stints-dialog", width);
  }
  await dialog.getByRole("button", { name: "Save stints" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);

  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });

    // The itinerary with its two stint headings, and the route card's "· 2 stints"
    await openRoute(page, address);
    await expect(itinerary(page).getByRole("heading")).toHaveCount(2);
    await expect(itinerary(page).getByRole("heading").first()).toHaveText(
      new RegExp(`^${FIRST_STINT} · `),
    );
    await expect(page.getByLabel("Totals")).toContainText("· 2 stints");
    await shootBoth(page, testInfo, "itinerary-stints", width, true);

    // The saved stints opened again with "Edit stints", cancelled
    dialog = await openStints(page, "Edit stints");
    await shootBoth(page, testInfo, "edit-stints-dialog", width);
    await dialog.getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
  }

  // A place added: the route is out of date, keeps its stints and says they will be cleared; it is not planned again
  const [name, lat, lon] = ADDED;
  const added = await page.request.post(`/api/projects/${projectId}/pois`, {
    data: { name, lat, lon },
  });
  expect(added.ok(), await added.text()).toBe(true);
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await openRoute(page, address);
    const plan = page.getByRole("button", { name: "Plan the route" });
    await expect(plan).toBeVisible();
    await expect(plan.locator("xpath=..")).toContainText(
      "Your 2 stints will be cleared.",
    );
    await expect(page.getByLabel("Totals")).toContainText("· 2 stints");
    await shootBoth(page, testInfo, "out-of-date-will-be-cleared", width);
  }

  console.log(`saved screenshots:\n${saved.join("\n")}`);
});

const failedIds = (run: Run) =>
  (run.report?.considered ?? [])
    .filter((row) => row.status === "failed")
    .map((row) => row.item_id);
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

const itinerary = (page: Page): Locator =>
  page.getByRole("list", { name: "Itinerary" });

// A page read afresh from the planner: a goto to the hash route already open would keep the answers read before.
async function openPage(page: Page, address: string): Promise<void> {
  await page.goto("about:blank");
  await page.goto(address);
  await expect(
    page.getByRole("button", { name: /^(Add|Build the trip)$/ }).first(),
  ).toBeVisible({ timeout: 60_000 });
}

async function openRoute(page: Page, address: string): Promise<void> {
  await openPage(page, address);
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible({
    timeout: 60_000,
  });
  await expect(itinerary(page).getByRole("listitem").first()).toBeVisible();
}

async function openDetails(page: Page, name: string): Promise<Locator> {
  await page
    .getByRole("list", { name: "Your trip" })
    .getByRole("button", { name, exact: true })
    .click();
  const details = page.getByRole("dialog", { name, exact: true });
  await expect(details).toBeVisible();
  return details;
}

/** Opens the stints dialog from the stints button of the route card (D441), named `label`. */
async function openStints(page: Page, label: string): Promise<Locator> {
  await page.getByRole("button", { name: label }).click();
  const dialog = page.getByRole("dialog", { name: "Split into stints" });
  await expect(dialog).toBeVisible();
  return dialog;
}

/** Presses "+ Start new stint here" right before the card at `row` (0-based). */
async function startStintBefore(dialog: Locator, row: number): Promise<void> {
  const top = (await dialog.locator(".stop-row").nth(row).boundingBox())!.y;
  let chosen: Locator | undefined;
  for (const cut of await dialog
    .getByRole("button", { name: "+ Start new stint here" })
    .all()) {
    if ((await cut.boundingBox())!.y < top) chosen = cut;
  }
  await chosen!.click();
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
    "../../.data/e2e/slice-stints",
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

// A project of its own holding the places, HOME Start and End; returns its id.
async function seed(page: Page, testInfo: TestInfo): Promise<string> {
  const project = await createDemoProject(
    page.request,
    `screenshots slice stints (${testInfo.project.name} ${Date.now()})`,
  );
  made.push(project.id);
  const ids: Record<string, string> = {};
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
  return project.id;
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
