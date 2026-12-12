<script lang="ts">
  // The box "Roads the planner remembers" on the Road map screen (D356, D363): the total in its sub line, one 44 px row
  // per trip with known roads (the name cut with CutName, "{n} roads", a bin that turns in place into "Forget?" with yes
  // and "Keep them"), and "Forget all", confirmed in place. After a forget the box says what went and reads the rows
  // again; a refusal (409 while a plan is being made) is the planner's own message, and nothing is forgotten. While a
  // forget is on its way every control of the box is disabled; when the rows cannot be read again, none are shown.
  // Since slice 12d (D559) the box is a panel closed on opening, its title with the number of roads, apart from the
  // regions.
  import { onMount } from 'svelte';
  import CutName from './CutName.svelte';
  import { countText } from './planState';
  import {
    failureText,
    forgetAllRoads,
    forgetTripRoads,
    readKnownRoads,
    type KnownRoads,
  } from './api';

  let known = $state<KnownRoads | undefined>();
  let unreadable = $state(false);
  let asking = $state<string | undefined>(); // the trip whose bin asks "Forget?"
  let askingAll = $state(false);
  let busy = $state(false);
  let done = $state('');
  let refusal = $state('');

  /** "1 road", "{n} roads": the box's one way of counting roads. */
  const roadsText = (n: number): string => `${countText(n)} ${n === 1 ? 'road' : 'roads'}`;

  async function read(): Promise<void> {
    try {
      known = await readKnownRoads();
      unreadable = false;
    } catch {
      known = undefined; // no old rows under what went
      unreadable = true;
    }
  }

  async function forget(trip: { project_id: string; name: string } | undefined): Promise<void> {
    busy = true;
    done = '';
    refusal = '';
    try {
      const { forgotten } = trip ? await forgetTripRoads(trip.project_id) : await forgetAllRoads();
      await read(); // the rows and what went are shown together
      done = trip ? `Forgot ${roadsText(forgotten)} of ${trip.name}` : 'Forgot every road';
    } catch (error) {
      refusal = failureText(error);
    }
    stopAsking();
    busy = false;
  }

  /** The one question open at a time: a trip's "Forget?", "Forget all", or none. */
  function stopAsking(): void {
    asking = undefined;
    askingAll = false;
  }

  onMount(() => void read());
</script>

<section class="box" aria-label="Roads the planner remembers">
  <details>
    <summary>
      <h2>Roads the planner remembers{known ? ` · ${countText(known.roads)}` : ''}</h2>
    </summary>
    {#if known}
      <p class="sub">
        {roadsText(known.roads)} between stops, kept so that planning again is quick. Forget them if a
        route looks wrong after the roads changed.
      </p>
      {#if known.trips.length > 0}
        <ul aria-label="Trips with known roads">
          {#each known.trips as trip (trip.project_id)}
            <li class="row">
              <CutName name={trip.name} />
              {#if asking === trip.project_id}
                <span class="ask">
                  <span>Forget?</span>
                  <button
                    type="button"
                    class="icon danger"
                    aria-label={`Yes, forget the roads of ${trip.name}`}
                    disabled={busy}
                    onclick={() => forget(trip)}
                  >
                    ✓
                  </button>
                  <button
                    type="button"
                    class="icon"
                    aria-label="Keep them"
                    disabled={busy}
                    onclick={() => (asking = undefined)}
                  >
                    ✕
                  </button>
                </span>
              {:else}
                <span class="count">{roadsText(trip.roads)}</span>
                <button
                  type="button"
                  class="icon"
                  aria-label={`Forget the roads of ${trip.name}`}
                  disabled={busy}
                  onclick={() => {
                    stopAsking();
                    asking = trip.project_id;
                  }}
                >
                  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                    <path
                      d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                    />
                  </svg>
                </button>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
      {#if known.roads > 0}
        <div class="all">
          {#if askingAll}
            <span>
              {known.roads === 1 ? 'Forget 1 road?' : `Forget all ${roadsText(known.roads)}?`}
            </span>
            <button type="button" class="danger" disabled={busy} onclick={() => forget(undefined)}>
              Yes
            </button>
            <button type="button" disabled={busy} onclick={() => (askingAll = false)}>No</button>
          {:else}
            <button
              type="button"
              class="danger"
              disabled={busy}
              onclick={() => {
                stopAsking();
                askingAll = true;
              }}
            >
              Forget all
            </button>
          {/if}
        </div>
      {/if}
    {:else if unreadable}
      <p class="sub">The planner could not say which roads it remembers.</p>
    {/if}
    {#if done}
      <p role="status">{done}</p>
    {/if}
    {#if refusal}
      <p role="alert">{refusal}</p>
    {/if}
  </details>
</section>

<style>
  .box {
    margin: var(--space-4) 0;
    padding: var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  summary {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-height: 2.75rem;
    list-style: none;
    cursor: pointer;
  }
  summary::before {
    content: '▸';
    color: var(--color-text-muted);
  }
  details[open] > summary::before {
    content: '▾';
  }
  summary::-webkit-details-marker {
    display: none;
  }
  h2 {
    display: inline;
    margin: 0;
    font-size: var(--text-lg);
  }
  p {
    margin: var(--space-2) 0;
  }
  .sub {
    color: var(--color-text-muted);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  /* One line, 44 px, whatever the width: nothing in a row wraps or grows (owner feedback, D357). */
  .row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    align-items: center;
    gap: var(--space-2);
    box-sizing: border-box; /* the bottom border inside the 44 px */
    height: 44px;
    overflow: hidden;
    white-space: nowrap;
    border-bottom: 1px solid var(--color-border);
  }
  .ask {
    display: flex;
    grid-column: 2 / 4;
    align-items: center;
    gap: var(--space-1);
  }
  .count {
    color: var(--color-text-muted);
  }
  .icon {
    display: inline-grid;
    place-items: center;
    width: 40px;
    height: 40px;
    padding: 0;
  }
  .all {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }
</style>
