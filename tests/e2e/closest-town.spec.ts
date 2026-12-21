// The town Marco picks for the night, read on the screens he uses: the scenario "Marco ends his first stint in the
// town he picked for the night" of tests/acceptance/overland_route_planner_mvp/slice-closest-town-pick.feature, as
// the owner walks it. The Gherkin lines are kept in the body as its steps.
//
// Runs in the same job as stints.spec.ts, on chromium against the packaged planner on PLANNER_URL, and skips itself
// on the phone width: the journey is read at laptop width, the phone reading the stint file instead.
//
// The planner is real here and so is its road map (straight line x 1.3), which answers both roads the pick needs.
// Only the public towns service is replaced: the browser's own GET of the towns offered at the cut is answered with
// one town near the lake, as the recorded answers of tests/contract/nearby_towns hold them, because no test of this
// repository reaches the public service. Everything after that - the pick, the stints, the place of the trip, the
// itinerary and the mark - is the planner's own answer.
import { expect, test, type Locator, type Page, type TestInfo } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import { AT_LAPTOP, anchorAt, planOnce, seedTrip, type Seeded } from "./slices0708";

const CASA = "Casa Marco, Torino";
// Synthetic places (no owner data), as stints.spec.ts seeds them, and a town the planner offers near the lake.
const PLACES: [string, number, number][] = [
  [CASA, 45.0703, 7.6869],
  ["Briancon", 44.8986, 6.6435],
  ["Lago del Moncenisio", 45.2333, 6.9333],
  ["Via del Sale", 44.4, 7.55],
];
const TOWN = { name: "Susa", lat: 45.1372, lon: 7.0472, distance_km: 12 };
const PLANNER_ADDED = "added by the planner";

const itinerary = (page: Page): Locator => page.getByRole("list", { name: "Itinerary" });
const steps = (page: Page): Locator => itinerary(page).getByRole("button");

function laptopOnly(testInfo: TestInfo): void {
  test.setTimeout(180_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
}

/** The town the planner offers at every cut, in place of the public towns service. */
async function offerTheTown(page: Page): Promise<void> {
  await page.route(/\/api\/plan-runs\/[^/]+\/cuts\/\d+\/towns$/, (route) =>
    route.request().method() === "GET" ? route.fulfill({ json: [TOWN] }) : route.continue(),
  );
}

/** The trip planned once on the offline road map, Start and End at CASA. */
async function plannedTrip(page: Page, testInfo: TestInfo): Promise<Seeded> {
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(page, testInfo, [], PLACES);
  await anchorAt(page, trip, CASA);
  await planOnce(page, trip);
  return trip;
}

/** Presses "+ Start new stint here" right above the card of the stop at `row`. */
async function cutAbove(page: Page, dialog: Locator, row: number): Promise<void> {
  const card = dialog.locator(".stop-row").nth(row);
  const cuts = await dialog.getByRole("button", { name: "+ Start new stint here" }).all();
  const top = (await card.boundingBox())!.y;
  let chosen: Locator | undefined;
  for (const cut of cuts) {
    if ((await cut.boundingBox())!.y < top) chosen = cut;
  }
  await chosen!.click();
}

test("Marco ends his first stint in the town he picked for the night", async ({ page }, testInfo) => {
  laptopOnly(testInfo);
  // Given the route of the trip is planned and the planner offers a town near "Lago del Moncenisio"
  const trip = await plannedTrip(page, testInfo);
  await offerTheTown(page);
  await page.setViewportSize(AT_LAPTOP);
  await page.goto(`/#/projects/${trip.id}`);
  await expect(steps(page)).toHaveCount(PLACES.length + 1);

  // When Marco cuts his route after the lake, asks for the closest town and picks it
  await page.getByRole("button", { name: "Split into stints" }).click();
  const dialog = page.getByRole("dialog", { name: "Split into stints" });
  await cutAbove(page, dialog, 3);
  await dialog.getByRole("button", { name: "Add the closest town to stint 1" }).click();
  await expect(dialog.getByRole("list", { name: "Towns near the end of stint 1" })).toBeVisible();
  await dialog.getByRole("button", { name: `Add ${TOWN.name} to stint 1` }).click();

  // Then the town is the last stop of that stint, marked as added by the planner, and the stint total holds the
  //   road to it
  const rows = dialog.locator(".stop-row");
  await expect(rows).toHaveCount(PLACES.length + 2);
  await expect(rows.nth(3)).toContainText(TOWN.name);
  await expect(rows.nth(3)).toContainText(PLANNER_ADDED);

  // And once he presses "Save stints" the town is in his itinerary, marked, and in the places of his trip
  await dialog.getByRole("button", { name: "Save stints" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(steps(page)).toHaveCount(PLACES.length + 2);
  await expect(steps(page).nth(3)).toContainText(TOWN.name);
  await expect(steps(page).nth(3)).toContainText(PLANNER_ADDED);

  // And the list of his trip, which he opens again from the route, shows the town among his places with its mark
  await page.getByRole("button", { name: "Build the trip" }).click();
  const tripList = page.getByRole("list", { name: "Your trip" });
  await expect(tripList.getByText(TOWN.name)).toBeVisible();
  await expect(tripList.locator("li", { hasText: TOWN.name })).toContainText(PLANNER_ADDED);

  const places = await (await page.request.get(`/api/projects/${trip.id}/items`)).json();
  const town = (places as { name: string; added_by_planner?: boolean }[]).find(
    (place) => place.name === TOWN.name,
  );
  expect(town, "the town the planner added is a place of the trip").toBeTruthy();
  expect(town!.added_by_planner, "and it carries the mark that tells it from Marco's own places").toBe(true);
});
