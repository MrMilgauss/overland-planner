// The one-time clean-up of the "__demo" projects already on the Pi (slice 11, D531, D541), run by the orchestrator at
// the slice 11 gate through the app's own delete. Never run by CI: it skips itself unless DEMO_CLEANUP=1, and runs on
// chromium only.
//
// Any planner: the address is PLANNER_URL (playwright.config.ts); a household password, if the planner has one, comes
// from PLANNER_BASIC_AUTH_USER and PLANNER_BASIC_AUTH_PASSWORD, read from the environment and held in memory only.
// It deletes only projects whose name starts "__demo " (./demoProjects.ts reads each name back before its DELETE), and
// it snapshots every project whose name does not start "__" (the household's trips) with its places, trails and plans
// before and after: the two snapshots must be identical.
import { expect, test, type APIRequestContext } from "@playwright/test";
import { deleteDemoProject, isDemoName, listProjects } from "./demoProjects";

const username = process.env.PLANNER_BASIC_AUTH_USER;
const password = process.env.PLANNER_BASIC_AUTH_PASSWORD;
if (username && password) test.use({ httpCredentials: { username, password } });

type Snapshot = {
  id: string;
  name: string;
  items: unknown[];
  runs: unknown[];
}[];

/** Every project not starting "__", with its items and plans, sorted by id. */
async function household(request: APIRequestContext): Promise<Snapshot> {
  const kept = (await listProjects(request)).filter(
    (project) => !project.name.startsWith("__"),
  );
  const snapshot: Snapshot = [];
  for (const { id, name } of kept) {
    const items = await request.get(`/api/projects/${id}/items`);
    const runs = await request.get(`/api/projects/${id}/plan-runs`);
    expect(items.status(), `the trip ${name} opens`).toBe(200);
    expect(runs.status(), `the plans of ${name} open`).toBe(200);
    snapshot.push({
      id,
      name,
      items: (await items.json()) as unknown[],
      runs: (await runs.json()) as unknown[],
    });
  }
  return snapshot.sort((a, b) => a.id.localeCompare(b.id));
}

test("Delete the __demo projects and nothing else", async ({
  request,
}, testInfo) => {
  test.skip(process.env.DEMO_CLEANUP !== "1", "the one-time Pi clean-up only");
  test.skip(testInfo.project.name !== "chromium", "chromium only");
  test.setTimeout(900_000);

  const before = await household(request);
  const demos = (await listProjects(request)).filter((project) =>
    isDemoName(project.name),
  );
  for (const demo of demos) await deleteDemoProject(request, demo.id);

  const left = (await listProjects(request)).filter((project) =>
    isDemoName(project.name),
  );
  expect(left, "every __demo project is gone").toEqual([]);
  expect(
    await household(request),
    "the household's trips are unchanged",
  ).toEqual(before);
  console.log(`deleted ${demos.length} __demo projects`);
});
