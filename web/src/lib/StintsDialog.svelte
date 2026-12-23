<script lang="ts">
  // "Split into stints" (D428, sketch v5 D423): the button in the route card's row (D441; "Split into stints" with no stints,
  // "Edit stints" with some) opens a modal over the page. The stops are the itinerary's own flat rows (StopRow, D444),
  // read-only, with the figures of the stints being edited (StintLayout); between two rows "+ Start new stint here", none right
  // after the Start (D427); on a cut "New stint starts here · ✕ join back", the first line of the new stint's band: two or more stints alternate
  // between band A and band B (D448), so the colour changes where the new stint starts. Each stint has a name ("Stint n" until typed)
  // and its "stint total", live, in a polite live region. Cancel, Close and Escape call nothing and discard; "Save
  // stints" sends one PUT with the version the dialog opened with. On success the dialog closes and the page takes the
  // answer (`onstints`); a refusal's sentence stays in the dialog. On stints_changed the run is read again: the dialog
  // then shows the stints stored, and the page has them too. On stints_not_latest the page reads its runs again
  // (`onnewer`), so Your route is the newest route, and the dialog then shows that route's stints (D438).
  // While Marco has the town lookup switched off (`townLookup` false, the switch of the Road map screen) a stint says
  // nothing about towns at all, no question and no link; the question comes back as soon as the lookup is on.
  // Each stint that ends at a cut asks "Add a nearby town?" at its own end, under its last stop and above the line of
  // the stint that follows (owner's feedback 2026-12-23): never the stint that ends at the End Marco chose and never
  // the Start, because those rows are not cuts. A yes reads the towns of that cut from the planner and lists at most
  // three of them with their distance; a no leaves the small link "Add a nearby town" at the end of that stint, which
  // asks again; a closed list, an empty answer and a planner that cannot look towns up now all leave the stops and
  // the cuts exactly as Marco made them. A stint that already ends in a town the planner added asks nothing at all.
  // That town's row carries its own two buttons (owner's choice 2026-12-23): one picks another town for the stint,
  // the towns of the cut with the town already there left out, and one takes the town out again. Taking it out is the
  // planner's own delete of the town (D41): the town and its place go, the cut stays the cut Marco made, so the stint
  // ends at his own stop again and the question comes back. The planner names a town's place by its id, which only
  // the trip's list of places holds, so the dialog reads that list and `TownPlaces` says which place this row is.
  // "Add {town} to stint {n}" picks one (D37): the stints the dialog holds and the version it opened with go with the
  // pick, so the split and the town are saved together, and the route the planner answers becomes what the dialog
  // shows, the town the last row of its stint with the road into it in that stint's total. No new stint may start at
  // a town the planner added, because the town ends the stint before it. A refusal stays in the dialog and leaves the
  // stops and the cuts exactly as Marco made them.
  // The join back line of a cut the planner added a town to names that town (D17): pressing it takes the town's row
  // out of the itinerary the dialog shows at once, every later cut reading one row lower, and "Save stints" then sends
  // the split without that cut, which is what makes the planner drop the night and its place.
  import Modal from './Modal.svelte';
  import StopRow, { discText } from './StopRow.svelte';
  import TripIcons from './TripIcons.svelte';
  import { StintLayout, WHOLE_ROUTE, bandOf, stintsOf, type StintGroup } from './stintLayout';
  import { minutesText } from './duration';
  import {
    deleteTownOfRun,
    failureText,
    listItems,
    pickTown,
    PlannerError,
    readPlanRun,
    saveStints,
    townsOfCut,
    type PlanRunDetail,
    type PlanStop,
    type RunStints,
    type Town,
  } from './api';
  import { TownPlaces } from './townPlaces';

  // D9: the towns come from the road map loaded on the planner, so the words name that map (K10: no town outside it).
  const NO_TOWN_NEAR = 'No town of your road map is near the end of this stint.';
  /** The same answer while the stint already ends in a town: the one it holds is never offered again. */
  const NO_OTHER_TOWN_NEAR = 'No other town of your road map is near the end of this stint.';
  const QUESTION = 'Add a nearby town?';
  const LINK = 'Add a nearby town';

  let {
    runId,
    projectId,
    stops,
    stints,
    townLookup = true,
    onstints,
    onrun,
    onnewer,
  }: {
    runId: string;
    /** The trip the run belongs to: its list of places names the place a town the planner added became (D41). */
    projectId: string;
    stops: PlanStop[];
    /** The run's stints as the page last read them. */
    stints: RunStints;
    /** The owner's town lookup switch, as the page read it: while it is off a cut says nothing about towns at all,
     * no question and no message, because he switched the lookup off himself (owner's answer of 2026-12-21). */
    townLookup?: boolean;
    /** The stints the planner now holds for the run: saved, or read again after a refusal. */
    onstints: (stints: RunStints) => void;
    /** The route the planner answers a pick with: the page shows that route, so the town is in the itinerary too. */
    onrun?: (run: PlanRunDetail) => void;
    /** A newer route exists: the page reads its runs again, as after a plan, and then passes the newest route in. */
    onnewer: () => Promise<void>;
  } = $props();

  type Draft = { starts_at: number; name: string };
  /** What Marco was answered at one cut: the towns offered, or the plain sentence saying why there are none. */
  type Offer = { towns: Town[]; problem: string };

  let open = $state(false);
  let draft = $state<Draft[]>([]);
  let version = 0; // the version the dialog opened with (or read again)
  let problem = $state('');
  let busy = $state(false);
  /** Per cut row: no entry while the question still stands, 'none' once Marco said no, else what he was offered. */
  let answers = $state<Record<number, Offer | 'none'>>({});
  let asking = $state<number | null>(null);
  /** Whether a cut Marco joined back took a night with it, so the save gives that night and its place up. */
  let lostNight = false;
  /** The itinerary the dialog shows once a pick or a join back changed it; none while it shows what the page read. */
  let shown = $state<PlanStop[] | null>(null);

  const rows = $derived(shown ?? stops);
  const layout = $derived(
    new StintLayout(
      rows,
      draft.map(({ starts_at }) => ({ starts_at, name: null })),
    ),
  );

  function edit(from: RunStints): void {
    const items = from.items.length > 0 ? from.items : WHOLE_ROUTE;
    draft = items.map(({ starts_at, name }) => ({ starts_at, name: name ?? '' }));
    version = from.version;
    answers = {};
    lostNight = false;
  }

  function show(): void {
    edit(stints);
    shown = null;
    problem = '';
    open = true;
  }

  function close(): void {
    if (busy) return;
    open = false;
  }

  const rowsOf = ({ first, last }: StintGroup): number[] =>
    Array.from({ length: last - first + 1 }, (_, at) => first + at);

  function cutAt(row: number): void {
    const at = draft.findIndex((cut) => cut.starts_at > row);
    const index = at === -1 ? draft.length : at;
    draft = [...draft.slice(0, index), { starts_at: row, name: '' }, ...draft.slice(index)];
  }

  /** The town the planner added for the night of that cut: the row right above it, which ends the stint there. */
  const townOf = (cut: number): PlanStop | null => {
    const above = rows[cut - 1];
    return above?.added_by_planner ? above : null;
  };

  /** Marco joins a stint back into the next one: the night of that cut goes with it, here and in the save. */
  function joinBack(index: number): void {
    const cut = draft[index].starts_at;
    closeTowns(cut);
    draft = draft.filter((_, at) => at !== index);
    if (townOf(cut) !== null) dropRow(cut - 1);
  }

  /** The row of a night that is gone leaves the itinerary at once; every cut and offer after it reads one row lower. */
  function dropRow(row: number): void {
    lostNight = true;
    shown = rows.filter((_, at) => at !== row);
    readOneLower(row);
  }

  /** A row is gone: every cut and every offer after it reads one row lower than it did. */
  function readOneLower(row: number): void {
    draft = draft.map((cut) =>
      cut.starts_at > row ? { ...cut, starts_at: cut.starts_at - 1 } : cut,
    );
    const moved: Record<number, Offer | 'none'> = {};
    for (const [at, offer] of Object.entries(answers)) {
      moved[Number(at) > row ? Number(at) - 1 : Number(at)] = offer;
    }
    answers = moved;
  }

  /** Marco answers yes at a cut: the planner is asked for the towns near the last stop of the stint ending there. */
  async function askTowns(row: number): Promise<void> {
    if (asking !== null) return;
    asking = row;
    try {
      answers[row] = { towns: await townsOfCut(runId, row), problem: '' };
    } catch (error) {
      answers[row] = { towns: [], problem: failureText(error) };
    } finally {
      asking = null;
    }
  }

  /** Marco adds one of the towns offered: the pick goes with the stints the dialog holds (D13, D37). */
  async function addTown(row: number, town: Town): Promise<void> {
    if (busy) return;
    busy = true;
    problem = '';
    try {
      const answer = await pickTown(runId, row, version, cuts(), {
        name: town.name,
        lat: town.lat,
        lon: town.lon,
      });
      shown = answer.run.stops;
      edit(answer.run.stints ?? answer.stints);
      onstints(answer.stints);
      onrun?.(answer.run);
    } catch (error) {
      problem = failureText(error);
    } finally {
      busy = false;
    }
  }

  /** Marco takes a town the planner added out again (D41, D42): the planner deletes the town and its place, the cut
   * stays the cut he made, so the stint ends at his own stop again and the question comes back for it. The place is
   * named by the trip's own list of places, which is where a town the planner added carries its id. */
  async function removeTown(row: number): Promise<void> {
    if (busy) return;
    busy = true;
    problem = '';
    try {
      const places = new TownPlaces(await listItems(projectId));
      const answer = await deleteTownOfRun(runId, places.idOf(rows[row].name));
      shown = answer.run.stops;
      version = answer.stints.version;
      readOneLower(row);
      closeTowns(row);
      onstints(answer.stints);
      onrun?.(answer.run);
    } catch (error) {
      problem = failureText(error);
    } finally {
      busy = false;
    }
  }

  /** The towns Marco may pick at that cut: the one his stint already ends in is never offered again. */
  const offered = (offer: Offer, town: PlanStop | null): Town[] =>
    town === null ? offer.towns : offer.towns.filter(({ name }) => name !== town.name);

  /** The stints the dialog holds, as the planner takes them. */
  const cuts = (): { starts_at: number; name: string | null }[] =>
    draft.map(({ starts_at, name }) => ({ starts_at, name: name.trim() || null }));

  function noTown(row: number): void {
    answers[row] = 'none';
  }

  function closeTowns(row: number): void {
    delete answers[row];
  }

  async function save(): Promise<void> {
    if (busy) return;
    busy = true;
    problem = '';
    try {
      const saved = await saveStints(runId, version, cuts());
      busy = false;
      open = false;
      onstints(saved);
      if (lostNight) await nightGone();
    } catch (error) {
      problem = failureText(error);
      if (error instanceof PlannerError && error.code === 'stints_changed') await reload();
      if (error instanceof PlannerError && error.code === 'stints_not_latest') {
        await onnewer();
        edit(stints);
      }
    } finally {
      busy = false;
    }
  }

  /** A night went with a cut: the page reads the route again, so its itinerary and its figures hold the road the
   *  route drove before that night was ever added. */
  async function nightGone(): Promise<void> {
    try {
      onrun?.(await readPlanRun(runId));
    } catch {
      // the page keeps the route it has; it reads the stored one again when the dialog is opened
    }
  }

  async function reload(): Promise<void> {
    try {
      const run = await readPlanRun(runId);
      const stored = stintsOf(run);
      edit(stored);
      onstints(stored);
    } catch {
      // the refusal's sentence already asks Marco to open them again
    }
  }
