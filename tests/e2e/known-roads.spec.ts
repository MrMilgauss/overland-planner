// Slice 05 known roads (US-09a, US-09b) and two of the owner's D343 additions (D359, D360): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-05-incremental-recalculation.feature, one test per scenario,
// named after it (DISTILL D365-D368). Each body was written by step 15-05, which built its behaviour; the Gherkin
// lines are kept in each body as the plan. The trip-list grid (D357) is in trip-grid.spec.ts.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test with `page.setViewportSize`) and
// webkit-iphone14 (390 px) against the packaged planner on PLANNER_URL, which plans on the offline road map, as
// consideration-list.spec.ts (slice 04). A test meant for one width skips itself on the other project.
//
// Words are the owner's (D363): the planning line "Looking up roads: {done} of {new} new, {known} already known",
// then "Looking up roads: {new} new, {known} already known"; the Details row "Roads" with "{new} looked up, {known}
// already known"; the Road map screen box "Roads the planner remembers" with its sub line, one row per trip with
// "{n} roads" and a bin ("Forget the roads of {trip}", then "Forget?" with "Yes, forget the roads of {trip}" and
// "Keep them"), "Forget all" then "Forget all {total} roads?", "Forgot {n} roads of {trip}" / "Forgot every road";
// the diagnostics section "Planning again"; the card after a plan with no run (D359); the unreachable lines (D360).
// Numbers use en-GB thousands separators (4,210).
//
// Seeding: as consideration-list.spec.ts, each test makes its own projects through `page.request` to the planner's
// own API: the 12-item trip "Alpi Occidentali giugno 2027" and, where named, "Valle di Susa weekend" (Casa Marco,
// Bardonecchia, Forte di Fenestrelle, Rifugio III Alpini). The counts in the words (90, 110, 116, 22; D369: no identical-point pair counted, remembered roads of every road map) are the
// feature's (D365), counted from a known state: before each test the planner forgets every road (`DELETE
// /api/known-roads`, tried again while a plan of an earlier test is still being made, 409), so that no road another
// test left is counted; the totals are still read from `GET /api/known-roads` after the test's own plans.
//
// The planner's store of roads is one for the whole run, and these tests forget roads: CI job 7 runs this file alone,
// after the other specs, with one worker (both projects one after the other); the other specs exclude it.
//
// States the packaged planner cannot reach on its own are set by rewriting its answer in this browser (policy waiver
// W4, D278): the real answer is read ONCE with `page.request` at setup and the route handler only fulfills the
// rewritten copy (`answerWith`); a handler never calls `route.fetch`. Used for: a plan job in the middle of its
// look-up, a run detail with no road counts (made before slice 05), a forget refused with 409 `plan_job_active` (the one W4
// use that answers a DELETE, D367), a plan job that ended without a run over an Out of date route, an `unreachable`
// run naming an item inside or outside the served map, and unknown coverage.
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
const FORGET_REFUSED =
  "A plan is being made. Forget the roads when it has finished.";
const NO_RUN_CARD =
  "The plan stopped before a new route was found. Your route below is from before the last changes.";
const INSIDE_LINE =
  "No road reaches these from your other stops, though they are inside the road map. Exclude them, or check where they start and end.";
const FIRST_SENTENCE = "No road reaches these from your other stops.";
const BOX = "Roads the planner remembers";

const HOME = "Casa Marco, Torino";
const VIA_DEL_SALE = "Via del Sale";
const RIFUGIO: [string, number, number] = [
  "Rifugio III Alpini",
  45.045,
  6.5911,
];
// The new place whose 22 roads must be new: a few metres from the rifugio, apart for each test, so that no earlier plan
// on the same planner (its store is shared by the whole run) knows them.
const newRifugio = (): [string, number, number] => [
  RIFUGIO[0],
  RIFUGIO[1] + (Date.now() % 997) * 1e-5,
  RIFUGIO[2],
];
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
const VALLE: [string, number, number][] = [
  [HOME, 45.0703, 7.6869],
  ["Bardonecchia", 45.078, 6.704],
  ["Forte di Fenestrelle", 45.0347, 7.0547],
  RIFUGIO,
];

