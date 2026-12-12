// Slice 12d, change the road map as one clear workflow (US-27, US-30, US-31 reworked; D559): the Playwright @ui
// scenarios of tests/acceptance/overland_route_planner_mvp/slice-12d-road-map-workflow.feature, one test per scenario
// (one per outline row), named after it (DISTILL D560). Every test is `test.fixme` until the DELIVER step that builds
// its phase; the Gherkin lines are kept in each body as its plan. The @vitest scenarios are
// web/src/lib/roadMapDraft.test.ts; the sketch check is slice-12d-screenshots.spec.ts.
//
// Runs in CI job 7 on chromium (1440 x 900 set per test) and webkit-iphone14 (390 px) against the packaged planner on
// PLANNER_URL with the slice 12c fixture volume (ROAD_MAP_FIXTURE_DIR: the eight regions, 6.4 GB, map data of
// 27 November 2026; the region service stand-in .github/scripts/fake-geofabrik.py, which serves france.poly since 12d).
// As road-map.spec.ts: a test that writes a real change into the shared changes folder runs on chromium only and
// leaves the folder as it found it; the helper's notes (running.txt, progress.txt, result.txt) are written by the test
// itself, as the acceptance steps write them (PINs of steps/road_map_workflow_steps.py); states the packaged planner
// cannot reach (a rebuild ended well on a map it does not serve, the clock of "15 days old") are rewritten inside
// Playwright with `answerWith` (waiver W4: the real answer read once, the handler only fulfills it).
//
// The screens (owner sketch "Road map workflow - proposal", D559; names DELIVER may change with the component):
// - a step bar `navigation "Road map steps"` with five items, the current one `aria-current="step"`: "Your map",
//   "Choose changes", "Review", "Applying", "Done" (or "Not applied");
// - Your map: `list "Loaded regions"` (read-only), the line "Last change: ...", buttons "Change regions" (main) and
//   "Refresh map data", and below it the closed `details` "Roads the planner remembers · N" (KnownRoadsBox);
// - Choose changes: `list "Regions after the change"`, each row's mark ("Kept", "Removing", "Adding",
//   "Replaced by <region>") and its "Remove <region>" or "Undo <region>" button; `form "Add a region"`; the sticky
//   `region "Change bar"` with its text, "Discard" and "Review changes";
// - Review: `region "Review"` with "+ <region>" and "− <region>" lines, the result line, "Takes about", the planning
//   pause, the sentence that the current map keeps working, radios "Now" and "Tonight", "Apply now" or
//   "Schedule for HH:MM", "Back to changes"; a refusal is `role="alert"`;
// - Applying: `region "Applying"` with "Started HH:MM · ready about HH:MM", four `listitem`s of `list "Rebuild steps"`,
//   the download's `progressbar` with its text, "Region changes are locked until this finishes.", "Cancel";
// - Done: "Road map updated", "See road map"; Not applied: "Changes not applied", "Your current map is untouched",
//   "Try again", "Edit changes", "Discard changes".
import {
  expect,
  test,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import { rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { serveTheBaseMap } from "./blankTile";

const AT_LAPTOP = { width: 1440, height: 900 };
const AT_PHONE = { width: 390, height: 844 };
const GB = 1_000_000_000;

test.use({ timezoneId: "Europe/Rome" });

const CHANGES_DIR = join(process.env.ROAD_MAP_FIXTURE_DIR ?? "", "changes");
const WRITTEN = [
  "request.txt",
  "cancelled.txt",
  "running.txt",
  "progress.txt",
  "result.txt",
  "previous-result.txt",
  "result-seen.txt",
  "stop.txt",
];
test.beforeEach(async ({ page }, testInfo) => {
  writeFileSync(join(CHANGES_DIR, "helper-seen"), "");
  await serveTheBaseMap(page, testInfo);
});
test.afterEach(({}, testInfo) => {
  if (testInfo.project.name !== "chromium") return;
  for (const note of WRITTEN) rmSync(join(CHANGES_DIR, note), { force: true });
});

// ============================================================================================ helpers
const stepBar = (page: Page): Locator =>
  page.getByRole("navigation", { name: "Road map steps" });
const changeBar = (page: Page): Locator =>
  page.getByRole("region", { name: "Change bar" });
const draftList = (page: Page): Locator =>
  page.getByRole("list", { name: "Regions after the change" });

async function openTheRoadMap(page: Page): Promise<void> {
  await page.goto("/");
  await page
    .getByRole("navigation", { name: "Main" })
    .getByRole("link", { name: "Road map" })
    .click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Road map" }),
  ).toBeVisible();
}

async function expectPhase(page: Page, phase: string): Promise<void> {
  await expect(stepBar(page).locator('[aria-current="step"]')).toHaveText(
    phase,
  );
}

// The row of a region by its own name (a row marked "Replaced by France" is not the row of France).
function rowOf(page: Page, name: string): Locator {
  return draftList(page)
    .getByRole("listitem")
    .filter({ has: page.getByText(name, { exact: true }) });
}

// The helper's notes as the helper writes them (D562, D563 PINs), for the phases the packaged planner cannot reach.
function helperIsRunning(note: Record<string, string | number>): void {
  writeFileSync(
    join(CHANGES_DIR, "progress.txt"),
    Object.entries(note)
      .map(([key, value]) => `${key}=${value}\n`)
      .join(""),
  );
}

const BOX = "Roads the planner remembers";
type RoadMapAnswer = Record<string, unknown>;

// W4 without a race (as road-map.spec.ts): the planner's real answer is read once now, changed, and every later GET of
// the road map is fulfilled with that copy; the handler never fetches.
async function answerWith<T>(
  page: Page,
  change: (real: T) => T,
): Promise<void> {
  const real = (await (await page.request.get("/api/road-map")).json()) as T;
  const rewritten = change(real);
  await page.route(/\/api\/road-map$/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: rewritten })
      : route.continue(),
  );
}

