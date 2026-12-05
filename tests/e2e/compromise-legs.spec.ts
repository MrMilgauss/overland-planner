// Slice 06b, compromise legs used only when needed and always explained (US-10b): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-06b-compromise-legs.feature, one test per scenario, named after it,
// plus the slice 09 scenario that waited for 06b, "Marco reviews the route with its warnings on the map and exports it"
// (reworded to the Check dialog, D467). DISTILL D465-D474; the Gherkin lines are kept in each body as its steps.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test) and webkit-iphone14 (390 px) against the
// packaged planner on PLANNER_URL, as stints.spec.ts. A test meant for one width skips itself on the other. Every test
// was `test.fixme` until step 18-08 (web) turned it into `test`; the slice 09 scenario waits for 18-09 (acceptance, CI).
//
// The screens (owner sketch v1 approved as is, D453; DESIGN D457, D459, D460, D462; the step 3 look of D444-D448 kept):
// - the stop row's amber tag shows `check.tag` ("closed road", "1.2 km off road", "closed road · 0.4 km", "driven
//   back"), its title `check.sentence`; the tag never wraps, the name keeps its ellipsis, the row stays one line at
//   390 px with the longest tag ("closed road · 1.5 km");
// - "Check before you go": the box "N roads to check on the ground" ("1 road to check on the ground"), replacing
//   "N roads not confirmed", lists in route order every row with a `check`, retraces included: disc (`discText`),
//   name, sentence; the box shows when N > 0; the "⚠ N" number still counts boxes;
// - a failed plan, per failed item in this order: outside the road map (D360) keeps its line; else with `off_road_m`
//   "<name> is X km from the nearest road. The planner can bridge up to Y km. Move it closer to a road, or exclude it."
//   (X rounded up to one decimal, Y from `report.bridge_m`); several such items get "<name> is X km from the nearest
//   road." each, then once "The planner can bridge up to 1.5 km. Move them closer to a road, or exclude them." (D464);
//   else the D360 inside-the-map line; a run stored before 06b (no `off_road_m`, no `bridge_m`) shows today's lines;
// - the map: a compromise road drawn along the real road plus its straight parts, orange dotted with "!" whose title
//   is the sentence; never grey "route not available" when the shape can be fetched (D462).
//
// Seeding: CI job 7 plans on the offline road map the e2e job builds (.github/scripts/build-road-map-fixture.py,
// ROAD_MAP_FIXTURE_DIR). DELIVER (18-09) either gives that road map the 06b script keys (`points`, `closed`, DESIGN
// D455) for the synthetic places below, so the real planner makes the compromises, or, where the road map cannot,
// rewrites the run detail inside Playwright (waiver W4, as stints.spec.ts: the real answer read once with
// `page.request`, the handler fulfills the copy with `check`, `off_road_m`, `bridge_m`). The map test needs the real
// planner (its shapes come from the map service). Never the owner's files.
//
// Specs that change on purpose with this slice (DESIGN 18-08; DELIVER updates them in the same step, D472):
// - consideration-list.spec.ts:433-474 "The Check dialog counts the roads not confirmed of the route (D441)": the box
//   "2 roads not confirmed" becomes "2 roads to check on the ground" with its list; the stops' tag is no longer
//   "Unconfirmed";
// - trip-workflow.spec.ts:993-995 and 1485: the retrace is tagged "driven back", not "Unconfirmed";
// - any spec counting the "⚠ N" boxes of a route with a retrace (input-hygiene.spec.ts:218): a retrace now adds the
//   box "1 road to check on the ground".
import {
  expect,
  test,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import {
  AT_LAPTOP,
  AT_PHONE,
  ROW_HEIGHT_PX,
  TRIP,
  anchorAt,
  planOnce,
  rowHeights,
  seedTrip,
  type Seeded,
} from "./slices0708";

// Kept so the trip name is decided once.
void TRIP;
void rowHeights;

const CASA = "Casa Marco, Torino";
const BARBARA = "Rifugio Barbara";
const LAGO_NERO = "Lago Nero";
const GARDETTA = "Rifugio Gardetta";
const SOMMEILLER = "Colle del Sommeiller";
const ISLAND = "Isola del Giglio";
// Synthetic places (no owner data), as tests/acceptance/.../steps/places.py; the distances are the road map's script.
const PLACES: [string, number, number][] = [
  [CASA, 45.0703, 7.6869],
  [LAGO_NERO, 44.95, 7.6869],
  [BARBARA, 44.774, 7.04],
  [GARDETTA, 44.405, 7.18],
];
const CLOSED_ROAD =
  "Uses a road closed to traffic (no access, closed or restricted).";
const DRIVEN_BACK =
  "Drives the trail back the way it came. Check it can be driven in reverse.";
const LAGO_NERO_FAR =
  "Lago Nero is 1.2 km from the nearest road. The last part is a straight line.";
const BARBARA_FAR =
  "Uses a road closed to traffic (no access, closed or restricted). Rifugio Barbara is 1.5 km from the nearest road. The last part is a straight line.";
const TRAIL_START_FAR =
  "The trail starts 1.2 km from the nearest road. The last part is a straight line.";

type Check = { tag: string; sentence: string } | null;
type Stop = Record<string, unknown> & { name: string; type: string };
type Detail = Record<string, unknown> & {
  id: string;
  status: string;
  stops: Stop[];
  report: Record<string, unknown> | null;
};

const itinerary = (page: Page): Locator =>
  page.getByRole("list", { name: "Itinerary" });
/** The step (the stop's card) named `name`; `nth` picks among several of that name (a trail and its retrace). */
const stepOf = (page: Page, name: string, nth = 0): Locator =>
  itinerary(page).getByRole("button").filter({ hasText: name }).nth(nth);
const tagOf = (step: Locator): Locator => step.locator(".tag");
const checkButton = (page: Page): Locator =>
  page.getByRole("button", { name: /^Check before you go, \d+$/ });
const checkDialog = (page: Page): Locator =>
  page.getByRole("dialog", { name: "Check before you go" });
const mapFrame = (page: Page): Locator =>
  page.getByRole("region", { name: "Map of the trip" });

/** TRIP seeded with PLACES (and `files`), Start and End at CASA, planned once on the offline road map; its run. */
async function plannedTrip(
  page: Page,
  testInfo: TestInfo,
  files: string[] = [],
): Promise<{ trip: Seeded; runId: string }> {
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(page, testInfo, files, PLACES);
  await anchorAt(page, trip, CASA);
  await planOnce(page, trip);
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as { id: string; number: number }[];
  const latest = runs.reduce((a, b) => (b.number > a.number ? b : a));
  return { trip, runId: latest.id };
}

/** W4 (D434): the run detail's real answer is read once, `change`d, and every later GET of it gets the copy. */
async function answerWith(
  page: Page,
  runId: string,
  change: (real: Detail) => Detail,
): Promise<Detail> {
  const address = `/api/plan-runs/${runId}`;
  const rewritten = change(
    (await (await page.request.get(address)).json()) as Detail,
  );
  await page.route(new RegExp(`/api/plan-runs/${runId}$`), (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: rewritten })
      : route.continue(),
  );
  return rewritten;
}