type Seeded = { id: string; name: string; ids: Record<string, string> };
type Job = {
  state: string;
  plan_run_id: string | null;
  legs_total: number | null;
  legs_new: number | null;
  legs_cached: number | null;
};
type KnownRoads = {
  roads: number;
  trips: { project_id: string; name: string; roads: number }[];
};

const en = (n: number): string => n.toLocaleString("en-GB");

async function newTrip(
  page: Page,
  testInfo: TestInfo,
  label: string,
): Promise<Seeded> {
  const name = `${label} (${testInfo.project.name} ${Date.now()})`;
  const project = (await (
    await page.request.post("/api/projects", { data: { name } })
  ).json()) as { id: string };
  return { id: project.id, name, ids: {} };
}

async function addPlaces(
  page: Page,
  trip: Seeded,
  places: [string, number, number][],
): Promise<void> {
  for (const [place, lat, lon] of places) {
    const item = (await (
      await page.request.post(`/api/projects/${trip.id}/pois`, {
        data: { name: place, lat, lon },
      })
    ).json()) as { id: string };
    trip.ids[place] = item.id;
  }
}

async function anchorHome(page: Page, trip: Seeded): Promise<void> {
  await page.request.put(`/api/projects/${trip.id}/anchors`, {
    data: { start_item_id: trip.ids[HOME], end_item_id: trip.ids[HOME] },
  });
}

// The 12-item trip of the feature, made through the planner's own API: five trails, seven places, HOME Start and End.
async function seedAlpi(page: Page, testInfo: TestInfo): Promise<Seeded> {
  const trip = await newTrip(page, testInfo, "Alpi Occidentali giugno 2027");
  for (const file of TRAIL_FILES) {
    const answer = await page.request.post(`/api/projects/${trip.id}/tracks`, {
      multipart: {
        files: {
          name: file,
          mimeType: "application/gpx+xml",
          buffer: readFileSync(
            path.join(testInfo.project.testDir, GPX_DIR, file),
          ),
        },
      },
    });
    for (const item of (
      (await answer.json()) as { added: { id: string; name: string }[] }
    ).added)
      trip.ids[item.name] = item.id;
  }
  await addPlaces(page, trip, PLACES);
  await anchorHome(page, trip);
  return trip;
}

async function seedValle(page: Page, testInfo: TestInfo): Promise<Seeded> {
  const trip = await newTrip(page, testInfo, "Valle di Susa weekend");
  await addPlaces(page, trip, VALLE);
  await anchorHome(page, trip);
  return trip;
}

async function include(
  page: Page,
  trip: Seeded,
  name: string,
  included: boolean,
): Promise<void> {
  const answer = await page.request.patch(`/api/projects/${trip.id}/items`, {
    data: { item_ids: [trip.ids[name]], included },
  });
  expect(answer.status()).toBe(200);
}

// One plan more, made by the planner and waited for; its job's last answer (the counts of the look-up).
async function planOnce(
  page: Page,
  trip: Seeded,
): Promise<{ jobId: string; job: Job }> {
  const accepted = await page.request.post(
    `/api/projects/${trip.id}/plan-runs`,
  );
  expect(accepted.status()).toBe(202);
  const { job_id: jobId } = (await accepted.json()) as { job_id: string };
  let job: Job | undefined;
  await expect
    .poll(
      async () => {
        job = (await (
          await page.request.get(`/api/plan-jobs/${jobId}`)
        ).json()) as Job;
        return job.state;
      },
      { timeout: 120_000, message: "the planner's job ends" },
    )
    .toBe("done");
  return { jobId, job: job! };
}

async function knownRoads(page: Page): Promise<KnownRoads> {
  return (await (
    await page.request.get("/api/known-roads")
  ).json()) as KnownRoads;
}

async function openTrip(
  page: Page,
  testInfo: TestInfo,
  trip: Seeded,
): Promise<void> {
  if (testInfo.project.name === "chromium")
    await page.setViewportSize(AT_LAPTOP);
  await page.goto(`/#/projects/${trip.id}`);
}

async function openRoadMap(page: Page, testInfo: TestInfo): Promise<Locator> {
  if (testInfo.project.name === "chromium")
    await page.setViewportSize(AT_LAPTOP);
  await page.goto("/#/road-map");
  const box = page.getByRole("region", { name: BOX });
  await expect(box).toBeVisible();
  return box;
}