// One trip planned by the planner through its own API (as known-roads.spec.ts): Torino as Start and End, and Milano;
// its name, once the planner remembers its roads.
async function planOneTrip(page: Page, testInfo: TestInfo): Promise<string> {
  const name = `Remembered roads (${testInfo.project.name} ${Date.now()})`;
  const { id } = (await (
    await page.request.post("/api/projects", { data: { name } })
  ).json()) as { id: string };
  const ids: string[] = [];
  for (const [place, lat, lon] of [
    ["Torino", 45.0703, 7.6869],
    ["Milano", 45.4642, 9.19],
  ] as const) {
    const item = (await (
      await page.request.post(`/api/projects/${id}/pois`, {
        data: { name: place, lat, lon },
      })
    ).json()) as { id: string };
    ids.push(item.id);
  }
  await page.request.put(`/api/projects/${id}/anchors`, {
    data: { start_item_id: ids[0], end_item_id: ids[0] },
  });
  const accepted = await page.request.post(`/api/projects/${id}/plan-runs`);
  expect(accepted.status()).toBe(202);
  const { job_id: jobId } = (await accepted.json()) as { job_id: string };
  await expect
    .poll(
      async () =>
        (
          (await (
            await page.request.get(`/api/plan-jobs/${jobId}`)
          ).json()) as {
            state: string;
          }
        ).state,
      { timeout: 120_000, message: "the planner's job ends" },
    )
    .toBe("done");
  return name;
}

// Referenced by the bodies DELIVER writes; kept so the widths and figures are decided once.
void AT_LAPTOP;
void GB;
void helperIsRunning;

