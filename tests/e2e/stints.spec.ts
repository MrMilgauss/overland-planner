// Slice stints, see the time to each stop and split the route into stints (US-32, US-33): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-stints-split-into-stints.feature, one test per scenario, named
// after it (DISTILL D430-D436). The Gherkin lines are kept in each body as its steps.
//
// Runs in CI job 7 on chromium (Desktop Chrome; 1440 x 900 set per test) and webkit-iphone14 (390 px) against the
// packaged planner on PLANNER_URL, as gpx-import.spec.ts. A test meant for one width skips itself on the other.
//
// The screens (owner sketch v5 approved, D423; DESIGN D428; flat rows since D444, sketch v7): each itinerary row has
// a figure block on the right, "total Xh" in bold and the parts line "drive Xh · trail Yh · visit Zh" below (none on
// the Start, none for a run without
// per-stop times), on the right at 390 px too (the name is one cut line, D444 supersedes D439's wrap); with stints, a
// group row per stint named "{name} · N stops · stint total Xh" (N counts every row, the Start and the End included),
// the total on its right; one button "Split into stints" (no stints) or "Edit stints", in Your route's title row
// (D444; D441 put it in the route card's row of buttons);
// the modal `StintsDialog` titled "Split into stints" with the same rows (never a table), "+ Start new stint here"
// between two rows but not between the Start and the first stop (D427), "New stint starts here · ✕ join back" on a cut
// (the ✕ named "Join back stint {n}"), a name input per stint (label "Name of stint n", placeholder "Stint n") and
// "stint total Xh", live; Cancel / "Save stints"; RouteCard "· N stints"; "Your N stints will be cleared." beside both
// "Plan the route" buttons and "Search again" (the Check dialog's, D441; it was "Re-optimise").
//
// Figures: CI job 7 plans on the offline road map (straight line x 1.3), which cannot give the owner's 3h00 / 1h00 /
// 8h00 / 2h00. DELIVER seeds the trip through `page.request` (as slices0708.ts) and, for the figures, rewrites the
// run detail's per-stop times (`leg_s`, `offroad_s`, `visit_s`, `cumulative_s`) to the owner's example inside
// Playwright (waiver W4, as slice 04 and 05: the real answer read once with `page.request`, the handler fulfills the
// copy). The same W4 rewrite gives "a route stored before the per-stop times" (those fields null). Saving stints and
// "Your N stints will be cleared." go to the real planner.
//
// Buttons other specs count (DELIVER checks these stay true):
// - trip-workflow.spec.ts:180 and ui-foundation.spec.ts:397 count one `button.primary` on the page: "Split into stints"
//   and "Edit stints" are not primary buttons; "Save stints" is primary only inside the open dialog.
// - trip-workflow.spec.ts:451 counts no button named /^Add/: no stints control is named "Add ..." ("+ Start new stint
//   here" begins with "+"), and no test leaves the stints dialog open beside the Add dialog, so two "Add" buttons are
//   never visible at once.
// - trip-workflow.spec.ts:292-293 count the buttons of a trip row: the trip rows do not change (D343, D421).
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
import { planTheRoute } from "./planning";

// Kept so the trip name is decided once.
void TRIP;

const H = 3600;
const CASA = "Casa Marco, Torino";
// Synthetic places (no owner data): a round trip from CASA through three stops, planned on the offline road map.
const PLACES: [string, number, number][] = [
  [CASA, 45.0703, 7.6869],
  ["Briancon", 44.8986, 6.6435],
  ["Lago del Moncenisio", 45.2333, 6.9333],
  ["Via del Sale", 44.4, 7.55],
];

type Stop = Record<string, unknown> & { name: string };
type Detail = Record<string, unknown> & {
  id: string;
  stops: Stop[];
  totals: Record<string, number> | null;
};
type StintItem = { starts_at: number; name: string | null };

const itinerary = (page: Page): Locator =>
  page.getByRole("list", { name: "Itinerary" });
