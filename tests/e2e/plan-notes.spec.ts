// What a Most corners route tells the rider about his extra-time limit, read in the browser. A ready run's messages
// are not shown on this page on purpose (D442), so a sentence that only travels among them never reaches him: the
// route card shows the notes of the corner figures under those figures.
//
// Runs on chromium against the packaged planner on PLANNER_URL, at laptop width. The planner is real here and so is
// its offline road map: it draws no curvier road for these places, so the plan is the fastest route and the rider
// must read that no curvier route fits.
//
// The words this test holds to (the design names the fact, this test fixes the spelling; a different spelling is a
// question for the design owner, never a silent change of the test).
import { expect, test, type Page, type TestInfo } from "@playwright/test";
import { planTheRoute } from "./planning";
import { AT_LAPTOP, openTrip, seedTrip, type Seeded } from "./slices0708";

const CASA = "Casa Marco, Torino";
const BARDONECCHIA = "Bardonecchia";
const CUNEO = "Cuneo";
const PLACES: [string, number, number][] = [
  [CASA, 45.0703, 7.6869],
  [BARDONECCHIA, 45.078, 6.704],
  [CUNEO, 44.3845, 7.5427],
];
const NO_CURVIER_ROUTE =
  "No curvier route fits the extra driving time you allowed";

/** A trip of three places, the first its Start and the last its End: a trip that can be planned. */
async function aTripToPlan(page: Page, testInfo: TestInfo): Promise<Seeded> {
  const trip = await seedTrip(page, testInfo, [], PLACES);
  const answer = await page.request.put(`/api/projects/${trip.id}/anchors`, {
    data: { start_item_id: trip.ids[CASA], end_item_id: trip.ids[CUNEO] },
  });
  expect(answer.ok(), "the Start and the End are kept with the trip").toBe(
    true,
  );
  await openTrip(page, trip, AT_LAPTOP);
  return trip;
}

test.describe("A Most corners route", () => {
  test("tells the rider on screen that no curvier route fits his extra driving time", async ({
    page,
  }, testInfo) => {
    test.setTimeout(180_000);
    test.skip(testInfo.project.name !== "chromium", "a desktop browser");
    await aTripToPlan(page, testInfo);

    await planTheRoute(page, { goal: "Most corners", timeoutMs: 15_000 });

    await expect(
      page.getByRole("heading", { name: "Your route", exact: true }),
      "the plan is ready",
    ).toBeVisible({ timeout: 120_000 });
    await expect(
      page.getByText(NO_CURVIER_ROUTE, { exact: false }),
      `the route says "${NO_CURVIER_ROUTE}" on screen: the road map here draws no curvier road, and a rider who ` +
        "asked for corners and got the fastest route must read why, instead of reading nothing at all",
    ).toBeVisible();
  });
});