// ============================================================================================ Your map
// @US-27 @ui @D559 @D563
test("Your map shows what is loaded, how old it is and the last change", async ({
  page,
}) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given the served map holds the eight regions, 6.4 GB, with map data of 27 November 2026
  // And the last change was a refresh of the map data that ended on 27 November 2026 after 88 minutes  (W4: last_change)
  await answerWith<RoadMapAnswer>(page, (real) => ({
    ...real,
    last_change: {
      kind: "refresh",
      added: [],
      removed: [],
      started_at: "2026-11-27T00:00:00Z",
      finished_at: "2026-11-27T01:28:00Z",
    },
  }));
  // And today is 12 December 2026  (page.clock.setFixedTime)
  await page.clock.setFixedTime(new Date("2026-12-12T10:00:00Z"));
  // When Marco opens "Road map"
  await openTheRoadMap(page);
  // Then the step bar marks "Your map"
  await expectPhase(page, "Your map");
  await expect(stepBar(page).getByRole("listitem")).toHaveText([
    "Your map",
    "Choose changes",
    "Review",
    "Applying",
    "Done",
  ]);
  // And he reads "8 regions · 6.4 GB" and "Map data: 27 November 2026 · 15 days old"
  await expect(page.getByText("8 regions · 6.4 GB")).toBeVisible();
  await expect(
    page.getByText("Map data: 27 November 2026 · 15 days old"),
  ).toBeVisible();
  // And he reads "Last change: refreshed on 27 Nov, took 88 min"
  await expect(
    page.getByText("Last change: refreshed on 27 Nov, took 88 min"),
  ).toBeVisible();
  // And the eight regions are listed with no Remove button
  const loaded = page.getByRole("list", { name: "Loaded regions" });
  await expect(loaded.getByRole("listitem")).toHaveCount(8);
  await expect(page.getByRole("button", { name: /^Remove / })).toHaveCount(0);
  // And the main action is "Change regions", with "Refresh map data" beside it
  await expect(
    page.getByRole("button", { name: "Change regions" }),
  ).toHaveClass(/primary/);
  await expect(
    page.getByRole("button", { name: "Refresh map data" }),
  ).toBeVisible();
});

// @US-27 @ui @edge @D559
test("The roads the planner remembers are in their own closed panel below the regions", async ({
  page,
}, testInfo) => {
  test.setTimeout(180_000);
  await page.setViewportSize(AT_LAPTOP);
  // Given the planner remembers roads from earlier plans  (as known-roads.spec.ts: one planned trip)
  const trip = await planOneTrip(page, testInfo);
  const known = (await (await page.request.get("/api/known-roads")).json()) as {
    roads: number;
    trips: { name: string; roads: number }[];
  };
  const ours = known.trips.find((row) => row.name === trip)!;
  expect(ours.roads).toBeGreaterThan(0);
  // When Marco opens "Road map"
  await openTheRoadMap(page);
  // Then a closed panel "Roads the planner remembers" with their number sits below the regions
  const panel = page.locator("details").filter({ hasText: BOX });
  const title = panel.locator("summary");
  await expect(title).toHaveText(
    `${BOX} · ${known.roads.toLocaleString("en-GB")}`,
  );
  await expect(panel).not.toHaveAttribute("open");
  const box = page.getByRole("region", { name: BOX });
  const row = box.getByRole("listitem").filter({ hasText: trip });
  await expect(row).toBeHidden();
  const regions = await page
    .getByRole("list", { name: "Loaded regions" })
    .boundingBox();
  expect((await title.boundingBox())!.y).toBeGreaterThan(
    regions!.y + regions!.height,
  );
  // And opening it shows the roads and "Forget" as before
  await title.click();
  await expect(row).toContainText(`${ours.roads.toLocaleString("en-GB")} road`);
  await expect(
    row.getByRole("button", { name: `Forget the roads of ${trip}` }),
  ).toBeVisible();
});

// ============================================================================================ Choose changes
const FRENCH = [
  "Rhone-Alpes",
  "Provence Alpes-Cote-d'Azur",
  "Languedoc-Roussillon",
  "Midi-Pyrenees",
];

// Marco on "Your map" presses "Change regions".
async function chooseChanges(page: Page): Promise<void> {
  await openTheRoadMap(page);
  await page.getByRole("button", { name: "Change regions" }).click();
  await expectPhase(page, "Choose changes");
}

// Every request that would reach the Pi or ask the planner about a change (plan, preview, cancel).
function sentToThePi(page: Page): string[] {
  const sent: string[] = [];
  page.on("request", (request) => {
    if (
      request.url().includes("/api/road-map/change") &&
      request.method() !== "GET"
    )
      sent.push(`${request.method()} ${request.url()}`);
  });
  return sent;
}

async function searchFor(page: Page, words: string): Promise<Locator> {
  const form = page.getByRole("form", { name: "Search for a region" });
  await form.getByLabel("Region name").fill(words);
  await form.getByRole("button", { name: "Search", exact: true }).click();
  return form.getByRole("list", { name: "Search results" });
}

async function addFromSearch(page: Page, name: string): Promise<void> {
  await (
    await searchFor(page, name)
  )
    .getByRole("button", { name: `Add ${name}`, exact: true })
    .click();
}