/** The steps (the stops' cards), in order; with stints each stint is one item holding its own list (D448). */
const steps = (page: Page): Locator => itinerary(page).getByRole("button");
/** The step at `row`, 0-based: the Start and the End are both CASA. */
const step = (page: Page, row: number): Locator => steps(page).nth(row);
const figures = (card: Locator): Locator => card.locator(".figures");

/** The trip TRIP planned once on the offline road map, Start and End at CASA; the id of its run. */
async function plannedTrip(
  page: Page,
  testInfo: TestInfo,
): Promise<{ trip: Seeded; runId: string }> {
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(page, testInfo, [], PLACES);
  await anchorAt(page, trip, CASA);
  await planOnce(page, trip);
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as { id: string; number: number }[];
  const latest = runs.reduce((a, b) => (b.number > a.number ? b : a));
  return { trip, runId: latest.id };
}

/** Saves `items` as the run's stints through the planner's own API (a real PUT). */
async function saveStints(
  page: Page,
  runId: string,
  items: StintItem[],
): Promise<void> {
  const answer = await page.request.put(`/api/plan-runs/${runId}/stints`, {
    data: { expected_version: 0, items },
  });
  expect(answer.status()).toBe(200);
}

/** W4 (D434): the run detail's real answer is read once, `change`d, and every later GET of it gets the copy. */
async function answerWith(
  page: Page,
  runId: string,
  change: (real: Detail) => Detail,
): Promise<void> {
  const address = `/api/plan-runs/${runId}`;
  const rewritten = change(
    (await (await page.request.get(address)).json()) as Detail,
  );
  await page.route(new RegExp(`/api/plan-runs/${runId}$`), (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: rewritten })
      : route.continue(),
  );
}

/** The owner's example (D423) on the real rows: 3h00 to Briancon (plus `visit`), 1h00 to the lake, 1h30 of road and
 * 6h30 of trail for "Via del Sale", 2h00 home; the totals of the card agree. */
function ownersExample(visit = 0): (real: Detail) => Detail {
  const rows: [string, string, number | null, number | null, number | null][] =
    [
      [CASA, "poi", null, null, 0],
      ["Briancon", "poi", 3 * H, null, visit],
      ["Lago del Moncenisio", "poi", 1 * H, null, 0],
      ["Via del Sale", "track", 1.5 * H, 6.5 * H, null],
      [CASA, "poi", 2 * H, null, 0],
    ];
  return (real) => {
    expect(real.stops).toHaveLength(rows.length);
    let cumulative = 0;
    const stops = real.stops.map((stop, row) => {
      const [name, type, leg, offroad, visitS] = rows[row];
      cumulative += (leg ?? 0) + (offroad ?? 0) + (visitS ?? 0);
      return {
        ...stop,
        name,
        type,
        leg_s: leg,
        offroad_s: offroad,
        track_km: offroad === null ? null : 40,
        visit_s: visitS,
        cumulative_s: cumulative,
        leg_confidence: null,
        leg_reason: null,
      };
    });
    const totals = real.totals && {
      ...real.totals,
      road_s: 7.5 * H,
      offroad_s: 6.5 * H,
      stop_s: visit,
      total_s: cumulative,
    };
    return { ...real, stops, totals };
  };
}

/** A route stored before the per-stop times (05-07): every per-stop second null. */
function beforePerStopTimes(real: Detail): Detail {
  return {
    ...real,
    stops: real.stops.map((stop) => ({
      ...stop,
      leg_s: null,
      offroad_s: null,
      visit_s: null,
      cumulative_s: null,
    })),
  };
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
  await expect(steps(page)).toHaveCount(5);
}

async function noSidewaysScroll(page: Page): Promise<void> {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
}

/** The stint group rows of the itinerary, read by their names (D444: the stint total sits on the right). */
async function expectStintHeadings(page: Page, names: string[]): Promise<void> {
  const headings = itinerary(page).getByRole("heading");
  await expect(headings).toHaveCount(names.length);
  for (const [at, name] of names.entries()) {
    await expect(headings.nth(at)).toHaveAccessibleName(name);
  }
}

