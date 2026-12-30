<script module lang="ts">
  import type { PlanStop } from './api';

  /** The stop's number as the map has it: S for the Start, E for the End, else the position + 1. */
  export function discText(row: number, count: number): string {
    if (row === 0) return 'S';
    return row === count - 1 ? 'E' : String(row + 1);
  }

  /** The disc's colour as the trip's type tile: a trail or a retrace green, a place blue. */
  export function discKind(stop: Pick<PlanStop, 'type'>): 'place' | 'trail' {
    return stop.type === 'poi' ? 'place' : 'trail';
  }
</script>

<script lang="ts">
  // One stop as a flat row (D444, sketch Your route v7), shared by the Itinerary (inside its step button) and the stints
  // dialog (read-only), so a stop looks the same everywhere: the disc (S, the number, E) coloured as the trip's type tile
  // (a trail or a retrace green, a place blue), the name on one line cut with "…" (the full name in its title), a small
  // amber tag when the planner asks to check the road on the ground (its short `check.tag`, never wrapped, the whole
  // sentence in its title; D460), and on the right the figures, "total" in bold over the parts line, on every width
  // (the name never wraps, so nothing has to). The parts line names what the stop's time is made of instead of adding
  // it up (owner decision 2026-12-14): "drive D" on every row, then " · trail T" on a trail or a trail driven back,
  // then " · visit V" when Marco stays. No detail line under the name: the km are in the route's totals and the GPX.
  import { durationText, minutesText } from './duration';
  import { surfaceKmText } from './surfaceKm';
  import type { StopFigures } from './stintLayout';

  /** A town the planner added at a stint cut (D11, D37): the one mark that tells it from a stop Marco entered. */
  const PLANNER_MARK = 'added by the planner';
  const PLANNER_LINE = 'The planner added this town for the night at the end of the stint';

  /** The second figure line: the parts of the stop's time, in the words the owner chose, joined by " · ". */
  function partsLine(parts: StopFigures, stop: PlanStop): string {
    const said = [`drive ${durationText(parts.drive_s)}`];
    if (parts.trail_s !== null) said.push(`trail ${durationText(parts.trail_s)}`);
    if (parts.visit_s !== null) said.push(`visit ${durationText(parts.visit_s)}`);
    return [...said, ...surfaceParts(stop)].join(' · ');
  }

  /** The surface of the road into the stop (D586, D587): each figure only where there are metres to name, so a road
   * read as paved from end to end adds nothing to the row. The whole plan always names both in its totals. */
  function surfaceParts(stop: PlanStop): string[] {
    const said = [];
    if (stop.leg_unpaved_m) said.push(`${surfaceKmText(stop.leg_unpaved_m / 1000)} unpaved`);
    if (stop.leg_unknown_m)
      said.push(`${surfaceKmText(stop.leg_unknown_m / 1000)} surface unknown`);
    return said;
  }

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

  const kind = $derived(discKind(stop));
</script>

<span class="stop-row">
  <span class="disc" data-kind={kind}>{disc}</span>
  <span class="main">
    <span class="name" title={stop.name}>{stop.name}</span>
    {#if stop.added_by_planner}
      <span class="planner" title={PLANNER_LINE}>{PLANNER_MARK}</span>
    {/if}
    {#if stop.check}
      <span class="tag" title={stop.check.sentence}>{stop.check.tag}</span>
    {/if}
  </span>
  {#if figures}
    <span class="figures">
      <strong class="total">total {minutesText(figures.total_min)}</strong>
      <span class="parts">{partsLine(figures, stop)}</span>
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
  /* The mark of a town the planner added: small, grey and never wrapped, so the row keeps its one line. */
  .planner {
    flex: none;
    white-space: nowrap;
    color: var(--color-text-muted);
    font-size: 0.75rem;
  }
  .tag {
    flex: none;
    white-space: nowrap;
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
  .parts {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
</style>