async function servedNames(page: Page): Promise<string[]> {
  const { served } = (await (
    await page.request.get("/api/road-map")
  ).json()) as {
    served: { regions: { name: string }[] };
  };
  return served.regions.map((region) => region.name);
}

// @US-27 @ui @D559
test("Choose changes lists the regions after the change, with nothing changed yet", async ({
  page,
}) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco is on "Your map" with the eight regions loaded
  // When he presses "Change regions"
  await chooseChanges(page);
  // Then the step bar marks "Choose changes"
  // And each of the eight regions is marked "Kept" with a Remove button
  const rows = draftList(page).getByRole("listitem");
  await expect(rows).toHaveCount(8);
  for (const name of await servedNames(page)) {
    await expect(rowOf(page, name)).toContainText("Kept");
    await expect(
      rowOf(page, name).getByRole("button", { name: `Remove ${name}` }),
    ).toBeVisible();
  }
  // And "Add a region" is beside the list
  const add = page.getByRole("region", { name: "Add a region" });
  await expect(
    add.getByRole("form", { name: "Search for a region" }),
  ).toBeVisible();
  // And the change bar reads "No changes · 6.4 GB" and "Review changes" cannot be pressed
  await expect(changeBar(page)).toContainText("No changes · 6.4 GB");
  await expect(
    changeBar(page).getByRole("button", { name: "Review changes" }),
  ).toBeDisabled();
});

// @US-27 @ui @D559
test("Removing a region marks it and the change bar counts it", async ({
  page,
}) => {
  await page.setViewportSize(AT_LAPTOP);
  const sent = sentToThePi(page);
  // Given Marco is choosing changes to the eight regions
  await chooseChanges(page);
  // When he removes Austria
  await rowOf(page, "Austria")
    .getByRole("button", { name: "Remove Austria" })
    .click();
  // Then Austria is marked "Removing" with an Undo button
  await expect(rowOf(page, "Austria")).toContainText("Removing");
  await expect(
    rowOf(page, "Austria").getByRole("button", { name: "Undo Austria" }),
  ).toBeVisible();
  // And the change bar reads "1 change · 6.4 GB → 5.7 GB" and "Review changes" can be pressed
  await expect(changeBar(page)).toContainText("1 change · 6.4 GB → 5.7 GB");
  await expect(
    changeBar(page).getByRole("button", { name: "Review changes" }),
  ).toBeEnabled();
  // And nothing has been sent to the Pi
  expect(sent).toEqual([]);
});

// @US-27 @ui @edge @D559
test("The last region cannot be removed", async ({ page }) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco is choosing changes and has removed every region but Italy
  await chooseChanges(page);
  for (const name of await servedNames(page)) {
    if (name === "Italy") continue;
    await rowOf(page, name)
      .getByRole("button", { name: `Remove ${name}` })
      .click();
  }
  // When he looks at the row of Italy
  const italy = rowOf(page, "Italy");
  await expect(italy).toContainText("Kept");
  // Then Italy has no Remove button
  await expect(italy.getByRole("button")).toHaveCount(0);
  await expect(changeBar(page)).toContainText("7 changes · 6.4 GB → 2.2 GB");
});

// @US-27 @ui @edge @D559
test("Discard drops the changes and the map is as it was", async ({ page }) => {
  await page.setViewportSize(AT_LAPTOP);
  const sent = sentToThePi(page);
  // Given Marco has removed Austria from the changes
  await chooseChanges(page);
  await rowOf(page, "Austria")
    .getByRole("button", { name: "Remove Austria" })
    .click();
  // When he presses "Discard"
  await changeBar(page).getByRole("button", { name: "Discard" }).click();
  // Then the step bar marks "Your map" with the eight regions loaded
  await expectPhase(page, "Your map");
  await expect(
    page.getByRole("list", { name: "Loaded regions" }).getByRole("listitem"),
  ).toHaveCount(8);
  // And nothing has been sent to the Pi
  expect(sent).toEqual([]);
  // and choosing again starts from nothing changed
  await page.getByRole("button", { name: "Change regions" }).click();
  await expect(rowOf(page, "Austria")).toContainText("Kept");
});

