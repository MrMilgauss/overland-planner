// Evidence for the orchestrator's Pi gate (slices 07 and 08): full-page screenshots of the Add dialog's result step
// (a trail with a warning and a refused file), a trail's details (FROM/TO, climb, its warnings and its history), the
// reverse dialog (heights, and for a loop), the merge dialog, the trip settings, a row's warning icon and Your route
// (its Check dialog, a visit and an own duration), at 1440, 768 and 390 px (chromium; 390 px also on
// webkit-iphone14), light and dark, saved under .data/e2e/slice-07-08/ (gitignored). Unlike the CI tests the real base
// map loads. Never compared, never run by CI: it skips itself unless SLICE_07_08_SCREENSHOTS is set.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It makes one project of its own ("__demo screenshots slices 07 08 ...") and plans it for real; the project is deleted afterwards (test.afterAll,
// ./demoProjects.ts). It changes nothing outside that project. The files are the synthetic corpus
// of slices 07/08 (tests/fixtures/gpx, D403) and a refused "notes.gpx" made in memory, never the owner's files.
//
// The screenshots follow the real planner's answer (D341): the synthetic trails may be away from real roads, so when
// a plan fails `unreachable` its failed items are excluded and the trip is planned again (at most 3 more times) until
// a run is ready. The loop is reversed once before planning, so its history has an entry and the route is up to date.
import { mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import {
  expect,
  test,
  type Locator,
  type Page,
  type TestInfo,
} from "@playwright/test";
import { createDemoProject, deleteDemoProject } from "./demoProjects";

const username = process.env.PLANNER_BASIC_AUTH_USER;
const password = process.env.PLANNER_BASIC_AUTH_PASSWORD;
if (username && password) test.use({ httpCredentials: { username, password } });

// The project this spec makes, deleted afterwards through the app (./demoProjects.ts, D541).
const made: string[] = [];
test.afterAll(async ({ request }) => {
  for (const id of made.splice(0)) await deleteDemoProject(request, id);
});

const HOME = "Casa Marco, Torino";
const VISITED = "Briancon";
const DESCENT = "Colle del Jafferau descent";
const LOOP = "Jafferau loop";
const LOMBARDA = "Colle della Lombarda";
const SALE_1 = "Via del Sale · part 1";
const SALE_2 = "Via del Sale · part 2";
const CORPUS_GPX = "../fixtures/gpx";
const FILES = [
  "lombarda-glitch.gpx",
  "jafferau-descent.gpx",
  "jafferau-loop.gpx",
  "via-del-sale.gpx",
];
const PLACES: [string, number, number][] = [
  [HOME, 45.0703, 7.6869],
  [VISITED, 44.899, 6.643],
];

const WIDTHS: Record<string, number[]> = {
  chromium: [1440, 768, 390],
  "webkit-iphone14": [390],
};

type Trip = { id: string; ids: Record<string, string> };
type Run = {
  id: string;
  number: number;
  status: string;
  failure_reason?: string | null;
  messages?: string[];
  report?: {
    considered?: { item_id: string; name: string; status: string }[];
  } | null;
};
type DrawnMap = {
  loaded(): boolean;
  isMoving(): boolean;
  once(e: string, f: () => void): void;
};

const saved: string[] = [];

test("Screenshots of real GPX import and input data hygiene", async ({
  page,
}, testInfo) => {
  test.skip(!process.env.SLICE_07_08_SCREENSHOTS, "Pi gate evidence only");
  const widths = WIDTHS[testInfo.project.name];
  test.skip(!widths, "chromium and webkit-iphone14 only");
  test.setTimeout(1_200_000);

  const trip = await seed(page, testInfo);
  const address = `/?e2e=1#/projects/${trip.id}`;
  await page.setViewportSize({ width: widths[0], height: 900 });
  await openPage(page, address);

  // The Add dialog's result step: four synthetic files and a refused one, shot at every width while it is open
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await page.getByRole("button", { name: /^Add a GPX file/ }).click();
  const added = page.getByRole("dialog");
  await added.getByLabel("GPX files").setInputFiles([
    ...FILES.map((file) => ({
      name: file,
      mimeType: "application/gpx+xml",
      buffer: readFileSync(
        path.join(testInfo.project.testDir, CORPUS_GPX, file),
      ),
    })),
    {
      name: "notes.gpx",
      mimeType: "application/gpx+xml",
      buffer: Buffer.from("shopping list, not a GPX file\n"),
    },
  ]);
  await added
    .getByRole("button", { name: `Add ${FILES.length + 1} files` })
    .click();
  await expect(added).toHaveAccessibleName(/^Added \d+ trails? from 5 files$/, {
    timeout: 60_000,
  });
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await shootBoth(page, testInfo, "add-result", width);
  }
  await added.getByRole("button", { name: "Done" }).click();
  await expect(added).toBeHidden();
  await page.setViewportSize({ width: widths[0], height: 900 });

  // A visit, an own duration and the loop reversed once (its history), through the screens
  let details = await openDetails(page, VISITED);
  await details.getByLabel("Visit time").fill("2:00");
  await details.getByRole("button", { name: "Save" }).click();
  await expect(details).toBeHidden();
  details = await openDetails(page, DESCENT);
  await details.getByLabel("My duration").fill("1:30");
  await details.getByRole("button", { name: "Save" }).click();
  await expect(details).toBeHidden();
  const loopReverse = await openReverse(page, LOOP);
  await loopReverse
    .getByRole("button", { name: "Reverse", exact: true })
    .click();
  await expect(loopReverse).toBeHidden();
  await closeDetails(page, LOOP);

  // The real plan (D341)
  let run = await planOnce(page, trip.id);
  for (let again = 1; run.status !== "ready"; again++) {
    expectUnreachable(run);
    expect(
      again,
      `still unreachable after 3 more plans: ${about(run)}`,
    ).toBeLessThanOrEqual(3);
    await exclude(page, trip.id, failedIds(run));
    run = await planOnce(page, trip.id);
  }

  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });

    // Your route: the itinerary with the visit and the own duration, the Check dialog open when the run has something to check (D441)
    await openPage(page, address);
    await expect(page.getByRole("button", { name: "Export GPX" })).toBeVisible({
      timeout: 60_000,
    });
    const check = page.getByRole("button", {
      name: /^Check before you go, \d+$/,
    });
    if ((await check.count()) > 0) await check.click();
    else
      console.log(
        `plan run #${run.number} has nothing to check: ${about(run)}`,
      );
    await shootBoth(page, testInfo, "your-route", width, true);
    if ((await check.count()) > 0)
      await page.getByRole("button", { name: "Close" }).click();

    // The trip list: a row's warning icon, pointed at
    await page.getByRole("button", { name: "Build the trip" }).click();
    const icon = rowOf(page, LOMBARDA).getByRole("img", {
      name: /^Check this: /,
    });
    await icon.hover();
    await shootBoth(page, testInfo, "row-warning", width, true);

    // A trail's details: FROM/TO and climb, its warnings, the loop's history
    await expect(await openDetails(page, DESCENT)).toContainText(
      /FROM the .* TO the /,
    );
    await shootBoth(page, testInfo, "track-details", width);
    await closeDetails(page, DESCENT);
    details = await openDetails(page, LOMBARDA);
    await details.getByRole("tab", { name: "Warnings" }).click();
    await shootBoth(page, testInfo, "track-details-warnings", width);
    await closeDetails(page, LOMBARDA);
    details = await openDetails(page, LOOP);
    await details.getByRole("tab", { name: "History" }).click();
    await expect(details.getByRole("tabpanel")).toContainText("Reversed on");
    await shootBoth(page, testInfo, "track-details-history", width);
    await closeDetails(page, LOOP);

    // The reverse dialog, with heights and for a loop; always cancelled here
    for (const [name, phase] of [
      [DESCENT, "reverse-dialog"],
      [LOOP, "reverse-dialog-loop"],
    ]) {
      const reverse = await openReverse(page, name);
      await shootBoth(page, testInfo, phase, width);
      await reverse.getByRole("button", { name: "Cancel" }).click();
      await expect(reverse).toBeHidden();
      await closeDetails(page, name);
    }

    // The merge dialog of the two parts of one file, cancelled
    await page.getByRole("button", { name: "Select", exact: true }).click();
    for (const part of [SALE_2, SALE_1])
      await page.getByRole("checkbox", { name: `Select ${part}` }).check();
    await page
      .getByRole("group", { name: "Trip list tools" })
      .getByRole("button", { name: "Merge" })
      .click();
    const merge = page.getByRole("dialog", {
      name: "Merge 2 parts into one trail",
    });
    await expect(merge).toBeVisible();
    await shootBoth(page, testInfo, "merge-dialog", width);
    await merge.getByRole("button", { name: "Cancel" }).click();
    await expect(merge).toBeHidden();
    await page.getByRole("button", { name: "Done", exact: true }).click();

    // The trip settings, cancelled
    await page.getByRole("button", { name: "Trip settings" }).click();
    const settings = page.getByRole("dialog", { name: "Trip settings" });
    await expect(settings).toBeVisible();
    await shootBoth(page, testInfo, "trip-settings", width);
    await settings.getByRole("button", { name: "Cancel" }).click();
    await expect(settings).toBeHidden();
  }

  console.log(`saved screenshots:\n${saved.join("\n")}`);
});

