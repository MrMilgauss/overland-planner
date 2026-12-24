// The run map of slice 09 (step 10-04), in Chromium on a desktop and on the iPhone 14 profile. Two uses:
//  - on its own (`make e2e-local`, CI job 7): Marco makes a small plan in the browser and checks its map;
//  - driven by the @ui @phone scenario "Giulia uses the map on her phone" (steps/browser.py, MapPhoneJourney): the
//    plan run exists, the spec opens its project at 390 px and writes what the screen showed to result.json.
// Tiles and the base map never come from the internet: the light base map's style address is answered with the tests'
// own small style and every other request to a host other than the planner's with a blank tile (serveTheBaseMap).
import { writeFile } from "node:fs/promises";
import path from "node:path";
import { expect, test, type Locator, type Page } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import { planTheRoute } from "./planning";

const ASSIETTA =
  "../acceptance/overland_route_planner_mvp/fixtures/gpx/assietta.gpx";
const HOME = "Casa Marco, Torino";
const projectId = process.env.MAP_PROJECT_ID;
const resultDir = process.env.MAP_RESULT_DIR;
const driven = Boolean(projectId && resultDir);
const screenWidth = Number(process.env.MAP_SCREEN_WIDTH ?? "0");
// US-16 (POI with the Add dialog, D375): the one action a driven run does ("add" or "cancel"); empty = the spec makes its own plan and does them all.
const poiAction = process.env.MAP_POI_ACTION ?? "";
const SUSA = {
  lat: Number(process.env.MAP_POI_LAT ?? "45.1376"),
  lon: Number(process.env.MAP_POI_LON ?? "7.0486"),
};

if (driven && screenWidth > 0) {
  test.use({
    viewport: { width: screenWidth, height: 844 },
    isMobile: true,
    hasTouch: true,
  });
}