// @US-27 @ui @phone @edge @D559
test("On a phone the change bar stays in view", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "webkit-iphone14", "the phone only");
  await page.setViewportSize(AT_PHONE);
  // Given Marco is choosing changes on his phone with Portugal added
  await chooseChanges(page);
  await addFromSearch(page, "Portugal");
  await expect(rowOf(page, "Portugal")).toContainText("Adding");
  await expect(changeBar(page)).toBeInViewport();
  // When he scrolls to the end of the list
  await rowOf(page, "Portugal").scrollIntoViewIfNeeded();
  // Then the change bar is still in view, nothing scrolls sideways and every button is at least 44 px high
  await expect(changeBar(page)).toBeInViewport();
  await expect(changeBar(page)).toContainText("1 change · 6.4 GB → 6.8 GB");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  for (const button of await page.getByRole("button").all()) {
    if (!(await button.isVisible())) continue;
    expect((await button.boundingBox())!.height).toBeGreaterThanOrEqual(44);
  }
});

// ============================================================================================ containment
// @US-27 @ui @D559 @D561
test("Adding France replaces the four French regions and says why", async ({
  page,
}) => {
  await page.setViewportSize(AT_LAPTOP);
  const sent = sentToThePi(page);
  // Given Marco is choosing changes to the eight regions
  await chooseChanges(page);
  // When he adds France from "Add a region"
  await addFromSearch(page, "France");
  // Then France is marked "Adding"
  await expect(rowOf(page, "France")).toContainText("Adding");
  // And Rhone-Alpes, Provence Alpes-Cote-d'Azur, Languedoc-Roussillon and Midi-Pyrenees are each marked "Replaced by France"
  for (const name of FRENCH)
    await expect(rowOf(page, name)).toContainText("Replaced by France");
  // And one line says France contains them, so they are replaced
  const why = page.getByText(/^France contains .*, so they are replaced\.$/);
  await expect(why).toHaveCount(1);
  for (const name of FRENCH) await expect(why).toContainText(name);
  // And the change bar reads "5 changes · 6.4 GB → 8.3 GB"
  await expect(changeBar(page)).toContainText("5 changes · 6.4 GB → 8.3 GB");
  expect(sent).toEqual([]);
});

// @US-27 @ui @edge @D561
test("Undoing France brings the four French regions back", async ({ page }) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco has added France in place of the four French regions
  await chooseChanges(page);
  await addFromSearch(page, "France");
  await expect(rowOf(page, "France")).toContainText("Adding");
  // When he undoes France
  await rowOf(page, "France")
    .getByRole("button", { name: "Undo France" })
    .click();
  // Then the four French regions are marked "Kept" again
  for (const name of FRENCH)
    await expect(rowOf(page, name)).toContainText("Kept");
  await expect(rowOf(page, "France")).toHaveCount(0);
  await expect(page.getByText(/so they are replaced/)).toHaveCount(0);
  // And the change bar reads "No changes · 6.4 GB"
  await expect(changeBar(page)).toContainText("No changes · 6.4 GB");
});

// @US-27 @ui @edge @D561
test("A region inside a region of the changes shows where it is and cannot be added", async ({
  page,
}) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco has added France in place of the four French regions
  await chooseChanges(page);
  await addFromSearch(page, "France");
  await expect(rowOf(page, "France")).toContainText("Adding");
  // When he searches "Rhone" in "Add a region"
  const results = await searchFor(page, "Rhone");
  // Then "Rhone-Alpes" shows "In France" and has no Add button
  const rhone = results
    .getByRole("listitem")
    .filter({ hasText: "Rhone-Alpes" });
  await expect(rhone).toContainText("In France");
  await expect(rhone.getByRole("button")).toHaveCount(0);
});

// The names of the regions the planner was asked about: the served ones by their key, and France from the list.
async function namesOfKeys(page: Page, keys: string[]): Promise<string[]> {
  const { served } = (await (
    await page.request.get("/api/road-map")
  ).json()) as { served: { regions: { key: string; name: string }[] } };
  const { results } = (await (
    await page.request.get("/api/road-map/catalogue?q=France")
  ).json()) as { results: { key: string; name: string }[] };
  const named = new Map(
    [...served.regions, ...results].map((region) => [region.key, region.name]),
  );
  return keys.map((key) => named.get(key) ?? key).sort();
}

