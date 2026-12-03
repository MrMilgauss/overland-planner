<script lang="ts">
  // The first route card (D286): the status, the totals large with the road and off-road split beside them, each with an
  // edge mark in the map's own line colour (a run stored before the totals has a card without numbers), and one row of
  // buttons that wraps on a phone (D441): 'Plan the route' when out of date, Export GPX (an older run's too, D208), the
  // stints button (D428), Edit trip and the amber '⚠ Check N' (CheckDialog). Out of date: 'Plan the route' is the main
  // action and Export GPX stays, secondary (D259), also on a Previous route once the trip changed since the failed run
  // (D337). Under Couldn't plan the older ready run's card is headed 'Previous route'. A route with stints says
  // '· N stints' after its total time, and beside its 'Plan the route' that planning again clears them (D428).
  import type { Snippet } from 'svelte';
  import CheckDialog from './CheckDialog.svelte';
  import StatusBadge from './StatusBadge.svelte';
  import type { PlanLook } from './planState';
  import type { PlanRunDetail, Stint } from './api';
  import { durationText } from './duration';
  import { legKmText } from './legKm';
  import { ROAD_COLOUR, TRACK_COLOUR } from './runMap';
  import { clearedLine, stintsText } from './stintLayout';

  let {
    run,
    look,
    previous = false,
    exportUrl,
    onedit,
    onplan,
    stoppedWithoutRun = false,
    stints = [],
    onreoptimise = () => {},
    stintsControl,
  }: {
    run: PlanRunDetail;
    /** The status of the plan: the badge of the card, but for a previous route. */
    look: PlanLook;
    previous?: boolean;
    /** The export address of this run; undefined while a job is active. */
    exportUrl: string | undefined;
    onedit: () => void;
    /** Plan again; offered as the main action when the route is out of date. */
    onplan?: () => void;
    /** The last plan ended with no run: over an out-of-date route the card says so (D359). */
    stoppedWithoutRun?: boolean;
    /** The stints of the run on show (D426). */
    stints?: Stint[];
    /** Plan again ignoring the earlier answer: Search again in the Check dialog. */
    onreoptimise?: () => void;
    /** The stints button ('Split into stints' / 'Edit stints') and its dialog, in the row of buttons. */
    stintsControl?: Snippet;
  } = $props();

  const totals = $derived(run.totals ?? null);
  const outOfDate = $derived(look.state === 'stale');
  const planOffered = $derived(outOfDate && onplan !== undefined);
</script>

<div class="card">
  <div class="pills">
    {#if previous}
      <StatusBadge tone="success" fill="filled" glyph="✓" label="Previous route" />
    {:else}
      <StatusBadge
        tone={look.role}
        fill={look.fill}
        glyph={look.glyph}
        label={look.label}
        data-plan-state={look.state}
      />
    {/if}
  </div>
  {#if outOfDate && stoppedWithoutRun}
    <p class="stopped">
      The plan stopped before a new route was found. Your route below is from before the last
      changes.
    </p>
  {/if}
  {#if totals}
    <dl class="figures" aria-label="Totals">
      <div class="whole">
        <dt>Total</dt>
        <dd class="total">{legKmText(totals.total_km)}</dd>
        <dd class="total">{durationText(totals.total_s)}</dd>
        {#if stints.length > 0}
          <dd class="stints">· {stintsText(stints.length)}</dd>
        {/if}
      </div>
      <div class="part" style:border-left-color={ROAD_COLOUR}>
        <dt>Road</dt>
        <dd>{legKmText(totals.road_km)}</dd>
        <dd>{durationText(totals.road_s)}</dd>
      </div>
      <div class="part" style:border-left-color={TRACK_COLOUR}>
        <dt>Off-road</dt>
        <dd>{legKmText(totals.offroad_km)}</dd>
        <dd>{durationText(totals.offroad_s)}</dd>
      </div>
    </dl>
    {#if totals.stop_s}
      <p class="stops">The total includes stops {durationText(totals.stop_s)}</p>
    {/if}
  {/if}
  <div class="actions">
    {#if planOffered}
      <button type="button" class="primary" onclick={onplan}>Plan the route</button>
      {#if stints.length > 0}
        <span class="cleared">{clearedLine(stints.length)}</span>
      {/if}
    {/if}
    {#if exportUrl}
      <a class={planOffered ? 'button' : 'button primary'} href={exportUrl}>Export GPX</a>
    {/if}
    {@render stintsControl?.()}
    <button type="button" onclick={onedit}>Edit trip</button>
    <CheckDialog {run} stints={stints.length} onsearchagain={onreoptimise} />
  </div>
</div>

<style>
  .stops {
    margin: 0;
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .card {
    display: grid;
    gap: var(--space-3);
    padding: var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  .pills,
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
  }
  .stopped {
    margin: 0;
  }
  .figures {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--space-2) var(--space-3);
    margin: 0;
  }
  .figures dd,
  .figures dt {
    margin: 0;
  }
  .whole {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-3);
    align-items: baseline;
  }
  .whole dt {
    flex-basis: 100%;
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .total {
    font-size: var(--text-2xl);
    font-weight: 700;
    line-height: 1.1;
  }
  .stints {
    font-size: var(--text-lg);
    font-weight: 600;
  }
  .cleared {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .part {
    display: grid;
    gap: var(--space-1);
    padding-left: var(--space-2);
    border-left: 4px solid;
  }
  .part dt {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .part dd {
    font-weight: 600;
  }
</style>
