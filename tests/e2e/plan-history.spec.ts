// Slice 10, what changed since the last route and every earlier plan (US-17): the @ui scenarios of
// tests/acceptance/overland_route_planner_mvp/slice-10-run-diff-history.feature, one test per scenario, named after
// it. DISTILL D505-D512, D515-D516; the Gherkin lines are kept in each body as its steps. The Scenario Outline "A plan is named by
// the day and time it was made" is not here: its examples are Vitest cases of web/src/lib/planWhen.test.ts (19-04).
//
// Every test is `test.fixme` until DELIVER builds the screens: 19-04 (plan names, the failed-plan headings; built), 19-05
// (the change box), 19-06 (History, an earlier plan); 19-07 removes the last `fixme`. Runs then in CI job 7 on chromium
// (Desktop Chrome; 1440 x 900 set per test) and webkit-iphone14 (390 px) against the packaged planner on PLANNER_URL,
// as stints.spec.ts and compromise-legs.spec.ts; a test meant for one width skips itself on the other.
//
// The screens (owner sketch v1 approved as is, D495; DESIGN D501-D503; the step 3 look of D444-D448 kept):
// - the change box (`ChangeBox.svelte` in `RouteCard`, Your route only, between the summary and the itinerary, absent
//   when `changes` is null): "Since your route of {when}"; the signed total "+12.4 km · −0h25" (U+2212 minus, middle dot;
//   a part that reads 0.0 km or 0h00 has no sign); the road / off-road line; one 1-line row per changed stop with the
//   StopRow disc (`discText(row, stop_count)`, a removed stop `discText(was_row, previous_stop_count)` on a grey disc,
//   its name struck through) and "added", "removed" or "was N"; "Roads to check on the ground: 2 → 3" only when the
//   count changed; past three rows "Show N more"; `unchanged` reads only "No changes since your route of {when}.";
// - plan names (`planWhen`, the browser's zone, 24-hour): "Today, 14:32", "Yesterday, 18:10", "Thu 3 Dec, 09:15",
//   "12 Nov 2025, 09:15"; no run number on any screen (D491);
// - "History" in the title row of Your route, of Couldn't plan and of an earlier plan, when the trip has a plan and no
//   plan is being made; the "Plan history" dialog (`HistoryDialog.svelte`, the Modal), newest first, one fixed-height
//   row per plan: the name; km and time, or the failure sentence (`failureSentences`, the same lines as Couldn't plan)
//   cut with "…" and whole in its title; the marks "N to check", "not fully optimised", "on show"; "Couldn't plan" in
//   red; a row opens that plan, the row on show only closes the dialog;
// - an earlier ready plan (`RouteCard` old mode): "Plan of {when}", "An earlier plan, read-only. Its trip may differ
//   from today's.", no status badge, no change box, its totals and itinerary with its stints read-only, its own "⚠ N"
//   opening the Check dialog without "Search again", the map drawing it; "Back to your route" main (D504: "Back to your
//   trip" when the trip has no ready route), "Export GPX" secondary; an earlier failed plan: the same title row and
//   line, "Couldn't plan", its failure sentences and "What this plan considered", no action; left by Back, Build the
//   trip, a reload or any plan;
// - the failed-plan headings (D491, D500, D504): "What this plan considered"; "The trip changed since the plan of
//   {when} failed. Plan the route again."; the unreachable line "'<name>' cannot be connected to any other stop.".
//
// Seeding: CI job 7 plans on the offline road map the e2e job builds (.github/scripts/build-road-map-fixture.py); the
// trip is seeded through the planner's own API (`page.request`, `seedTrip` and `planOnce` of slices0708.ts) and planned
// several times by pressing "Plan the route" (exclude a trail, add a place, add the island), so the runs, their times
// and their `changes` are the real planner's. States the packaged planner cannot reach are rewritten inside Playwright
// (waiver W4, D510: the real answer read once with `page.request`, the handler fulfills the copy): more than three
// changed stops, a plan not fully optimised, a trip whose every plan failed, a plan being made, a run stored before the
// totals. Synthetic places only (tests/acceptance/.../steps/places.py), never the owner's files.
//
// Specs that change on purpose with this slice (DESIGN 19-04; DELIVER updates them in the same step, D509):
// - consideration-list.spec.ts:574, 606-610, 657 ("Plan run #6 failed: ... at any confidence level", "What plan #6
//   considered", "The trip changed since plan #6 failed. Plan the route again.");
// - known-roads.spec.ts:689, trip-grid.spec.ts:239, slice-04-screenshots.spec.ts:349, road-map.spec.ts:634 (the
//   unreachable line with "Plan run #N failed:");
// - trip-workflow.spec.ts:887-898, and 1342 and 1416 found by the 19-04 grep (the export's file name "-run1-estimate.gpx",
//   D514);
// - ui-foundation.spec.ts:748 and trip-workflow.spec.ts:1141, 1279, 1328 (the time-limit line with "plan run #N failed",
//   "What plan #N considered").
import { expect, test } from "@playwright/test";
import { serveTheBaseMap } from "./blankTile";
import { anchorAt, AT_LAPTOP, AT_PHONE, seedTrip, TRIP } from "./slices0708";