// @US-27 @ui @error @D561
test("The cost of France asked of the planner holds France and not the four French regions", async ({
  page,
}) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco has added France in place of the four French regions
  await chooseChanges(page);
  await addFromSearch(page, "France");
  await expect(rowOf(page, "France")).toContainText("Adding");
  // When he presses "Review changes"
  const asked = page.waitForRequest(
    (request) =>
      request.url().endsWith("/api/road-map/change/preview") &&
      request.method() === "POST",
  );
  await changeBar(page).getByRole("button", { name: "Review changes" }).click();
  // Then the regions the planner was asked about are Italy, Spain, Switzerland, Austria and France
  //      (the body of POST /api/road-map/change/preview read with page.waitForRequest)
  const { region_keys: keys } = (await asked).postDataJSON() as {
    region_keys: string[];
  };
  expect(await namesOfKeys(page, keys)).toEqual([
    "Austria",
    "France",
    "Italy",
    "Spain",
    "Switzerland",
  ]);
  // And Review lists "+ France" and, for each of the four French regions, "− <region> (inside France)"
  await expect(
    review(page).getByText("+ France", { exact: true }),
  ).toBeVisible();
  for (const name of FRENCH)
    await expect(
      review(page).getByText(`− ${name} (inside France)`, { exact: true }),
    ).toBeVisible();
});

// ============================================================================================ Review
const review = (page: Page): Locator =>
  page.getByRole("region", { name: "Review" });

// Marco has added Portugal to the changes and presses "Review changes".
async function reviewPortugal(page: Page): Promise<void> {
  await chooseChanges(page);
  await addFromSearch(page, "Portugal");
  await expect(rowOf(page, "Portugal")).toContainText("Adding");
  await changeBar(page).getByRole("button", { name: "Review changes" }).click();
}

// No control that changes the regions is on the screen.
async function expectNoEditing(page: Page): Promise<void> {
  for (const name of ["Change regions", "Refresh map data", /^Remove /])
    await expect(page.getByRole("button", { name })).toHaveCount(0);
  await expect(
    page.getByRole("form", { name: "Search for a region" }),
  ).toHaveCount(0);
}