/** W4: the route's stops are `names` (the Start CASA first, the End CASA last), each with its words (`checks`). */
function withStops(
  names: [string, string][],
  checks: Record<number, Check>,
): (real: Detail) => Detail {
  return (real) => {
    const template = real.stops[0];
    const stops = names.map(([name, type], row) => ({
      ...template,
      name,
      type,
      check: checks[row] ?? null,
    }));
    return { ...real, stops };
  };
}

/** W4: the trip's latest run answers Failed with one `considered` row per item; `far` gives the failed ones their
 * distance from the nearest road (`off_road_m`), `bridgeM` the run's limit; a run stored before 06b has neither. */
async function failedRun(
  page: Page,
  trip: Seeded,
  far: Record<string, number | null>,
  bridgeM: number | null = 1500,
): Promise<void> {
  const items = (await (
    await page.request.get(`/api/projects/${trip.id}/items`)
  ).json()) as { id: string; name: string; type: string }[];
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as object[];
  const failed = {
    id: "failed-run",
    number: 99,
    status: "failed",
    stale: false,
  };
  const withDistance = bridgeM !== null;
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
        messages: [],
        report: {
          reason: "unreachable",
          items: Object.keys(far),
          unconfirmed_legs: null,
          ...(withDistance ? { bridge_m: bridgeM } : {}),
          considered: items.map((item) => {
            const failedHere = item.name in far;
            return {
              item_id: item.id,
              name: item.name,
              type: item.type,
              status: failedHere ? "failed" : "included",
              positions: [],
              reason: failedHere ? "unreachable" : null,
              ...(withDistance
                ? { off_road_m: failedHere ? far[item.name] : null }
                : {}),
            };
          }),
        },
      },
    }),
  );
}

