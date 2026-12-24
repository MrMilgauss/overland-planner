// Slice 10, what changed since the last route and every earlier plan (US-17): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-10-run-diff-history.feature, one test per scenario, named after
// it. DISTILL D505-D512, D515-D516; the Gherkin lines are kept in each body as its steps. The Scenario Outline "A plan is named by
// the day and time it was made" is not here: its examples are Vitest cases of web/src/lib/planWhen.test.ts (19-04).
//
// Every test was marked fixme until DELIVER built its screen: 19-04 (plan names, the failed-plan headings), 19-05 (the
// change box), 19-06 (History, an earlier plan); all are built and no `fixme` is left. They run in CI job 7 on chromium
// (Desktop Chrome; 1440 x 900 set per test) and webkit-iphone14 (390 px) against the packaged planner on PLANNER_URL,
// as stints.spec.ts and compromise-legs.spec.ts; a test meant for one width skips itself on the other.
//
// The screens (owner sketch v1 approved as is, D495; DESIGN D501-D503; the step 3 look of D444-D448 kept):
// - the change box (`ChangeBox.svelte` in `RouteCard`, Your route only, between the summary and the itinerary, absent
//   when `changes` is null): "Since your route of {when}"; the signed total "+12.4 km · −0h25" (U+2212 minus, middle dot;
//   a part that reads 0.0 km or 0h00 has no sign); the road / off-road line; one 1-line row per changed stop with the
//   StopRow disc (`discText(row, stop_count)`, a removed stop `discText(was_row, previous_stop_count)` on a grey disc,
//   its name struck through) and "added", "removed" or "was N"; "Roads to check on the ground: 2 → 3" only when the
//   count changed; past three rows "Show N more"; `unchanged` reads only "No changes since your route of {when}.";
// - plan names (`planWhen`, the browser's zone, 24-hour): "Today, 14:32", "Yesterday, 18:10", "Thu 3 Dec, 09:15",
//   "12 Nov 2025, 09:15"; no run number on any screen (D491);
// - "History" in the title row of Your route, of Couldn't plan and of an earlier plan, when the trip has a plan and no
//   plan is being made; the "Plan history" dialog (`HistoryDialog.svelte`, the Modal), newest first, one fixed-height
//   row per plan: the name; km and time, or the failure sentence (`failureSentences`, the same lines as Couldn't plan)
//   cut with "…" and whole in its title; the marks "N to check", "not fully optimised", "on show"; "Couldn't plan" in
//   red; a row opens that plan, the row on show only closes the dialog;
// - an earlier ready plan (`RouteCard` old mode): "Plan of {when}", "An earlier plan, read-only. Its trip may differ
//   from today's.", no status badge, no change box, its totals and itinerary with its stints read-only, its own "⚠ N"
//   opening the Check dialog without "Search again", the map drawing it; "Back to your route" main (D504: "Back to your
//   trip" when the trip has no ready route), "Export GPX" secondary; an earlier failed plan: the same title row and
//   line, "Couldn't plan", its failure sentences and "What this plan considered", no action; left by Back, Build the
//   trip, a reload or any plan;
// - the failed-plan headings (D491, D500, D504): "What this plan considered"; "The trip changed since the plan of
//   {when} failed. Plan the route again."; the unreachable line "'<name>' cannot be connected to any other stop.".
//
// Seeding: CI job 7 plans on the offline road map the e2e job builds (.github/scripts/build-road-map-fixture.py); the
// trip is seeded through the planner's own API (`page.request`, `seedTrip` and `planOnce` of slices0708.ts) and planned
// several times by pressing "Plan the route" (exclude a trail, add a place, add the island), so the runs, their times
// and their `changes` are the real planner's. States the packaged planner cannot reach are rewritten inside Playwright
// (waiver W4, D510: the real answer read once with `page.request`, the handler fulfills the copy): more than three
// changed stops, a plan not fully optimised, a trip whose every plan failed, a plan being made, a run stored before the
// totals. Synthetic places only (tests/acceptance/.../steps/places.py), never the owner's files.
//
// Specs that change on purpose with this slice (DESIGN 19-04; DELIVER updates them in the same step, D509):
// - consideration-list.spec.ts:574, 606-610, 657 ("Plan run #6 failed: ... at any confidence level", "What plan #6
//   considered", "The trip changed since plan #6 failed. Plan the route again.");
// - known-roads.spec.ts:689, trip-grid.spec.ts:239, slice-04-screenshots.spec.ts:349, road-map.spec.ts:634 (the
//   unreachable line with "Plan run #N failed:");
// - trip-workflow.spec.ts:887-898, and 1342 and 1416 found by the 19-04 grep (the export's file name "-run1-estimate.gpx",
//   D514);
// - ui-foundation.spec.ts:748 and trip-workflow.spec.ts:1141, 1279, 1328 (the time-limit line with "plan run #N failed",
//   "What plan #N considered").
import {
  expect,
  test,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import {
import { planTheRoute } from "./planning";
  anchorAt,
  AT_LAPTOP,
  AT_PHONE,
  planFromPage,
  planOnce,
  seedTrip,
  type Seeded,
} from "./slices0708";

const CASA = "Casa Marco, Torino";
const BRIANCON = "Briancon";
const MONCENISIO = "Lago del Moncenisio";
const VIA_DEL_SALE = "Via del Sale";
const FENESTRELLE = "Forte di Fenestrelle";
const ISLAND = "Isola del Giglio";
const READ_ONLY =
  "An earlier plan, read-only. Its trip may differ from today's.";
const UNREACHABLE = `'${ISLAND}' cannot be connected to any other stop.`;
const MINUS = "−";

// ----------------------------------------------------------------------------------- the change box (19-05)

const FENESTRELLE_AT: [string, number, number] = [FENESTRELLE, 45.0353, 7.0506];
const PLACES: [string, number, number][] = [
  [CASA, 45.0703, 7.6869],
  [BRIANCON, 44.8986, 6.6419],
  [MONCENISIO, 45.2333, 6.9333],
];

type ChangedStop = { name: string; change: string };
type Detail = Record<string, unknown> & {
  id: string;
  changes: (Record<string, unknown> & { stops: ChangedStop[] }) | null;
};

const changeBox = (page: Page): Locator =>
  page.getByRole("group", { name: "What changed" });
const changedRow = (page: Page, name: string): Locator =>
  changeBox(page).getByRole("listitem").filter({ hasText: name });
/** The plan names of planWhen, any of its four forms. */
const WHEN = String.raw`(Today|Yesterday|\w{3} \d{1,2} \w{3}|\d{1,2} \w{3} \d{4}), \d{2}:\d{2}`;
const SIGNED_KM = String.raw`[+${MINUS}]\d+\.\d km`;
const SIGNED_TIME = String.raw`[+${MINUS}]\d+h\d{2}`;

function oneWidth(testInfo: TestInfo, project: string): void {
  test.setTimeout(300_000);
  test.skip(
    testInfo.project.name !== project,
    project === "chromium" ? "a desktop browser" : "a phone",
  );
}

/** TRIP (Via del Sale and the places, Start and End at CASA) planned once, then `change`d through the planner's own
 * API (`page.request`) and planned again: the planner's real runs and their real `changes`. Via del Sale is the
 * acceptance file, one trail of that name (the corpus file imports as "Via del Sale · part 1" and "· part 2"). */
async function plannedAgain(
  page: Page,
  testInfo: TestInfo,
  change: (trip: Seeded) => Promise<void>,
  files = ["acceptance/via-del-sale.gpx"],
): Promise<Seeded> {
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(page, testInfo, files, PLACES);
  await anchorAt(page, trip, CASA);
  await planOnce(page, trip);
  await change(trip);
  await planOnce(page, trip);
  return trip;
}

async function exclude(page: Page, trip: Seeded, name: string): Promise<void> {
  expect(trip.ids[name], `the trip holds "${name}"`).toBeDefined();
  const answer = await page.request.patch(`/api/projects/${trip.id}/items`, {
    data: { item_ids: [trip.ids[name]], included: false },
  });
  expect(answer.status()).toBe(200);
}

async function addPlace(
  page: Page,
  trip: Seeded,
  [name, lat, lon]: [string, number, number],
): Promise<void> {
  const answer = await page.request.post(`/api/projects/${trip.id}/pois`, {
    data: { name, lat, lon },
  });
  expect(answer.ok()).toBe(true);
}

/** The detail of the trip's latest run, as the planner answers it. */
async function latestRun(page: Page, trip: Seeded): Promise<Detail> {
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as { id: string; number: number }[];
  const latest = runs.reduce((a, b) => (b.number > a.number ? b : a));
  return (await (
    await page.request.get(`/api/plan-runs/${latest.id}`)
  ).json()) as Detail;
}

/** W4 (D510): the latest run's real detail is read once, `change`d, and every later GET of it gets the copy. */
async function answerWith(
  page: Page,
  trip: Seeded,
  change: (real: Detail) => Detail,
): Promise<void> {
  const real = await latestRun(page, trip);
  const rewritten = change(real);
  await page.route(new RegExp(`/api/plan-runs/${real.id}$`), (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: rewritten })
      : route.continue(),
  );
}

