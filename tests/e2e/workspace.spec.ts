// Browser journey of slice 01a (step 03-10, CI job 7 on chromium and webkit-iphone14 against the compose stack).
// NON-SSOT UI regression check: every slice-01a scenario drives the HTTP API; this one has Marco in a browser.
// Single example by design (E2E level): the trail is the synthetic assietta.gpx of the acceptance fixtures.
import path from "node:path";
import { expect, test, type Locator, type Page } from "@playwright/test";

const ASSIETTA =
  "../acceptance/overland_route_planner_mvp/fixtures/gpx/assietta.gpx";

function itemRow(page: Page, name: string) {
  return page
    .getByRole("list", { name: "Your trip" })
    .getByRole("listitem")
    .filter({ hasText: name });
}

async function addPlace(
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
}

// The S or E disc of the place's row (D357; was the ⋯ menu).
async function setFromTheRow(
  page: Page,
  place: string,
  role: "Start" | "End",
): Promise<void> {
  await itemRow(page, place)
    .getByRole("button", { name: `${role}: ${place}`, exact: true })
    .click();
}
const disc = (page: Page, place: string, role: "Start" | "End"): Locator =>
  itemRow(page, place).getByRole("button", { name: `${role}: ${place}` });

test("Marco creates a project, imports a trail, adds a POI and sets Start and End in the browser", async ({
  page,
}, testInfo) => {
  // Both browser projects run at once against the same planner: each creates its own project.
  const projectName = `Alpi Occidentali giugno 2027 (${testInfo.project.name} ${Date.now()})`;

  await page.goto("/");
  await page.getByLabel("Project name").fill(projectName);
  await page.getByRole("button", { name: "New project" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: projectName }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Add", exact: true }).click();
  await page.getByRole("button", { name: /^Add a GPX file/ }).click();
  await page
    .getByRole("dialog")
    .getByLabel("GPX files")
    .setInputFiles(path.join(testInfo.project.testDir, ASSIETTA));
  await page.getByRole("dialog").getByRole("button", { name: /^Add/ }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Done" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(
    itemRow(page, "Strada dell'Assietta").getByRole("img", { name: "Trail" }),
  ).toHaveCount(1);

  await addPlace(page, "Briancon", "144.8990", "6.6430");
  await expect(page.getByRole("alert")).toHaveText(
    "Latitude must be between -90 and 90",
  );
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(itemRow(page, "Briancon")).toHaveCount(0);

  await addPlace(page, "Casa Marco, Torino", "45.0703", "7.6869");
  await expect(
    itemRow(page, "Casa Marco, Torino").getByRole("img", { name: "Place" }),
  ).toHaveCount(1);

  await setFromTheRow(page, "Casa Marco, Torino", "Start");
  await setFromTheRow(page, "Casa Marco, Torino", "End");
  await expect(disc(page, "Casa Marco, Torino", "Start")).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await expect(disc(page, "Casa Marco, Torino", "End")).toHaveAttribute(
    "aria-pressed",
    "true",
  );

  await page.getByRole("link", { name: "Projects" }).click();
  await expect(page.getByRole("link", { name: projectName })).toBeVisible();
  await page.getByRole("link", { name: projectName }).click();
  await expect(disc(page, "Casa Marco, Torino", "End")).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await expect(
    page.getByRole("list", { name: "Your trip" }).getByRole("listitem"),
  ).toHaveCount(2);
});