const rowOf = (box: Locator, trip: Seeded): Locator =>
  box.getByRole("listitem").filter({ hasText: trip.name });
const card = (page: Page): Locator => page.locator(".card");

// W4 without a race (as consideration-list.spec.ts): the planner's real answer at `address` is read once now,
// changed, and every later request of `method` matching `pattern` is fulfilled with that copy (with `status`); the
// handler never fetches.
async function answerWith<T>(
  page: Page,
  pattern: RegExp,
  address: string,
  change: (real: T) => unknown,
  method: "GET" | "DELETE" = "GET",
  status = 200,
): Promise<void> {
  const real = (await (await page.request.get(address)).json()) as T;
  const rewritten = change(real);
  await page.route(pattern, (route) =>
    route.request().method() === method
      ? route.fulfill({ status, json: rewritten })
      : route.continue(),
  );
}

// W4: "Plan the route" is answered with the real job `jobId` (already ended), and its poll with the copy `answer()`
// gives at the time of each poll, so that the test sets the look-up's progress; the handler only fulfills.
async function holdJob(
  page: Page,
  jobId: string,
  answer: () => Record<string, unknown>,
): Promise<void> {
  await page.route(/\/api\/projects\/[^/]+\/plan-runs$/, (route) =>
    route.request().method() === "POST"
      ? route.fulfill({ status: 202, json: { job_id: jobId, notices: [] } })
      : route.continue(),
  );
  await page.route(new RegExp(`/api/plan-jobs/${jobId}$`), (route) =>
    route.fulfill({ json: answer() }),
  );
}

async function pressPlan(page: Page): Promise<void> {
  const edit = page.getByRole("button", { name: "Edit trip" });
  await expect(
    page.getByRole("button", { name: /Plan the route|Edit trip/ }).first(),
  ).toBeVisible();
  if (await edit.isVisible()) await edit.click();
  await page.getByRole("button", { name: "Plan the route" }).click();
}

const planningLine = (page: Page): Locator =>
  page.getByRole("region", { name: "Planning" }).getByRole("status");

// The known state of every test: the planner remembers no road. A forget is refused (409) while any plan is being made,
// so it is tried again until it goes through.
test.beforeEach(async ({ request }) => {
  await expect
    .poll(async () => (await request.delete("/api/known-roads")).status(), {
      timeout: 120_000,
      intervals: [1_000],
      message: "the planner forgets every road once no plan is being made",
    })
    .toBe(200);
  const left = (await (
    await request.get("/api/known-roads")
  ).json()) as KnownRoads;
  expect(left.roads, "the planner remembers no road").toBe(0);
});

// ===================================================================== US-09a Plan again without looking up known roads

test("Planning again says that no road needs looking up", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await planOnce(page, trip);
  await include(page, trip, VIA_DEL_SALE, false);
  // W4: the real plan of the trip without Via del Sale is made and read once; the page's poll holds it in its look-up
  const { jobId, job } = await planOnce(page, trip);
  await holdJob(page, jobId, () => ({
    ...job,
    state: "computing_legs",
    plan_run_id: null,
  }));
  await openTrip(page, testInfo, trip);

  // Given plan run #3 of "Alpi Occidentali giugno 2027" is up to date
  // When Marco excludes "Via del Sale" and presses "Plan the route"
  await pressPlan(page);
  // Then the planning line reads "Looking up roads: 0 new, 90 already known" (in place of "Computing legs")
  await expect(planningLine(page)).toHaveText(
    "Looking up roads: 0 new, 90 already known",
  );
});

test("The planning line counts the new roads as they are found", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await planOnce(page, trip);
  await addPlaces(page, trip, [newRifugio()]);
  // W4: the plan job answers state "computing_legs" with its real totals, 5 of the new roads found, then all of them
  const { jobId, job } = await planOnce(page, trip);
  let found = 5;
  await holdJob(page, jobId, () => ({
    ...job,
    state: "computing_legs",
    plan_run_id: null,
    legs_new: found,
  }));
  await openTrip(page, testInfo, trip);

  // Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
  // And Marco has added the place "Rifugio III Alpini"
  // When he presses "Plan the route" and 5 of the new roads have been found
  await pressPlan(page);
  // Then the planning line reads "Looking up roads: 5 of 22 new, 110 already known"
  await expect(planningLine(page)).toHaveText(
    "Looking up roads: 5 of 22 new, 110 already known",
  );
  // And once all are found it reads "Looking up roads: 22 new, 110 already known"
  found = job.legs_new!;
  await expect(planningLine(page)).toHaveText(
    "Looking up roads: 22 new, 110 already known",
  );
});