/** Opens the stints dialog from the stints button of Your route's title row (D444), named `label`. */
async function openStints(page: Page, label: string): Promise<Locator> {
  await page.getByRole("button", { name: label }).click();
  const dialog = page.getByRole("dialog", { name: "Split into stints" });
  await expect(dialog).toBeVisible();
  return dialog;
}

/** Presses "+ Start new stint here" right before the card at `row` (0-based). */
async function startStintBefore(dialog: Locator, row: number): Promise<void> {
  const card = dialog.locator(".stop-row").nth(row);
  const cuts = await dialog
    .getByRole("button", { name: "+ Start new stint here" })
    .all();
  const top = (await card.boundingBox())!.y;
  let chosen: Locator | undefined;
  for (const cut of cuts) {
    if ((await cut.boundingBox())!.y < top) chosen = cut;
  }
  await chosen!.click();
}

/** The cut line keeps "join back" with its ✕ on the line of "New stint starts here", at any width the owner reads it
 * at (his feedback of 2026-12-23: the words fell apart on the phone). One line box: the line is no taller than the
 * control it holds. */
async function joinBackReadsOnOneLine(dialog: Locator): Promise<void> {
  const join = dialog.getByRole("button", { name: "Join back stint 2" });
  await expect(join).toBeVisible();
  expect(
    await join.textContent(),
    "the words belong to the control, so nothing can split them",
  ).toContain("join back");
  const line = (await dialog
    .getByText(/New stint starts here/)
    .first()
    .boundingBox())!;
  const control = (await join.boundingBox())!;
  expect(
    line.height,
    "the cut line holds the control on one line, at this width",
  ).toBeLessThanOrEqual(control.height + 4);
}

async function saveAndClose(page: Page, dialog: Locator): Promise<void> {
  await dialog.getByRole("button", { name: "Save stints" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

function laptopOnly(testInfo: TestInfo): void {
  test.setTimeout(180_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
}

// ----------------------------------------------------------------------------------------- US-32
test("Each stop shows its time and the total", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  // Given the route of TRIP goes from "Casa Marco, Torino" to "Briancon" in 3h00, then to "Lago del Moncenisio" in
  //   1h00, then drives "Via del Sale" in 8h00 including the road to it, then home in 2h00
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, ownersExample());
  // When Marco plans the route
  await openRoute(page, trip);
  // Then the itinerary shows "Briancon" drive 3h00 total 3h00, "Lago del Moncenisio" drive 1h00 total 4h00,
  //   "Via del Sale" drive 1h30 · trail 6h30 total 12h00 and "Casa Marco, Torino" drive 2h00 total 14h00
  // And the figures are on each stop itself, not only when the pointer rests on it
  const expected: [number, string, string, string][] = [
    [1, "Briancon", "drive 3h00", "3h00"],
    [2, "Lago del Moncenisio", "drive 1h00", "4h00"],
    [3, "Via del Sale", "drive 1h30 · trail 6h30", "12h00"],
    [4, CASA, "drive 2h00", "14h00"],
  ];
  for (const [row, name, parts, total] of expected) {
    await expect(step(page, row)).toContainText(name);
    await expect(figures(step(page, row))).toBeVisible();
    await expect(figures(step(page, row))).toHaveText(
      new RegExp(`^total ${total}\\s*${parts}$`),
    );
  }
  // And the Start shows no figures
  await expect(figures(step(page, 0))).toHaveCount(0);
});

test("A visit counts in its stop and in the total", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco has set a visit of 1h00 at "Briancon"
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, ownersExample(1 * H));
  // When Marco plans the route
  await openRoute(page, trip);
  // Then "Briancon" shows drive 3h00 · visit 1h00 and total 4h00
  await expect(figures(step(page, 1))).toHaveText(
    /^total 4h00\s*drive 3h00 · visit 1h00$/,
  );
  // And "Lago del Moncenisio" shows total 5h00
  await expect(figures(step(page, 2))).toHaveText(
    /^total 5h00\s*drive 1h00$/,
  );
});

