<script lang="ts">
  // "Split into stints" (D428, sketch v5 D423): the button in the route card's row (D441; "Split into stints" with no stints,
  // "Edit stints" with some) opens a modal over the page. The stops are the itinerary's own cards (StopCard), read-only,
  // with the figure block of the stints being edited (StintLayout); between two rows "+ Start new stint here", none right
  // after the Start (D427); on a cut "New stint starts here · ✕ join back". Each stint has a name ("Stint n" until typed)
  // and its "stint total", live, in a polite live region. Cancel, Close and Escape call nothing and discard; "Save
  // stints" sends one PUT with the version the dialog opened with. On success the dialog closes and the page takes the
  // answer (`onstints`); a refusal's sentence stays in the dialog. On stints_changed the run is read again: the dialog
  // then shows the stints stored, and the page has them too. On stints_not_latest the page reads its runs again
  // (`onnewer`), so Your route is the newest route, and the dialog then shows that route's stints (D438).
  import Modal from './Modal.svelte';
  import StopCard, { discText } from './StopCard.svelte';
  import { StintLayout, WHOLE_ROUTE, stintsOf } from './stintLayout';
  import { durationText } from './duration';
  import {
    failureText,
    PlannerError,
    readPlanRun,
    saveStints,
    type PlanStop,
    type RunStints,
  } from './api';

  let {
    runId,
    stops,
    stints,
    own = [],
    onstints,
    onnewer,
  }: {
    runId: string;
    stops: PlanStop[];
    /** The run's stints as the page last read them. */
    stints: RunStints;
    /** The positions (1-based) of the trails driven in Marco's own duration. */
    own?: number[];
    /** The stints the planner now holds for the run: saved, or read again after a refusal. */
    onstints: (stints: RunStints) => void;
    /** A newer route exists: the page reads its runs again, as after a plan, and then passes the newest route in. */
    onnewer: () => Promise<void>;
  } = $props();

  type Draft = { starts_at: number; name: string };

  let open = $state(false);
  let draft = $state<Draft[]>([]);
  let version = 0; // the version the dialog opened with (or read again)
  let problem = $state('');
  let busy = $state(false);

  const layout = $derived(
    new StintLayout(
      stops,
      draft.map(({ starts_at }) => ({ starts_at, name: null })),
    ),
  );

  function edit(from: RunStints): void {
    const items = from.items.length > 0 ? from.items : WHOLE_ROUTE;
    draft = items.map(({ starts_at, name }) => ({ starts_at, name: name ?? '' }));
    version = from.version;
  }

  function show(): void {
    edit(stints);
    problem = '';
    open = true;
  }

  function close(): void {
    if (busy) return;
    open = false;
  }

  /** The stint (0-based) whose first row is `row`; -1 when `row` is inside a stint. */
  const startingAt = (row: number): number => draft.findIndex((cut) => cut.starts_at === row);

  function cutAt(row: number): void {
    const at = draft.findIndex((cut) => cut.starts_at > row);
    const index = at === -1 ? draft.length : at;
    draft = [...draft.slice(0, index), { starts_at: row, name: '' }, ...draft.slice(index)];
  }

  function joinBack(index: number): void {
    draft = draft.filter((_, at) => at !== index);
  }

  async function save(): Promise<void> {
    if (busy) return;
    busy = true;
    problem = '';
    const items = draft.map(({ starts_at, name }) => ({ starts_at, name: name.trim() || null }));
    try {
      const saved = await saveStints(runId, version, items);
      busy = false;
      open = false;
      onstints(saved);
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

<button type="button" class="opener" aria-haspopup="dialog" onclick={show}
  >{stints.items.length > 0 ? 'Edit stints' : 'Split into stints'}</button
>

{#if open}
  <Modal title="Split into stints" onclose={close}>
    <ol class="rows" aria-label="Stops">
      {#each stops as stop, row (row)}
        {@const index = startingAt(row)}
        {@const group = index === -1 ? undefined : layout.groups[index]}
        <li>
          {#if group}
            {#if index > 0}
              <p class="cut">
                New stint starts here ·
                <button
                  type="button"
                  class="join"
                  aria-label={`Join back stint ${group.number}`}
                  onclick={() => joinBack(index)}>✕</button
                > join back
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
              {#if group.total_s !== null}
                <span class="total" aria-live="polite"
                  >stint total {durationText(group.total_s)}</span
                >
              {/if}
            </div>
          {:else if row >= 2}
            <button type="button" class="add-cut" onclick={() => cutAt(row)}
              >+ Start new stint here</button
            >
          {/if}
          <div class="card">
            <StopCard
              {stop}
              disc={discText(row, stops.length)}
              own={own.includes(row + 1)}
              figures={layout.figures(row)}
            />
          </div>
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
  .rows {
    display: grid;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: grid;
    gap: var(--space-2);
    min-width: 0;
  }
  .card {
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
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
  .join {
    padding: 0 var(--space-2);
  }
  .add-cut {
    justify-self: start;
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
