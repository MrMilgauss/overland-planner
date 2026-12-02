<script lang="ts">
  // The stops of a plan run as steps, in order (FR-6.1, D286): each a button (44 px) with the stop's number as the map
  // has it (the itinerary position + 1; S and E for the Start and the End), the name, the type word (Trail, Place; a
  // retrace reads 'Back the same way' and keeps the planner's reason), the road leg, a trail's length and off-road
  // time ("set by you" when it is Marco's own), a place's visit, and the Unconfirmed warning of a reason. The
  // cumulative km and the entry and exit coordinates are in the step's title, and in the GPX. A run stored before the
  // per-stop columns shows only what it has. The page holds the selected stop: a press tells it, and a stop picked on
  // the map scrolls its step into view. Each stop but the Start has a figure block (D423, D428): "total" in bold, its
  // own time below (StopCard, shared with the stints dialog), wrapping under the name when the card is narrow; with stints, each stint starts with its heading. The figures
  // are StintLayout's.
  import type { PlanStop, Point, Stint } from './api';
  import { durationText } from './duration';
  import { legKmText } from './legKm';
  import StopCard from './StopCard.svelte';
  import { StintLayout, headingText } from './stintLayout';

  let {
    stops,
    selected = undefined,
    own = [],
    stints = [],
    onselect,
  }: {
    stops: PlanStop[];
    /** The stints of the run (D426); none shows no headings. */
    stints?: Stint[];
    /** The positions (1-based) of the trails driven in Marco's own duration: marked "set by you" (D392). */
    own?: number[];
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

  function disc(position: number): string {
    if (position === 0) return 'S';
    return position === stops.length - 1 ? 'E' : String(position + 1);
  }

  function titleOf(stop: PlanStop): string {
    const parts = [];
    if (stop.cumulative_km != null)
      parts.push(`Cumulative ${distanceAndTime(stop.cumulative_km, stop.cumulative_s)}`);
    if (stop.entry && stop.exit)
      parts.push(`${coordinates(stop.entry)} -> ${coordinates(stop.exit)}`);
    return parts.join('. ');
  }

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

<ol aria-label="Itinerary">
  {#each stops as stop, position (position)}
    {@const group = stints.length > 0 ? layout.startingAt(position) : undefined}
    <li>
      {#if group}
        <h3 class="stint">{headingText(group)}</h3>
      {/if}
      <button
        type="button"
        class="step"
        aria-current={selected === position + 1 ? 'step' : undefined}
        title={titleOf(stop) || undefined}
        bind:this={buttons[position + 1]}
        onclick={() => press(position + 1)}
      >
        <StopCard
          {stop}
          disc={disc(position)}
          own={own.includes(position + 1)}
          figures={layout.figures(position)}
        />
      </button>
    </li>
  {/each}
</ol>

<style>
  ol {
    display: grid;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    min-width: 0;
  }
  .step {
    display: block;
    box-sizing: border-box;
    width: 100%;
    min-width: 44px;
    min-height: 44px;
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
    color: var(--color-text);
    text-align: left;
  }
  .step[aria-current='step'] {
    border-color: var(--color-accent);
    box-shadow: inset 0 0 0 2px var(--color-accent);
  }
  .stint {
    margin: var(--space-2) 0 var(--space-1);
    font-size: var(--text-base);
    overflow-wrap: anywhere;
  }
</style>