test("A trail's time is the road to it and the trail itself", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given the road to "Via del Sale" takes 1h30 and Marco has set its own time to 6h30
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, ownersExample());
  // When Marco plans the route
  await openRoute(page, trip);
  // Then "Via del Sale" shows drive 1h30 · trail 6h30 (the split is in the figures, not in a line under the name, D444)
  await expect(figures(step(page, 3))).toContainText("drive 1h30 · trail 6h30");
  await expect(step(page, 3)).not.toContainText("off-road");
});

test("The End's total is the route's total", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  const { trip } = await plannedTrip(page, testInfo);
  // When Marco plans the route (the planner's own answer, no rewrite)
  await openRoute(page, trip);
  // Then the End's total equals the total time of Your route's summary "{km} · {time}" (D444)
  const summary = await page.getByLabel("Totals").locator("strong").innerText();
  const cardTotal = summary.split(" · ")[1];
  expect(cardTotal).toMatch(/^\d+h\d\d$/);
  await expect(figures(step(page, 4)).locator(".total")).toHaveText(
    `total ${cardTotal}`,
  );
});

test("A route planned before per-stop times shows what it has", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given a route of TRIP stored before the per-stop times (W4: the run detail's per-stop times null)
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, beforePerStopTimes);
  // When Marco opens it
  await openRoute(page, trip);
  // Then its itinerary shows its stops with no figures, and no error
  await expect(steps(page)).toHaveCount(5);
  await expect(itinerary(page).locator(".figures")).toHaveCount(0);
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("The figures sit on the right of the stop's name, on a laptop and on a phone", async ({
  page,
}, testInfo) => {
  test.setTimeout(180_000);
  // Given Marco has the planned route of TRIP open on his 1440 x 900 laptop, the itinerary in the side panel
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, ownersExample());
  await openRoute(page, trip, AT_LAPTOP);
  // Then each stop's figures are on the right of its name, on the name's line (D423), at 1280 x 800 as well, and on
  //   Giulia's 390 px wide iPhone (AT_PHONE): the name is one cut line, so nothing wraps (D444, superseding D439)
  for (const viewport of [AT_LAPTOP, { width: 1280, height: 800 }, AT_PHONE]) {
    await page.setViewportSize(viewport);
    for (const row of [1, 2, 3, 4]) {
      const card = step(page, row);
      await expect(figures(card)).toBeVisible();
      const name = (await card.locator(".name").boundingBox())!;
      const main = (await card.locator(".main").boundingBox())!;
      const block = (await figures(card).boundingBox())!;
      expect(block.y).toBeLessThan(name.y + name.height);
      expect(block.x).toBeGreaterThanOrEqual(main.x + main.width - 1);
      expect(block.x + block.width).toBeLessThanOrEqual(viewport.width);
      expect((await card.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    }
  }
  // And on the phone there is no sideways scrolling
  await noSidewaysScroll(page);
  // And tapping a stop still shows it on the map
  await step(page, 2).click();
  await expect(step(page, 2)).toHaveAttribute("aria-current", "step");
  await expect(
    page.getByRole("button", { name: "Show whole route" }),
  ).toBeAttached();
});

// ----------------------------------------------------------------------------------------- US-33
test("Each stint shows its own total, and the totals start again in each stint", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco has set a visit of 1h00 at "Briancon" and planned the route
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, ownersExample(1 * H));
  await openRoute(page, trip);
  // When Marco starts a new stint at "Via del Sale" in "Split into stints" and saves
  const dialog = await openStints(page, "Split into stints");
  await startStintBefore(dialog, 3);
  await saveAndClose(page, dialog);
  // Then "Stint 1" reads "3 stops · stint total 5h00" and "Stint 2" reads "2 stops · stint total 10h00"
  await expectStintHeadings(page, [
    "Stint 1 · 3 stops · stint total 5h00",
    "Stint 2 · 2 stops · stint total 10h00",
  ]);
  // And "Via del Sale" shows total 8h00 and the End shows total 10h00
  await expect(figures(step(page, 3)).locator(".total")).toHaveText(
    "total 8h00",
  );
  await expect(figures(step(page, 4)).locator(".total")).toHaveText(
    "total 10h00",
  );
  // And the route card adds "· 2 stints"
  await expect(page.getByLabel("Totals")).toContainText("· 2 stints");
  // And the trip list rows keep one line of the same height (ROW_HEIGHT_PX)
  await page.getByRole("button", { name: "Build the trip" }).click();
  const heights = await rowHeights(page);
  expect(heights).toHaveLength(PLACES.length);
  expect(new Set(heights)).toEqual(new Set([ROW_HEIGHT_PX]));
});