async function lookAtYourRoute(
  page: Page,
  trip: Seeded,
  viewport = AT_LAPTOP,
): Promise<void> {
  await page.setViewportSize(viewport);
  const url = `/#/projects/${trip.id}`;
  // The same URL again only moves to its own fragment, reading nothing: read the page again instead.
  if (page.url().endsWith(url)) await page.reload();
  else await page.goto(url);
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("list", { name: "Itinerary" })).toBeVisible();
}

/** Via del Sale removed: struck through on a grey disc, "removed" on the right. */
async function expectRemoved(page: Page, name: string): Promise<void> {
  const row = changedRow(page, name);
  await expect(row).toHaveCount(1);
  await expect(row.locator("s")).toHaveText(name);
  await expect(row.locator(".disc")).toHaveAttribute("data-kind", "gone");
  await expect(row.locator(".what")).toHaveText("removed");
}

/** Export GPX of the run `id` (D544 4: Export GPX was a link whose href was the run's file; it is a button since slice
 * 11 that fetches that file, or opens the run's export list when it has stints, closed again here). */
async function expectExportOf(
  page: Page,
  button: Locator,
  id: string,
): Promise<void> {
  const asked = page.waitForRequest((request) =>
    new URL(request.url()).pathname.startsWith(`/api/plan-runs/${id}/export`),
  );
  await button.click();
  await asked;
  const list = page.getByRole("dialog", { name: "Export GPX" });
  if (await list.isVisible()) await page.keyboard.press("Escape");
}

