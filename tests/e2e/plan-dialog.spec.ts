// The Plan dialog as the rider reads it and leaves it: it asks its question in words above the goals, it asks the one
// question about unpaved roads for every goal and opens at the answer the trip itself keeps, it tells him an End is
// missing before he presses anything, and the Escape key still closes it after a tap beside it.
//
// Runs on chromium against the packaged planner on PLANNER_URL, at laptop width, and skips itself on the phone
// width: these are words on the dialog and the key that closes it, read once at the width the owner checks.
//
// The planner is real here and so is its offline road map; nothing is replaced. Each test seeds its own trip through
// the planner's own API (`seedTrip`, as closest-town.spec.ts does), with one place as the Start and no End, which is
// the trip the rider is looking at when the dialog has something to tell him.
//
// The words this file holds to (the design names the facts, this test fixes the spelling; a different spelling is a
// question for the design owner, never a silent change of the test):
//  - the question above the goals, which is also the name of the group of goals, so the sentence is on screen and
//    not only in the accessible name;
//  - the reason on the blocked Plan button, in the same words the trip page already uses for a missing Start, and
//    carried as the button's own description, as the trip page carries its own.
import {
  expect,
  test,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import { AT_LAPTOP, openTrip, seedTrip, type Seeded } from "./slices0708";

const CASA = "Casa Marco, Torino"; // a synthetic place, as the other browser tests seed it
const PLACES: [string, number, number][] = [[CASA, 45.0703, 7.6869]];
const QUESTION = "What should the planner plan for?";
const UNPAVED_QUESTION = "Unpaved roads"; // asked of every goal since 2026-12-30 (D585, approved screens)
const GOALS = ["Shortest distance", "Shortest time", "Most corners"] as const;
const ALLOWED_SAYS = "Gravel and dirt roads may be used.";
const AVOIDED_SAYS =
  "The plan fails if a drive needs more than 200 m of unpaved road. Your imported trails are always driven.";
const GONE = ["Paved only", "Unpaved allowed"]; // the question Most corners alone used to ask
const NEEDS_AN_END = "Set an End: press E on a place.";
const BESIDE_THE_DIALOG_PX = 12; // how far beside the dialog the tap lands, when there is room for it

function laptopOnly(testInfo: TestInfo): void {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
}

/** A trip of one place, that place its Start, with no End at all: what the rider has before he sets the End. */
async function aTripWithNoEnd(page: Page, testInfo: TestInfo): Promise<Seeded> {
  const trip = await seedTrip(page, testInfo, [], PLACES);
  const answer = await page.request.put(`/api/projects/${trip.id}/anchors`, {
    data: { start_item_id: trip.ids[CASA], end_item_id: null },
  });
  expect(answer.ok(), "the Start alone is kept with the trip").toBe(true);
  await openTrip(page, trip, AT_LAPTOP);
  return trip;
}

/** "Plan the route" pressed: the dialog that asks what to plan for. */
async function theOpenDialog(page: Page): Promise<Locator> {
  await page.getByRole("button", { name: "Plan the route" }).click();
  const dialog = page.getByRole("dialog", { name: "Plan the route" });
  await expect(dialog).toBeVisible();
  return dialog;
}

/** A point of the screen beside the dialog, above it or to its left, wherever the dialog leaves room. */
async function besideTheDialog(
  dialog: Locator,
): Promise<{ x: number; y: number }> {
  const box = await dialog.boundingBox();
  expect(box, "the dialog is on screen").not.toBeNull();
  const room = { x: box!.x, y: box!.y };
  expect(
    Math.max(room.x, room.y),
    "the dialog leaves somewhere beside it to tap: a tap on the dialog itself proves nothing",
  ).toBeGreaterThan(2 * BESIDE_THE_DIALOG_PX);
  return room.y > room.x
    ? { x: box!.x + box!.width / 2, y: BESIDE_THE_DIALOG_PX }
    : { x: BESIDE_THE_DIALOG_PX, y: box!.y + box!.height / 2 };
}

/** What the trip holds and what has been planned for it: nothing the rider did here may change either. */
async function tripAndPlans(
  page: Page,
  trip: Seeded,
): Promise<[string, number]> {
  const kept = (await (
    await page.request.get(`/api/projects/${trip.id}`)
  ).json()) as {
    objective: string;
  };
  const runs = (await (
    await page.request.get(`/api/projects/${trip.id}/plan-runs`)
  ).json()) as unknown[];
  return [kept.objective, runs.length];
}

test.describe("The Plan dialog", () => {
  test("asks in words what the planner should plan for", async ({
    page,
  }, testInfo) => {
    laptopOnly(testInfo);
    await aTripWithNoEnd(page, testInfo);

    const dialog = await theOpenDialog(page);

    const question = dialog.getByText(QUESTION, { exact: true });
    await expect(
      question,
      `the dialog asks "${QUESTION}" on screen, in words`,
    ).toBeVisible();
    const goals = dialog.getByRole("radiogroup", { name: QUESTION });
    await expect(
      goals,
      "the goals are introduced by that same sentence, not by a bare label",
    ).toBeVisible();
    const [asked, offered] = await Promise.all([
      question.boundingBox(),
      goals.boundingBox(),
    ]);
    expect(
      asked!.y + asked!.height,
      "the question stands above the goals it asks about",
    ).toBeLessThanOrEqual(offered!.y + 1);
  });

  test("tells the rider an End is missing instead of letting him start a plan", async ({
    page,
  }, testInfo) => {
    laptopOnly(testInfo);
    const trip = await aTripWithNoEnd(page, testInfo);
    const before = await tripAndPlans(page, trip);

    const dialog = await theOpenDialog(page);

    const start = dialog.getByRole("button", { name: "Start planning" });
    await expect(
      start,
      "with no End the plan cannot be started",
    ).toBeDisabled();
    await expect(
      dialog.getByText(NEEDS_AN_END, { exact: true }),
      `the dialog says "${NEEDS_AN_END}" on screen`,
    ).toBeVisible();
    await expect(
      start,
      "the blocked button carries that reason, so it never reads only Start planning",
    ).toHaveAccessibleDescription(NEEDS_AN_END);
    expect(
      await tripAndPlans(page, trip),
      "nothing was planned and nothing was kept",
    ).toEqual(before);
  });

  test("asks the one question about unpaved roads for every goal, at the trip's own answer", async ({
    page,
  }, testInfo) => {
    laptopOnly(testInfo);
    const trip = await aTripWithNoEnd(page, testInfo);
    const stored = await page.request.patch(`/api/projects/${trip.id}`, {
      data: { unpaved_roads: "avoided" },
    });
    expect(stored.ok(), "the trip keeps Avoided as its answer").toBe(true);
    await page.reload();

    const dialog = await theOpenDialog(page);

    const allowed = dialog.getByRole("radio", { name: "Allowed" });
    const avoided = dialog.getByRole("radio", { name: "Avoided" });
    await expect(
      avoided,
      "the dialog opens at the answer the trip kept, never at Allowed again",
    ).toBeChecked();
    for (const goal of GOALS) {
      await dialog.getByRole("radio", { name: goal }).check();
      await expect(
        dialog.getByText(UNPAVED_QUESTION, { exact: true }),
        `${goal} is asked about unpaved roads too`,
      ).toBeVisible();
      await expect(allowed, `${goal} may allow unpaved roads`).toBeEnabled();
      await expect(
        avoided,
        `${goal} may avoid unpaved roads on this map`,
      ).toBeEnabled();
      await expect(
        avoided,
        `the answer stands while the goal changes to ${goal}`,
      ).toBeChecked();
      for (const words of [ALLOWED_SAYS, AVOIDED_SAYS]) {
        await expect(
          dialog.getByText(words, { exact: true }),
          `${goal} reads what the answer does: "${words}"`,
        ).toBeVisible();
      }
      for (const old of GONE) {
        await expect(
          dialog.getByRole("radio", { name: old }),
          `${goal} no longer offers "${old}"`,
        ).toHaveCount(0);
      }
    }
  });

  test("closes on Escape after a tap beside it", async ({ page }, testInfo) => {
    laptopOnly(testInfo);
    const trip = await aTripWithNoEnd(page, testInfo);
    const before = await tripAndPlans(page, trip);
    const dialog = await theOpenDialog(page);
    const beside = await besideTheDialog(dialog);

    await page.mouse.click(beside.x, beside.y);
    await expect(
      dialog,
      "a tap beside the dialog leaves it open",
    ).toBeVisible();
    await page.keyboard.press("Escape");

    await expect(
      dialog,
      "Escape closes the dialog, wherever the last tap landed",
    ).toBeHidden();
    expect(
      await tripAndPlans(page, trip),
      "leaving the dialog plans nothing and keeps nothing",
    ).toEqual(before);
    await expect(
      page.getByRole("button", { name: "Plan the route" }),
      "the trip is ready to be planned as before",
    ).toBeEnabled();
  });
});