test("The route's details say how its roads were found", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await planOnce(page, trip);
  await addPlaces(page, trip, [newRifugio()]);
  await openTrip(page, testInfo, trip);

  // Given plan run #5 of "Alpi Occidentali giugno 2027" looked up 22 new roads and knew 110
  await pressPlan(page);
  await expect(page.getByRole("link", { name: "Export GPX" })).toBeVisible({
    timeout: 120_000,
  });
  // When Marco opens the details of "Your route" (RunDetails)
  await page.getByText("Details", { exact: true }).click();
  // Then the row "Roads" reads "22 looked up, 110 already known"
  await expect(page.getByText(/^Roads:/)).toHaveText(
    "Roads: 22 looked up, 110 already known",
  );
});

test("A route opened again after a reload still says how its roads were found", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await planOnce(page, trip);
  await addPlaces(page, trip, [newRifugio()]);
  await openTrip(page, testInfo, trip);

  // Given Marco planned the route and its details say how its roads were found
  await pressPlan(page);
  await expect(page.getByRole("link", { name: "Export GPX" })).toBeVisible({
    timeout: 120_000,
  });
  await page.getByText("Details", { exact: true }).click();
  const roads = page.getByText(/^Roads:/);
  await expect(roads).toHaveText(
    /^Roads: [\d,]+ looked up, [\d,]+ already known$/,
  );
  const said = await roads.textContent();
  // When he reloads the page and opens the details of "Your route" again
  await page.reload();
  await page.getByText("Details", { exact: true }).click();
  // Then the row "Roads" still reads as it did
  await expect(page.getByText(/^Roads:/)).toHaveText(said!);
});

test("A route made before the planner counted its roads has no Roads row", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  const { job } = await planOnce(page, trip);
  // W4: the run's detail is answered as a run stored before the planner counted its roads (no counts)
  const runId = job.plan_run_id!;
  await answerWith<Record<string, unknown>>(
    page,
    new RegExp(`/api/plan-runs/${runId}$`),
    `/api/plan-runs/${runId}`,
    (real) => ({ ...real, legs_new: null, legs_cached: null }),
  );
  await openTrip(page, testInfo, trip);

  // Given plan run #1 of "Alpi Occidentali giugno 2027" was made before the planner counted its roads
  // When Marco opens the details of "Your route"
  await page.getByText("Details", { exact: true }).click();
  await expect(page.getByText("Plan run #1")).toBeVisible();
  // Then the details show no "Roads" row
  await expect(page.getByText(/^Roads:/)).toHaveCount(0);
});

test("The diagnostics page shows how planning again went", async ({
  page,
}, testInfo) => {
  test.setTimeout(600_000);
  const trip = await seedAlpi(page, testInfo);
  // Given Marco excluded and included "Via del Sale" three times this week, planning the route after each change
  // (the first plan looks up the 110 roads a fresh store does not know; a store that knows some counts them known)
  const first = (await planOnce(page, trip)).job;
  const known = first.legs_cached! + 600;
  for (let round = 0; round < 3; round += 1) {
    await include(page, trip, VIA_DEL_SALE, false);
    await planOnce(page, trip);
    await include(page, trip, VIA_DEL_SALE, true);
    await planOnce(page, trip);
  }
  // When Marco opens the diagnostics page (filtered to the trip: W4, the trip's real figures read once)
  await answerWith(
    page,
    /\/api\/diagnostics(\?.*)?$/,
    `/api/diagnostics?project_id=${trip.id}`,
    (real) => real,
  );
  await page.goto("/#/diagnostics");
  const section = page.getByRole("region", { name: "Planning again" });
  // Then the section "Planning again" reads "Switch-only plans that asked the routing engine: 0 % (0 of 6)"
  await expect(section).toContainText(
    "Switch-only plans that asked the routing engine: 0 % (0 of 6)",
  );
  // And it reads "Roads already known when planning: 85 % (600 of 710)"
  await expect(section).toContainText(
    `Roads already known when planning: ${Math.round((100 * known) / 710)} % (${known} of 710)`,
  );
});