// The page's own controls (12-04): Add -> "Add a GPX file" takes the file, Add -> "Enter coordinates" opens
// the form (the Add dialog, D375), the row menu of a place sets Start and End.
async function uploadTheTrail(page: Page, testDir: string): Promise<void> {
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await page.getByRole("button", { name: /^Add a GPX file/ }).click();
  await page
    .getByRole("dialog")
    .getByLabel("GPX files")
    .setInputFiles(path.join(testDir, ASSIETTA));
  await page.getByRole("dialog").getByRole("button", { name: /^Add/ }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Done" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

async function typeAPlace(
  page: Page,
  name: string,
  lat: string,
  lon: string,
): Promise<void> {
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await page.getByRole("button", { name: /^Enter coordinates/ }).click();
  const form = page.getByRole("form", { name: "Enter coordinates" });
  await form.getByLabel("Name").fill(name);
  await form.getByLabel("Latitude").fill(lat);
  await form.getByLabel("Longitude").fill(lon);
  await form.getByRole("button", { name: "Add" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

async function setStartAndEnd(page: Page, place: string): Promise<void> {
  // The row's S and E discs (D357; was the ⋯ menu).
  for (const role of ["Start", "End"])
    await page
      .getByRole("list", { name: "Your trip" })
      .getByRole("button", { name: `${role}: ${place}`, exact: true })
      .click();
  await expect(page.locator("[data-pending]")).toHaveCount(0);
}

async function makeAPlan(
  page: Page,
  testDir: string,
  projectName: string,
  query = "",
): Promise<void> {
  await page.goto(`/${query}`);
  await page.getByLabel("Project name").fill(projectName);
  await page.getByRole("button", { name: "New project" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: projectName }),
  ).toBeVisible();
  await uploadTheTrail(page, testDir);
  await expect(
    page.getByRole("list", { name: "Your trip" }).getByRole("listitem"),
  ).toHaveCount(1);
  await typeAPlace(page, HOME, "45.0703", "7.6869");
  await expect(
    page.getByRole("list", { name: "Your trip" }).getByRole("listitem"),
  ).toHaveCount(2);
  await setStartAndEnd(page, HOME);
  await planTheRoute(page);
  await expect(page.getByRole("button", { name: "Export GPX" })).toBeVisible({
    timeout: 120_000,
  });
}

async function centres(markers: Locator): Promise<{ x: number; y: number }[]> {
  const found = [];
  for (const marker of await markers.all()) {
    const box = await marker.boundingBox();
    if (box)
      found.push({ x: box.x + box.width / 2, y: box.y + box.height / 2 });
  }
  return found;
}

const spread = (points: { x: number; y: number }[]): number =>
  Math.hypot(points[0].x - points.at(-1)!.x, points[0].y - points.at(-1)!.y);

type RenderedMap = {
  queryRenderedFeatures(options: { layers: string[] }): unknown[];
  getFilter(layer: string): unknown;
  getSource(id: string): {
    serialize(): { data: { features: SourceFeature[] } };
  };
};
type SourceFeature = {
  properties: { kind: string };
  geometry: { coordinates: [number, number][] };
};

// What the map RENDERED, asked of MapLibre (polled until the first frames are drawn): the track line and its direction arrows draw features, a
// retrace (when the run has one) draws without arrows, and the track's drawn line starts at the track's entry.
async function checkRenderedLines(
  page: Page,
  projectIdShown: string,
): Promise<void> {
  const state = () =>
    page.evaluate(() => {
      const map = (window as unknown as { __overlandRunMap?: RenderedMap })
        .__overlandRunMap;
      if (!map) return undefined;
      const count = (layer: string): number =>
        map.queryRenderedFeatures({ layers: [layer] }).length;
      const drawn = map.getSource("run").serialize().data.features;
      return {
        track: count("track"),
        arrows: count("track-arrows"),
        retrace: count("retrace"),
        retraces: drawn.filter(
          (feature) => feature.properties.kind === "retrace",
        ).length,
        arrowFilter: JSON.stringify(map.getFilter("track-arrows")),
        trackStart: drawn.find((feature) => feature.properties.kind === "track")
          ?.geometry.coordinates[0],
      };
    });
  await expect
    .poll(async () => (await state())?.track ?? 0, {
      message: "the track line renders",
    })
    .toBeGreaterThan(0);
  await expect
    .poll(async () => (await state())?.arrows ?? 0, {
      message: "the arrows render",
    })
    .toBeGreaterThan(0);
  const seen = (await state())!;
  expect(seen.arrowFilter, "arrows are for tracks, never retraces").toContain(
    "track",
  );
  expect(seen.arrowFilter).not.toContain("retrace");
  if (seen.retraces > 0)
    expect(seen.retrace, "the retrace renders").toBeGreaterThan(0);
  const listed = await (
    await page.request.get(`/api/projects/${projectIdShown}/items`)
  ).json();
  const track = listed.find((item: { type: string }) => item.type === "track");
  expect(seen.trackStart![1]).toBeCloseTo(track.entry.lat, 5);
  expect(seen.trackStart![0]).toBeCloseTo(track.entry.lon, 5);
}

test("the map of the run shows its roads, tracks, numbers and credit, and pans and zooms", async ({
  page,
}, testInfo) => {
  test.skip(poiAction !== "", "a POI run is driven: the map checks are not");
  test.setTimeout(180_000);
  await serveTheBaseMap(page, testInfo);

  // `?e2e=1` makes the page hand its MapLibre map to `window.__overlandRunMap`, to ask what was rendered.
  if (driven) await page.goto(`/?e2e=1#/projects/${projectId}`);
  else
    await makeAPlan(
      page,
      testInfo.project.testDir,
      `Mappa ${testInfo.project.name} ${Date.now()}`,
      "?e2e=1",
    );

  const map = page.getByRole("region", { name: "Map of the trip" });
  await expect(map.locator("canvas.maplibregl-canvas")).toBeVisible({
    timeout: 60_000,
  });
  const config = await (await page.request.get("/api/config/map")).json();
  const credit = map.locator(".maplibregl-ctrl-attrib");
  await expect(credit).toBeVisible();
  await expect(credit).toContainText(
    String(config.base_attribution).trim().slice(0, 20),
  );
  await expect(map.getByRole("button", { name: /attribution/i })).toHaveCount(
    0,
  ); // always open: nothing to close

  const numbered = map.locator(".run-marker.numbered");
  await expect(numbered.first()).toBeVisible();
  const numbers = await numbered.allInnerTexts();
  expect(numbers.length).toBeGreaterThan(1);
  for (const text of numbers) expect(text).toMatch(/\d/);

  await checkRenderedLines(
    page,
    driven ? projectId! : new URL(page.url()).hash.split("/").pop()!,
  );

  const screen = page.viewportSize()!.width;
  const pageWidth = await page.evaluate(() =>
    Math.max(document.documentElement.scrollWidth, document.body.scrollWidth),
  );
  expect(pageWidth, "no horizontal scroll").toBeLessThanOrEqual(screen);

  await map.scrollIntoViewIfNeeded();
  const frame = (await map.locator("canvas.maplibregl-canvas").boundingBox())!;
  const middle = {
    x: frame.x + frame.width / 2,
    y: frame.y + frame.height / 2,
  };

  const before = await centres(numbered);
  await page.mouse.move(middle.x, middle.y);
  await page.mouse.down();
  await page.mouse.move(middle.x - 60, middle.y - 40, { steps: 8 });
  await page.mouse.up();
  await expect
    .poll(async () => (await centres(numbered))[0].x, {
      message: "the map pans",
    })
    .not.toBeCloseTo(before[0].x, 0);
  const panned = await centres(numbered);
  const widthBefore = spread(panned);

  // A wheel on a desktop; on a phone profile the map's own Zoom in control (Playwright has no pinch, and mobile WebKit
  // has no wheel).
  if (testInfo.project.use.isMobile || driven)
    await map.getByRole("button", { name: "Zoom in" }).click();
  else {
    await page.mouse.move(middle.x, middle.y);
    await page.mouse.wheel(0, -400);
  }
  await expect
    .poll(async () => spread(await centres(numbered)), {
      message: "the map zooms",
    })
    .toBeGreaterThan(widthBefore);

  if (driven) {
    await writeFile(
      path.join(resultDir!, "result.json"),
      JSON.stringify({
        screen_width: screen,
        page_width: pageWidth,
        canvas_visible: true,
        credit_text: await credit.innerText(),
        numbers,
        panned: true,
        zoomed: true,
      }),
    );
  }
});

// ---------------------------------------------------------------------------------- POI with the Add dialog (US-16)
// The Add dialog's "Enter coordinates" (US-16, D375; was a click on the map): the dialog is offered on Build the trip.
const coordinatesForm = (page: Page): Locator =>
  page.getByRole("form", { name: "Enter coordinates" });

async function openCoordinates(page: Page, name: string): Promise<void> {
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await page.getByRole("button", { name: /^Enter coordinates/ }).click();
  await expect(coordinatesForm(page)).toBeVisible();
  await coordinatesForm(page).getByLabel("Name").fill(name);
  await coordinatesForm(page).getByLabel("Latitude").fill(String(SUSA.lat));
  await coordinatesForm(page).getByLabel("Longitude").fill(String(SUSA.lon));
}

test("a POI with the Add dialog: typed, placed, cancelled", async ({
  page,
}, testInfo) => {
  test.skip(driven && poiAction === "", "driven by another scenario");
  test.setTimeout(150_000);
  await serveTheBaseMap(page, testInfo);
  if (driven) await page.goto(`/#/projects/${projectId}`);
  else
    await makeAPlan(
      page,
      testInfo.project.testDir,
      `POI ${testInfo.project.name} ${Date.now()}`,
    );

  await page.getByRole("button", { name: "Build the trip" }).click();
  const items = page.getByRole("list", { name: "Your trip" });
  const dialog = page.getByRole("dialog");
  const action = (name: string): boolean =>
    poiAction === "" || poiAction === name;
  const seen = { form_shown: false, form_gone: false, listed: false };

  if (action("add")) {
    const name = process.env.MAP_POI_NAME || "Susa trailhead";
    await openCoordinates(page, name);
    seen.form_shown = true;
    const box = (await dialog.boundingBox())!;
    expect(box.x + box.width, "the dialog fits the screen").toBeLessThanOrEqual(
      page.viewportSize()!.width,
    );
    await coordinatesForm(page).getByRole("button", { name: "Add" }).click();
    await expect(dialog).toHaveCount(0);
    seen.form_gone = true;
    await expect(items.getByText(name)).toBeVisible();
    seen.listed = true;
  }

  if (action("cancel")) {
    const count = await items.getByRole("listitem").count();
    await openCoordinates(page, "Not added");
    seen.form_shown = true;
    await coordinatesForm(page).getByRole("button", { name: "Cancel" }).click();
    await expect(dialog).toHaveCount(0);
    seen.form_gone = true;
    if (poiAction === "") {
      await openCoordinates(page, "Not added"); // Escape leaves it too
      await page.keyboard.press("Escape");
      await expect(dialog).toHaveCount(0);
      await openCoordinates(page, ""); // an empty name keeps it open with the planner's message
      await coordinatesForm(page).getByRole("button", { name: "Add" }).click();
      await expect(coordinatesForm(page).getByRole("alert")).toBeVisible();
      await dialog.getByRole("button", { name: "Close" }).click();
      await expect(dialog).toHaveCount(0);
    }
    await expect(items.getByRole("listitem")).toHaveCount(count);
  }

  if (driven) {
    await writeFile(path.join(resultDir!, "result.json"), JSON.stringify(seen));
  }
});
