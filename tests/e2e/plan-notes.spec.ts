// What a Most corners route tells the rider about his extra-time limit, read in the browser. A ready run's messages
// are not shown on this page on purpose (D442), so a sentence that only travels among them never reaches him: the
// route card shows the notes of the corner figures under those figures.
//
// Runs on chromium against the packaged planner on PLANNER_URL, at laptop width. The planner is real here and so is
// its offline road map, which draws no road at all for a pair of places: it measures the straight line between them
// and draws nothing to compare, so every drive of this plan is left out of the comparison and the one note the rider
// must read is that some roads could not be compared (D44, D45, D49). The sentence about no curvier route fitting
// belongs to a plan whose drives were all compared, so it must not be on this page.
//
// The words this test holds to are the planner's own, read from the sentences of a run (the design names the facts
// in D45 and D68, this test fixes the spelling; a different spelling is a question for the design owner, never a
// silent change of the test).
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
const NOT_COMPARED =
  "Some roads could not be compared, so the plan may drive fewer corners than it could";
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
  test("tells the rider on screen that some roads could not be compared", async ({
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
      page.getByText(NOT_COMPARED, { exact: false }),
      `the route says "${NOT_COMPARED}" on screen: this road map draws no road to compare on any drive, and a rider ` +
        "who asked for corners must read why his plan may hold fewer of them, instead of reading nothing at all",
    ).toBeVisible();
    await expect(
      page.getByText(NO_CURVIER_ROUTE, { exact: false }),
      `the route does not say "${NO_CURVIER_ROUTE}": nothing here was compared, so telling him that no curvier ` +
        "route fits his extra time would be telling him the roads were weighed and found wanting",
    ).toBeHidden();
  });
});
