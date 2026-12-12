// Evidence for the orchestrator's Pi gate (slice 12d, D559): full-page screenshots of the five phases of the Road map
// screen - Your map, Choose changes (France in place of the four French regions), Review, Applying (a download at
// "2.1 of 5.1 GB · 41 %"), Done and Not applied - at 1440, 768 and 390 px (chromium; 390 px also on webkit-iphone14),
// light and dark, saved under .data/e2e/slice-12d/ (gitignored), to be compared by eye with the approved sketch
// "Road map workflow - proposal". Never compared by the test, never run by CI: it skips itself unless
// SLICE_12D_SCREENSHOTS is set. The `@ui @manual` scenario "Each phase matches the approved sketch at three widths,
// light and dark" of slice-12d-road-map-workflow.feature.
//
// It never changes the road map of the planner it points at: Choose changes is a draft in the page; Review asks the
// planner's preview (it writes nothing); every phase shows the planner's own answer with its change rewritten inside
// Playwright (waiver W4: read once, fulfilled by the handler; Your map with no change, Applying, Done and Not applied
// with the sketch's), so whatever the Pi is doing the six screens can be shot; no POST or DELETE of
// /api/road-map/change ever leaves the browser (every one is aborted, and the test fails if one is seen).
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
import { mkdirSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page, type TestInfo } from "@playwright/test";

const username = process.env.PLANNER_BASIC_AUTH_USER;
const password = process.env.PLANNER_BASIC_AUTH_PASSWORD;
if (username && password) test.use({ httpCredentials: { username, password } });

const WIDTHS: Record<string, number[]> = {
  chromium: [1440, 768, 390],
  "webkit-iphone14": [390],
};
const OUT = path.join("..", ".data", "e2e", "slice-12d");

test.skip(!process.env.SLICE_12D_SCREENSHOTS, "Pi-gate evidence only");
test.use({ timezoneId: "Europe/Rome" });

type RoadMapAnswer = Record<string, unknown>;
const NO_CHANGE = { state: "none", start_at: null, added: [], removed: [] };
const PORTUGAL = [{ key: "portugal", name: "Portugal" }];

// Every change of the road map is stopped in the browser: the screenshots never touch the Pi's map.
async function neverChangeTheMap(page: Page): Promise<string[]> {
  const stopped: string[] = [];
  await page.route(/\/api\/road-map\/change$/, (route) => {
    stopped.push(route.request().method());
    return route.abort();
  });
  return stopped;
}

// W4: the planner's real answer is read once; each phase rewrites only its `change` (and, for Done, the last change);
// every later GET of the road map is fulfilled with the copy of the phase being shot, the handler never fetches.
async function answerAsThePhase(
  page: Page,
): Promise<(change: RoadMapAnswer, extra?: RoadMapAnswer) => void> {
  const real = (await (
    await page.request.get("/api/road-map")
  ).json()) as RoadMapAnswer;
  let answer: RoadMapAnswer = { ...real, change: NO_CHANGE };
  await page.route(/\/api\/road-map$/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: answer })
      : route.continue(),
  );
  return (change, extra = {}) => {
    answer = { ...real, ...extra, change };
  };
}

// A download of Portugal at "2.1 of 5.1 GB · 41 %", begun an hour ago (the sketch's figures).
function downloading(): RoadMapAnswer {
  const now = Date.now();
  const at = (minutes: number): string =>
    new Date(now + minutes * 60_000).toISOString();
  return {
    state: "running",
    step: "downloading",
    steps_done: 1,
    started_at: at(-60),
    ready_about: at(30),
    steps: [
      { step: "checking", ended_at: at(-59) },
      { step: "downloading", ended_at: null },
      { step: "building", ended_at: null },
      { step: "switching", ended_at: null },
    ],
    download: { done_bytes: 2_100_000_000, total_bytes: 5_100_000_000 },
    start_at: null,
    added: PORTUGAL,
    removed: [],
  };
}