// ===================================================================== US-09b Make the planner forget known roads

// Both trips planned, so that each has an up-to-date route and its roads are remembered.
async function bothTrips(
  page: Page,
  testInfo: TestInfo,
): Promise<[Seeded, Seeded]> {
  const alpi = await seedAlpi(page, testInfo);
  await planOnce(page, alpi);
  const valle = await seedValle(page, testInfo);
  await planOnce(page, valle);
  return [alpi, valle];
}

test("The Road map screen lists the roads the planner remembers", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  const [alpi, valle] = await bothTrips(page, testInfo);
  const known = await knownRoads(page);
  // When Marco opens the Road map screen
  const box = await openRoadMap(page, testInfo);
  // Then the box "Roads the planner remembers" (under the regions) reads "116 roads between stops, kept so that
  //   planning again is quick. Forget them if a route looks wrong after the roads changed."
  // (the store of a planner that planned other trips holds more: the total is read at setup)
  await expect(box).toContainText(
    `${en(known.roads)} roads between stops, kept so that planning again is quick. Forget them if a route looks wrong after the roads changed.`,
  );
  // And it has a row "Alpi Occidentali giugno 2027" with "110 roads" and a row "Valle di Susa weekend" with
  //   "12 roads" (trip-name order, names cut with CutName and their tooltip)
  await expect(rowOf(box, alpi)).toContainText("110 roads");
  await expect(rowOf(box, valle)).toContainText("12 roads");
  const names = await box
    .getByRole("listitem")
    .locator(".cut-name")
    .allTextContents();
  expect(names.indexOf(alpi.name)).toBeLessThan(names.indexOf(valle.name));
});

test("Marco forgets the roads of one trip from its row", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  const [alpi, valle] = await bothTrips(page, testInfo);
  const box = await openRoadMap(page, testInfo);
  // When Marco presses "Forget the roads of Alpi Occidentali giugno 2027" (the bin turns into "Forget?" in the same
  //   footprint) and then "Yes, forget the roads of Alpi Occidentali giugno 2027"
  const row = rowOf(box, alpi);
  const before = (await row.boundingBox())!;
  await row
    .getByRole("button", { name: `Forget the roads of ${alpi.name}` })
    .click();
  await expect(row).toContainText("Forget?");
  expect(Math.round((await row.boundingBox())!.height)).toBe(
    Math.round(before.height),
  );
  await row
    .getByRole("button", { name: `Yes, forget the roads of ${alpi.name}` })
    .click();
  // Then the box says "Forgot 110 roads of Alpi Occidentali giugno 2027"
  await expect(box.getByRole("status")).toHaveText(
    `Forgot 110 roads of ${alpi.name}`,
  );
  // And the only row left is "Valle di Susa weekend" with "6 roads" (the shared ones went too, D351)
  await expect(rowOf(box, alpi)).toHaveCount(0);
  await expect(rowOf(box, valle)).toContainText("6 roads");
});

test("Keeping the roads leaves the row as it was", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  const [alpi] = await bothTrips(page, testInfo);
  const known = await knownRoads(page);
  const box = await openRoadMap(page, testInfo);
  // When Marco presses "Forget the roads of Alpi Occidentali giugno 2027" and then "Keep them"
  const row = rowOf(box, alpi);
  await row
    .getByRole("button", { name: `Forget the roads of ${alpi.name}` })
    .click();
  await row.getByRole("button", { name: "Keep them" }).click();
  // Then the row "Alpi Occidentali giugno 2027" still reads "110 roads"
  await expect(row).toContainText("110 roads");
  await expect(
    row.getByRole("button", { name: `Forget the roads of ${alpi.name}` }),
  ).toBeVisible();
  // And nothing was forgotten (GET /api/known-roads, read with page.request, answers the same)
  expect(await knownRoads(page)).toEqual(known);
});