test("The change box sits between the summary and the itinerary", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
  const trip = await plannedAgain(page, testInfo, (t) =>
    exclude(page, t, VIA_DEL_SALE),
  );
  const served = (await latestRun(page, trip)).changes!;
  // When Marco looks at Your route
  await lookAtYourRoute(page, trip);
  // Then between the summary and the itinerary he reads "Since your route of {when}", {when} being the earlier plan's name
  const box = changeBox(page);
  await expect(box).toBeVisible();
  const summary = (await page
    .getByRole("group", { name: "Totals" })
    .boundingBox())!;
  const at = (await box.boundingBox())!;
  const itinerary = (await page
    .getByRole("list", { name: "Itinerary" })
    .boundingBox())!;
  expect(summary.y + summary.height).toBeLessThanOrEqual(at.y);
  expect(at.y + at.height).toBeLessThanOrEqual(itinerary.y);
  await expect(box.locator("p").first()).toHaveText(
    new RegExp(`^Since your route of ${WHEN}$`),
  );
  // And the total, shorter on both parts without the trail, then the road and off-road line
  await expect(box.locator("p.total")).toHaveText(
    new RegExp(`^${MINUS}\\d+\\.\\d km · ${MINUS}\\d+h\\d{2}$`),
  );
  await expect(box.getByText(/^Road .+ · Off-road .+$/)).toHaveText(
    new RegExp(
      `^Road (0\\.0 km|${SIGNED_KM}) (0h00|${SIGNED_TIME}) · Off-road ${MINUS}\\d+\\.\\d km ${MINUS}\\d+h\\d{2}$`,
    ),
  );
  // And one line for each stop that moved, with its disc and "was N" (the planner's order on the offline map)
  for (const moved of served.stops.filter((s) => s.change === "moved")) {
    await expect(changedRow(page, moved.name).locator(".what")).toHaveText(
      /^was (S|E|\d+)$/,
    );
  }
  // And one line for "Via del Sale", its name struck through on a grey disc, and "removed"
  await expectRemoved(page, VIA_DEL_SALE);
});

test("A part that did not change reads without a sign", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // Given Marco has added "Forte di Fenestrelle" to "Alpi Occidentali giugno 2027" and planned the route again
  // (places only: no trail, so nothing off road before or after)
  const trip = await plannedAgain(
    page,
    testInfo,
    (t) => addPlace(page, t, FENESTRELLE_AT),
    [],
  );
  // When Marco looks at Your route
  await lookAtYourRoute(page, trip);
  // Then the off-road part reads "0.0 km 0h00", without a sign
  const box = changeBox(page);
  await expect(box.getByText(/^Road .+ · Off-road .+$/)).toHaveText(
    new RegExp(
      `^Road (0\\.0 km|\\+\\d+\\.\\d km) (0h00|\\+\\d+h\\d{2}) · Off-road 0\\.0 km 0h00$`,
    ),
  );
  // And the line for "Forte di Fenestrelle" reads "added" beside its disc, a number between the Start and the End
  const row = changedRow(page, FENESTRELLE);
  await expect(row.locator(".what")).toHaveText("added");
  await expect(row.locator(".disc")).toHaveText(/^\d+$/);
});

test("The roads to check on the ground show only when their count changed", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // W4 (D510): the offline road map's counts are rewritten, 0 → 2, then the same before and after, then unknown
  // Given Marco has added "Forte di Fenestrelle" to "Alpi Occidentali giugno 2027" and planned the route again
  const trip = await plannedAgain(page, testInfo, (t) =>
    addPlace(page, t, FENESTRELLE_AT),
  );
  const counts = { before: 0 as number | null, after: 2 as number | null };
  const real = await latestRun(page, trip);
  await page.route(new RegExp(`/api/plan-runs/${real.id}$`), (route) =>
    route.request().method() === "GET"
      ? route.fulfill({
          json: {
            ...real,
            changes: {
              ...real.changes!,
              unchanged: false,
              to_check_before: counts.before,
              to_check_after: counts.after,
            },
          },
        })
      : route.continue(),
  );
  // When Marco looks at Your route
  await lookAtYourRoute(page, trip);
  // Then the box reads "Roads to check on the ground: 0 → 2"
  await expect(
    changeBox(page).getByText("Roads to check on the ground: 0 → 2", {
      exact: true,
    }),
  ).toBeVisible();
  // And with the count unchanged, or unknown on a route stored before slice 06b, the box has no such line
  for (const [before, after] of [
    [2, 2],
    [null, 2],
  ] as const) {
    counts.before = before;
    counts.after = after;
    await lookAtYourRoute(page, trip);
    await expect(changeBox(page)).toBeVisible();
    await expect(changeBox(page)).not.toContainText("Roads to check");
  }
});

test('More than three changed stops fold behind "Show N more"', async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // W4: the route's `changes` rewritten to 5 changed stops
  // Given Marco's new route has 5 changed stops
  const trip = await plannedAgain(page, testInfo, (t) =>
    addPlace(page, t, FENESTRELLE_AT),
  );
  const five = [
    [FENESTRELLE, "added", 1, null],
    [BRIANCON, "moved", 2, 1],
    [MONCENISIO, "moved", 3, 2],
    ["Rifugio Barbara", "added", 4, null],
    [VIA_DEL_SALE, "removed", null, 3],
  ] as const;
  await answerWith(page, trip, (real) => ({
    ...real,
    changes: {
      ...real.changes!,
      unchanged: false,
      stop_count: 6,
      previous_stop_count: 5,
      stops: five.map(([name, change, row, wasRow]) => ({
        item_id: `w4-${name}`,
        name,
        type: "poi",
        change,
        row,
        was_row: wasRow,
      })),
    },
  }));
  // When Marco looks at Your route
  await lookAtYourRoute(page, trip);
  // Then the box shows 3 of them and "Show 2 more"
  const rows = changeBox(page).getByRole("listitem");
  await expect(rows).toHaveCount(3);
  // And pressing "Show 2 more" shows all 5
  await changeBox(page).getByRole("button", { name: "Show 2 more" }).click();
  await expect(rows).toHaveCount(5);
  await expect(changeBox(page).getByRole("button")).toHaveCount(0);
});