const CASA = "Casa Marco, Torino";
const BRIANCON = "Briancon";
const MONCENISIO = "Lago del Moncenisio";
const VIA_DEL_SALE = "Via del Sale";
const FENESTRELLE = "Forte di Fenestrelle";
const ISLAND = "Isola del Giglio";
const READ_ONLY =
  "An earlier plan, read-only. Its trip may differ from today's.";
const UNREACHABLE = `'${ISLAND}' cannot be connected to any other stop.`;
const MINUS = "−";

// Decided once here so DELIVER fills the bodies against the same names and words.
void [CASA, BRIANCON, MONCENISIO, VIA_DEL_SALE, FENESTRELLE, READ_ONLY];
void [UNREACHABLE, MINUS, AT_LAPTOP, AT_PHONE, TRIP];

test.fixme("The change box sits between the summary and the itinerary", async () => {
  throw new Error("not built: 19-05"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
  // When Marco looks at Your route
  // Then between the summary and the itinerary he reads "Since your route of {when}", {when} being the earlier plan's name
  // And the total "−29.8 km · −1h29", then the road and off-road line
  // And one line for "Lago del Moncenisio" with its disc and "was 2"
  // And one line for "Via del Sale", its name struck through on a grey disc, and "removed"
});

test.fixme("A part that did not change reads without a sign", async () => {
  throw new Error("not built: 19-05"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco has added "Forte di Fenestrelle" to "Alpi Occidentali giugno 2027" and planned the route again
  // When Marco looks at Your route
  // Then the off-road part reads "0.0 km · 0h00", without a sign
  // And the line for "Forte di Fenestrelle" reads "added" beside its disc 3
});

test.fixme("The roads to check on the ground show only when their count changed", async () => {
  throw new Error("not built: 19-05"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco has added "Forte di Fenestrelle" to "Alpi Occidentali giugno 2027" and planned the route again
  // When Marco looks at Your route
  // Then the box reads "Roads to check on the ground: 0 → 2"
  // And after excluding a trail with no road to check the box has no such line
});

test.fixme('More than three changed stops fold behind "Show N more"', async () => {
  throw new Error("not built: 19-05"); // un-fixme only with the body written (DISTILL D518)
  // W4: the route's `changes` rewritten to 5 changed stops
  // Given Marco's new route has 5 changed stops
  // When Marco looks at Your route
  // Then the box shows 3 of them and "Show 2 more"
  // And pressing "Show 2 more" shows all 5
});

test.fixme("Planning again with nothing changed reads one line", async () => {
  throw new Error("not built: 19-05"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco has planned the route again with nothing changed
  // When Marco looks at Your route
  // Then the box reads only "No changes since your route of {when}."
});

test.fixme("The first route shows no change box", async () => {
  throw new Error("not built: 19-05"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco has planned his trip for the first time
  // When Marco looks at Your route
  // Then there is no change box between the summary and the itinerary
});

test.fixme("The change box stays on a route that is out of date", async () => {
  throw new Error("not built: 19-05"); // un-fixme only with the body written (DISTILL D518)
  // D513 (7)
  // Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
  // And Marco has since excluded "Briancon"
  // When Marco looks at Your route
  // Then the route reads "Out of date"
  // And the change box still reads "Since your route of {when}" with "Via del Sale" removed
});

test.fixme("The plan history lists every plan, newest first", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco has excluded "Isola del Giglio" from "Alpi Occidentali giugno 2027" after a failed plan and planned
  //   the route again
  // When Marco presses "History" on Your route
  // Then the "Plan history" dialog lists 4 plans, newest first, one row of the same height each
  // And each route's row shows its name, its km and time and, when there are any, "N to check"
  // And the failed plan's row reads "Couldn't plan" in red and its failure sentence, cut, with the whole sentence when
  //   pointed at
  // And the row of the route on show is marked "on show"
});

test.fixme("A plan not fully optimised is marked in the history", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // W4: the run list rewritten with `not_fully_optimised: "stopped"` on the earlier plan
  // Given Marco's earlier plan was stopped before it was fully optimised
  // When Marco opens the plan history
  // Then its row is marked "not fully optimised"
});

test.fixme("History is offered on Your route, on Couldn't plan and on an earlier plan", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // W4 for the plan being made (the plan job held at running)
  // Given the trip has a plan
  // Then "History" is in the title row of Your route, of Couldn't plan and of an earlier plan
  // And it is not offered while a plan is being made
});

test.fixme("An earlier plan opens read-only with its map", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
  // When Marco opens his first plan from the plan history
  // Then the panel is titled "Plan of {when}" and reads "An earlier plan, read-only. Its trip may differ from today's."
  // And it shows that plan's totals, its stints and its stops, "Via del Sale" among them
  // And its "⚠ N" opens its own roads to check, without "Search again"
  // And the map draws that plan
  // And "Back to your route" is the main action and "Export GPX" the second
  // And there is no change box
});

test.fixme("An earlier plan is left by going back, by building the trip, by a new plan or by reloading", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco is looking at his first plan
  // When he presses "Back to your route"
  // Then Your route shows his latest route again and the map draws it
  // And opening "Build the trip", planning the route or reloading the page also leaves the earlier plan
});