// @US-27 @US-31 @ui @D559
test("Review shows the planner's size and time for exactly the changes", async ({
  page,
}) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco has added Portugal to the changes
  // When he presses "Review changes"
  await reviewPortugal(page);
  // Then the step bar marks "Review"
  await expectPhase(page, "Review");
  // And Review lists "+ Portugal" and the result "9 regions, 6.8 GB"
  await expect(
    review(page).getByText("+ Portugal", { exact: true }),
  ).toBeVisible();
  await expect(review(page)).toContainText("9 regions, 6.8 GB");
  // And it shows the download size, "Takes about 58 minutes" and that planning is paused about 41 minutes near the end only
  await expect(review(page)).toContainText("Download 6.8 GB");
  await expect(review(page)).toContainText("Takes about 58 minutes");
  await expect(review(page)).toContainText(
    "Planning is paused about 41 minutes, near the end only",
  );
  // And it says the current map keeps working until the switch
  await expect(review(page)).toContainText(
    "Your current map keeps working until the switch",
  );
  // And When offers "Now" or "Tonight" at a time, with "Apply now" as the main action and "Back to changes"
  await expect(review(page).getByRole("radio", { name: "Now" })).toBeChecked();
  await expect(
    review(page).getByRole("radio", { name: "Tonight" }),
  ).toBeVisible();
  await expect(
    review(page).getByRole("button", { name: "Apply now" }),
  ).toHaveClass(/primary/);
  await expect(
    review(page).getByRole("button", { name: "Back to changes" }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

// @US-27 @ui @edge @D559
test("Back to changes keeps the changes", async ({ page }) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco is on Review with Portugal added
  await reviewPortugal(page);
  await expectPhase(page, "Review");
  // When he presses "Back to changes"
  await review(page).getByRole("button", { name: "Back to changes" }).click();
  // Then Portugal is still marked "Adding" and the change bar reads "1 change · 6.4 GB → 6.8 GB"
  await expectPhase(page, "Choose changes");
  await expect(rowOf(page, "Portugal")).toContainText("Adding");
  await expect(changeBar(page)).toContainText("1 change · 6.4 GB → 6.8 GB");
});

// @US-31 @ui @D559
test("Refresh map data goes straight to Review", async ({ page }) => {
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco is on "Your map" with the eight regions loaded
  await openTheRoadMap(page);
  await expect(
    page.getByRole("list", { name: "Loaded regions" }).getByRole("listitem"),
  ).toHaveCount(8);
  // When he presses "Refresh map data"
  await page.getByRole("button", { name: "Refresh map data" }).click();
  // Then Review reads "Same 8 regions, fresh map data" with its size and time
  await expectPhase(page, "Review");
  await expect(review(page)).toContainText("Same 8 regions, fresh map data");
  await expect(review(page)).toContainText("Download 6.4 GB");
  await expect(review(page)).toContainText(/Takes about \d+ minutes/);
  // And "Cancel" brings him back to "Your map"
  await review(page).getByRole("button", { name: "Cancel" }).click();
  await expectPhase(page, "Your map");
  await expect(
    page.getByRole("list", { name: "Loaded regions" }).getByRole("listitem"),
  ).toHaveCount(8);
});

// Marco chooses "Tonight" at the time and presses "Schedule for <time>".
async function scheduleTonight(page: Page, time: string): Promise<void> {
  await review(page).getByRole("radio", { name: "Tonight" }).check();
  await review(page).getByLabel("Start time").fill(time);
  await review(page)
    .getByRole("button", { name: `Schedule for ${time}` })
    .click();
}

// @US-31 @ui @D559
test("Scheduling for tonight shows the planned change with its start time and Cancel", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes a real change into the folder both projects share",
  );
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco is on Review with Portugal added
  await reviewPortugal(page);
  // When he chooses "Tonight" at 02:00 and presses "Schedule for 02:00"
  await scheduleTonight(page, "02:00");
  // Then the step bar marks "Applying" and the panel says the change starts at 02:00
  await expectPhase(page, "Applying");
  await expect(page.getByText(/planned for .*02:00/)).toBeVisible();
  // And it offers "Cancel" and no way to change regions
  await expect(page.getByRole("button", { name: "Cancel" })).toBeVisible();
  await expectNoEditing(page);
});

// @US-31 @ui @edge @D559
test("Cancelling a planned change returns to Your map with nothing changed", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes a real change into the folder both projects share",
  );
  await page.setViewportSize(AT_LAPTOP);
  // Given Marco has scheduled Portugal for tonight at 02:00
  await reviewPortugal(page);
  await scheduleTonight(page, "02:00");
  await expectPhase(page, "Applying");
  // When he presses "Cancel"
  await page.getByRole("button", { name: "Cancel" }).click();
  // Then the step bar marks "Your map" with the eight regions loaded and nothing is planned
  await expectPhase(page, "Your map");
  await expect(
    page.getByRole("list", { name: "Loaded regions" }).getByRole("listitem"),
  ).toHaveCount(8);
  await expect(page.getByRole("button", { name: "Cancel" })).toHaveCount(0);
  const { change } = (await (
    await page.request.get("/api/road-map")
  ).json()) as { change: { state: string } };
  expect(["none", "cancelled"]).toContain(change.state);
  expect(await servedNames(page)).not.toContain("Portugal");
});

// ============================================================================================ Applying
// @US-30 @ui @D559 @D562
test.fixme("Apply now locks the screen and shows the applying panel", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes a real change into the folder both projects share",
  );
  // Given Marco is on Review with Portugal added
  // When he presses "Apply now"  (the fixture map's day refuses "now": dayHasNoMap as road-map.spec.ts)
  // Then the step bar marks "Applying"
  // And the panel says when it started and when it should be ready, what is being applied, and
  //     "You can close this page; the Pi carries on"
  // And it lists four steps: check room, download 6.8 GB, build with planning paused, and switch
  // And it says "Region changes are locked until this finishes." with "Cancel" and "Cancelling keeps your current map"
  void page;
});