test("A stint of a single stop shows that stop's time as its total", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, ownersExample());
  await openRoute(page, trip);
  // When Marco starts a new stint at "Via del Sale" and another at the End in "Split into stints" and saves
  const dialog = await openStints(page, "Split into stints");
  await startStintBefore(dialog, 4);
  await startStintBefore(dialog, 3);
  await saveAndClose(page, dialog);
  // Then the stint holding only "Via del Sale" reads "1 stop · stint total 8h00"
  await expectStintHeadings(page, [
    "Stint 1 · 3 stops · stint total 4h00",
    "Stint 2 · 1 stop · stint total 8h00",
    "Stint 3 · 1 stop · stint total 2h00",
  ]);
});

test("The dialog shows the stops as the itinerary does and updates the totals while Marco edits", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given the route of TRIP is planned
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, ownersExample());
  await openRoute(page, trip);
  // When Marco opens "Split into stints" under the itinerary
  const dialog = await openStints(page, "Split into stints");
  // Then the dialog shows each stop with its total in bold and its time below, not as a table
  const cards = dialog.locator(".stop-row");
  await expect(cards).toHaveCount(5);
  await expect(figures(cards.nth(0))).toHaveCount(0);
  await expect(figures(cards.nth(3))).toHaveText(
    /^total 12h00\s*drive 1h30 · trail 6h30$/,
  );
  await expect(figures(cards.nth(3)).locator("strong")).toHaveText(
    "total 12h00",
  );
  await expect(dialog.locator("table, [role=table], [role=grid]")).toHaveCount(
    0,
  );
  await expect(dialog.getByText("stint total 14h00")).toBeVisible();
  // And after he presses "+ Start new stint here" before "Via del Sale", the line "New stint starts here · ✕ join
  //   back" appears and "Stint 2" reads "stint total 10h00"
  await startStintBefore(dialog, 3);
  await expect(
    dialog.getByText(/New stint starts here · ✕ join back/),
  ).toHaveCount(1);
  await expect(
    dialog.getByRole("button", { name: "Join back stint 2" }),
  ).toBeVisible();
  await expect(dialog.getByText("stint total 4h00")).toBeVisible();
  await expect(dialog.getByText("stint total 10h00")).toBeVisible();
  await expect(figures(cards.nth(3)).locator(".total")).toHaveText(
    "total 8h00",
  );
  // And the name of each stint shows "Stint 1", "Stint 2" until he types one
  const first = dialog.getByLabel("Name of stint 1");
  const second = dialog.getByLabel("Name of stint 2");
  await expect(first).toHaveAttribute("placeholder", "Stint 1");
  await expect(second).toHaveAttribute("placeholder", "Stint 2");
  await first.fill("Alps run");
  await expect(first).toHaveValue("Alps run");
  await expect(second).toHaveValue("");
  await expect(second).toHaveAttribute("placeholder", "Stint 2");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("The dialog offers no new stint right after the Start", async ({
  page,
}, testInfo) => {
  test.setTimeout(180_000);
  const phone = testInfo.project.name !== "chromium";
  // Given the route of TRIP is planned
  const { trip, runId } = await plannedTrip(page, testInfo);
  await answerWith(page, runId, ownersExample());
  await openRoute(page, trip, phone ? AT_PHONE : AT_LAPTOP);
  // When Marco opens "Split into stints" under the itinerary
  const dialog = await openStints(page, "Split into stints");
  // Then there is no "+ Start new stint here" between the Start and "Briancon"
  // And there is one between every two later stops
  const cuts = dialog.getByRole("button", { name: "+ Start new stint here" });
  await expect(cuts).toHaveCount(3);
  const cards = dialog.locator(".stop-row");
  for (const [index, row] of [
    [0, 2],
    [1, 3],
    [2, 4],
  ]) {
    const cut = (await cuts.nth(index).boundingBox())!;
    const before = (await cards.nth(row - 1).boundingBox())!;
    const after = (await cards.nth(row).boundingBox())!;
    expect(cut.y).toBeGreaterThanOrEqual(before.y + before.height - 1);
    expect(cut.y + cut.height).toBeLessThanOrEqual(after.y + 1);
    expect(cut.height).toBeGreaterThanOrEqual(44);
  }
  // And at 390 px the dialog fits the screen, each row's figures on the right of its name (D444), without sideways
  //   scrolling
  await page.setViewportSize(AT_PHONE);
  const box = (await dialog.boundingBox())!;
  expect(box.x + box.width).toBeLessThanOrEqual(AT_PHONE.width);
  for (const row of [1, 2, 3, 4]) {
    const name = (await cards.nth(row).locator(".name").boundingBox())!;
    const block = (await figures(cards.nth(row)).boundingBox())!;
    expect(block.y).toBeLessThan(name.y + name.height);
    expect(block.x).toBeGreaterThanOrEqual(name.x + name.width - 1);
    expect(block.x + block.width).toBeLessThanOrEqual(AT_PHONE.width);
  }
  await noSidewaysScroll(page);
  // And with a cut, every control of the dialog (the ✕ join back included) is at least 44 px tall, still at 390 px
  await cuts.first().click();
  await expect(
    dialog.getByRole("button", { name: "Join back stint 2" }),
  ).toBeVisible();
  // And the cut line reads "New stint starts here" with that control on one line, at 390 px and at laptop width
  await joinBackReadsOnOneLine(dialog);
  await page.setViewportSize(AT_LAPTOP);
  await joinBackReadsOnOneLine(dialog);
  await page.setViewportSize(AT_PHONE);
  const controls = dialog.locator("button, input");
  expect(await controls.count()).toBeGreaterThan(5);
  const short: string[] = [];
  for (const control of await controls.all()) {
    const label =
      (await control.getAttribute("aria-label")) ??
      (await control.textContent());
    const height = (await control.boundingBox())!.height;
    if (height < 44) short.push(`${label}: ${height} px`);
  }
  expect(short).toEqual([]);
  await noSidewaysScroll(page);
  await dialog.getByRole("button", { name: "Cancel" }).click();
});

