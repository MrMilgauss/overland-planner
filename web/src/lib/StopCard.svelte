<script module lang="ts">
  /** The stop's number as the map has it: S for the Start, E for the End, else the position + 1. */
  export function discText(row: number, count: number): string {
    if (row === 0) return 'S';
    return row === count - 1 ? 'E' : String(row + 1);
  }
</script>

<script lang="ts">
  // One stop as a card (D423, D428), shared by the Itinerary (inside its step button) and the stints dialog (read-only):
  // the disc, the name, the type word, the road and trail lines, and the figure block, "total" in bold on top-right and
  // "this stop" under it. The card is a size container: when the card itself is narrow (a phone, a side panel, the
  // dialog) the figures wrap under the name, whatever the width of the window; never a two-column table.
  import type { PlanStop } from './api';
  import { durationText } from './duration';
  import { legKmText } from './legKm';
  import type { StopFigures } from './stintLayout';

  let {
    stop,
    disc,
    own = false,
    figures = undefined,
  }: {
    stop: PlanStop;
    /** The stop's number as the map has it: S, E or the position + 1. */
    disc: string;
    /** A trail driven in Marco's own duration: "set by you" (D392). */
    own?: boolean;
    figures?: StopFigures | undefined;
  } = $props();

  const TYPE_TEXTS: Record<PlanStop['type'], string> = {
    track: 'Trail',
    poi: 'Place',
    retrace: 'Back the same way',
  };

  /** `seconds` is null for a run stored before the per-stop columns (05-07), and absent in an older answer still. */
  function distanceAndTime(km: number, seconds: number | null | undefined): string {
    return seconds == null ? legKmText(km) : `${legKmText(km)}, ${durationText(seconds)}`;
  }
</script>

<span class="stop-card">
  <span class="row">
    <span class="disc">{disc}</span>
    <span class="body">
      <span class="name">{stop.name}</span>
      <span class="type"
        >{TYPE_TEXTS[stop.type]}{#if stop.visit_s}, visit {durationText(stop.visit_s)}{/if}</span
      >
      {#if stop.type === 'retrace'}
        <span class="line unconfirmed">Unconfirmed: {stop.reason}</span>
        {#if stop.track_km != null}
          <span class="line">{distanceAndTime(stop.track_km, stop.offroad_s)} off-road</span>
        {/if}
      {/if}
      {#if stop.leg_confidence === 'unconfirmed'}
        <span class="line unconfirmed">Unconfirmed: {stop.leg_reason}</span>
      {/if}
      {#if stop.leg_km !== null}
        <span class="line">Road {distanceAndTime(stop.leg_km, stop.leg_s)}</span>
      {/if}
      {#if stop.type !== 'retrace' && stop.track_km != null}
        <span class="line"
          >Trail {distanceAndTime(stop.track_km, stop.offroad_s)} off-road{own
            ? ', set by you'
            : ''}</span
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
</span>

<style>
  .stop-card {
    display: block;
    container: stop-card / inline-size;
    overflow-wrap: anywhere;
  }
  .row {
    display: flex;
    gap: var(--space-3);
    align-items: flex-start;
  }
  .disc {
    display: inline-flex;
    flex: none;
    align-items: center;
    justify-content: center;
    min-width: 1.75rem;
    height: 1.75rem;
    padding: 0 var(--space-1);
    border-radius: var(--radius-pill);
    background: var(--color-accent);
    color: var(--color-on-accent);
    font-weight: 700;
    box-sizing: border-box;
  }
  .body {
    flex: 1 1 auto;
    min-width: 0;
  }
  .figures {
    display: grid;
    flex: none;
    margin-left: auto;
    text-align: right;
    white-space: nowrap;
  }
  .this-stop {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  /* A narrow card (its own width, not the window's): the figures sit under the stop's name (D428). */
  @container stop-card (max-width: 24rem) {
    .row {
      flex-wrap: wrap;
    }
    .figures {
      flex: 1 0 100%;
      box-sizing: border-box;
      margin-left: 0;
      padding-left: calc(1.75rem + var(--space-3));
      text-align: left;
    }
  }
  .name {
    font-weight: 600;
  }
  .type {
    margin-left: var(--space-2);
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .line {
    display: block;
    color: var(--color-text-muted);
  }
  .unconfirmed {
    color: var(--color-warning-fg);
  }
</style>