test("Planning again with nothing changed reads one line", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // Given Marco has planned the route again with nothing changed
  const trip = await plannedAgain(page, testInfo, async () => {});
  // When Marco looks at Your route
  await lookAtYourRoute(page, trip);
  // Then the box reads only "No changes since your route of {when}."
  await expect(changeBox(page)).toHaveText(
    new RegExp(`^No changes since your route of ${WHEN}\\.$`),
  );
  await expect(changeBox(page).getByRole("listitem")).toHaveCount(0);
});

test("The first route shows no change box", async ({ page }, testInfo) => {
  oneWidth(testInfo, "chromium");
  // Given Marco has planned his trip for the first time
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(page, testInfo, [], PLACES);
  await anchorAt(page, trip, CASA);
  await planOnce(page, trip);
  // When Marco looks at Your route
  await lookAtYourRoute(page, trip);
  // Then there is no change box between the summary and the itinerary
  await expect(page.getByRole("group", { name: "Totals" })).toBeVisible();
  await expect(changeBox(page)).toHaveCount(0);
  await expect(page.getByText(/since your route/i)).toHaveCount(0);
});

test("The change box stays on a route that is out of date", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // D513 (7)
  // Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
  const trip = await plannedAgain(page, testInfo, (t) =>
    exclude(page, t, VIA_DEL_SALE),
  );
  // And Marco has since excluded "Briancon"
  await exclude(page, trip, BRIANCON);
  // When Marco looks at Your route
  await lookAtYourRoute(page, trip);
  // Then the route reads "Out of date"
  await expect(page.locator("[data-plan-state]")).toHaveText(/Out of date/);
  // And the change box still reads "Since your route of {when}" with "Via del Sale" removed
  await expect(changeBox(page).locator("p").first()).toHaveText(
    new RegExp(`^Since your route of ${WHEN}$`),
  );
  await expectRemoved(page, VIA_DEL_SALE);
});

// ------------------------------------------------------------------------- History and an earlier plan (19-06)

const ISLAND_AT: [string, number, number] = [ISLAND, 42.36, 10.901];
type Listed = Record<string, unknown> & {
  id: string;
  number: number;
  status: string;
};

/** The trip's runs as the planner lists them, oldest first. */
async function listedRuns(page: Page, trip: Seeded): Promise<Listed[]> {
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as Listed[];
  return runs.sort((a, b) => a.number - b.number);
}

/** What a plan that no road could connect to the island stored (D499), as the run list serves it. */
function islandFailure(trip: Seeded): Record<string, unknown> {
  return {
    reason: "unreachable",
    messages: [UNREACHABLE],
    report_reason: "unreachable",
    failed: [{ item_id: trip.ids[ISLAND], name: ISLAND, off_road_m: null }],
    bridge_m: null,
    search_m: null,
  };
}

/** W4 (D510): every later GET of the run list gets the planner's real answer `change`d. */
async function listWith(
  page: Page,
  trip: Seeded,
  change: (runs: Listed[]) => Listed[],
): Promise<void> {
  await page.route(
    new RegExp(`/api/projects/${trip.id}/plan-runs$`),
    async (route) => {
      if (route.request().method() !== "GET") return route.continue();
      const real = (await (await route.fetch()).json()) as Listed[];
      return route.fulfill({ json: change(real) });
    },
  );
}

/** W4 (D510): the runs of `failedIds` read as plans no road could connect to the island, in the list and in their
 * details (CI's road map holds the island, so the packaged planner cannot fail on it). */
async function failedOnTheIsland(
  page: Page,
  trip: Seeded,
  failedIds: string[],
): Promise<void> {
  const failure = islandFailure(trip);
  await listWith(page, trip, (runs) =>
    runs.map((run) =>
      failedIds.includes(run.id)
        ? {
            ...run,
            status: "failed",
            total_km: null,
            total_s: null,
            to_check: null,
            not_fully_optimised: null,
            failure,
          }
        : run,
    ),
  );
  const items = (await (
    await page.request.get(`/api/projects/${trip.id}/items`)
  ).json()) as { id: string; name: string; type: string }[];
  for (const id of failedIds) {
    const real = (await (
      await page.request.get(`/api/plan-runs/${id}`)
    ).json()) as Detail;
    await page.route(new RegExp(`/api/plan-runs/${id}$`), (route) =>
      route.request().method() === "GET"
        ? route.fulfill({
            json: {
              ...real,
              status: "failed",
              failure_reason: "unreachable",
              stops: [],
              totals: null,
              changes: null,
              not_fully_optimised: null,
              messages: [UNREACHABLE],
              report: {
                reason: "unreachable",
                items: [ISLAND],
                unconfirmed_legs: null,
                considered: items.map((item) => ({
                  item_id: item.id,
                  name: item.name,
                  type: item.type,
                  status: item.name === ISLAND ? "failed" : "included",
                  positions: [],
                  reason: item.name === ISLAND ? "unreachable" : null,
                })),
              },
            },
          })
        : route.continue(),
    );
  }
}