test("Cancelling the dialog changes nothing", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  // Given the route of TRIP is split into 2 stints
  const { trip, runId } = await plannedTrip(page, testInfo);
  await saveStints(page, runId, [
    { starts_at: 0, name: null },
    { starts_at: 3, name: null },
  ]);
  await openRoute(page, trip);
  // When Marco joins them back in "Split into stints" and presses Cancel
  const dialog = await openStints(page, "Edit stints");
  await dialog.getByRole("button", { name: "Join back stint 2" }).click();
  await expect(dialog.getByText(/New stint starts here/)).toHaveCount(0);
  const puts: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "PUT") puts.push(request.url());
  });
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(puts).toEqual([]);
  // Then the itinerary still shows its 2 stints
  await expect(itinerary(page).getByRole("heading")).toHaveCount(2);
  // And the button under the itinerary reads "Edit stints"
  const button = page.getByRole("button", { name: "Edit stints" });
  await expect(button).toBeVisible();
  await expect(button).toBeFocused();
});

test("The button under the itinerary says whether the route has stints", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given the route of TRIP is planned
  const { trip } = await plannedTrip(page, testInfo);
  await openRoute(page, trip);
  // Then the button under the itinerary reads "Split into stints"
  const split = page.getByRole("button", { name: "Split into stints" });
  await expect(split).toBeVisible();
  await expect(split).not.toHaveClass(/primary/);
  await expect(page.getByRole("button", { name: "Edit stints" })).toHaveCount(
    0,
  );
  // And after Marco saves 2 stints it reads "Edit stints"
  const dialog = await openStints(page, "Split into stints");
  await expect(dialog.getByRole("button", { name: "Save stints" })).toHaveClass(
    /primary/,
  );
  await startStintBefore(dialog, 3);
  await saveAndClose(page, dialog);
  const edit = page.getByRole("button", { name: "Edit stints" });
  await expect(edit).toBeVisible();
  await expect(edit).not.toHaveClass(/primary/);
  await expect(
    page.getByRole("button", { name: "Split into stints" }),
  ).toHaveCount(0);
  // the stints button is never the primary one: since slice 11 the only primary button is "Export GPX" (D537)
  await expect(page.locator("button.primary")).toHaveText(["Export GPX"]);
});