const failedIds = (run: Run) =>
  (run.report?.considered ?? [])
    .filter((row) => row.status === "failed")
    .map((row) => row.item_id);
const about = (run: Run) =>
  `plan run #${run.number} is ${run.status}, reason ${run.failure_reason ?? "none"}: ${(run.messages ?? []).join(" ")}`;

// A failed run this spec can go on from: `unreachable`, naming at least one failed item; anything else ends the test.
function expectUnreachable(run: Run): void {
  expect(
    run.status,
    `the plan is neither ready nor failed: ${about(run)}`,
  ).toBe("failed");
  expect(
    run.failure_reason,
    `the plan failed for another reason: ${about(run)}`,
  ).toBe("unreachable");
  expect(
    failedIds(run).length,
    `the failed plan names no failed item: ${about(run)}`,
  ).toBeGreaterThan(0);
}

// A page read afresh from the planner: a goto to the hash route already open would keep the answers read before.
async function openPage(page: Page, address: string): Promise<void> {
  await page.goto("about:blank");
  await page.goto(address);
  await expect(
    page.getByRole("button", { name: /^(Add|Build the trip)$/ }).first(),
  ).toBeVisible({ timeout: 60_000 });
}

const tripList = (page: Page) => page.getByRole("list", { name: "Your trip" });
const rowOf = (page: Page, name: string): Locator =>
  tripList(page)
    .getByRole("listitem")
    .filter({ has: page.getByRole("button", { name, exact: true }) });