/** The trip planned, the island added and planned (rewritten as failed, W4), the island excluded and planned again. */
async function failedBetweenRoutes(
  page: Page,
  testInfo: TestInfo,
): Promise<{ trip: Seeded; runs: Listed[] }> {
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(page, testInfo, [], PLACES);
  await anchorAt(page, trip, CASA);
  await planOnce(page, trip);
  await addPlace(page, trip, FENESTRELLE_AT);
  await planOnce(page, trip);
  const island = (await (
    await page.request.post(`/api/projects/${trip.id}/pois`, {
      data: { name: ISLAND_AT[0], lat: ISLAND_AT[1], lon: ISLAND_AT[2] },
    })
  ).json()) as { id: string };
  trip.ids[ISLAND] = island.id;
  await planOnce(page, trip);
  await exclude(page, trip, ISLAND);
  await planOnce(page, trip);
  const runs = await listedRuns(page, trip);
  await failedOnTheIsland(page, trip, [runs[2].id]);
  return { trip, runs };
}

const historyButton = (page: Page): Locator =>
  page.getByRole("button", { name: "History", exact: true });
const historyDialog = (page: Page): Locator =>
  page.getByRole("dialog", { name: "Plan history" });
const historyRows = (page: Page): Locator =>
  historyDialog(page).getByRole("listitem");
const backButton = (page: Page, name: string): Locator =>
  page.getByRole("button", { name, exact: true });

async function openHistory(page: Page): Promise<Locator> {
  await historyButton(page).click();
  await expect(historyDialog(page)).toBeVisible();
  return historyRows(page);
}

/** The plan of the `index`th row of the history (0 = the newest), opened; its name. */
async function openPlan(page: Page, index: number): Promise<string> {
  const rows = await openHistory(page);
  const row = rows.nth(index);
  const when = (await row.locator(".when").textContent()) ?? "";
  await row.getByRole("button").click();
  await expect(historyDialog(page)).toHaveCount(0);
  return when;
}

const planOf = (page: Page, when: string): Locator =>
  page.getByRole("heading", { name: `Plan of ${when}`, exact: true });

test("The plan history lists every plan, newest first", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // W4 (D510): the plan with the island is read as failed (CI's road map holds the island)
  // Given Marco has excluded "Isola del Giglio" from "Alpi Occidentali giugno 2027" after a failed plan and planned
  //   the route again
  const { trip, runs } = await failedBetweenRoutes(page, testInfo);
  await lookAtYourRoute(page, trip);
  // When Marco presses "History" on Your route
  const rows = await openHistory(page);
  // Then the "Plan history" dialog lists 4 plans, newest first, one row of the same height each
  await expect(rows).toHaveCount(4);
  const heights = await Promise.all(
    (await rows.all()).map(async (row) =>
      Math.round((await row.boundingBox())!.height),
    ),
  );
  expect(new Set(heights).size).toBe(1);
  const newestFirst = [...runs].reverse();
  // And each route's row shows its name, its km and time and, when there are any, "N to check"
  for (const [index, run] of newestFirst.entries()) {
    const row = rows.nth(index);
    await expect(row.locator(".when")).toHaveText(new RegExp(`^${WHEN}$`));
    if (index === 1) continue; // the failed plan
    await expect(row.locator(".sub")).toHaveText(/^\d+\.\d km · \d+h\d{2}$/);
    const toCheck = run.to_check as number | null;
    if (toCheck)
      await expect(row.getByText(`${toCheck} to check`)).toBeVisible();
    else await expect(row).not.toContainText("to check");
  }
  // And the failed plan's row reads "Couldn't plan" in red and its failure sentence, cut, with the whole sentence when
  //   pointed at
  const failed = rows.nth(1);
  const mark = failed.getByText("Couldn't plan", { exact: true });
  await expect(mark).toBeVisible();
  const danger = await page.evaluate(() => {
    const probe = document.createElement("span");
    probe.style.color = "var(--color-danger-fg)";
    document.body.append(probe);
    const color = getComputedStyle(probe).color;
    probe.remove();
    return color;
  });
  expect(await mark.evaluate((el) => getComputedStyle(el).color)).toBe(danger);
  await expect(failed.locator(".sub")).toHaveText(UNREACHABLE);
  await expect(failed.locator(".sub")).toHaveAttribute("title", UNREACHABLE);
  expect(
    await failed
      .locator(".sub")
      .evaluate((el) => getComputedStyle(el).textOverflow),
  ).toBe("ellipsis");
  // And the row of the route on show is marked "on show"
  await expect(rows.nth(0).getByText("on show", { exact: true })).toBeVisible();
  await expect(historyDialog(page).getByText("on show")).toHaveCount(1);
});

test("A plan not fully optimised is marked in the history", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // W4: the run list rewritten with `not_fully_optimised: "stopped"` on the earlier plan
  // Given Marco's earlier plan was stopped before it was fully optimised
  const trip = await plannedAgain(page, testInfo, (t) =>
    addPlace(page, t, FENESTRELLE_AT),
  );
  const [earlier] = await listedRuns(page, trip);
  await listWith(page, trip, (runs) =>
    runs.map((run) =>
      run.id === earlier.id ? { ...run, not_fully_optimised: "stopped" } : run,
    ),
  );
  await lookAtYourRoute(page, trip);
  // When Marco opens the plan history
  const rows = await openHistory(page);
  // Then its row is marked "not fully optimised"
  await expect(
    rows.nth(1).getByText("not fully optimised", { exact: true }),
  ).toBeVisible();
  await expect(rows.nth(0)).not.toContainText("not fully optimised");
});

