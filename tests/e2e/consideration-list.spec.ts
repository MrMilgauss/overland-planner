// Slice 04 the consideration list (US-07a, US-07b, US-08): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-04-consideration-list.feature, one test per scenario, named after
// it (DISTILL D335). Every test is `test.fixme` until the DELIVER step that builds its behaviour writes its body and
// turns it into `test`; the Gherkin lines are kept in each body as the plan.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test with `page.setViewportSize`) and
// webkit-iphone14 (390 px) against the packaged planner on PLANNER_URL, which plans on the offline road map, as
// trip-workflow.spec.ts (slice 12b). A test meant for one width skips itself on the other project.
//
// Words are the owner's (D329): the switch "In plan" / "Excluded", "Select", "Exclude", "Include", "Done", the bar's
// "N excluded" / "N included", the anchor line, the filter "All N" / "Trails N" / "Places N", "N of M in the plan",
// "What this plan included" / "What plan #N considered", "Unconfirmed roads: N", "Find an item", "Not reached" with
// "Exclude it", "Stop <n>" as the map's discs (D332).
//
// Seeding: each test makes its own project through the page and `page.request` to the planner's own API (the 12-item
// trip of the feature: the five trail files of tests/acceptance/overland_route_planner_mvp/fixtures/gpx and seven
// places, "Casa Marco, Torino" Start and End), and excludes with the slice 04 routes once they exist
// (`PATCH /api/projects/{id}/items/{item_id}`, `PATCH /api/projects/{id}/items`).
//
// States the packaged planner cannot reach on its own are set by rewriting its answer in this browser (policy waiver
// W4, the rule learned in slice 12, D278): the real answer is read ONCE with `page.request` at setup and the route
// handler only fulfills the rewritten copy (`answerWith`); a handler never calls `route.fetch`. Used for: a failed run
// naming "Isola del Giglio" (CI has no island off the offline road map), a run with 2 Unconfirmed roads, a run stored
// before slice 04 (`report.considered` null), and a plan still being made.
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
const AT_PHONE = { width: 390, height: 844 };
const ANCHOR_LINE =
  "Start and End are always in the plan. Set another Start or End to exclude this one.";

// Referenced by the bodies DELIVER writes; kept so the widths and words are decided once.
void AT_PHONE;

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
async function seedAlpi(page: Page, testInfo: TestInfo): Promise<Seeded> {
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
const switchOf = (page: Page, name: string): Locator =>
  rowOf(page, name).getByRole("switch", { name: "In plan" });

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
void answerWith;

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

test("Start and End cannot be excluded", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given "Casa Marco, Torino" is Start and End of "Alpi Occidentali giugno 2027"
  // When Marco looks at the row "Casa Marco, Torino"
  // Then it has no "In plan" switch
  // And he sees ANCHOR_LINE on that row
  const home = rowOf(page, HOME);
  await expect(home).toContainText(ANCHOR_LINE);
  await expect(home.getByRole("switch")).toHaveCount(0);
  await expect(switchOf(page, "Via del Sale")).toHaveCount(1);
});

test("Marco filters the list to tracks only", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given project "Alpi Occidentali giugno 2027" has 5 tracks and 7 POIs
  // When Marco filters the item list by Trails
  // Then he sees the 5 tracks and no POI
  await page.getByRole("radio", { name: "Trails 5" }).check();
  const rows = tripList(page).getByRole("listitem");
  await expect(rows).toHaveCount(5);
  for (const row of await rows.all()) await expect(row).toContainText("Trail");
  await expect(tripList(page)).not.toContainText("Place");
  await expect(tripList(page)).not.toContainText(HOME);
});

test("The filter and the count line say how many are in the plan", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);

  // Given "Via del Sale" and "Colle del Sommeiller" are Excluded
  // When Marco opens "Build the trip"
  // Then the filter reads "All 12", "Trails 5" and "Places 7"
  // And the count line reads "10 of 12 in the plan"
  // And with Trails chosen it reads "3 of 5 trails in the plan"
  await exclude(page, trip, ["Via del Sale", "Colle del Sommeiller"]);
  await openTrip(page, testInfo, trip);
  await expect(page.getByRole("radio", { name: "All 12" })).toBeChecked();
  await expect(page.getByRole("radio", { name: "Trails 5" })).toBeVisible();
  await expect(page.getByRole("radio", { name: "Places 7" })).toBeVisible();
  await expect(page.getByText("10 of 12 in the plan")).toBeVisible();
  await page.getByRole("radio", { name: "Trails 5" }).check();
  await expect(page.getByText("3 of 5 trails in the plan")).toBeVisible();
});