test.fixme("An earlier plan stays open when a plan being made finishes", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // D513 (7): the plan started through the API (as Giulia's phone), the panel's poll sees it finish
  // Given Marco is looking at his first plan while a plan Giulia started on her phone is being made
  // When that plan finishes
  // Then the earlier plan stays open, titled "Plan of {when}"
  // And after "Back to your route" Your route shows the new route
});

test.fixme("Back to your trip when the trip has no route", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // W4: a trip whose every plan failed (the island alone, planned twice)
  // Given every plan of the trip has failed
  // When Marco opens an earlier failed plan from the plan history
  // Then the main action reads "Back to your trip"
});

test.fixme("An earlier failed plan shows Couldn't plan and what it considered", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // Given Marco has excluded "Isola del Giglio" from "Alpi Occidentali giugno 2027" after a failed plan and planned
  //   the route again
  // When Marco opens the failed plan from the plan history
  // Then it reads "Couldn't plan" and "'Isola del Giglio' cannot be connected to any other stop."
  // And "What this plan considered" lists "Isola del Giglio" as not reached
  // And no action is offered on its items
});

test.fixme("An earlier failed plan shows only what it stored, not today's road map", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // D513 (2): `storedFailureSentences`; no road-map read when History opens (W4: coverage answer naming the island
  // outside today's road map)
  // Given a plan failed because no road reaches "Isola del Giglio", which lies outside the road map loaded today
  // And a later plan of the trip is ready
  // When Marco opens the failed plan from the plan history
  // Then its row and its panel read only "'Isola del Giglio' cannot be connected to any other stop."
  // And neither reads a line about the road map loaded today
});