test("History is offered on Your route, on Couldn't plan and on an earlier plan", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // W4 for the plan being made (the plan job held at running)
  // Given the trip has a plan
  const trip = await plannedAgain(page, testInfo, (t) =>
    addPlace(page, t, FENESTRELLE_AT),
  );
  await lookAtYourRoute(page, trip);
  // Then "History" is in the title row of Your route, of Couldn't plan and of an earlier plan
  const titleRow = (heading: Locator): Locator =>
    page.locator(".bar").filter({ has: heading });
  await expect(
    titleRow(
      page.getByRole("heading", { name: "Your route", exact: true }),
    ).getByRole("button", { name: "History", exact: true }),
  ).toBeVisible();
  const when = await openPlan(page, 1);
  await expect(
    titleRow(planOf(page, when)).getByRole("button", {
      name: "History",
      exact: true,
    }),
  ).toBeVisible();
  const runs = await listedRuns(page, trip);
  await failedOnTheIsland(
    page,
    trip,
    runs.map((run) => run.id),
  );
  await page.reload();
  await expect(page.locator("[data-plan-state]")).toHaveText(/Couldn't plan/);
  await expect(
    page
      .locator(".bar")
      .filter({ has: page.locator("[data-plan-state]") })
      .getByRole("button", { name: "History", exact: true }),
  ).toBeVisible();
  // And it is not offered while a plan is being made
  await page.route(/\/api\/plan-jobs\/[^/]+$/, (route) =>
    route.fulfill({
      json: {
        state: "solving",
        reason: null,
        message: null,
        plan_run_id: null,
        elapsed_s: 1,
        stoppable: false,
      },
    }),
  );
  await planTheRoute(page);
  await expect(
    page.getByRole("progressbar", { name: "Planning" }),
  ).toBeVisible();
  await expect(historyButton(page)).toHaveCount(0);
});

test("An earlier plan opens read-only with its map", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
  const trip = await plannedAgain(page, testInfo, (t) =>
    exclude(page, t, VIA_DEL_SALE),
  );
  const [first] = await listedRuns(page, trip);
  await lookAtYourRoute(page, trip);
  // When Marco opens his first plan from the plan history
  const drawn = page.waitForResponse(
    (answer) =>
      answer.url().endsWith(`/api/plan-runs/${first.id}/geometry`) &&
      answer.ok(),
  );
  const when = await openPlan(page, 1);
  // Then the panel is titled "Plan of {when}" and reads "An earlier plan, read-only. Its trip may differ from today's."
  await expect(planOf(page, when)).toBeVisible();
  await expect(page.getByText(READ_ONLY, { exact: true })).toBeVisible();
  // And it shows that plan's totals, its stints and its stops, "Via del Sale" among them
  await expect(page.getByRole("group", { name: "Totals" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Itinerary" })).toContainText(
    VIA_DEL_SALE,
  );
  await expect(page.getByRole("button", { name: /stints/i })).toHaveCount(0); // its stints are read-only: no stints button
  // And its "⚠ N" opens its own roads to check, without "Search again"
  await page
    .getByRole("button", { name: /^Check before you go, \d+$/ })
    .click();
  const check = page.getByRole("dialog", { name: "Check before you go" });
  await expect(check).toBeVisible();
  await expect(check.getByRole("button", { name: "Search again" })).toHaveCount(
    0,
  );
  await check.getByRole("button", { name: "Close" }).click();
  // And the map draws that plan
  await drawn;
  // And "Back to your route" is the main action and "Export GPX" the second
  const back = backButton(page, "Back to your route");
  await expect(back).toHaveClass(/primary/);
  const gpx = page.getByRole("button", { name: "Export GPX" });
  await expect(gpx).not.toHaveClass(/primary/);
  await expectExportOf(page, gpx, first.id);
  expect((await back.boundingBox())!.y).toBeLessThan(
    (await gpx.boundingBox())!.y,
  );
  // And there is no change box
  await expect(changeBox(page)).toHaveCount(0);
  await expect(page.locator("[data-plan-state]")).toHaveCount(0);
});

test("An earlier plan is left by going back, by building the trip, by a new plan or by reloading", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // Given Marco is looking at his first plan
  const trip = await plannedAgain(page, testInfo, (t) =>
    exclude(page, t, VIA_DEL_SALE),
  );
  const latest = (await listedRuns(page, trip)).at(-1)!;
  await lookAtYourRoute(page, trip);
  await openPlan(page, 1);
  await expect(page.getByText(READ_ONLY)).toBeVisible();
  // When he presses "Back to your route"
  const drawn = page.waitForResponse((answer) =>
    answer.url().endsWith(`/api/plan-runs/${latest.id}/geometry`),
  );
  await backButton(page, "Back to your route").click();
  // Then Your route shows his latest route again and the map draws it
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible();
  await expect(page.getByText(READ_ONLY)).toHaveCount(0);
  await expectExportOf(
    page,
    page.getByRole("button", { name: "Export GPX" }),
    latest.id,
  );
  await drawn;
  // And opening "Build the trip", planning the route or reloading the page also leaves the earlier plan
  await openPlan(page, 1);
  await page.getByRole("button", { name: "Build the trip" }).click();
  await expect(
    page.getByRole("region", { name: "Build the trip" }),
  ).toBeVisible();
  await expect(page.getByText(READ_ONLY)).toHaveCount(0);
  await planFromPage(page);
  await expect(page.getByText(READ_ONLY)).toHaveCount(0);
  await expect(historyButton(page)).toBeVisible();
  await expect(await openHistory(page)).toHaveCount(3);
  await page.keyboard.press("Escape");
  await openPlan(page, 1);
  await expect(page.getByText(READ_ONLY)).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible();
  await expect(page.getByText(READ_ONLY)).toHaveCount(0);
});