async function openRoute(
  page: Page,
  trip: Seeded,
  viewport = AT_LAPTOP,
): Promise<void> {
  await page.setViewportSize(viewport);
  await page.goto(`/#/projects/${trip.id}`);
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible();
}

async function openFailedRoute(page: Page, trip: Seeded): Promise<void> {
  await page.setViewportSize(AT_LAPTOP);
  await page.goto(`/#/projects/${trip.id}`);
  await expect(page.locator("[data-plan-state]")).toHaveText(/Couldn't plan/);
}

async function openCheck(page: Page): Promise<Locator> {
  await checkButton(page).click();
  await expect(checkDialog(page)).toBeVisible();
  return checkDialog(page);
}

/** The height of a one-line stop: the Start's step, which has no tag (ROW_HEIGHT_PX is the trip list's row). */
async function oneLine(page: Page): Promise<number> {
  return Math.round((await stepOf(page, CASA).boundingBox())!.height);
}

async function noSidewaysScroll(page: Page): Promise<void> {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
}

function laptopOnly(testInfo: TestInfo): void {
  test.setTimeout(180_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
}

function phoneOnly(testInfo: TestInfo): void {
  test.setTimeout(180_000);
  test.skip(testInfo.project.name === "chromium", "a phone");
}

// ----------------------------------------------------------------------------------------- the stop row (D460)
test("The stop shows the short reason and the whole sentence when pointed at", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip, runId } = await plannedTrip(page, testInfo);
  // Given the route of TRIP reaches "Rifugio Barbara" only by a road closed to traffic (W4)
  await answerWith(
    page,
    runId,
    withStops(
      [
        [CASA, "poi"],
        [BARBARA, "poi"],
        [CASA, "poi"],
      ],
      { 1: { tag: "closed road", sentence: CLOSED_ROAD } },
    ),
  );
  // When Marco opens Your route
  await openRoute(page, trip);
  // Then the stop "Rifugio Barbara" shows the amber tag "closed road"
  const step = stepOf(page, BARBARA);
  await expect(tagOf(step)).toHaveText("closed road");
  // And pointing at the tag shows the whole sentence
  await expect(tagOf(step)).toHaveAttribute("title", CLOSED_ROAD);
  // And the row stays one line
  expect(Math.round((await step.boundingBox())!.height)).toBeLessThanOrEqual(
    Math.max(ROW_HEIGHT_PX, await oneLine(page)),
  );
  await expect(stepOf(page, CASA).locator(".tag")).toHaveCount(0);
});

test("On a phone the longest tag keeps the stop on one line", async ({
  page,
}, testInfo) => {
  phoneOnly(testInfo);
  const { trip, runId } = await plannedTrip(page, testInfo);
  // Given the route of TRIP reaches "Rifugio Barbara" by a road closed to traffic that ends 1.5 km from it (W4)
  await answerWith(
    page,
    runId,
    withStops(
      [
        [CASA, "poi"],
        [BARBARA, "poi"],
        [CASA, "poi"],
      ],
      { 1: { tag: "closed road · 1.5 km", sentence: BARBARA_FAR } },
    ),
  );
  // When Giulia opens Your route on her 390 px wide phone
  await openRoute(page, trip, AT_PHONE);
  // Then the stop "Rifugio Barbara" shows the tag "closed road · 1.5 km" in full, its name cut short if needed
  const step = stepOf(page, BARBARA);
  const tag = tagOf(step);
  await expect(tag).toHaveText("closed road · 1.5 km");
  expect(await tag.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
    true,
  );
  // And the row stays one line, without sideways scrolling
  expect(Math.round((await step.boundingBox())!.height)).toBeLessThanOrEqual(
    Math.max(ROW_HEIGHT_PX, await oneLine(page)),
  );
  await noSidewaysScroll(page);
});