test("The switch takes an item out of the plan and back", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
  // When Marco turns the "In plan" switch of "Via del Sale" off (role="switch", aria-checked, 44 px target)
  // Then the row of "Via del Sale" reads "Excluded"
  // And turning it on again reads "In plan"
  const toggle = switchOf(page, "Via del Sale");
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  const box = (await toggle.boundingBox())!;
  expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(44);
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await expect(rowOf(page, "Via del Sale")).toContainText("Excluded");
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await expect(rowOf(page, "Via del Sale")).toContainText("In plan");
  await expect(rowOf(page, "Via del Sale")).not.toContainText("Excluded");
});

test("Marco excludes three trails at once and the bar says so", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given Marco has chosen "Select"
  // And he has ticked "Colle del Sommeiller", "Maira-Varaita ridge" and "Jafferau loop" (the ticks survive a filter)
  // When he chooses "Exclude"
  // Then the bar reads "3 excluded" until he chooses "Done"
  // And the three rows read "Excluded"
  // And no other row has changed
  const three = [
    "Colle del Sommeiller",
    "Maira-Varaita ridge",
    "Jafferau loop",
  ];
  await page.getByRole("button", { name: "Select", exact: true }).click();
  await expect(rowOf(page, HOME).getByRole("checkbox")).toHaveCount(0);
  await rowOf(page, three[0]).getByRole("checkbox").check();
  await page.getByRole("radio", { name: "Trails 5" }).check();
  await rowOf(page, three[1]).getByRole("checkbox").check();
  await rowOf(page, three[2]).getByRole("checkbox").check();
  await page.getByRole("radio", { name: "All 12" }).check();
  await expect(rowOf(page, three[0]).getByRole("checkbox")).toBeChecked();
  await expect(page.getByText("3 selected")).toBeVisible();
  await page.getByRole("button", { name: "Exclude", exact: true }).click();
  await expect(page.getByText("3 excluded")).toBeVisible();
  for (const name of three)
    await expect(rowOf(page, name)).toContainText("Excluded");
  await expect(
    tripList(page).getByText("Excluded", { exact: true }),
  ).toHaveCount(3);
  await page.getByRole("button", { name: "Done", exact: true }).click();
  await expect(page.getByText("3 excluded")).toHaveCount(0);
  await expect(switchOf(page, "Via del Sale")).toHaveAttribute(
    "aria-checked",
    "true",
  );
});

test("A change marks the route Out of date and no plan starts", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  for (let run = 0; run < 3; run += 1) await planOnce(page, trip);
  await openTrip(page, testInfo, trip, false);

  // Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
  // When Marco turns the "In plan" switch of "Via del Sale" off
  // Then the route reads "Out of date" with "Plan the route" as the main action
  // And no plan is being made (the planner's plan runs, read with page.request, are still #1 to #3)
  await page.getByRole("button", { name: "Edit trip" }).click();
  await expect(tripList(page).getByRole("listitem")).toHaveCount(12);
  await switchOf(page, "Via del Sale").click();
  await expect(switchOf(page, "Via del Sale")).toHaveAttribute(
    "aria-checked",
    "false",
  );
  await expect(page.locator("[data-plan-state]")).toHaveText(
    /Out of date, plan again/,
  );
  await expect(
    page.getByRole("button", { name: "Plan the route" }),
  ).toHaveClass(/primary/);
  await expect(page.getByRole("region", { name: "Planning" })).toHaveCount(0);
  expect(await runNumbers(page, trip)).toEqual([1, 2, 3]);
});