test("Marco forgets every road from the box", async ({ page }, testInfo) => {
  test.setTimeout(300_000);
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  await bothTrips(page, testInfo);
  const known = await knownRoads(page);
  const box = await openRoadMap(page, testInfo);
  // When Marco presses "Forget all" (danger style)
  const all = box.getByRole("button", { name: "Forget all" });
  await expect(all).toHaveClass(/danger/);
  await all.click();
  // Then the button turns into "Forget all 116 roads?" with yes and no, in place
  await expect(box).toContainText(`Forget all ${en(known.roads)} roads?`);
  await expect(
    box.getByRole("button", { name: "No", exact: true }),
  ).toBeVisible();
  // And choosing yes makes the box say "Forgot every road" and shows no row
  await box.getByRole("button", { name: "Yes", exact: true }).click();
  await expect(box.getByRole("status")).toHaveText("Forgot every road");
  await expect(box.getByRole("listitem")).toHaveCount(0);
});

test("The box refuses to forget while a plan is being made", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  const [alpi, valle] = await bothTrips(page, testInfo);
  // W4 (D367): DELETE /api/known-roads answers 409 {code: "plan_job_active", message: FORGET_REFUSED}
  await answerWith(
    page,
    /\/api\/known-roads$/,
    "/api/known-roads",
    () => ({ code: "plan_job_active", message: FORGET_REFUSED }),
    "DELETE",
    409,
  );
  // Given a plan of "Valle di Susa weekend" is being made
  const box = await openRoadMap(page, testInfo);
  await expect(rowOf(box, alpi)).toContainText("110 roads");
  // When Marco presses "Forget all" and then yes
  await box.getByRole("button", { name: "Forget all" }).click();
  await box.getByRole("button", { name: "Yes", exact: true }).click();
  // Then the box shows FORGET_REFUSED
  await expect(box.getByRole("alert")).toHaveText(FORGET_REFUSED);
  // And the rows still read as before
  await expect(rowOf(box, alpi)).toContainText("110 roads");
  await expect(rowOf(box, valle)).toContainText("12 roads");
});

test("On a phone the box rows stay one line", async ({ page }, testInfo) => {
  // webkit-iphone14 only (390 px); chromium skips
  test.skip(testInfo.project.name === "chromium", "a phone check (390 px)");
  test.setTimeout(300_000);
  // Given trips "Alpi Occidentali giugno 2027" and "Valle di Susa weekend" both have an up-to-date route
  const [alpi, valle] = await bothTrips(page, testInfo);
  // When Giulia opens the Road map screen on her phone
  const box = await openRoadMap(page, testInfo);
  expect(page.viewportSize()?.width).toBe(AT_PHONE.width);
  // Then each trip row of the box is one line 44 px high with a cut name, its count and its bin
  for (const trip of [alpi, valle]) {
    const row = rowOf(box, trip);
    expect(Math.round((await row.boundingBox())!.height)).toBe(44);
    await expect(row.locator(".cut-name")).toHaveText(trip.name);
    await expect(row).toContainText(/\d roads/);
    await expect(
      row.getByRole("button", { name: `Forget the roads of ${trip.name}` }),
    ).toBeVisible();
  }
  // And the page does not scroll sideways (document scrollWidth <= viewport width)
  const { scroll, width } = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    width: window.innerWidth,
  }));
  expect(scroll, "the page scrolls sideways").toBeLessThanOrEqual(width);
});

// ===================================================================== D343 additions: the card (D359), the line (D360)

// W4: "Plan the route" is accepted and the job ends "failed" (routing_engine_unreachable) with no plan_run_id.
async function stopsWithoutRun(page: Page): Promise<void> {
  await page.route(/\/api\/projects\/[^/]+\/plan-runs$/, (route) =>
    route.request().method() === "POST"
      ? route.fulfill({
          status: 202,
          json: { job_id: "stopped-job", notices: [] },
        })
      : route.continue(),
  );
  await page.route(/\/api\/plan-jobs\/stopped-job$/, (route) =>
    route.fulfill({
      json: {
        state: "failed",
        reason: "routing_engine_unreachable",
        message:
          "The routing engine could not be reached - nothing was changed",
        plan_run_id: null,
        elapsed_s: 1.5,
        stoppable: false,
      },
    }),
  );
}