test("Marco is told before planning again that his stints will be cleared", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given the route of TRIP is split into 2 stints
  const { trip, runId } = await plannedTrip(page, testInfo);
  await saveStints(page, runId, [
    { starts_at: 0, name: null },
    { starts_at: 3, name: null },
  ]);
  // When the route becomes Out of date (a place added to the trip)
  const added = await page.request.post(`/api/projects/${trip.id}/pois`, {
    data: { name: "Sestriere", lat: 44.958, lon: 6.879 },
  });
  expect(added.ok()).toBe(true);
  const dialogs: string[] = [];
  page.on("dialog", (dialog) => {
    dialogs.push(dialog.message());
    void dialog.dismiss();
  });
  await openRoute(page, trip);
  // Then it still shows its 2 stints
  await expect(
    itinerary(page).getByRole("heading", {
      name: /^Stint \d · \d stops? · stint total /,
    }),
  ).toHaveCount(2);
  await expect(page.getByLabel("Totals")).toContainText("· 2 stints");
  // And beside "Plan the route" it reads "Your 2 stints will be cleared."
  const plan = page.getByRole("button", { name: "Plan the route" });
  await expect(plan).toBeVisible();
  await expect(plan.locator("xpath=..")).toContainText(
    "Your 2 stints will be cleared.",
  );
  await page.getByRole("button", { name: "Build the trip" }).click();
  await expect(plan).toBeVisible();
  await expect(plan.locator("xpath=..")).toContainText(
    "Your 2 stints will be cleared.",
  );
  // And no confirmation is asked when he plans the route again
  await planTheRoute(page);
  await expect(steps(page)).toHaveCount(6, {
    timeout: 120_000,
  });
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(dialogs).toEqual([]);
  await expect(itinerary(page).getByRole("heading")).toHaveCount(0);
  await expect(page.getByText(/will be cleared/)).toHaveCount(0);
});

test("Stints changed from another screen are told inside the dialog", async ({
  page,
}, testInfo) => {
  laptopOnly(testInfo);
  // Given Marco has opened "Split into stints" while Giulia saves stints on her phone (a `page.request` PUT)
  const { trip, runId } = await plannedTrip(page, testInfo);
  await openRoute(page, trip);
  const dialog = await openStints(page, "Split into stints");
  await startStintBefore(dialog, 2);
  await saveStints(page, runId, [
    { starts_at: 0, name: null },
    { starts_at: 3, name: "Coast run" },
  ]);
  // When Marco presses "Save stints"
  await dialog.getByRole("button", { name: "Save stints" }).click();
  // Then the dialog says "The stints were changed elsewhere. Open them again." (role="alert")
  await expect(dialog.getByRole("alert")).toHaveText(
    "The stints were changed elsewhere. Open them again.",
  );
  // And it shows the stints Giulia saved
  await expect(dialog.getByLabel("Name of stint 2")).toHaveValue("Coast run");
  await expect(dialog.getByText(/New stint starts here/)).toHaveCount(1);
  const cards = dialog.locator(".stop-row");
  const cut = (await dialog.getByText(/New stint starts here/).boundingBox())!;
  const before = (await cards.nth(2).boundingBox())!;
  const after = (await cards.nth(3).boundingBox())!;
  expect(cut.y).toBeGreaterThanOrEqual(before.y + before.height - 1);
  expect(cut.y).toBeLessThanOrEqual(after.y);
  await dialog.getByRole("button", { name: "Cancel" }).click();
});

