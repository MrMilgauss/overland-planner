// Evidence for the orchestrator's Pi gate (slice 06b, US-10b): full-page screenshots of a plan that fails because a
// place is too far from any road (its "X km from the nearest road" line and what the planner can bridge), then of the
// route planned again without it: the itinerary with the tags the real planner gave, "Check before you go" with its
// list of roads to check on the ground, and the map with any compromise road drawn orange dotted with "!". Then a stop
// with each tag ("closed road", "1.2 km off road", "closed road · 0.4 km", "driven back") and the Check dialog listing
// them, at 1440, 768 and 390 px (chromium; 390 px also on webkit-iphone14), light and dark, saved under
// .data/e2e/slice-06b/ (gitignored). Unlike the CI tests the real base map loads. Never compared, never run by CI: it
// skips itself unless SLICE_06B_SCREENSHOTS is set.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It makes one project of its own ("__demo screenshots slice 06b ...") and plans it for real; the project is deleted afterwards (test.afterAll,
// ./demoProjects.ts). It changes nothing outside that project. The places are synthetic places of the
// persona trip (D380) and the summit of the Pi scenario "A summit far from any road cannot be connected", never the
// owner's data.
//
// The screenshots follow the real planner's answer (D341): the failure shot is taken only when the plan fails
// `unreachable`; the failed items are then excluded and the trip is planned again (at most 3 more times) until a run is
// ready. Which roads the real planner tags depends on the road map, so the shots of every tag rewrite that ready run's
// stops inside Playwright (waiver W4, as compromise-legs.spec.ts) and are named `every-tag-*`; nothing is sent back.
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
const PLACES: [string, number, number][] = [
  [HOME, 45.0703, 7.6869],
  ["Lago Nero", 44.95, 7.6869],
  ["Rifugio Barbara", 44.774, 7.04],
  ["Rifugio Gardetta", 44.405, 7.18],
  ["Vetta del Monte Bianco", 45.8326, 6.8652],
];
const CLOSED =
  "Uses a road closed to traffic (no access, closed or restricted).";
const away = (name: string, km: string) =>
  `${name} is ${km} km from the nearest road. The last part is a straight line.`;
// The words of D453 and D464, one stop each, about the stop's own name (W4).
const EVERY_TAG: ((name: string) => { tag: string; sentence: string })[] = [
  () => ({ tag: "closed road", sentence: CLOSED }),
  (name) => ({ tag: "1.2 km off road", sentence: away(name, "1.2") }),
  (name) => ({
    tag: "closed road · 0.4 km",
    sentence: `${CLOSED} ${away(name, "0.4")}`,
  }),
  () => ({
    tag: "driven back",
    sentence:
      "Drives the trail back the way it came. Check it can be driven in reverse.",
  }),
];

const WIDTHS: Record<string, number[]> = {
  chromium: [1440, 768, 390],
  "webkit-iphone14": [390],
};

type Stop = Record<string, unknown> & { name: string; type: string };
type Run = {
  id: string;
  number: number;
  status: string;
  failure_reason?: string | null;
  messages?: string[];
  stops?: Stop[];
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

test("Screenshots of roads to check on the ground and of a place too far from any road", async ({
  page,
}, testInfo) => {
  test.skip(!process.env.SLICE_06B_SCREENSHOTS, "Pi gate evidence only");
  const widths = WIDTHS[testInfo.project.name];
  test.skip(!widths, "chromium and webkit-iphone14 only");
  test.setTimeout(1_200_000);

  const projectId = await seed(page, testInfo);
  const address = `/?e2e=1#/projects/${projectId}`;

  // The real plan (D341): a summit far from any road fails it, and the failure says how far
  let run = await planOnce(page, projectId);
  if (isUnreachable(run)) {
    for (const width of widths) {
      await page.setViewportSize({ width, height: 900 });
      await openPage(page, address);
      await expect(page.locator("[data-plan-state]")).toHaveText(
        /Couldn't plan/,
      );
      await shootBoth(page, testInfo, "too-far-failure", width);
    }
  } else {
    console.log(`no too-far failure to shoot: ${about(run)}`);
  }
  for (let again = 1; run.status !== "ready"; again++) {
    expect(isUnreachable(run), `not a plan to go on from: ${about(run)}`).toBe(
      true,
    );
    expect(
      again,
      `still unreachable after 3 more plans: ${about(run)}`,
    ).toBeLessThanOrEqual(3);
    await exclude(page, projectId, failedIds(run));
    run = await planOnce(page, projectId);
  }
  const tagged = (run.stops ?? []).filter((stop) => stop.check);
  console.log(
    `plan run #${run.number}: ${tagged.length} roads to check on the ground (${tagged.map((stop) => stop.name).join(", ")})`,
  );

  // The route as the real planner answered: its tags, the Check dialog and the map
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await openRoute(page, address);
    await shootBoth(page, testInfo, "itinerary", width, true);
    if (await openCheck(page)) {
      await shootBoth(page, testInfo, "check-dialog", width);
      await page.keyboard.press("Escape");
    }
  }

  // W4: a stop with each tag and the Check dialog listing them (the real run's stops, rewritten in the browser only)
  const stops = run.stops ?? [];
  expect(
    stops.length,
    `plan run #${run.number} has too few stops for every tag`,
  ).toBeGreaterThanOrEqual(EVERY_TAG.length + 1);
  const rewritten = {
    ...run,
    stops: stops.map((stop, row) => ({
      ...stop,
      check:
        row >= 1 && row <= EVERY_TAG.length
          ? EVERY_TAG[row - 1](stop.name)
          : null,
    })),
  };
  await page.route(new RegExp(`/api/plan-runs/${run.id}$`), (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: rewritten })
      : route.continue(),
  );
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await openRoute(page, address);
    await expect(itinerary(page).locator(".tag")).toHaveCount(EVERY_TAG.length);
    await shootBoth(page, testInfo, "every-tag-itinerary", width, true);
    expect(await openCheck(page)).toBe(true);
    await shootBoth(page, testInfo, "every-tag-check-dialog", width);
    await page.keyboard.press("Escape");
  }

  console.log(`saved screenshots:\n${saved.join("\n")}`);
});

const failedIds = (run: Run) =>
  (run.report?.considered ?? [])
    .filter((row) => row.status === "failed")
    .map((row) => row.item_id);
const about = (run: Run) =>
  `plan run #${run.number} is ${run.status}, reason ${run.failure_reason ?? "none"}: ${(run.messages ?? []).join(" ")}`;
const isUnreachable = (run: Run) =>
  run.status === "failed" &&
  run.failure_reason === "unreachable" &&
  failedIds(run).length > 0;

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

/** Opens "Check before you go" from its "⚠ N" button when the route has one; false when it has none. */
async function openCheck(page: Page): Promise<boolean> {
  const button = page.getByRole("button", {
    name: /^Check before you go, \d+$/,
  });
  if ((await button.count()) === 0) return false;
  await button.click();
  await expect(
    page.getByRole("dialog", { name: "Check before you go" }),
  ).toBeVisible();
  return true;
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
    "../../.data/e2e/slice-06b",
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
    `screenshots slice 06b (${testInfo.project.name} ${Date.now()})`,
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