test("A plan that stopped without a new route offers to plan again", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  await planOnce(page, trip);
  // Given plan run #4 of "Alpi Occidentali giugno 2027" is Out of date
  await include(page, trip, VIA_DEL_SALE, false);
  await stopsWithoutRun(page);
  await openTrip(page, testInfo, trip);
  // And the last plan stopped before a new route was found
  await card(page).getByRole("button", { name: "Plan the route" }).click();
  // When Marco looks at the route card
  // Then it reads "Out of date" with NO_RUN_CARD
  await expect(card(page).locator("[data-plan-state]")).toHaveText(
    /Out of date/,
  );
  await expect(card(page)).toContainText(NO_RUN_CARD);
  // And "Plan the route" is its main action (Export GPX secondary, Edit trip as under Out of date)
  await expect(
    card(page).getByRole("button", { name: "Plan the route" }),
  ).toHaveClass(/primary/);
  await expect(
    card(page).getByRole("link", { name: "Export GPX" }),
  ).not.toHaveClass(/primary/);
  await expect(
    card(page).getByRole("button", { name: "Edit trip" }),
  ).toBeVisible();
});

test("A plan that stopped without a new route over an up-to-date route keeps the card as it was", async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  await serveTheBaseMap(page, testInfo);
  const trip = await seedAlpi(page, testInfo);
  // Given plan run #4 of "Alpi Occidentali giugno 2027" is up to date
  await planOnce(page, trip);
  await stopsWithoutRun(page);
  await openTrip(page, testInfo, trip);
  // And the last plan stopped before a new route was found
  await pressPlan(page);
  // When Marco looks at the route card
  await expect(page.getByRole("alert")).toContainText(
    "The routing engine could not be reached",
  );
  // Then it reads as an up-to-date route with "Export GPX" as its main action (Re-optimise stays in Details)
  await expect(
    card(page).getByRole("link", { name: "Export GPX" }),
  ).toHaveClass(/primary/);
  await expect(
    card(page).getByRole("button", { name: "Plan the route" }),
  ).toHaveCount(0);
  await expect(card(page)).not.toContainText(NO_RUN_CARD);
});

// W4: the latest run is #6, Failed `unreachable`, its report naming `failed` as not reached (each a real place of the
// trip, added at setup); the coverage and the served regions are the trip's real answers, changed by `coverage`.
async function failedOn(
  page: Page,
  testInfo: TestInfo,
  failed: [string, number, number][],
  coverage: (ids: string[]) => Record<string, unknown>,
): Promise<Seeded> {
  const trip = await seedAlpi(page, testInfo);
  await addPlaces(page, trip, failed);
  const failedIds = failed.map(([name]) => trip.ids[name]);
  const items = (await (
    await page.request.get(`/api/projects/${trip.id}/items`)
  ).json()) as {
    id: string;
    name: string;
    type: string;
  }[];
  const run = { id: "failed-run-6", number: 6, status: "failed", stale: false };
  await answerWith(
    page,
    /\/api\/projects\/[^/]+\/plan-runs$/,
    `/api/projects/${trip.id}/plan-runs`,
    () => [run],
  );
  await page.route(/\/api\/plan-runs\/failed-run-6$/, (route) =>
    route.fulfill({
      json: {
        ...run,
        project_id: trip.id,
        failure_reason: "unreachable",
        stops: [],
        totals: null,
        estimate: true,
        messages: [
          `Plan run #6 failed: '${failed[0][0]}' cannot be connected to any other stop at any confidence level`,
        ],
        report: {
          reason: "unreachable",
          items: failed.map(([name]) => name),
          unconfirmed_legs: null,
          considered: items.map((item) => ({
            item_id: item.id,
            name: item.name,
            type: item.type,
            status: failedIds.includes(item.id) ? "failed" : "included",
            positions: [],
            reason: failedIds.includes(item.id) ? "unreachable" : null,
          })),
        },
      },
    }),
  );
  await answerWith(
    page,
    /\/api\/projects\/[^/]+\/coverage$/,
    `/api/projects/${trip.id}/coverage`,
    (real: object) => ({
      ...real,
      ...coverage(failedIds),
    }),
  );
  await answerWith(
    page,
    /\/api\/road-map$/,
    "/api/road-map",
    (real: { served: object }) => ({
      ...real,
      served: {
        ...real.served,
        known: true,
        regions: [
          {
            key: "europe/france/rhone-alpes",
            name: "Rhône-Alpes",
            parent_name: "France",
            bytes: 1,
          },
        ],
      },
    }),
  );
  return trip;
}

