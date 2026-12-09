// Evidence for the orchestrator's Pi gate (slice 11, US-18a, US-34): full-page screenshots of the "Export GPX" list of a
// route cut into two stints, of a red line under a refused stint file, and of the delete dialog of that trip, at 1440,
// 768 and 390 px (chromium; 390 px also on webkit-iphone14), light and dark, saved under .data/e2e/slice-11/
// (gitignored). Unlike the CI tests the real base map loads. Never compared, never run by CI: it skips itself unless
// SLICE_11_SCREENSHOTS is set.
// The red line: a healthy planner gives the file, so the answer for the file of stint 2 alone is rewritten inside
// Playwright to the "road map changed" refusal (waiver W4, as device-gpx.spec.ts), then the rewrite is removed.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It makes one project of its own ("__demo screenshots slice 11 ..."), plans it for real once and cuts it into two
// stints, and deletes that project in `finally` through the app's delete (./demoProjects.ts, D531, D541). It changes
// nothing outside that project. The places are synthetic places of the persona trip (D380), never the owner's data.
// The delete dialog is shot and then cancelled; the project is deleted by the helper, never through the dialog.
import { mkdirSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page, type TestInfo } from "@playwright/test";
import { createDemoProject, deleteDemoProject } from "./demoProjects";

const username = process.env.PLANNER_BASIC_AUTH_USER;
const password = process.env.PLANNER_BASIC_AUTH_PASSWORD;
if (username && password) test.use({ httpCredentials: { username, password } });

const HOME = "Casa Marco, Torino";
const PLACES: [string, number, number][] = [
  [HOME, 45.0703, 7.6869],
  ["Briancon", 44.8986, 6.6419],
  ["Lago del Moncenisio", 45.2333, 6.9333],
  ["Forte di Fenestrelle", 45.0353, 7.0506],
];

const MAP_CHANGED =
  "The road map changed since this plan. Plan the route again to export it.";

const WIDTHS: Record<string, number[]> = {
  chromium: [1440, 768, 390],
  "webkit-iphone14": [390],
};

type Run = { id: string; number: number; status: string };

const saved: string[] = [];

test("Screenshots of the export list of a route in two stints and of the delete dialog", async ({
  page,
}, testInfo) => {
  test.skip(!process.env.SLICE_11_SCREENSHOTS, "Pi gate evidence only");
  const widths = WIDTHS[testInfo.project.name];
  test.skip(!widths, "chromium and webkit-iphone14 only");
  test.setTimeout(900_000);

  const { id: projectId, name } = await createDemoProject(
    page.request,
    `screenshots slice 11 (${testInfo.project.name} ${Date.now()})`,
  );
  try {
    const ids: Record<string, string> = {};
    for (const [place, lat, lon] of PLACES) {
      const answer = await page.request.post(
        `/api/projects/${projectId}/pois`,
        { data: { name: place, lat, lon } },
      );
      expect(answer.ok(), await answer.text()).toBe(true);
      ids[place] = ((await answer.json()) as { id: string }).id;
    }
    await page.request.put(`/api/projects/${projectId}/anchors`, {
      data: { start_item_id: ids[HOME], end_item_id: ids[HOME] },
    });
    const run = await planOnce(page, projectId);
    expect(run.status).toBe("ready");
    const cut = await page.request.put(`/api/plan-runs/${run.id}/stints`, {
      data: {
        expected_version: 0,
        items: [
          { starts_at: 0, name: null },
          { starts_at: 3, name: null },
        ],
      },
    });
    expect(cut.status(), await cut.text()).toBe(200);

    for (const width of widths) {
      await page.setViewportSize({ width, height: 900 });

      // The export list
      await page.goto("about:blank");
      await page.goto(`/?e2e=1#/projects/${projectId}`);
      await expect(
        page.getByRole("heading", { name: "Your route", exact: true }),
      ).toBeVisible({ timeout: 60_000 });
      await page
        .getByRole("button", { name: "Export GPX", exact: true })
        .click();
      await expect(
        page.getByRole("dialog", { name: "Export GPX" }),
      ).toBeVisible();
      await shootBoth(page, testInfo, "export-list", width);

      // A red line under the row of the refused stint file (W4)
      const stint2 = new RegExp(
        `/api/plan-runs/${run.id}/stints/2/export[.]gpx$`,
      );
      await page.route(stint2, (route) =>
        route.request().method() === "GET"
          ? route.fulfill({
              status: 409,
              json: { code: "road_map_changed", message: MAP_CHANGED },
            })
          : route.continue(),
      );
      const row = page
        .getByRole("dialog", { name: "Export GPX" })
        .getByRole("listitem")
        .filter({ hasText: "Stint 2" });
      await row.getByRole("button", { name: "Download" }).click();
      await expect(row.getByRole("alert")).toHaveText(MAP_CHANGED);
      await shootBoth(page, testInfo, "red-line", width);
      await page.unroute(stint2);
      await page.keyboard.press("Escape");

      // The delete dialog, cancelled
      await page.goto("/?e2e=1#/");
      await page.getByRole("button", { name: `Delete ${name}` }).click();
      const dialog = page.getByRole("dialog", { name: `Delete "${name}"?` });
      await expect(dialog).toBeVisible();
      await shootBoth(page, testInfo, "delete-dialog", width);
      await dialog.getByRole("button", { name: "Cancel" }).click();
    }
  } finally {
    await deleteDemoProject(page.request, projectId);
  }

  console.log(`saved screenshots:\n${saved.join("\n")}`);
});

async function planOnce(page: Page, projectId: string): Promise<Run> {
  const accepted = await page.request.post(
    `/api/projects/${projectId}/plan-runs`,
  );
  expect(accepted.status(), await accepted.text()).toBe(202);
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
      { timeout: 600_000, message: "the planner's job ends" },
    )
    .toBe("done");
  const runs = (await (
    await page.request.get(`/api/projects/${projectId}/plan-runs`)
  ).json()) as Run[];
  return runs.reduce((a, b) => (b.number > a.number ? b : a));
}

async function shootBoth(
  page: Page,
  testInfo: TestInfo,
  phase: string,
  width: number,
): Promise<void> {
  const folder = path.resolve(
    testInfo.project.testDir,
    "../../.data/e2e/slice-11",
  );
  mkdirSync(folder, { recursive: true });
  for (const scheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    await page.waitForLoadState("networkidle");
    const file = path.join(
      folder,
      `${phase}-${width}px-${scheme}-${testInfo.project.name}.png`,
    );
    await page.screenshot({ path: file, fullPage: true });
    saved.push(file);
  }
}
