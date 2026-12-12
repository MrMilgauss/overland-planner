// Evidence for the orchestrator's Pi gate (slice 12d, D559): full-page screenshots of the five phases of the Road map
// screen - Your map, Choose changes (France in place of the four French regions), Review, Applying (a download at
// "2.1 of 5.1 GB · 41 %"), Done and Not applied - at 1440, 768 and 390 px (chromium; 390 px also on webkit-iphone14),
// light and dark, saved under .data/e2e/slice-12d/ (gitignored), to be compared by eye with the approved sketch
// "Road map workflow - proposal". Never compared by the test, never run by CI: it skips itself unless
// SLICE_12D_SCREENSHOTS is set. The `@ui @manual` scenario "Each phase matches the approved sketch at three widths,
// light and dark" of slice-12d-road-map-workflow.feature.
//
// It never changes the road map of the planner it points at: Choose changes is a draft in the page; Review asks the
// planner's preview (it writes nothing); Applying, Done and Not applied are the planner's own answer rewritten inside
// Playwright (waiver W4: read once, fulfilled by the handler); no POST or DELETE of /api/road-map/change ever leaves
// the browser (every one is aborted, and the test fails if one is seen).
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
import { mkdirSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

const username = process.env.PLANNER_BASIC_AUTH_USER;
const password = process.env.PLANNER_BASIC_AUTH_PASSWORD;
if (username && password) test.use({ httpCredentials: { username, password } });

const WIDTHS: Record<string, number[]> = {
  chromium: [1440, 768, 390],
  "webkit-iphone14": [390],
};
const PHASES = [
  "your-map",
  "choose-changes",
  "review",
  "applying",
  "done",
  "not-applied",
] as const;
const OUT = path.join("..", ".data", "e2e", "slice-12d");

test.skip(!process.env.SLICE_12D_SCREENSHOTS, "Pi-gate evidence only");
test.use({ timezoneId: "Europe/Rome" });

// Every change of the road map is stopped in the browser: the screenshots never touch the Pi's map.
async function neverChangeTheMap(page: Page): Promise<string[]> {
  const stopped: string[] = [];
  await page.route(/\/api\/road-map\/change$/, (route) => {
    stopped.push(route.request().method());
    return route.abort();
  });
  return stopped;
}

for (const scheme of ["light", "dark"] as const)
  test.fixme(`the five phases at each width, ${scheme}`, async ({
    page,
  }, testInfo) => {
    await page.emulateMedia({ colorScheme: scheme });
    const stopped = await neverChangeTheMap(page);
    mkdirSync(OUT, { recursive: true });
    for (const width of WIDTHS[testInfo.project.name] ?? []) {
      await page.setViewportSize({ width, height: 900 });
      for (const phase of PHASES) {
        // DELIVER: reach `phase` (W4 for applying, done and not-applied), then
        await page.screenshot({
          path: path.join(OUT, `${phase}-${width}-${scheme}.png`),
          fullPage: true,
        });
      }
    }
    expect(stopped).toEqual([]);
  });