const DONE = {
  state: "done",
  start_at: null,
  added: PORTUGAL,
  removed: [],
  result: {
    code: null,
    message: "Road map rebuilt. Portugal added.",
    finished_at: "2026-11-28T01:04:00Z",
  },
};
const LAST_CHANGE = {
  kind: "regions",
  added: PORTUGAL,
  removed: [],
  started_at: "2026-11-28T00:00:00Z",
  finished_at: "2026-11-28T01:04:00Z",
};
const NOT_APPLIED = {
  state: "failed",
  start_at: null,
  added: PORTUGAL,
  removed: [],
  result: {
    code: "disk",
    message:
      'The rebuild didn\'t finish: the Pi has 18 GB of free disk and needs 25 GB. The previous road map is back; nothing is lost. Your change is kept: free some space and press "Try again".',
    finished_at: "2026-11-28T01:04:00Z",
  },
};

async function openTheRoadMap(page: Page, phase: string): Promise<void> {
  await page.goto("/");
  await page
    .getByRole("navigation", { name: "Main" })
    .getByRole("link", { name: "Road map" })
    .click();
  await expect(
    page
      .getByRole("navigation", { name: "Road map steps" })
      .locator('[aria-current="step"]'),
  ).toHaveText(phase);
}

// Choose changes as in the sketch: France in place of the four French regions; a Pi already holding France (or not
// offering it) gets Portugal instead. Only the draft in the page changes.
async function chooseAChange(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Change regions" }).click();
  const form = page.getByRole("form", { name: "Search for a region" });
  for (const name of ["France", "Portugal"]) {
    await form.getByLabel("Region name").fill(name);
    await form.getByRole("button", { name: "Search", exact: true }).click();
    const results = form.getByRole("list", { name: "Search results" });
    await expect(results).toBeVisible();
    const add = results.getByRole("button", {
      name: `Add ${name}`,
      exact: true,
    });
    if ((await add.count()) === 1) {
      await add.click();
      break;
    }
  }
  await expect(
    page
      .getByRole("region", { name: "Change bar" })
      .getByRole("button", { name: "Review changes" }),
  ).toBeEnabled();
}

async function shoot(
  page: Page,
  phase: string,
  width: number,
  scheme: string,
): Promise<void> {
  await page.screenshot({
    path: path.join(OUT, `${phase}-${width}-${scheme}.png`),
    fullPage: true,
  });
}

for (const scheme of ["light", "dark"] as const)
  test(`the five phases at each width, ${scheme}`, async ({
    page,
  }, testInfo: TestInfo) => {
    const widths = WIDTHS[testInfo.project.name];
    test.skip(!widths, "chromium and webkit-iphone14 only");
    test.setTimeout(300_000);
    await page.emulateMedia({ colorScheme: scheme });
    const stopped = await neverChangeTheMap(page);
    const phaseIs = await answerAsThePhase(page);
    mkdirSync(OUT, { recursive: true });
    for (const width of widths) {
      await page.setViewportSize({ width, height: 900 });
      phaseIs(NO_CHANGE);
      await openTheRoadMap(page, "Your map");
      await shoot(page, "your-map", width, scheme);
      await chooseAChange(page);
      await shoot(page, "choose-changes", width, scheme);
      await page
        .getByRole("region", { name: "Change bar" })
        .getByRole("button", { name: "Review changes" })
        .click();
      await expect(page.getByRole("region", { name: "Review" })).toBeVisible();
      await shoot(page, "review", width, scheme);
      phaseIs(downloading());
      await openTheRoadMap(page, "Applying");
      await shoot(page, "applying", width, scheme);
      phaseIs(DONE, { last_change: LAST_CHANGE });
      await openTheRoadMap(page, "Done");
      await shoot(page, "done", width, scheme);
      phaseIs(NOT_APPLIED);
      await openTheRoadMap(page, "Not applied");
      await shoot(page, "not-applied", width, scheme);
    }
    expect(stopped).toEqual([]);
  });