test("While a plan is being made the list cannot be changed", async ({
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
  // Then no row has an "In plan" switch
  // And "Select" is not offered
  await page.getByRole("button", { name: "Plan the route" }).click();
  await expect(page.getByRole("region", { name: "Planning" })).toBeVisible();
  await expect(tripList(page).getByRole("listitem")).toHaveCount(12);
  await expect(tripList(page).getByRole("switch")).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Select", exact: true }),
  ).toHaveCount(0);
  await expect(
    tripList(page).getByRole("button", { name: /^Actions for/ }),
  ).toHaveCount(0);
});

test("Cancelling a removal keeps the item", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await openTrip(page, testInfo, trip);

  // Given "Colle del Sommeiller" is in the item list of "Alpi Occidentali giugno 2027"
  // When Marco cancels the removal of "Colle del Sommeiller" (the row menu's confirmation)
  // Then "Colle del Sommeiller" is still in the item list
  const name = "Colle del Sommeiller";
  await rowOf(page, name)
    .getByRole("button", { name: `Actions for ${name}` })
    .click();
  await rowOf(page, name).getByRole("button", { name: "Remove" }).click();
  await expect(rowOf(page, name)).toContainText(
    `Remove '${name}' from the trip?`,
  );
  await rowOf(page, name).getByRole("button", { name: "Cancel" }).click();
  await expect(rowOf(page, name)).toHaveCount(1);
  await expect(tripList(page).getByRole("listitem")).toHaveCount(12);
});

// ===================================================================== US-07b Consideration report (J-05, HC-3)

test.fixme("Marco finds out whether Via del Sale is in this plan", async () => {
  // Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
  // When Marco types "via del sale" in "Find an item" under "What this plan included"
  // Then the only row left is "Via del Sale" reading "Excluded" (case- and accent-insensitive match)
  // And the report heading line reads "12 items: 10 in the plan, 2 excluded"
});

test.fixme("The report numbers the stops as the map does", async () => {
  // Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
  // When Marco opens "Your route"
  // Then "Casa Marco, Torino" reads "Start and End" in the report
  // And the first stop after the Start reads "Stop 2", as its disc on the map (D332)
});

test.fixme("The report counts the Unconfirmed roads of the route", async () => {
  // W4: the run detail answers `report.unconfirmed_legs` 2 and two stops with `leg_confidence` "unconfirmed"
  // Given a plan run of "Alpi Occidentali giugno 2027" uses 2 Unconfirmed roads
  // When Marco opens "Your route"
  // Then the report header reads "Unconfirmed roads: 2"
});

test.fixme("A plan made before the planner listed what it considered says so on screen", async () => {
  // W4: the run detail answers `report.considered` null (a run stored before slice 04)
  // Given plan run #1 of "Alpi Occidentali giugno 2027" was made before the planner listed what it considered
  // When Marco opens "Your route"
  // Then the report section reads "This plan was made before the planner listed what it considered."
});

test.fixme("On a phone the list and the report fit without sideways scrolling", async () => {
  // webkit-iphone14 only (390 px); chromium skips
  // Given plan run #4 was computed with "Via del Sale" and "Colle del Sommeiller" Excluded
  // When Giulia opens "Build the trip" and then "Your route" on her 390 px wide iPhone
  // Then neither page scrolls sideways (document scrollWidth <= viewport width)
  // And every "In plan" switch can be tapped (at least 44 x 44 px)
});

// ===================================================================== US-08 Unreachable item named (J-05, HC-3)

test.fixme("A failed plan's report names what was not reached", async () => {
  // W4: the latest run answers Failed `unreachable`, naming "Isola del Giglio", with its `considered` rows
  // Given plan run #6 failed because of "Isola del Giglio"
  // When Marco opens "Couldn't plan"
  // Then the report is headed "What plan #6 considered"
  // And it reads "13 items: 1 not reached, 12 not planned"
  // And "Isola del Giglio" is under "Not reached" reading "No road reaches it"
});

test.fixme("An item the last plan could not reach is tagged and excluded with one click", async () => {
  // W4: as above, the latest run names "Isola del Giglio" as unreachable
  // Given plan run #6 failed because of "Isola del Giglio"
  // When Marco opens "Build the trip"
  // Then the row of "Isola del Giglio" carries "Not reached" and the button "Exclude it"
  // And choosing "Exclude it" makes the row read "Excluded" and the route "Out of date"
});