// ----------------------------------------------------------------------------------------- Check before you go (D460)
test("Check before you go lists each road to check on the ground in route order", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip, runId } = await plannedTrip(page, testInfo);
  // Given the route of TRIP drives "Colle del Sommeiller" back the way it came, then reaches "Lago Nero" 1.2 km
  //   from the nearest road (W4)
  await answerWith(
    page,
    runId,
    withStops(
      [
        [CASA, "poi"],
        [SOMMEILLER, "track"],
        [SOMMEILLER, "retrace"],
        [LAGO_NERO, "poi"],
        [CASA, "poi"],
      ],
      {
        2: { tag: "driven back", sentence: DRIVEN_BACK },
        3: { tag: "1.2 km off road", sentence: LAGO_NERO_FAR },
      },
    ),
  );
  await openRoute(page, trip);
  // When Marco presses "⚠ N" on Your route
  const dialog = await openCheck(page);
  // Then "Check before you go" has the box "2 roads to check on the ground"
  const box = dialog.getByRole("group", {
    name: "2 roads to check on the ground",
  });
  await expect(box).toBeVisible();
  // And it lists, in route order, "Colle del Sommeiller" with its sentence and "Lago Nero" with its sentence,
  //   each with its disc
  const listed = box.getByRole("listitem");
  await expect(listed).toHaveCount(2);
  await expect(listed.nth(0)).toContainText(SOMMEILLER);
  await expect(listed.nth(0)).toContainText(DRIVEN_BACK);
  await expect(listed.nth(1)).toContainText(LAGO_NERO);
  await expect(listed.nth(1)).toContainText(LAGO_NERO_FAR);
  await expect(listed.locator(".disc")).toHaveCount(2);
  // And the box "roads not confirmed" is gone
  await expect(
    dialog.getByRole("group", { name: /roads? not confirmed/ }),
  ).toHaveCount(0);
});

test("One road to check is told as one", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  const { trip, runId } = await plannedTrip(page, testInfo);
  // Given the route of TRIP reaches "Lago Nero" 1.2 km from the nearest road and has no other compromise (W4)
  await answerWith(
    page,
    runId,
    withStops(
      [
        [CASA, "poi"],
        [LAGO_NERO, "poi"],
        [CASA, "poi"],
      ],
      { 1: { tag: "1.2 km off road", sentence: LAGO_NERO_FAR } },
    ),
  );
  await openRoute(page, trip);
  // When Marco presses "⚠ N" on Your route
  const dialog = await openCheck(page);
  // Then "Check before you go" has the box "1 road to check on the ground"
  await expect(
    dialog.getByRole("group", { name: "1 road to check on the ground" }),
  ).toBeVisible();
  await expect(
    dialog.getByRole("group", { name: /roads to check on the ground/ }),
  ).toHaveCount(0);
});

test("A route whose only compromise is a trail driven back still asks to check it", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip, runId } = await plannedTrip(page, testInfo);
  // Given the route of TRIP drives "Colle del Sommeiller" back the way it came and has no other compromise (W4)
  await answerWith(
    page,
    runId,
    withStops(
      [
        [CASA, "poi"],
        [SOMMEILLER, "track"],
        [SOMMEILLER, "retrace"],
        [CASA, "poi"],
      ],
      { 2: { tag: "driven back", sentence: DRIVEN_BACK } },
    ),
  );
  // When Marco opens Your route
  await openRoute(page, trip);
  // Then the title row shows "⚠ N" counting the box "1 road to check on the ground"
  await expect(checkButton(page)).toBeVisible();
  const dialog = await openCheck(page);
  await expect(
    dialog.getByRole("group", { name: "1 road to check on the ground" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Close" }).click();
  // And the stop shows the tag "driven back"
  const retrace = stepOf(page, SOMMEILLER, 1);
  await expect(tagOf(retrace)).toHaveText("driven back");
  await expect(tagOf(retrace)).toHaveAttribute("title", DRIVEN_BACK);
});

// ----------------------------------------------------------------------------------------- too far (D459, D464)
test("A place too far from any road is told how far it is and what the planner can bridge", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip } = await plannedTrip(page, testInfo);
  // Given a plan of TRIP failed because "Lago Nero" is 2100 m from the nearest road (W4)
  await failedRun(page, trip, { [LAGO_NERO]: 2100 });
  // When Marco opens Your route
  await openFailedRoute(page, trip);
  // Then he reads "Lago Nero is 2.1 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer
  //   to a road, or exclude it."
  await expect(
    page.getByText(
      "Lago Nero is 2.1 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.",
    ),
  ).toBeVisible();
});

