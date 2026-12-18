<script lang="ts">
  // The stops of a plan run as steps, in order (FR-6.1, D286), flat rows with dividers as the trip's list (D444): each a
  // button (44 px) holding the stop's row (StopRow, shared with the stints dialog): the disc with the stop's number as
  // the map has it (S and E for the Start and the End), the name on one line, the tag of a road to check on the ground
  // (D460), and each stop but the Start its figures, "total" in bold over the parts line (D423, D428, parts since 2026-12-14). The cumulative km and the entry and exit
  // coordinates are in the step's title, and in the GPX. The page holds the selected stop: a press tells it, and a stop
  // picked on the map scrolls its step into view. With stints, each stint is one item holding a thin group row, "{name} ·
  // N stops" on the left and "stint total X" on the right, and its stops as a nested list; two or more stints alternate
  // between two backgrounds, band A and band B, as banded rows in a table (D448). The figures are StintLayout's.
  import type { PlanStop, Point, Stint } from './api';
  import { durationText, minutesText } from './duration';
  import { legKmText } from './legKm';
  import StopRow, { discText } from './StopRow.svelte';
  import { StintLayout, bandOf, type StintGroup } from './stintLayout';
  import { headingText, stopsText } from './stintText';

  let {
    stops,
    selected = undefined,
    stints = [],
    onselect,
  }: {
    stops: PlanStop[];
    /** The stints of the run (D426); none shows no headings. */
    stints?: Stint[];
    selected?: number | undefined;
    onselect?: (stop: number) => void;
  } = $props();

  const layout = $derived(new StintLayout(stops, stints));

  let buttons: Record<number, HTMLButtonElement | undefined> = {};
  let pressed: number | undefined; // the step pressed here: the page's answer needs no scrolling

  function coordinates({ lat, lon }: Point): string {
    return `${lat.toFixed(4)}, ${lon.toFixed(4)}`;
  }

  /** `seconds` is null for a run stored before the per-stop columns (05-07), and absent in an older answer still. */
  function distanceAndTime(km: number, seconds: number | null | undefined): string {
    return seconds == null ? legKmText(km) : `${legKmText(km)}, ${durationText(seconds)}`;
  }

  function titleOf(stop: PlanStop): string {
    const parts = [];
    if (stop.cumulative_km != null)
      parts.push(`Cumulative ${distanceAndTime(stop.cumulative_km, stop.cumulative_s)}`);
    if (stop.entry && stop.exit)
      parts.push(`${coordinates(stop.entry)} -> ${coordinates(stop.exit)}`);
    return parts.join('. ');
  }

  const rowsOf = ({ first, last }: StintGroup): number[] =>
    Array.from({ length: last - first + 1 }, (_, at) => first + at);

  function press(number: number): void {
    pressed = number === selected ? undefined : number; // an unchanged selection runs no effect to reset it
    onselect?.(number);
  }

  $effect(() => {
    const stop = selected;
    if (stop === undefined) return;
    if (stop !== pressed) buttons[stop]?.scrollIntoView({ block: 'nearest' });
    pressed = undefined;
  });
</script>

{#snippet step(position: number)}
  {@const stop = stops[position]}
  <button
    type="button"
    class="step"
    aria-current={selected === position + 1 ? 'step' : undefined}
    title={titleOf(stop) || undefined}
    bind:this={buttons[position + 1]}
    onclick={() => press(position + 1)}
  >
    <StopRow {stop} disc={discText(position, stops.length)} figures={layout.figures(position)} />
  </button>
{/snippet}

<ol aria-label="Itinerary">
  {#if stints.length > 0}
    {#each layout.groups as group, index (index)}
      <li class="band" data-band={bandOf(index, layout.groups.length)}>
        <h3 class="stint" aria-label={headingText(group)}>
          <span class="stint-name">{group.name} · {stopsText(group.stops)}</span>
          {#if group.total_min !== null}
            <span>stint total {minutesText(group.total_min)}</span>
          {/if}
        </h3>
        <ol aria-label={group.name}>
          {#each rowsOf(group) as position (position)}
            <li>{@render step(position)}</li>
          {/each}
        </ol>
      </li>
    {/each}
  {:else}
    {#each [...stops.keys()] as position (position)}
      <li>{@render step(position)}</li>
    {/each}
  {/if}
</ol>

<style>
  ol {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    min-width: 0;
  }
  /* A stint's band (D448): its group row and its stops on one background, A and B alternating. */
  .band {
    margin-top: var(--space-2);
    padding: 0 var(--space-1) var(--space-1);
    border-radius: var(--radius-md);
  }
  .band[data-band='a'] {
    background: var(--color-band-a);
  }
  .band[data-band='b'] {
    background: var(--color-band-b);
  }
  .band .step {
    border-bottom-color: var(--color-band-divider);
  }
  .band li:last-child .step {
    border-bottom: 0;
  }
  /* A flat row with a divider, as the trip's rows (TripRow); the selected one is tinted, with an accent edge. */
  .step {
    display: block;
    box-sizing: border-box;
    width: 100%;
    min-width: 44px;
    min-height: 44px;
    padding: var(--space-1) var(--space-2);
    border: 0;
    border-bottom: 1px solid var(--color-border);
    border-radius: 0;
    background: transparent;
    color: var(--color-text);
    text-align: left;
  }
  .step:hover {
    background: var(--color-surface);
  }
  .step[aria-current='step'] {
    background: var(--color-surface);
    box-shadow: inset 3px 0 0 var(--color-accent);
  }
  /* A stint's group row: thin, muted, as a list's group header. */
  .stint {
    display: flex;
    justify-content: space-between;
    gap: var(--space-2);
    margin: 0;
    padding: var(--space-1) var(--space-2);
    border-bottom: 1px solid var(--color-border);
    color: var(--color-text-muted);
    font-size: var(--text-sm);
    font-weight: 600;
    white-space: nowrap;
  }
  .stint-name {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
</style>
