<script lang="ts">
  // Review (slice 12d, D559, D574; US-27, US-31): the changes as "+" and "−" lines (a replaced region "inside" the one
  // that replaces it), the map after them, then the planner's download size, time and planning pause for exactly these
  // changes, and that the current map keeps working until the switch; for "Refresh map data", the same regions with
  // fresh map data. There is no size limit (D574): only a day that already has a map, or a Pi without the helper,
  // refuses, and then "Apply now" is not offered. When: "Now" or "Tonight" at a time; the main button says which. The
  // planner's figures are only worded here; the choice is handed to the page as the UTC instant, or null for now.
  import type { ChangePreview, RoadMapLimits } from './api';
  import {
    minutesText,
    resultLine,
    reviewLines,
    sizeText,
    tonightAt,
    whenText,
  } from './roadMapView';

  let {
    summary,
    regionCount,
    refresh = false,
    insideOf = {},
    limits,
    serverOffsetMinutes,
    apply,
    back,
  }: {
    summary: ChangePreview;
    /** How many regions the map holds after the change; null for a refresh of a map whose regions are unknown. */
    regionCount: number | null;
    /** "Refresh map data": the same regions, fresh map data; "Cancel" in place of "Back to changes". */
    refresh?: boolean;
    /** A removed region's key to the name of the added region it is inside. */
    insideOf?: Record<string, string>;
    limits: RoadMapLimits;
    serverOffsetMinutes: number;
    apply: (startAt: string | null) => void;
    back: () => void;
  } = $props();

  let tonight = $state(false);
  let time = $state('02:00');

  const startAt = $derived(tonight ? tonightAt(time) : null);
  const refusal = $derived(
    limits.next_rebuild_from
      ? `The next rebuild can start from ${whenText(limits.next_rebuild_from, serverOffsetMinutes)}.`
      : !limits.rebuilds_set_up
        ? "Rebuilds aren't set up on the Pi yet"
        : '',
  );
</script>

<section aria-label="Review">
  <h2>Review</h2>
  {#if refresh}
    <p class="figure">
      {regionCount === null ? 'Same regions' : `Same ${regionCount} regions`}, fresh map data
    </p>
  {:else}
    <ul aria-label="Changes">
      {#each reviewLines(summary, insideOf) as line (line)}
        <li>{line}</li>
      {/each}
    </ul>
    <p class="figure">{resultLine(regionCount ?? 0, summary.total_bytes)}</p>
  {/if}
  <p>Download {sizeText(summary.total_bytes)}</p>
  <p>Takes about {minutesText(summary.estimate.total_minutes)}</p>
  <p>Planning is paused about {minutesText(summary.estimate.pause_minutes)}, near the end only</p>
  <p class="muted">Your current map keeps working until the switch to the new one.</p>
  {#if summary.not_linked_note}
    <p role="status">{summary.not_linked_note}</p>
  {/if}

  {#if refusal}
    <p role="alert">{refusal}</p>
  {:else}
    <fieldset>
      <legend>When</legend>
      <label class="choice">
        <input type="radio" name="when" checked={!tonight} onchange={() => (tonight = false)} />
        Now
      </label>
      <label class="choice">
        <input type="radio" name="when" checked={tonight} onchange={() => (tonight = true)} />
        Tonight
      </label>
      {#if tonight}
        <label class="choice">
          Start time
          <input type="time" bind:value={time} />
        </label>
        {#if startAt}
          <p>Starts at {whenText(startAt, serverOffsetMinutes)}</p>
        {/if}
      {/if}
    </fieldset>
  {/if}
  <div class="actions">
    {#if !refusal}
      <button
        type="button"
        class="primary"
        disabled={tonight && startAt === null}
        onclick={() => apply(startAt)}
      >
        {tonight ? `Schedule for ${time}` : 'Apply now'}
      </button>
    {/if}
    <button type="button" onclick={back}>{refresh ? 'Cancel' : 'Back to changes'}</button>
  </div>
</section>

<style>
  section {
    margin: var(--space-4) 0;
    padding: var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  h2 {
    margin: 0 0 var(--space-2);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    overflow-wrap: anywhere;
  }
  p {
    margin: var(--space-2) 0;
  }
  .figure {
    font-weight: 600;
  }
  .muted {
    color: var(--color-text-muted);
  }
  fieldset {
    margin: var(--space-3) 0;
    padding: 0;
    border: 0;
  }
  legend {
    padding: 0;
    font-weight: 600;
  }
  .choice {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    min-height: var(--target-min);
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }
  [role='alert'] {
    padding: var(--space-2) var(--space-3);
    border-radius: var(--radius-sm);
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
  }
</style>