async function openDetails(page: Page, name: string): Promise<Locator> {
  await tripList(page).getByRole("button", { name, exact: true }).click();
  const details = page.getByRole("dialog", { name, exact: true });
  await expect(details).toBeVisible();
  return details;
}

async function closeDetails(page: Page, name: string): Promise<void> {
  const details = page.getByRole("dialog", { name, exact: true });
  await details.getByRole("button", { name: "Cancel" }).click();
  await expect(details).toBeHidden();
}

async function openReverse(page: Page, name: string): Promise<Locator> {
  const details = await openDetails(page, name);
  await details.getByRole("button", { name: /^Reverse direction/ }).click();
  const reverse = page.getByRole("dialog", { name: `Reverse ${name}?` });
  await expect(reverse).toBeVisible();
  return reverse;
}

// The map has finished drawing: its own 'idle' event (or already idle), never a fixed sleep.
async function drawn(page: Page): Promise<void> {
  await page.waitForFunction(
    () =>
      !!(window as unknown as { __overlandRunMap?: unknown }).__overlandRunMap,
  );
  await page.evaluate(
    () =>
      new Promise<void>((resolve) => {
        const map = (window as unknown as { __overlandRunMap: DrawnMap })
          .__overlandRunMap;
        if (map.loaded() && !map.isMoving()) resolve();
        else map.once("idle", () => resolve());
      }),
  );
}