test("1,501 m reads 1.6 km, never 1.5 km", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  const { trip } = await plannedTrip(page, testInfo);
  // Given a plan of TRIP failed because "Lago Nero" is 1501 m from the nearest road (W4)
  await failedRun(page, trip, { [LAGO_NERO]: 1501 });
  // When Marco opens Your route
  await openFailedRoute(page, trip);
  // Then he reads "Lago Nero is 1.6 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer
  //   to a road, or exclude it."
  await expect(
    page.getByText(
      "Lago Nero is 1.6 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.",
    ),
  ).toBeVisible();
  await expect(
    page.getByText("Lago Nero is 1.5 km from the nearest road"),
  ).toHaveCount(0);
});

test("Several places too far get one line each and the limit once", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip } = await plannedTrip(page, testInfo);
  // Given a plan of TRIP failed because "Rifugio Barbara" is 1800 m and "Lago Nero" 2100 m from the nearest road (W4)
  await failedRun(page, trip, { [BARBARA]: 1800, [LAGO_NERO]: 2100 });
  // When Marco opens Your route
  await openFailedRoute(page, trip);
  // Then he reads "Rifugio Barbara is 1.8 km from the nearest road." and "Lago Nero is 2.1 km from the nearest road."
  await expect(
    page.getByText("Rifugio Barbara is 1.8 km from the nearest road.", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByText("Lago Nero is 2.1 km from the nearest road.", {
      exact: true,
    }),
  ).toBeVisible();
  // And then once "The planner can bridge up to 1.5 km. Move them closer to a road, or exclude them."
  await expect(
    page.getByText(
      "The planner can bridge up to 1.5 km. Move them closer to a road, or exclude them.",
    ),
  ).toHaveCount(1);
});

test("A Start too far from any road is named in the failure", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip } = await plannedTrip(page, testInfo);
  // Given a plan of TRIP failed because its Start "Rifugio Gardetta" is 2400 m from the nearest road (W4)
  await failedRun(page, trip, { [GARDETTA]: 2400 });
  // When Marco opens Your route
  await openFailedRoute(page, trip);
  // Then he reads "Rifugio Gardetta is 2.4 km from the nearest road. The planner can bridge up to 1.5 km. Move it
  //   closer to a road, or exclude it."
  await expect(
    page.getByText(
      "Rifugio Gardetta is 2.4 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.",
    ),
  ).toBeVisible();
  // And no other place is named
  for (const other of [CASA, LAGO_NERO, BARBARA]) {
    await expect(page.getByText(`${other} is`, { exact: false })).toHaveCount(
      0,
    );
  }
});

test("A place outside the road map keeps its own line", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip } = await plannedTrip(page, testInfo);
  const island = (await (
    await page.request.post(`/api/projects/${trip.id}/pois`, {
      data: { name: ISLAND, lat: 42.36, lon: 10.901 },
    })
  ).json()) as { id: string };
  trip.ids[ISLAND] = island.id;
  // Given a plan of TRIP failed because "Isola del Giglio" is outside the road map (W4: no distance, D360; the
  //   coverage read once and rewritten, as the CI road map's outlines hold the island)
  await failedRun(page, trip, { [ISLAND]: null });
  const coverage = `/api/projects/${trip.id}/coverage`;
  const real = (await (await page.request.get(coverage)).json()) as Record<
    string,
    unknown
  >;
  await page.route(new RegExp(`${coverage}$`), (route) =>
    route.fulfill({
      json: {
        ...real,
        known: true,
        outside_item_ids: [island.id],
        groups: [{ regions: [], item_ids: [island.id] }],
      },
    }),
  );
  // When Marco opens Your route
  await openFailedRoute(page, trip);
  // Then he reads the line that "Isola del Giglio" is outside the road map, not a distance from the nearest road
  await expect(
    page.getByText(/Isola del Giglio.*outside the road map/),
  ).toBeVisible();
  await expect(
    page.getByText(/Isola del Giglio is [\d.]+ km from the nearest road/),
  ).toHaveCount(0);
});