test("An earlier plan stays open when a plan being made finishes", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // D513 (7): the plan started through the API (as Giulia's phone); the panel reads the runs again on Back
  // Given Marco is looking at his first plan while a plan Giulia started on her phone is being made
  const trip = await plannedAgain(page, testInfo, (t) =>
    exclude(page, t, VIA_DEL_SALE),
  );
  await lookAtYourRoute(page, trip);
  const when = await openPlan(page, 1);
  // When that plan finishes
  await planOnce(page, trip);
  const newest = (await listedRuns(page, trip)).at(-1)!;
  // Then the earlier plan stays open, titled "Plan of {when}"
  await expect(planOf(page, when)).toBeVisible();
  await expect(page.getByText(READ_ONLY)).toBeVisible();
  // And after "Back to your route" Your route shows the new route
  await backButton(page, "Back to your route").click();
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible();
  await expectExportOf(
    page,
    page.getByRole("button", { name: "Export GPX" }),
    newest.id,
  );
});

test("Back to your trip when the trip has no route", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // W4: a trip whose every plan failed (the island alone, planned twice)
  // Given every plan of the trip has failed
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(
    page,
    testInfo,
    [],
    [[CASA, 45.0703, 7.6869], ISLAND_AT],
  );
  await anchorAt(page, trip, CASA);
  await planOnce(page, trip);
  await planOnce(page, trip);
  const runs = await listedRuns(page, trip);
  await failedOnTheIsland(
    page,
    trip,
    runs.map((run) => run.id),
  );
  await page.setViewportSize(AT_LAPTOP);
  await page.goto(`/#/projects/${trip.id}`);
  await expect(page.locator("[data-plan-state]")).toHaveText(/Couldn't plan/);
  // When Marco opens an earlier failed plan from the plan history
  const when = await openPlan(page, 1);
  await expect(planOf(page, when)).toBeVisible();
  // Then the main action reads "Back to your trip"
  await expect(backButton(page, "Back to your trip")).toHaveClass(/primary/);
  await expect(backButton(page, "Back to your route")).toHaveCount(0);
});

test("An earlier failed plan shows Couldn't plan and what it considered", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // W4 (D510): the plan with the island is read as failed (CI's road map holds the island)
  // Given Marco has excluded "Isola del Giglio" from "Alpi Occidentali giugno 2027" after a failed plan and planned
  //   the route again
  const { trip } = await failedBetweenRoutes(page, testInfo);
  await lookAtYourRoute(page, trip);
  // When Marco opens the failed plan from the plan history
  const when = await openPlan(page, 1);
  await expect(planOf(page, when)).toBeVisible();
  // Then it reads "Couldn't plan" and "'Isola del Giglio' cannot be connected to any other stop."
  await expect(page.getByText("Couldn't plan", { exact: true })).toBeVisible();
  await expect(page.getByText(UNREACHABLE, { exact: true })).toBeVisible();
  // And "What this plan considered" lists "Isola del Giglio" as not reached
  const considered = page.getByRole("region", {
    name: "What this plan considered",
    exact: true,
  });
  await expect(considered).toBeVisible();
  await expect(
    considered.getByRole("listitem").filter({ hasText: ISLAND }),
  ).toContainText("No road reaches it");
  // And no action is offered on its items
  await expect(considered.getByRole("button")).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Plan the route" }),
  ).toHaveCount(0);
});

test("An earlier failed plan shows only what it stored, not today's road map", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // D513 (2): `storedFailureSentences`; no road-map read when History opens (W4: coverage answer naming the island
  // outside today's road map)
  // Given a plan failed because no road reaches "Isola del Giglio", which lies outside the road map loaded today
  // And a later plan of the trip is ready
  const { trip } = await failedBetweenRoutes(page, testInfo);
  await page.route(
    new RegExp(`/api/projects/${trip.id}/coverage$`),
    async (route) => {
      const real = (await (await route.fetch()).json()) as Record<
        string,
        unknown
      >;
      return route.fulfill({
        json: {
          ...real,
          known: true,
          outside_item_ids: [trip.ids[ISLAND]],
          groups: [{ regions: [], item_ids: [trip.ids[ISLAND]] }],
        },
      });
    },
  );
  await lookAtYourRoute(page, trip);
  await page.waitForLoadState("networkidle");
  const roadMapReads: string[] = [];
  page.on("request", (request) => {
    if (/\/api\/road-map(\?|$)/.test(request.url()))
      roadMapReads.push(request.url());
  });
  // When Marco opens the failed plan from the plan history
  const rows = await openHistory(page);
  // Then its row and its panel read only "'Isola del Giglio' cannot be connected to any other stop."
  await expect(rows.nth(1).locator(".sub")).toHaveText(UNREACHABLE);
  await rows.nth(1).getByRole("button").click();
  await expect(page.locator(".failed p")).toHaveText([
    "Couldn't plan",
    UNREACHABLE,
  ]);
  // And neither reads a line about the road map loaded today
  await expect(page.locator(".phase")).not.toContainText("road map");
  expect(roadMapReads).toEqual([]);
});

