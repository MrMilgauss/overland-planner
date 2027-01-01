// The stop line of a plan that read its roads, laid out in a real browser at the two widths the owner checks
// (1440 px and 390 px). A plan carries the unpaved km and the km nobody could check of each stop since 2026-12-30,
// and those figures sit beside the stop's name: with no layout engine the unit tests could not see that the name
// collapsed to a few pixels, that the row ran past the panel and that the phone page scrolled sideways (measured by
// the host on 2027-01-01, with the examination of the feature "avoid unpaved roads").
//
// The offline road map of the browser tests reads no surface, so no plan made here carries the figures. The page
// therefore reads the planner's own answer for the run, with the surface fields filled in as the real planner fills
// them (src/overland_planner/adapters/http/schemas/plan_stop_resource.py): the run, its stops, the card and the row
// are the product's own, only the numbers are the test's. Nothing else is replaced.
//
// Your route, an earlier plan, the stints dialog and Previous route all draw the same component (StopRow.svelte), so
// one width check of Your route holds for the four of them; the words of the row are checked in StopRow.test.ts.
//
// Runs on chromium only: these are pixels of one layout, read once per width, and the phone project would measure
// the same rules a second time on a narrower device.
import { expect, test, type Page, type TestInfo } from "@playwright/test";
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
const FIGURES_LINE = /km unpaved/;

/** The run as the planner answers it when the map does say which surfaces are unknown: every stop with a drive
 * carries both figures, and the totals carry the km of the whole route. */
function withFigures(run: Record<string, unknown>): Record<string, unknown> {
  const stops = (run.stops as Record<string, unknown>[]).map((stop, row) =>
    stop.leg_km
      ? {
          ...stop,
          leg_surface: "unpaved",
          leg_unpaved_m: 140 + row * 1260,
          leg_unknown_m: 2100 + row * 430,
        }
      : stop,
  );
  const totals = run.totals as Record<string, unknown> | null;
  return {
    ...run,
    stops,
    totals: totals && { ...totals, unpaved_km: 3.92, unknown_km: 11.6 },
  };
}

/** The page reads the planner, and the planner's answer for a run carries the figures of its roads. */
async function planAnswersWithFigures(page: Page): Promise<void> {
  await page.route(/\/api\/plan-runs\/[0-9a-f]+$/, async (route) => {
    const answer = await route.fetch();
    const run = (await answer.json()) as Record<string, unknown>;
    await route.fulfill({ response: answer, json: withFigures(run) });
  });
}

/** A planned trip of three places, opened on Your route with the figures on every stop. */
async function aRouteWithFigures(
  page: Page,
  testInfo: TestInfo,
): Promise<Seeded> {
  const trip = await seedTrip(page, testInfo, [], PLACES);
  const anchors = await page.request.put(`/api/projects/${trip.id}/anchors`, {
    data: {
      start_item_id: trip.ids["Casale Monferrato"],
      end_item_id: trip.ids["Ovada"],
    },
  });
  expect(anchors.ok(), "the trip keeps its Start and its End").toBe(true);
  await planOnce(page, trip);
  await planAnswersWithFigures(page);
  return trip;
}

/** What the screen shows of each stop row: the name's own width against the width it needs, and where the row ends. */
async function rowsOf(page: Page): Promise<
  {
    name: string;
    shown: number;
    needed: number;
    right: number;
    panelRight: number;
  }[]
> {
  const itinerary = page.getByRole("list", { name: "Itinerary" });
  await expect(itinerary).toBeVisible();
  return itinerary.evaluate((list) =>
    [...list.querySelectorAll("li")].flatMap((row) => {
      const name = [...row.querySelectorAll<HTMLElement>("[title]")].find(
        (part) => part.title === part.textContent?.trim(),
      );
      const line = row.querySelector<HTMLElement>("span");
      if (!name || !line) return [];
      return [
        {
          name: name.textContent?.trim() ?? "",
          shown: Math.round(name.getBoundingClientRect().width),
          needed: name.scrollWidth,
          right: Math.round(row.getBoundingClientRect().right),
          panelRight: Math.round(list.getBoundingClientRect().right),
        },
      ];
    }),
  );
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
      const trip = await aRouteWithFigures(page, testInfo);

      await page.setViewportSize(viewport);
      await page.goto(`/#/projects/${trip.id}`);
      await expect(
        page.getByRole("heading", { name: "Your route", exact: true }),
      ).toBeVisible({ timeout: 120_000 });
      await expect(
        page.getByText(FIGURES_LINE).first(),
        "the plan on show is one that read its roads",
      ).toBeVisible();

      const rows = await rowsOf(page);
      expect(rows.length, "every stop of the trip has a row").toBe(
        PLACES.length,
      );
      for (const row of rows) {
        expect(
          row.shown,
          `the name "${row.name}" keeps the width it needs (${row.needed} px)`,
        ).toBeGreaterThanOrEqual(row.needed);
        expect(
          row.right,
          `the row of "${row.name}" ends inside the itinerary`,
        ).toBeLessThanOrEqual(row.panelRight + 1);
      }

      const pageWidth = await page.evaluate(() =>
        Math.max(
          document.documentElement.scrollWidth,
          document.body.scrollWidth,
        ),
      );
      expect(
        pageWidth,
        "the page does not scroll sideways",
      ).toBeLessThanOrEqual(viewport.width);
    });
  }
});
