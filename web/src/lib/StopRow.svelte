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
  // sentence in its title; D460), and on the right the figures, "total" in bold over the parts line.
  // Two layouts, one per kind of row: a stop whose road was never read keeps the row of every plan before the surface
  // figures, a grid of three tracks on one line with the name cut with "…"; a stop that carries the unpaved and the
  // unknown km of its road gets the wrapping row (.with-surface), because those figures need the width of the whole
  // line: they sit beside the name while both fit and take a line of their own when they do not, so the name is never
  // cut to make room for them. Which layout a row gets follows from the stop, never from how wide its text happens to
  // be drawn. The parts line names what the stop's time is made of instead of adding
  // it up (owner decision 2026-12-14): "drive D" on every row, then " · trail T" on a trail or a trail driven back,
  // then " · visit V" when Marco stays. No detail line under the name: the km are in the route's totals and the GPX.
  import { durationText, minutesText } from './duration';
  import { surfaceKmText } from './surfaceKm';
  import type { StopFigures } from './stintLayout';

  /** A town the planner added at a stint cut (D11, D37): the one mark that tells it from a stop Marco entered. */
  const PLANNER_MARK = 'added by the planner';
  const PLANNER_LINE = 'The planner added this town for the night at the end of the stint';

  /** The second figure line: the parts of the stop's time and of the surface of its road, in the words the owner
   * chose. Each part is drawn on its own, so a narrow screen breaks the line between two parts and never inside a
   * figure; the line the rider reads is the parts joined by " · ". */
  function partsOf(parts: StopFigures, stop: PlanStop): string[] {
    const said = [`drive ${durationText(parts.drive_s)}`];
    if (parts.trail_s !== null) said.push(`trail ${durationText(parts.trail_s)}`);
    if (parts.visit_s !== null) said.push(`visit ${durationText(parts.visit_s)}`);
    return [...said, ...surfaceParts(stop)];
  }

  /** The surface of the road into the stop (D586, D587, acceptance 9): both figures on every stop whose drive was
   * read, 0 as 0, so the rider sees that the road was read and not that the figure is missing. A stop with no drive
   * of its own, and every stop of a plan that read no road, keep neither figure; the card's own line says so. */
  function surfaceParts(stop: PlanStop): string[] {
    const said = [];
    if (stop.leg_unpaved_m != null)
      said.push(`${surfaceKmText(stop.leg_unpaved_m / 1000)} unpaved`);
    if (stop.leg_unknown_m != null)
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
  /** Whether this row carries the surface of its road, which decides the layout of the row (0 km is a figure too). */
  const withSurface = $derived(surfaceParts(stop).length > 0);
</script>

<span class="stop-row" class:with-surface={withSurface}>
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
      <span class="parts">
        {#each partsOf(figures, stop) as part, index (part)}{index > 0 ? ' · ' : ''}<span
            class="part"
          >
            {part}
          </span>{/each}
      </span>
    </span>
  {/if}
</span>

<style>
  /* The row of a plan that read no road: three tracks on one line, as every plan drew it before the surface figures. */
  .stop-row {
    display: grid;
    grid-template-columns: 1.75rem minmax(0, 1fr) auto;
    align-items: center;
    gap: var(--space-3);
    min-height: 2.75rem;
    white-space: nowrap;
    overflow-wrap: normal;
  }
  /* The row of a stop that carries the surface of its road: the figures sit beside the name while both fit and wrap
   * to a line of their own when they do not, which leaves the name the whole row (the examination of 2027-01-01). */
  .stop-row.with-surface {
    display: flex;
    flex-wrap: wrap;
    column-gap: var(--space-3);
  }
  /* The line gives the name its room; the name's own text never asks the page for more, so a long name cuts itself
   * instead of making the panel wider than the screen (the examination of 2027-01-01, a name of 57 letters). */
  .with-surface .main {
    flex: 1 1 6rem;
    width: 0;
  }
  .with-surface .figures {
    flex: 0 1 auto;
    margin-left: auto;
  }
  /* Only where the figures may wrap: the line breaks between two figures, never inside one. */
  .with-surface .parts {
    white-space: normal;
  }
  .part {
    white-space: nowrap;
  }
  /* The trip's type tile colours (TripRow): a trail green, a place blue. */
  .disc {
    flex: none;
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