// @US-30 @ui @D559 @D562
test.fixme("A running download shows how much has arrived of how much is expected", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes the helper's notes into the folder both projects share",
  );
  // Given the Pi is downloading the change adding Portugal and 2.1 GB of 5.1 GB have arrived
  //       (running.txt from a real POST renamed, progress.txt: step=downloading, checking_at, downloading_at,
  //        download_done_bytes=2100000000, download_total_bytes=5100000000)
  // When Marco opens "Road map"
  // Then the download step reads "2.1 of 5.1 GB · 41 %" with a bar at 41 %  (progressbar aria-valuenow 41)
  // And the check step shows the time it ended
  void page;
});

// @US-30 @ui @edge @D562
test.fixme("During the build the current step shows the minutes left", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes the helper's notes into the folder both projects share",
  );
  // Given the Pi is building the change adding Portugal and planning is back in about 31 minutes
  // When Marco opens "Road map"
  // Then the build step reads "about 31 minutes left"
  // And the check and download steps show the times they ended
  void page;
});

// @US-30 @ui @edge @D562
test.fixme("Closing the page and coming back shows the same applying panel", async ({
  page,
}) => {
  // Given the Pi is downloading the change adding Portugal and 2.1 GB of 5.1 GB have arrived  (W4 on the phone)
  // And Marco has closed the page
  // When he opens "Road map" again on his phone
  // Then the applying panel shows the download's progress
  void page;
});

// @US-30 @US-31 @ui @error @D559
for (const state of ["planned for tonight", "running"])
  test.fixme(`Nothing can be edited while a change is ${state}`, async ({
    page,
  }) => {
    // Given a change adding Portugal is <state>  (W4: the road map's `change`)
    // When Marco opens "Road map"
    // Then there is no "Change regions", "Refresh map data", Remove or "Add a region" on the screen
    void page;
  });

// @US-30 @ui @edge @D565
test.fixme("Cancelling while applying keeps the current map", async ({
  page,
}) => {
  // Given the Pi is downloading the change adding Portugal and 2.1 GB of 5.1 GB have arrived  (W4)
  // When Marco presses "Cancel"  (the DELETE answered 202 by the rewrite)
  // Then the panel says the rebuild is being stopped and the current map is kept
  void page;
});

// ============================================================================================ Done / Not applied
// @US-30 @ui @D559 @D563
test.fixme("Done says the road map is updated", async ({ page }) => {
  // Given the rebuild adding Portugal ended well after 64 minutes  (W4: change done, last_change, the nine regions)
  // When Marco opens "Road map"
  // Then the step bar marks "Done" and he reads "Road map updated"
  // And he reads the nine regions, 6.8 GB, the new map date and "took 64 min"
  // And "See road map" opens "Your map" with the nine regions
  void page;
});

// @US-30 @ui @error @D559
test.fixme("A failed rebuild says the change was not applied, why, and keeps it", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes the helper's result into the folder both projects share",
  );
  // Given the rebuild adding Portugal failed because the disk had 18 GB free and needed 25 GB
  //       (result.txt: state=failed, code=disk, free_gb=18, need_gb=25, the request lines)
  // When Marco opens "Road map"
  // Then he reads "Changes not applied", the reason in words with the two figures, and "Your current map is untouched"
  // And the change adding Portugal is shown with "Try again", "Edit changes" and "Discard changes"
  void page;
});

// @US-30 @ui @error @D559
test.fixme("Try again plans the same change again", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes a real change into the folder both projects share",
  );
  // Given the rebuild adding Portugal failed because the disk had 18 GB free and needed 25 GB
  // When Marco presses "Try again"
  // Then the planner is asked for the same regions as before and the applying panel is shown
  void page;
});

// @US-30 @ui @edge @D559
test.fixme("Edit changes opens the kept change for choosing", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes the helper's result into the folder both projects share",
  );
  // Given the rebuild adding Portugal failed because the disk had 18 GB free and needed 25 GB
  // When Marco presses "Edit changes"
  // Then the step bar marks "Choose changes" with Portugal marked "Adding"
  void page;
});

// @US-30 @ui @edge @D564
test.fixme("Discard changes returns to Your map with the map untouched", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "chromium",
    "writes the helper's result into the folder both projects share",
  );
  // Given the rebuild adding Portugal failed because the disk had 18 GB free and needed 25 GB
  // When Marco presses "Discard changes"
  // Then the step bar marks "Your map" with the eight regions and the last change as before
  // And opening "Road map" again does not show the failure
  void page;
});