</script>

<button type="button" class="opener" aria-haspopup="dialog" onclick={show}>
  {stints.items.length > 0 ? 'Edit stints' : 'Split into stints'}
</button>

{#if open}
  <Modal title="Split into stints" onclose={close}>
    <ol class="rows" aria-label="Stops">
      {#each layout.groups as group, index (index)}
        <li class="band" data-band={bandOf(index, layout.groups.length)}>
          {#if index > 0}
            {@const night = townOf(group.first)}
            <p class="cut">
              New stint starts here ·
              <button
                type="button"
                class="join"
                aria-label={`Join back stint ${group.number}`}
                onclick={() => joinBack(index)}
              >
                ✕ join back
              </button>
              {#if night !== null}<span class="with">and {night.name} goes with it</span>{/if}
            </p>
          {/if}
          <div class="stint">
            <input
              type="text"
              maxlength="60"
              aria-label={`Name of stint ${group.number}`}
              placeholder={`Stint ${group.number}`}
              bind:value={draft[index].name}
            />
            {#if group.total_min !== null}
              <span class="total" aria-live="polite">
                stint total {minutesText(group.total_min)}
              </span>
            {/if}
          </div>
          <ol aria-label={group.name}>
            {#each rowsOf(group) as row (row)}
              <li>
                {#if row > group.first && row >= 2 && !rows[row]?.added_by_planner}
                  <button type="button" class="add-cut" onclick={() => cutAt(row)}>
                    + Start new stint here
                  </button>
                {/if}
                <div class="row">
                  <StopRow
                    stop={rows[row]}
                    disc={discText(row, rows.length)}
                    figures={layout.figures(row)}
                  />
                  {#if rows[row]?.added_by_planner}
                    <span class="tools">
                      {#if townLookup}
                        <button
                          type="button"
                          class="tool"
                          aria-label={`Pick another town for stint ${group.number}`}
                          disabled={busy || asking !== null}
                          onclick={() => askTowns(row + 1)}
                        >
                          <TripIcons name="place" />
                        </button>
                      {/if}
                      <button
                        type="button"
                        class="tool"
                        aria-label={`Remove ${rows[row].name} from stint ${group.number}`}
                        disabled={busy}
                        onclick={() => removeTown(row)}
                      >
                        <TripIcons name="bin" />
                      </button>
                    </span>
                  {/if}
                </div>
              </li>
            {/each}
          </ol>
          {#if index + 1 < layout.groups.length}
            {@const cutRow = layout.groups[index + 1].first}
            {@const ending = group.number}
            {@const town = townOf(cutRow)}
            {@const answer = answers[cutRow]}
            {#if answer !== undefined && answer !== 'none'}
              {@const towns = offered(answer, town)}
              <div class="towns">
                {#if answer.problem}
                  <p>{answer.problem}</p>
                {:else if towns.length === 0}
                  <p>{town === null ? NO_TOWN_NEAR : NO_OTHER_TOWN_NEAR}</p>
                {:else}
                  <ol aria-label={`Towns near the end of stint ${ending}`}>
                    {#each towns as one (one.name)}
                      <li>
                        <button
                          type="button"
                          class="pick"
                          aria-label={`Add ${one.name} to stint ${ending}`}
                          disabled={busy}
                          onclick={() => addTown(cutRow, one)}
                        >
                          <TripIcons name="yes" />
                          <span>{one.name} - {Math.round(one.distance_km)} km</span>
                        </button>
                      </li>
                    {/each}
                  </ol>
                {/if}
                <button
                  type="button"
                  aria-label={`Close the towns of stint ${ending}`}
                  onclick={() => closeTowns(cutRow)}
                >
                  Close
                </button>
              </div>
            {:else if townLookup && town === null}
              {#if answer === 'none'}
                <button
                  type="button"
                  class="link"
                  aria-label={`${LINK} to stint ${ending}`}
                  disabled={asking !== null}
                  onclick={() => askTowns(cutRow)}
                >
                  {LINK}
                </button>
              {:else}
                <div class="town-question">
                  <p>{QUESTION}</p>
                  <button
                    type="button"
                    aria-label={`${LINK} to stint ${ending}`}
                    disabled={asking !== null}
                    onclick={() => askTowns(cutRow)}
                  >
                    Yes
                  </button>
                  <button
                    type="button"
                    aria-label={`No town for stint ${ending}`}
                    onclick={() => noTown(cutRow)}
                  >
                    No
                  </button>
                </div>
              {/if}
            {/if}
          {/if}
        </li>
      {/each}
    </ol>
    {#if problem}
      <p role="alert">{problem}</p>
    {/if}
    <div class="buttons">
      <button type="button" class="primary" disabled={busy} onclick={save}>Save stints</button>
      <button type="button" onclick={close} disabled={busy}>Cancel</button>
    </div>
  </Modal>
{/if}

<style>
  .opener {
    justify-self: start;
  }
  /* "Add this town": the whole line is the button, the name and the distance inside it, so the words Marco reads are
     the words he presses, and the line keeps the target height every other control of the box keeps. */
  .pick {
    display: flex;
    align-items: center;
    justify-content: flex-start;
    gap: var(--space-2);
    width: 100%;
    min-height: var(--target-min);
    text-align: left;
  }
  .rows,
  .rows ol {
    display: grid;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .rows {
    gap: var(--space-2);
  }
  li {
    display: grid;
    gap: var(--space-1);
    min-width: 0;
  }
  /* A stint's band (D448): its cut line, its name and its stops on one background, A and B alternating. */
  .band {
    padding: var(--space-1) var(--space-2) var(--space-2);
    border-radius: var(--radius-md);
  }
  .band[data-band='a'] {
    background: var(--color-band-a);
  }
  .band[data-band='b'] {
    background: var(--color-band-b);
  }
  /* A flat row with a subtle divider, as the itinerary's and the trip's rows; the row of a town the planner added
     keeps its two buttons on its right, the stop itself taking the rest of the width. */
  .row {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-1) var(--space-2);
    border-bottom: 1px solid var(--color-band-divider);
  }
  .row > :global(.stop-row) {
    flex: 1 1 auto;
    min-width: 0;
  }
  .tools {
    display: flex;
    flex: none;
    gap: var(--space-1);
  }
  .tool {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: var(--target-min);
    min-width: 0;
    padding: 0;
  }
  .band li:last-child .row {
    border-bottom: 0;
  }
  .stint {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
  .stint input {
    flex: 1 1 10rem;
    min-width: 0;
    font-weight: 600;
  }
  .total {
    font-weight: 600;
  }
  .cut {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1);
    margin: 0;
    color: var(--color-text-muted);
  }
  /* The ✕ and the words it belongs to are one control, so the line never splits them (owner's feedback 2026-12-23);
     the night that goes with the cut is its own piece, which moves whole when the line is too narrow. */
  .with {
    white-space: nowrap;
  }
  .join {
    flex: none;
    padding: 0 var(--space-2);
    white-space: nowrap;
  }
  /* The question at the end of a stint, and the towns it answers, under the last stop of that stint. */
  .town-question,
  .towns {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    color: var(--color-text-muted);
  }
  .towns ol {
    gap: 0;
  }
  /* The small link a no leaves at the end of the stint: words, not a button face, and still a 44 px target. */
  .link {
    justify-self: start;
    min-width: 0;
    padding: 0 var(--space-1);
    border: 0;
    background: none;
    color: var(--color-accent);
    font-size: var(--text-sm);
    text-align: left;
    text-decoration: underline;
  }
  .add-cut {
    justify-self: start;
    margin-top: var(--space-1);
    border-style: dashed;
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
  p {
    margin: 0;
  }
</style>