// One screenshot; `withMap` waits for the trip's map first, otherwise for the network to rest.
async function shoot(
  page: Page,
  testInfo: TestInfo,
  phase: string,
  width: number,
  scheme: "light" | "dark",
  withMap: boolean,
): Promise<void> {
  const folder = path.resolve(
    testInfo.project.testDir,
    "../../.data/e2e/slice-07-08",
  );
  mkdirSync(folder, { recursive: true });
  await page.emulateMedia({ colorScheme: scheme });
  if (withMap) await drawn(page);
  else await page.waitForLoadState("networkidle");
  const file = path.join(
    folder,
    `${phase}-${width}px-${scheme}-${testInfo.project.name}.png`,
  );
  await page.screenshot({ path: file, fullPage: true });
  saved.push(file);
}

async function shootBoth(
  page: Page,
  testInfo: TestInfo,
  phase: string,
  width: number,
  withMap = false,
): Promise<void> {
  for (const scheme of ["light", "dark"] as const)
    await shoot(page, testInfo, phase, width, scheme, withMap);
}

// A project of its own holding the two places, HOME Start and End; the trails come through the Add dialog.
async function seed(page: Page, testInfo: TestInfo): Promise<Trip> {
  const project = await createDemoProject(
    page.request,
    `screenshots slices 07 08 (${testInfo.project.name} ${Date.now()})`,
  );
  made.push(project.id);
  const ids: Record<string, string> = {};
  for (const [place, lat, lon] of PLACES) {
    const item = (await (
      await page.request.post(`/api/projects/${project.id}/pois`, {
        data: { name: place, lat, lon },
      })
    ).json()) as { id: string };
    ids[place] = item.id;
  }
  await page.request.put(`/api/projects/${project.id}/anchors`, {
    data: { start_item_id: ids[HOME], end_item_id: ids[HOME] },
  });
  return { id: project.id, ids };
}

async function exclude(
  page: Page,
  projectId: string,
  itemIds: string[],
): Promise<void> {
  const answer = await page.request.patch(`/api/projects/${projectId}/items`, {
    data: { item_ids: itemIds, included: false },
  });
  expect(answer.status(), await answer.text()).toBe(200);
}

const listRuns = async (page: Page, projectId: string): Promise<Run[]> =>
  (await (
    await page.request.get(`/api/projects/${projectId}/plan-runs`)
  ).json()) as Run[];

async function latestRun(page: Page, projectId: string): Promise<Run> {
  const runs = await listRuns(page, projectId);
  const latest = runs.reduce((a, b) => (b.number > a.number ? b : a));
  return (await (
    await page.request.get(`/api/plan-runs/${latest.id}`)
  ).json()) as Run;
}

// One real plan: waits only until its run exists (a running job has none), ready or failed, then reads it whole.
async function planOnce(page: Page, projectId: string): Promise<Run> {
  const before = (await listRuns(page, projectId)).length;
  const answer = await page.request.post(
    `/api/projects/${projectId}/plan-runs`,
  );
  expect(answer.status(), await answer.text()).toBe(202);
  await expect
    .poll(async () => (await listRuns(page, projectId)).length, {
      timeout: 600_000,
      message: "the planner's run is ready or failed",
    })
    .toBeGreaterThan(before);
  return latestRun(page, projectId);
}