test("The headings of a failed plan name no plan number", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  test.skip(testInfo.project.name !== "chromium", "a desktop browser");
  await serveTheBaseMap(page, testInfo);
  const trip = await seedTrip(
    page,
    testInfo,
    [],
    [
      [CASA, 45.0703, 7.6869],
      [BRIANCON, 44.8986, 6.6419],
      [ISLAND, 42.36, 10.901],
    ],
  );
  await anchorAt(page, trip, CASA);
  // W4 (D510): CI's road map holds the island, so the planner cannot fail on it; the run list (read once, empty) is
  //   answered with one failed plan made on 12 Nov 2025 at 08:15 UTC, the trip changed since, and its detail with the
  //   planner's own words for it and a `considered` row for each item.
  const items = (await (
    await page.request.get(`/api/projects/${trip.id}/items`)
  ).json()) as { id: string; name: string; type: string }[];
  const failed = {
    id: "failed-run-9",
    number: 9,
    status: "failed",
    stale: true,
    created_at: "2025-11-12T08:15:00+00:00",
  };
  await page.route(/\/api\/projects\/[^/]+\/plan-runs$/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ json: [failed] })
      : route.continue(),
  );
  await page.route(/\/api\/plan-runs\/failed-run-9$/, (route) =>
    route.fulfill({
      json: {
        ...failed,
        project_id: trip.id,
        failure_reason: "unreachable",
        stops: [],
        totals: null,
        estimate: true,
        changes: null,
        messages: [UNREACHABLE],
        report: {
          reason: "unreachable",
          items: [ISLAND],
          unconfirmed_legs: null,
          considered: items.map((item) => ({
            item_id: item.id,
            name: item.name,
            type: item.type,
            status: item.name === ISLAND ? "failed" : "included",
            positions: [],
            reason: item.name === ISLAND ? "unreachable" : null,
          })),
        },
      },
    }),
  );
  await page.setViewportSize(AT_LAPTOP);

  // Given Marco's latest plan failed because of "Isola del Giglio"
  // And Marco has changed the trip since
  // When Marco looks at Couldn't plan
  await page.goto(`/#/projects/${trip.id}`);
  await expect(page.locator("[data-plan-state]")).toHaveText(
    /Out of date, plan again/,
  );
  // Then he reads "The trip changed since the plan of {when} failed. Plan the route again."
  //   ({when} is planWhen's: another year, in the browser's zone, so only the hour depends on it)
  await expect(
    page.getByText(
      /^The trip changed since the plan of 12 Nov 2025, \d{2}:\d{2} failed\. Plan the route again\.$/,
    ),
  ).toBeVisible();
  // And the list is headed "What this plan considered"
  await expect(
    page.getByRole("region", {
      name: "What this plan considered",
      exact: true,
    }),
  ).toBeVisible();
  // And no line on the screen names a plan number
  await expect(page.locator("body")).not.toContainText(/plan #\d|run #\d/i);
  await expect(page.locator("body")).not.toContainText("confidence level");
});

test.fixme("A plan stored before this update shows in the history without figures", async () => {
  throw new Error("not built: 19-06"); // un-fixme only with the body written (DISTILL D518)
  // W4: the run list rewritten with null figures (`total_km`, `total_s`, `to_check`) on the first plan
  // Given an earlier plan of the trip was stored before the planner kept totals
  // When Marco opens the plan history
  // Then its row shows its name and "Route ready" without km or time
});

test.fixme("Giulia reads the change box on her phone", async () => {
  throw new Error("not built: 19-05"); // un-fixme only with the body written (DISTILL D518)
  // webkit-iphone14 (390 px) only
  // Given Marco has excluded "Via del Sale" from "Alpi Occidentali giugno 2027" and planned the route again
  // When Giulia looks at Your route on her phone
  // Then every line of the change box stays on one line, long names cut with "…"
});
