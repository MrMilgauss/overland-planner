// The stop line of a plan that read its roads, laid out in a real browser at the two widths the owner checks
// (1440 px and 390 px). A plan carries the unpaved km and the km nobody could check of each stop since 2026-12-30,
// and those figures sit beside the stop's name: with no layout engine the unit tests could not see that the name
// collapsed to a few pixels, that the row ran past the panel and that the phone page scrolled sideways (measured by
// the host on 2027-01-01, with the examination of the feature "avoid unpaved roads").
//
// The row has two layouts, and which one a row gets follows from the stop, never from the width its text happens to
// be drawn at: a stop whose road was never read keeps the row of every plan before these figures, on one line with
// its name cut, and a stop that carries the surface of its road gets the row whose figures may take a line of their
// own. Fonts differ between this machine and the machine of the checks, so the cases below also read both layouts
// with the text made wider than any font would draw it, which is how the wrapping of a row without the figures was
// found (GitHub runs 53175414100 and 53183682582). StopRow.test.ts reads which layout a stop gets; the pixels are
// here.
//
// The offline road map of the browser tests reads no surface, so no plan made here carries the figures. The page
// therefore reads the planner's own answer for the run, with the surface fields filled in as the real planner fills
// them (src/overland_planner/adapters/http/schemas/plan_stop_resource.py): the run, its stops, the card and the row
// are the product's own, only the numbers are the test's. Nothing else is replaced.
//
// Your route, an earlier plan, the stints dialog and Previous route all draw the same component (StopRow.svelte);
// the itinerary and the stints dialog are both read here, and the words of the row are checked in StopRow.test.ts.
import {
  expect,
  test,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import {
  AT_LAPTOP,
  AT_PHONE,
  planOnce,
  seedTrip,
  type Seeded,
} from "./slices0708";

// Names of the length the owner's own trips hold, all of which fit on one line at 390 px.
const PLACES: [string, number, number][] = [
  ["Casale Monferrato", 45.1333, 8.4528],
  ["Berzano di Tortona", 44.8861, 8.8272],
  ["Ovada", 44.6381, 8.6467],
];
// A trip whose middle stop carries a name longer than any screen can hold, as the examination used it.
const LONG_PLACES: [string, number, number][] = [
  ["Casale Monferrato", 45.1333, 8.4528],
  [
    "San Giorgio Monferrato di Casale sopra la Collina Vecchia",
    46.1372,
    8.4697,
  ],
  ["Ovada", 44.6381, 8.6467],
];
const FIGURES_LINE = /km unpaved/;
const TAG = "closed road · 1.5 km";
const TAG_SENTENCE =
  "The road to this stop is closed to traffic. Check it on the ground before you drive it.";
// Wider than any font of any machine draws this text, so a layout that depends on the width of its text breaks here.
const WIDER_TEXT = ".stop-row { letter-spacing: 0.12em; }";

/** The run as the planner answers it when the map does say which surfaces are unknown: every stop with a drive
 * carries both figures, and the totals carry the km of the whole route. `tagged` also asks the middle stop to be
 * checked on the ground, which draws the amber tag beside its name (D460). */
function withFigures(
  run: Record<string, unknown>,
  tagged: boolean,
): Record<string, unknown> {
  const stops = (run.stops as Record<string, unknown>[]).map((stop, row) => {
    if (!stop.leg_km) return stop;
    const read = {
      ...stop,
      leg_surface: "unpaved",
      leg_unpaved_m: 140 + row * 1260,
      leg_unknown_m: 2100 + row * 430,
    };
    return tagged && row === 1
      ? { ...read, check: { tag: TAG, sentence: TAG_SENTENCE } }
      : read;
  });
  const totals = run.totals as Record<string, unknown> | null;
  return {
    ...run,
    stops,
    totals: totals && { ...totals, unpaved_km: 3.92, unknown_km: 11.6 },
  };
}

/** The page reads the planner, and the planner's answer for a run carries the figures of its roads. */
async function planAnswersWithFigures(
  page: Page,
  tagged = false,
): Promise<void> {
  await page.route(/\/api\/plan-runs\/[0-9a-f]+$/, async (route) => {
    const answer = await route.fetch();
    const run = (await answer.json()) as Record<string, unknown>;
    await route.fulfill({ response: answer, json: withFigures(run, tagged) });
  });
}

/** A planned trip of three places; with `figures` the planner's answer carries the surface of every road. */
async function aPlannedTrip(
  page: Page,
  testInfo: TestInfo,
  {
    figures = true,
    tagged = false,
    places = PLACES,
  }: {
    figures?: boolean;
    tagged?: boolean;
    places?: [string, number, number][];
  } = {},
): Promise<Seeded> {
  const trip = await seedTrip(page, testInfo, [], places);
  const anchors = await page.request.put(`/api/projects/${trip.id}/anchors`, {
    data: {
      start_item_id: trip.ids[places[0][0]],
      end_item_id: trip.ids[places[places.length - 1][0]],
    },
  });
  expect(anchors.ok(), "the trip keeps its Start and its End").toBe(true);
  await planOnce(page, trip);
  if (figures) await planAnswersWithFigures(page, tagged);
  return trip;
}

/** Your route of the trip, at this width, with the text made wider when the case asks for it. */
async function openRouteAt(
  page: Page,
  trip: Seeded,
  viewport: { width: number; height: number },
  { wider = false }: { wider?: boolean } = {},
): Promise<void> {
  await page.setViewportSize(viewport);
  await page.goto(`/#/projects/${trip.id}`);
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible({ timeout: 120_000 });
  if (wider) await page.addStyleTag({ content: WIDER_TEXT });
}

type Row = {
  name: string;
  shown: number;
  needed: number;
  right: number;
  panelRight: number;
  figuresBeside: boolean | null;
  fillsItsLine: boolean;
};

/** What the screen shows of each stop row of a part of the page: the name's own width against the width it needs,
 * where the row ends, and whether the figures stand beside the name rather than under it. */
async function rowsOf(part: Locator): Promise<Row[]> {
  await expect(part).toBeVisible();
  return part.evaluate((box) =>
    [...box.querySelectorAll<HTMLElement>(".stop-row")].flatMap((row) => {
      const name = row.querySelector<HTMLElement>(".name");
      const main = row.querySelector<HTMLElement>(".main");
      const figures = row.querySelector<HTMLElement>(".figures");
      if (!name || !main) return [];
      return [
        {
          name: name.textContent?.trim() ?? "",
          shown: Math.round(name.getBoundingClientRect().width),
          needed: name.scrollWidth,
          right: Math.round(row.getBoundingClientRect().right),
          panelRight: Math.round(box.getBoundingClientRect().right),
          fillsItsLine:
            main.getBoundingClientRect().right >=
            row.getBoundingClientRect().right - 1,
          figuresBeside: figures
            ? figures.getBoundingClientRect().top <
                name.getBoundingClientRect().bottom &&
              figures.getBoundingClientRect().left >=
                main.getBoundingClientRect().right - 1
            : null,
        },
      ];
    }),
  );
}

const itineraryOf = (page: Page): Locator =>
  page.getByRole("list", { name: "Itinerary" });

async function noSidewaysScroll(page: Page, width: number): Promise<void> {
  const pageWidth = await page.evaluate(() =>
    Math.max(document.documentElement.scrollWidth, document.body.scrollWidth),
  );
  expect(pageWidth, "the page does not scroll sideways").toBeLessThanOrEqual(
    width,
  );
}

/** Every name of these rows is drawn whole, and no row runs past the part of the page that holds it. */
function namesAreWhole(rows: Row[]): void {
  for (const row of rows) {
    expect(
      row.shown,
      `the name "${row.name}" keeps the width it needs (${row.needed} px)`,
    ).toBeGreaterThanOrEqual(row.needed);
    insideThePanel(row);
  }
}

/** A name longer than its whole line is cut, as it always was, but only by the line: nothing stands beside it on
 * that line, so the figures took none of its room. */
function namesUseTheirWholeLine(rows: Row[]): void {
  for (const row of rows) {
    if (row.shown < row.needed)
      expect(
        row.fillsItsLine,
        `the name "${row.name}" is cut only because its line is full, not by the figures`,
      ).toBe(true);
    insideThePanel(row);
  }
}

function insideThePanel(row: Row): void {
  expect(
    row.right,
    `the row of "${row.name}" ends inside the panel that holds it`,
  ).toBeLessThanOrEqual(row.panelRight + 1);
}

test.describe("the stop line of a plan that read its roads", () => {
  test.beforeEach(({}, testInfo) => {
    test.setTimeout(180_000);
    test.skip(
      testInfo.project.name !== "chromium",
      "one layout, read in one browser",
    );
  });

  for (const [where, viewport] of [
    ["on the laptop", AT_LAPTOP],
    ["on the phone", AT_PHONE],
  ] as const) {
    test(`keeps every stop name whole and inside the panel ${where}`, async ({
      page,
    }, testInfo) => {
      const trip = await aPlannedTrip(page, testInfo);

      await openRouteAt(page, trip, viewport);
      await expect(
        page.getByText(FIGURES_LINE).first(),
        "the plan on show is one that read its roads",
      ).toBeVisible();

      const rows = await rowsOf(itineraryOf(page));
      expect(rows.length, "every stop of the trip has a row").toBe(
        PLACES.length,
      );
      namesAreWhole(rows);
      await noSidewaysScroll(page, viewport.width);
    });
  }
});

// The fonts of this machine are not the fonts of the machine that runs the checks, and a row that wrapped because its
// text was a little wider was found only there. These cases make the text wider than any font draws it, so the two
// layouts are read for what they are and not for what this machine happens to measure.
test.describe("the stop line with text wider than any font draws it", () => {
  test.beforeEach(() => {
    test.setTimeout(180_000);
  });

  test("a stop whose road was never read keeps its figures beside its name", async ({
    page,
  }, testInfo) => {
    const trip = await aPlannedTrip(page, testInfo, { figures: false });

    await openRouteAt(page, trip, AT_PHONE, { wider: true });

    const rows = await rowsOf(itineraryOf(page));
    const withFiguresShown = rows.filter((row) => row.figuresBeside !== null);
    expect(
      withFiguresShown.length,
      "the stops reached by a road show their figures",
    ).toBeGreaterThan(0);
    for (const row of withFiguresShown)
      expect(
        row.figuresBeside,
        `the figures of "${row.name}" stand beside its name, on its line`,
      ).toBe(true);
    await noSidewaysScroll(page, AT_PHONE.width);
  });

  test("a stop that carries the surface of its road keeps its whole name", async ({
    page,
  }, testInfo) => {
    const trip = await aPlannedTrip(page, testInfo);

    await openRouteAt(page, trip, AT_PHONE, { wider: true });
    await expect(page.getByText(FIGURES_LINE).first()).toBeVisible();

    namesAreWhole(await rowsOf(itineraryOf(page)));
    await noSidewaysScroll(page, AT_PHONE.width);
  });

  test("a long name with a tag and the surface figures keeps the name and the tag", async ({
    page,
  }, testInfo) => {
    const trip = await aPlannedTrip(page, testInfo, {
      tagged: true,
      places: LONG_PLACES,
    });

    await openRouteAt(page, trip, AT_PHONE, { wider: true });
    await expect(page.getByText(FIGURES_LINE).first()).toBeVisible();

    const tag = itineraryOf(page).locator(".tag").first();
    await expect(tag, "the stop asks to be checked on the ground").toHaveText(
      TAG,
    );
    expect(
      await tag.evaluate((el) => el.scrollWidth <= el.clientWidth),
      "the tag is drawn in full",
    ).toBe(true);
    namesUseTheirWholeLine(await rowsOf(itineraryOf(page)));
    await noSidewaysScroll(page, AT_PHONE.width);
  });

  test("the stints dialog draws the same rows as the itinerary", async ({
    page,
  }, testInfo) => {
    const trip = await aPlannedTrip(page, testInfo);

    await openRouteAt(page, trip, AT_PHONE, { wider: true });
    await page
      .getByRole("button", { name: /Split into stints|Edit stints/ })
      .first()
      .click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await page.addStyleTag({ content: WIDER_TEXT });

    const rows = await rowsOf(dialog);
    expect(
      rows.length,
      "the dialog holds the stops of the trip",
    ).toBeGreaterThan(0);
    namesAreWhole(rows);
    await noSidewaysScroll(page, AT_PHONE.width);
  });
});
