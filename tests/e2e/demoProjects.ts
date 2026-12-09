// Demo projects of the browser specs (slice 11, D531, D541): every spec that makes a project makes it here, named
// "__demo ...", and deletes it afterwards (afterAll or finally) through the planner's own delete. This helper creates
// and deletes only names starting "__demo " (the space included): the name is read back before every DELETE, retries
// included, and anything else is refused.
// A DELETE answered 409 (a plan of that trip is still running) is tried again for up to 60 s.
import { expect, type APIRequestContext } from "@playwright/test";

export const DEMO_PREFIX = "__demo";
const RETRY_FOR_MS = 60_000;
const RETRY_EVERY_MS = 1_000;

export type Project = { id: string; name: string };

/** Every project of the planner, as the Projects list shows them. */
export async function listProjects(
  request: APIRequestContext,
): Promise<Project[]> {
  const answer = await request.get("/api/projects");
  expect(answer.status(), "the list of trips opens").toBe(200);
  return ((await answer.json()) as Project[]).map(({ id, name }) => ({
    id,
    name,
  }));
}

/** True for a demo project's name: "__demo " then a label that is not only blanks (the space included, so
 * "__demonstration" is not one). */
export function isDemoName(name: string): boolean {
  return (
    name.startsWith(`${DEMO_PREFIX} `) &&
    name.slice(DEMO_PREFIX.length + 1).trim() !== ""
  );
}

/** A new project named `__demo <label>`; refuses a label that would not keep the prefix. */
export async function createDemoProject(
  request: APIRequestContext,
  label: string,
): Promise<Project> {
  const name = `${DEMO_PREFIX} ${label}`;
  if (!isDemoName(name))
    throw new Error(`not a demo project name: ${JSON.stringify(name)}`);
  const answer = await request.post("/api/projects", { data: { name } });
  expect(answer.status(), `the project ${name} is made`).toBe(201);
  const made = (await answer.json()) as Project;
  return { id: made.id, name: made.name };
}

/** The name of project `id` read now, or null when it is gone; refuses (throws) a name that is not a demo name. */
async function demoNameNow(
  request: APIRequestContext,
  id: string,
): Promise<string | null> {
  const read = await request.get(`/api/projects/${id}`);
  if (read.status() === 404) return null;
  expect(read.status(), `the project ${id} opens`).toBe(200);
  const { name } = (await read.json()) as Project;
  if (!isDemoName(name))
    throw new Error(`refused: ${JSON.stringify(name)} is not a demo project`);
  return name;
}

/** Deletes the project `id`, its name read back and checked before every DELETE (a rename between two tries is
 * caught); gone already is fine; a 409 (a plan still running) is tried again for up to 60 s. */
export async function deleteDemoProject(
  request: APIRequestContext,
  id: string,
): Promise<void> {
  const until = Date.now() + RETRY_FOR_MS;
  for (;;) {
    const name = await demoNameNow(request, id);
    if (name === null) return;
    const answer = await request.delete(`/api/projects/${id}`);
    if (answer.status() === 204 || answer.status() === 404) return;
    if (answer.status() !== 409 || Date.now() > until)
      expect(
        answer.status(),
        `${name} is deleted: ${await answer.text()}`,
      ).toBe(204);
    await new Promise((resolve) => setTimeout(resolve, RETRY_EVERY_MS));
  }
}