test("Giulia reads the stints on her phone", async ({ page }, testInfo) => {
  test.setTimeout(180_000);
  // Given the route of TRIP is split into 2 stints with the first named "Alps run"
  const { trip, runId } = await plannedTrip(page, testInfo);
  await saveStints(page, runId, [
    { starts_at: 0, name: "Alps run" },
    { starts_at: 3, name: null },
  ]);
  await answerWith(page, runId, ownersExample());
  // When Giulia opens it on her 390 px wide iPhone (AT_PHONE)
  await openRoute(page, trip, AT_PHONE);
  // Then she reads "Alps run · 3 stops · stint total 4h00" and "Stint 2 · 2 stops · stint total 10h00" without
  //   sideways scrolling
  await expectStintHeadings(page, [
    "Alps run · 3 stops · stint total 4h00",
    "Stint 2 · 2 stops · stint total 10h00",
  ]);
  const headings = itinerary(page).getByRole("heading");
  for (const heading of await headings.all()) {
    const box = (await heading.boundingBox())!;
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width).toBeLessThanOrEqual(AT_PHONE.width);
  }
  await noSidewaysScroll(page);
});

// ----------------------------------------------------------------------------------------- D448
/** The computed background of each stint band inside `list`, in order, with its data-band. */
async function bandColours(list: Locator): Promise<[string, string][]> {
  return list
    .locator("[data-band]")
    .evaluateAll((bands) =>
      bands.map((band) => [
        (band as HTMLElement).dataset.band ?? "",
        getComputedStyle(band).backgroundColor,
      ]),
    );
}

test("The stints alternate between two backgrounds, in the itinerary and in the dialog", async ({
  page,
}, testInfo) => {
  test.setTimeout(180_000);
  // Given the route of TRIP is split into 3 stints
  const { trip, runId } = await plannedTrip(page, testInfo);
  await saveStints(page, runId, [
    { starts_at: 0, name: null },
    { starts_at: 2, name: null },
    { starts_at: 4, name: null },
  ]);
  // When Marco opens it on a 390 px wide phone (AT_PHONE)
  await openRoute(page, trip, AT_PHONE);
  // Then stint 1 and stint 2 sit on different backgrounds and stint 3 on stint 1's, in the itinerary
  const shown = await bandColours(itinerary(page));
  expect(shown.map(([band]) => band)).toEqual(["a", "b", "a"]);
  expect(shown[1][1]).not.toBe(shown[0][1]);
  expect(shown[2][1]).toBe(shown[0][1]);
  await noSidewaysScroll(page);
  // And in "Edit stints" as well, the same two backgrounds
  const dialog = await openStints(page, "Edit stints");
  const edited = await bandColours(dialog.getByRole("list", { name: "Stops" }));
  expect(edited.map(([band]) => band)).toEqual(["a", "b", "a"]);
  expect(edited.map(([, colour]) => colour)).toEqual(
    shown.map(([, colour]) => colour),
  );
  await noSidewaysScroll(page);
  // And joining the stints back leaves the whole route unbanded
  await dialog.getByRole("button", { name: "Join back stint 3" }).click();
  await dialog.getByRole("button", { name: "Join back stint 2" }).click();
  await expect(dialog.locator("[data-band]")).toHaveCount(0);
  await dialog.getByRole("button", { name: "Cancel" }).click();
});