test("A failed plan stored before this update shows the lines it showed before", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip } = await plannedTrip(page, testInfo);
  // Given a plan of TRIP that failed before this update, so it holds no distance from the nearest road (W4: the
  //   run detail without `off_road_m` and `bridge_m`)
  await failedRun(page, trip, { [LAGO_NERO]: null }, null);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  // When Marco opens Your route
  await openFailedRoute(page, trip);
  // Then he reads the same failure lines as before the update, and no error
  await expect(page.getByText(/Lago Nero/).first()).toBeVisible();
  await expect(page.getByText(/from the nearest road/)).toHaveCount(0);
  await expect(page.getByText(/can bridge up to/)).toHaveCount(0);
  expect(errors).toEqual([]);
});

// ----------------------------------------------------------------------------------------- the map (D462)
test('The map draws a compromise road along the road, orange dotted with "!"', async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given the route of TRIP reaches "Lago Nero" 1.2 km from the nearest road (the real planner on the fixture road
  //   map with the 06b script keys, step 18-09: the shape comes from the map service, never rewritten)
  const { trip } = await plannedTrip(page, testInfo);
  // When Marco opens the map of the route
  await openRoute(page, trip);
  await expect(mapFrame(page).locator("canvas.maplibregl-canvas")).toBeVisible({
    timeout: 60_000,
  });
  // Then the road to "Lago Nero" is drawn orange dotted with a "!" whose title is its sentence
  const warning = mapFrame(page)
    .getByTitle(LAGO_NERO_FAR, { exact: true })
    .filter({ hasText: "!" });
  await expect(warning).toHaveCount(1);
  // And it is not drawn grey as "route not available"
  await expect(mapFrame(page).getByText(/route not available/i)).toHaveCount(0);
});

// ----------------------------------------------------------------------------------------- slice 09 (D378, D467)
test.fixme("Marco reviews the route with its warnings on the map and exports it", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco's project TRIP is open in his desktop browser
  // And one trail starts 1.2 km from the nearest road (W4 on the run detail: the road to that trail is tagged)
  const { trip, runId } = await plannedTrip(page, testInfo, [
    "colle-del-sommeiller.gpx",
  ]);
  const detail = await answerWith(page, runId, (real) => ({
    ...real,
    stops: real.stops.map((stop) =>
      stop.type === "track"
        ? {
            ...stop,
            check: { tag: "1.2 km off road", sentence: TRAIL_START_FAR },
          }
        : { ...stop, check: null },
    ),
  }));
  const trail = detail.stops.find((stop) => stop.type === "track")!;
  // And he has planned the route and opened the map
  await openRoute(page, trip);
  await expect(mapFrame(page).locator("canvas.maplibregl-canvas")).toBeVisible({
    timeout: 60_000,
  });
  // When he presses "Export GPX"
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: /Export GPX/ }).click(),
  ]);
  // Then the browser shows the numbered route with arrows on every trail
  await expect(
    mapFrame(page).locator(".run-marker.numbered").first(),
  ).toBeVisible();
  // And "Check before you go" lists the road to that trail with its sentence
  const dialog = await openCheck(page);
  const box = dialog.getByRole("group", {
    name: "1 road to check on the ground",
  });
  await expect(box.getByRole("listitem")).toHaveCount(1);
  await expect(box.getByRole("listitem")).toContainText(trail.name);
  await expect(box.getByRole("listitem")).toContainText(TRAIL_START_FAR);
  // And a GPX file of the run is downloaded
  expect(download.suggestedFilename()).toMatch(/\.gpx$/);
});