const reasonOf = (page: Page): Locator =>
  page
    .getByRole("alert")
    .filter({ hasText: "No road reaches these from your other stops" });

test("A place inside the road map that no road reaches is not told to move inside it", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  // W4: the latest run is Failed `unreachable`, its report naming "Rifugio III Alpini" failed; coverage known, the
  // item inside
  // Given plan run #6 failed because no road reaches "Rifugio III Alpini", which is inside the road map
  const trip = await failedOn(page, testInfo, [RIFUGIO], () => ({
    known: true,
    regions: ["Rhône-Alpes"],
    outside_item_ids: [],
  }));
  // When Marco opens "Couldn't plan"
  await openTrip(page, testInfo, trip);
  await expect(page.locator("[data-plan-state]").first()).toHaveText(
    /Couldn't plan/,
  );
  // Then he reads INSIDE_LINE
  await expect(reasonOf(page)).toContainText(INSIDE_LINE);
});

const GIGLIO: [string, number, number] = ["Isola del Giglio", 42.36, 10.901];
const CAPRAIA: [string, number, number] = ["Isola di Capraia", 43.05, 9.84];

test("A place outside the road map that no road reaches is named with the regions", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  // W4: as above, "Isola del Giglio" failed and listed as outside by GET /api/projects/{id}/coverage; the served
  // regions answer "Rhône-Alpes"
  // Given plan run #6 failed because no road reaches "Isola del Giglio", which is outside the road map of "Rhône-Alpes"
  const trip = await failedOn(page, testInfo, [GIGLIO], (ids) => ({
    known: true,
    regions: ["Rhône-Alpes"],
    outside_item_ids: ids,
  }));
  // When Marco opens "Couldn't plan"
  await openTrip(page, testInfo, trip);
  // Then he reads "No road reaches these from your other stops. Isola del Giglio is outside the road map
  //   (Rhône-Alpes): add its region on the Road map screen, or exclude it."
  await expect(reasonOf(page)).toContainText(
    "No road reaches these from your other stops. Isola del Giglio is outside the road map (Rhône-Alpes): add its region on the Road map screen, or exclude it.",
  );
});

test("Two places outside the road map are named together", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  // W4: as above with "Isola del Giglio" and "Isola di Capraia"
  // Given plan run #6 failed because no road reaches "Isola del Giglio" and "Isola di Capraia", both outside the road
  //   map of "Rhône-Alpes"
  const trip = await failedOn(page, testInfo, [GIGLIO, CAPRAIA], (ids) => ({
    known: true,
    regions: ["Rhône-Alpes"],
    outside_item_ids: ids,
  }));
  // When Marco opens "Couldn't plan"
  await openTrip(page, testInfo, trip);
  // Then he reads "No road reaches these from your other stops. Isola del Giglio and Isola di Capraia are outside the
  //   road map (Rhône-Alpes): add their region on the Road map screen, or exclude them."
  await expect(reasonOf(page)).toContainText(
    "No road reaches these from your other stops. Isola del Giglio and Isola di Capraia are outside the road map (Rhône-Alpes): add their region on the Road map screen, or exclude them.",
  );
});

test("Without knowing the road map the line makes no claim about it", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  await serveTheBaseMap(page, testInfo);
  // W4: coverage answers unknown (or the run has no report, stored before slice 04)
  // Given plan run #6 failed because no road reaches "Isola del Giglio"
  // And the planner cannot say which places its road map covers
  const trip = await failedOn(page, testInfo, [GIGLIO], () => ({
    known: false,
    regions: [],
    outside_item_ids: [],
  }));
  // When Marco opens "Couldn't plan"
  await openTrip(page, testInfo, trip);
  // Then he reads only FIRST_SENTENCE
  const reason = page.getByText(FIRST_SENTENCE, { exact: true });
  await expect(reason).toBeVisible();
  await expect(reason).toHaveText(FIRST_SENTENCE);
});
