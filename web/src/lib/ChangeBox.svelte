<script lang="ts">
  // What changed since the last ready route (D495, D502, D513 3), on Your route between the summary and the itinerary:
  // a softly tinted box, the muted line "Since your route of {when}", the signed total in bold ("−29.8 km · −1h29", a
  // part reading 0.0 km or 0h00 has no sign), the muted road / off-road line, then one 1-line row per changed stop with
  // StopRow's disc and, on the right, "added", "removed" (the name struck through on a grey disc at its old place) or
  // "was N"; "Roads to check on the ground: 2 → 3" only when both counts are known and differ; past three stop rows
  // "Show N more". Nothing changed reads the one line "No changes since your route of {when}.". Rows never wrap
  // (names cut with "…", whole in their title), as StopRow's (D444-D448).
  import type { ChangedStop, RunChanges } from './api';
  import { durationText } from './duration';
  import { legKmText } from './legKm';
  import { planWhen } from './planWhen';
  import { discKind, discText } from './StopRow.svelte';

  let {
    changes,
    now = new Date(),
  }: {
    changes: RunChanges;
    /** The time the plan names are read against (planWhen); injectable for tests. */
    now?: Date;
  } = $props();

  const FOLDED_ROWS = 3;
  const MINUS = '−';

  let unfolded = $state(false);

  const when = $derived(changes.since === null ? null : planWhen(changes.since, now));
  const heading = $derived(when === null ? 'Since your last route' : `Since your route of ${when}`);
  const unchangedLine = $derived(
    when === null ? 'No changes since your last route.' : `No changes since your route of ${when}.`,
  );
  const total = $derived(`${km(changes.total_km)} · ${time(changes.total_s)}`);
  const parts = $derived(
    `Road ${km(changes.road_km)} ${time(changes.road_s)} · ` +
      `Off-road ${km(changes.offroad_km)} ${time(changes.offroad_s)}`,
  );
  const hidden = $derived(unfolded ? 0 : Math.max(0, changes.stops.length - FOLDED_ROWS));
  const shown = $derived(changes.stops.slice(0, changes.stops.length - hidden));
  const roads = $derived(
    changes.to_check_before !== null &&
      changes.to_check_after !== null &&
      changes.to_check_before !== changes.to_check_after
      ? `Roads to check on the ground: ${changes.to_check_before} → ${changes.to_check_after}`
      : null,
  );

  /** A difference as read on screen, signed unless it reads zero. */
  function signed(value: number, text: (magnitude: number) => string): string {
    const read = text(Math.abs(value));
    if (read === text(0)) return read;
    return `${value < 0 ? MINUS : '+'}${read}`;
  }

  function km(value: number): string {
    return signed(value, legKmText);
  }

  function time(value: number): string {
    return signed(value, durationText);
  }

  /** StopRow's disc of a stop at its place in the earlier route. */
  function wasDisc(stop: ChangedStop): string {
    return discText(stop.was_row ?? 0, changes.previous_stop_count);
  }

  /** StopRow's disc: a removed stop at its old place in the earlier route. */
  function disc(stop: ChangedStop): string {
    return stop.change === 'removed' ? wasDisc(stop) : discText(stop.row ?? 0, changes.stop_count);
  }

  function what(stop: ChangedStop): string {
    return stop.change === 'moved' ? `was ${wasDisc(stop)}` : stop.change;
  }
</script>

<div class="change-box" role="group" aria-label="What changed">
  {#if changes.unchanged}
    <p class="muted one-line" title={unchangedLine}>{unchangedLine}</p>
  {:else}
    <p class="muted one-line" title={heading}>{heading}</p>
    <p class="total one-line" title={total}>{total}</p>
    <p class="muted one-line" title={parts}>{parts}</p>
    {#if shown.length > 0}
      <ul>
        {#each shown as stop (stop.item_id)}
          {@const gone = stop.change === 'removed'}
          <li class="row">
            <span class="disc" data-kind={gone ? 'gone' : discKind(stop)}>{disc(stop)}</span>
            {#if gone}
              <s class="name" title={stop.name}>{stop.name}</s>
            {:else}
              <span class="name" title={stop.name}>{stop.name}</span>
            {/if}
            <span class="what">{what(stop)}</span>
          </li>
        {/each}
      </ul>
    {/if}
    {#if hidden > 0}
      <button type="button" class="more" onclick={() => (unfolded = true)}>
        Show {hidden} more
      </button>
    {/if}
    {#if roads}
      <p class="muted one-line" title={roads}>{roads}</p>
    {/if}
  {/if}
</div>

<style>
  .change-box {
    display: grid;
    gap: var(--space-1);
    padding: var(--space-2) var(--space-3);
    border-radius: var(--radius-md);
    background: var(--color-surface);
    font-variant-numeric: tabular-nums;
  }
  p {
    margin: 0;
  }
  .muted {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .total {
    font-weight: 700;
  }
  ul {
    display: grid;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  /* One line each, as StopRow's: a 24 px disc, the name cut with "…", the word on the right. */
  .row {
    display: grid;
    grid-template-columns: 1.5rem minmax(0, 1fr) auto;
    align-items: center;
    gap: var(--space-2);
    min-height: 2.125rem;
    white-space: nowrap;
  }
  .disc {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.5rem;
    height: 1.5rem;
    border-radius: var(--radius-pill);
    background: var(--color-info-bg);
    color: var(--color-info-fg);
    font-size: 0.75rem;
    font-weight: 700;
  }
  .disc[data-kind='trail'] {
    background: var(--color-success-bg);
    color: var(--color-success-fg);
  }
  .disc[data-kind='gone'] {
    background: var(--color-border);
    color: var(--color-text-muted);
  }
  .name {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    font-weight: 600;
  }
  s.name {
    color: var(--color-text-muted);
  }
  .what {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .one-line {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .more {
    justify-self: start;
    min-height: 2.125rem;
    padding: 0;
    border: 0;
    background: none;
    color: var(--color-accent);
    font-size: var(--text-sm);
    font-weight: 600;
    cursor: pointer;
  }
</style>
