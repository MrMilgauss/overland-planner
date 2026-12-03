<script module lang="ts">
  /** The stop's number as the map has it: S for the Start, E for the End, else the position + 1. */
  export function discText(row: number, count: number): string {
    if (row === 0) return 'S';
    return row === count - 1 ? 'E' : String(row + 1);
  }
</script>

<script lang="ts">
  // One stop as a flat row (D444, sketch Your route v7), shared by the Itinerary (inside its step button) and the stints
  // dialog (read-only), so a stop looks the same everywhere: the disc (S, the number, E) coloured as the trip's type tile
  // (a trail or a retrace green, a place blue), the name on one line cut with "…" (the full name in its title), a small
  // amber "Unconfirmed" tag when the stop's road is unconfirmed (the planner's reason in its title), and on the right
  // the figures, "total" in bold over "this stop", on every width (the name never wraps, so nothing has to). No detail
  // line under the name: the road, trail and visit figures are in the route's totals and the GPX.
  import type { PlanStop } from './api';
  import { durationText } from './duration';
  import type { StopFigures } from './stintLayout';

  let {
    stop,
    disc,
    figures = undefined,
  }: {
    stop: PlanStop;
    /** The stop's number as the map has it: S, E or the position + 1. */
    disc: string;
    figures?: StopFigures | undefined;
  } = $props();

  const kind = $derived(stop.type === 'poi' ? 'place' : 'trail');
  /** A retrace is always unconfirmed (driven backwards); a road leg when the planner says so. */
  const reasons = $derived(
    [
      stop.type === 'retrace' ? (stop.reason ?? '') : undefined,
      stop.leg_confidence === 'unconfirmed' ? (stop.leg_reason ?? '') : undefined,
    ].filter((reason): reason is string => reason !== undefined),
  );
</script>

<span class="stop-row">
  <span class="disc" data-kind={kind}>{disc}</span>
  <span class="main">
    <span class="name" title={stop.name}>{stop.name}</span>
    {#if reasons.length > 0}
      <span class="unconfirmed" title={reasons.filter(Boolean).join('; ') || undefined}
        >Unconfirmed</span
      >
    {/if}
  </span>
  {#if figures}
    <span class="figures">
      <strong class="total">total {durationText(figures.total_s)}</strong>
      <span class="this-stop">this stop {durationText(figures.this_stop_s)}</span>
    </span>
  {/if}
</span>

<style>
  .stop-row {
    display: grid;
    grid-template-columns: 1.75rem minmax(0, 1fr) auto;
    align-items: center;
    gap: var(--space-3);
    min-height: 2.75rem;
    white-space: nowrap;
    overflow-wrap: normal;
  }
  /* The trip's type tile colours (TripRow): a trail green, a place blue. */
  .disc {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-sizing: border-box;
    width: 1.75rem;
    height: 1.75rem;
    border-radius: var(--radius-pill);
    background: var(--color-info-bg);
    color: var(--color-info-fg);
    font-size: var(--text-sm);
    font-weight: 700;
  }
  .disc[data-kind='trail'] {
    background: var(--color-success-bg);
    color: var(--color-success-fg);
  }
  .main {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-width: 0;
  }
  .name {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    font-weight: 600;
  }
  .unconfirmed {
    flex: none;
    padding: 0 var(--space-1);
    border: 1px solid var(--color-warning-fg);
    border-radius: var(--radius-sm);
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
    font-size: 0.75rem;
    font-weight: 600;
  }
  .figures {
    display: grid;
    text-align: right;
    line-height: 1.25;
  }
  .this-stop {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
</style>