test("The headings of a failed plan name no plan number", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(
    page,
    testInfo,
    [],
    [
      [CASA, 45.0703, 7.6869],
      [BRIANCON, 44.8986, 6.6419],
      [ISLAND, 42.36, 10.901],
    ],
  );
  await anchorAt(page, trip, CASA);
  // W4 (D510): CI's road map holds the island, so the planner cannot fail on it; the run list (read once, empty) is
  //   answered with one failed plan made on 12 Nov 2025 at 08:15 UTC, the trip changed since, and its detail with the
  //   planner's own words for it and a `considered` row for each item.
  const items = (await (
    await page.request.get(`/api/projects/${trip.id}/items`)
  ).json()) as { id: string; name: string; type: string }[];
  const failed = {
    id: "failed-run-9",
    number: 9,
    status: "failed",
    stale: true,
    created_at: "2025-11-12T08:15:00+00:00",
  };
  await page.route(/\/api\/projects\/[^/]+\/plan-runs$/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: [failed] })
      : route.continue(),
  );
  await page.route(/\/api\/plan-runs\/failed-run-9$/, (route) =>
    route.fulfill({
      json: {
        ...failed,
        project_id: trip.id,
        failure_reason: "unreachable",
        stops: [],
        totals: null,
        estimate: true,
        changes: null,
        messages: [UNREACHABLE],
        report: {
          reason: "unreachable",
          items: [ISLAND],
          unconfirmed_legs: null,
          considered: items.map((item) => ({
            item_id: item.id,
            name: item.name,
            type: item.type,
            status: item.name === ISLAND ? "failed" : "included",
            positions: [],
            reason: item.name === ISLAND ? "unreachable" : null,
          })),
        },
      },
    }),
  );
  await page.setViewportSize(AT_LAPTOP);

  // Given Marco's latest plan failed because of "Isola del Giglio"
  // And Marco has changed the trip since
  // When Marco looks at Couldn't plan
  await page.goto(`/#/projects/${trip.id}`);
  await expect(page.locator("[data-plan-state]")).toHaveText(
    /Out of date, plan again/,
  );
  // Then he reads "The trip changed since the plan of {when} failed. Plan the route again."
  //   ({when} is planWhen's: another year, in the browser's zone, so only the hour depends on it)
  await expect(
    page.getByText(
      /^The trip changed since the plan of 12 Nov 2025, \d{2}:\d{2} failed\. Plan the route again\.$/,
    ),
  ).toBeVisible();
  // And the list is headed "What this plan considered"
  await expect(
    page.getByRole("region", {
      name: "What this plan considered",
      exact: true,
    }),
  ).toBeVisible();
  // And no line on the screen names a plan number: not checked here, the failure's lines above are written by this
  //   test (W4). The planner's own words are checked by the bound acceptance scenario "A failed plan is told without a
  //   plan number" (test_slice_10.py), and the headings above are matched whole.
});

test("A plan stored before this update shows in the history without figures", async ({
  page,
}, testInfo) => {
  oneWidth(testInfo, "chromium");
  // W4: the run list rewritten with null figures (`total_km`, `total_s`, `to_check`) on the first plan
  // Given an earlier plan of the trip was stored before the planner kept totals
  const trip = await plannedAgain(page, testInfo, (t) =>
    addPlace(page, t, FENESTRELLE_AT),
  );
  const [first] = await listedRuns(page, trip);
  await listWith(page, trip, (runs) =>
    runs.map((run) =>
      run.id === first.id
        ? { ...run, total_km: null, total_s: null, to_check: null }
        : run,
    ),
  );
  await lookAtYourRoute(page, trip);
  // When Marco opens the plan history
  const rows = await openHistory(page);
  // Then its row shows its name and "Route ready" without km or time
  const row = rows.nth(1);
  await expect(row.locator(".when")).toHaveText(new RegExp(`^${WHEN}$`));
  await expect(row.locator(".sub")).toHaveText("Route ready");
  await expect(row).not.toContainText(/km|\dh\d{2}/);
});

test("Giulia reads the change box on her phone", async ({ page }, testInfo) => {
  // webkit-iphone14 (390 px) only
  oneWidth(testInfo, "webkit-iphone14");
  // Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
  const trip = await plannedAgain(page, testInfo, (t) =>
    exclude(page, t, VIA_DEL_SALE),
  );
  // When Giulia looks at Your route on her phone
  await lookAtYourRoute(page, trip, AT_PHONE);
  // Then every line of the change box stays on one line, long names cut with "…"
  const box = changeBox(page);
  await expect(box).toBeVisible();
  for (const line of await box.locator("p, li").all()) {
    const height = await line.evaluate(
      (element) => element.getBoundingClientRect().height,
    );
    expect(height).toBeLessThanOrEqual(40);
  }
  for (const name of await box.locator(".name").all()) {
    expect(
      await name.evaluate((element) => ({
        cut: getComputedStyle(element).textOverflow,
        wrap: getComputedStyle(element).whiteSpace,
      })),
    ).toEqual({ cut: "ellipsis", wrap: "nowrap" });
    await expect(name).toHaveAttribute("title", /.+/);
  }
  await expectRemoved(page, VIA_DEL_SALE);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
});
