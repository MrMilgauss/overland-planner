// What gpx-import.spec.ts and input-hygiene.spec.ts share (slices 07 and 08, step 16-07): the synthetic files and a
// trip seeded through the planner's own API (`page.request`), as trip-grid.spec.ts. The files are the synthetic corpus
// of slices 07/08 (`steps/gpx_corpus.py`, D403), never the owner's files: "assietta.gpx" and "notes.gpx" as committed
// for the acceptance tests, the four generated ones written once from `gpx_corpus.py` under tests/fixtures/gpx (a .gpx
// under tests/e2e/ is git-ignored, D178).
import { readFileSync } from "node:fs";
import path from "node:path";
import {
  expect,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import { planTheRoute } from "./planning";

const ACCEPTANCE_GPX = "../acceptance/overland_route_planner_mvp/fixtures/gpx";
const CORPUS_GPX = "../fixtures/gpx";
const FROM_ACCEPTANCE = new Set(["assietta.gpx", "notes.gpx"]);

export const AT_LAPTOP = { width: 1440, height: 900 };
export const AT_PHONE = { width: 390, height: 844 };
export const ROW_HEIGHT_PX = 44;
export const TRIP = "Alpi Occidentali giugno 2027";

export type Seeded = { id: string; ids: Record<string, string> };

/** A file of the corpus, or of the acceptance fixtures when named so or prefixed "acceptance/" (the corpus
 * "via-del-sale.gpx" imports in two parts, the acceptance one as the one trail "Via del Sale"). */
export function gpxPath(testInfo: TestInfo, file: string): string {
  const acceptance = /^acceptance\/(.+)$/.exec(file);
  if (acceptance)
    return path.join(testInfo.project.testDir, ACCEPTANCE_GPX, acceptance[1]);
  const folder = FROM_ACCEPTANCE.has(file) ? ACCEPTANCE_GPX : CORPUS_GPX;
  return path.join(testInfo.project.testDir, folder, file);
}

/** The trip TRIP (a unique name per run) holding the trails of `files` and the places of `places`. */
export async function seedTrip(
  page: Page,
  testInfo: TestInfo,
  files: string[],
  places: [string, number, number][] = [],
): Promise<Seeded> {
  const name = `${TRIP} (${testInfo.project.name} ${Date.now()})`;
  const project = (await (
    await page.request.post("/api/projects", { data: { name } })
  ).json()) as { id: string };
  const ids: Record<string, string> = {};
  for (const file of files) {
    const answer = await page.request.post(
      `/api/projects/${project.id}/tracks`,
      {
        multipart: {
          files: {
            name: file,
            mimeType: "application/gpx+xml",
            buffer: readFileSync(gpxPath(testInfo, file)),
          },
        },
      },
    );
    expect(answer.status()).toBe(201);
    for (const item of (
      (await answer.json()) as { added: { id: string; name: string }[] }
    ).added)
      ids[item.name] = item.id;
  }
  for (const [place, lat, lon] of places) {
    const item = (await (
      await page.request.post(`/api/projects/${project.id}/pois`, {
        data: { name: place, lat, lon },
      })
    ).json()) as { id: string };
    ids[place] = item.id;
  }
  return { id: project.id, ids };
}

export async function openTrip(
  page: Page,
  trip: Seeded,
  viewport = AT_LAPTOP,
): Promise<void> {
  await page.setViewportSize(viewport);
  await page.goto(`/#/projects/${trip.id}`);
  await expect(
    page.getByRole("button", { name: "Add", exact: true }),
  ).toBeVisible();
  await expect(tripList(page).getByRole("listitem")).toHaveCount(
    Object.keys(trip.ids).length,
  );
}

export const tripList = (page: Page): Locator =>
  page.getByRole("list", { name: "Your trip" });

/** The row whose name is exactly `name`. */
export const rowOf = (page: Page, name: string): Locator =>
  tripList(page)
    .getByRole("listitem")
    .filter({ has: page.getByRole("button", { name, exact: true }) });

export async function rowHeights(page: Page): Promise<number[]> {
  const rows = await tripList(page).getByRole("listitem").all();
  const boxes = await Promise.all(rows.map((row) => row.boundingBox()));
  return boxes.map((box) => Math.round(box!.height));
}

/** The details dialog of `name`, opened from its row's name. */
export async function openDetails(page: Page, name: string): Promise<Locator> {
  await tripList(page).getByRole("button", { name, exact: true }).click();
  const details = page.getByRole("dialog", { name, exact: true });
  await expect(details).toBeVisible();
  return details;
}

/** "Reverse direction…" in the details of `name`: the reverse dialog. */
export async function openReverse(page: Page, name: string): Promise<Locator> {
  const details = await openDetails(page, name);
  await details.getByRole("button", { name: /^Reverse direction/ }).click();
  const reverse = page.getByRole("dialog", { name: `Reverse ${name}?` });
  await expect(reverse).toBeVisible();
  return reverse;
}

/** `name` as the trip's Start and End, through the planner's own API. */
export async function anchorAt(
  page: Page,
  trip: Seeded,
  name: string,
): Promise<void> {
  const answer = await page.request.put(`/api/projects/${trip.id}/anchors`, {
    data: { start_item_id: trip.ids[name], end_item_id: trip.ids[name] },
  });
  expect(answer.ok()).toBe(true);
}

/** One plan more, made by the planner (the offline road map) and waited for. */
export async function planOnce(page: Page, trip: Seeded): Promise<void> {
  const accepted = await page.request.post(
    `/api/projects/${trip.id}/plan-runs`,
  );
  expect(accepted.status()).toBe(202);
  const { job_id: jobId } = (await accepted.json()) as { job_id: string };
  await expect
    .poll(
      async () =>
        (
          (await (
            await page.request.get(`/api/plan-jobs/${jobId}`)
          ).json()) as {
            state: string;
          }
        ).state,
      { timeout: 120_000, message: "the planner's job ends" },
    )
    .toBe("done");
}

/** The trip with an up-to-date route opens on Your route. */
export async function openRoute(page: Page, trip: Seeded): Promise<void> {
  await page.setViewportSize(AT_LAPTOP);
  await page.goto(`/#/projects/${trip.id}`);
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible();
}

/** "Plan the route" (from an out-of-date Your route or Build the trip), and Your route again. */
export async function planFromPage(page: Page): Promise<void> {
  await planTheRoute(page);
  await expect(
    page.getByRole("heading", { name: "Your route", exact: true }),
  ).toBeVisible({
    timeout: 120_000,
  });
}
