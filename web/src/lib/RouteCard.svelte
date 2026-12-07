<script lang="ts">
  // Your route (D286, D441; D444, sketch Your route v7), laid out as Your trip: the title row "Your route" with, on the
  // right, the amber '⚠ N' (CheckDialog) and the stints button (D428); the summary "{km} · {time}" in bold with the
  // status beside it, and one muted line of the parts "Road … · Off-road … · stops … · N stints" (a run stored before
  // the totals has the status only); the itinerary (the children); at the bottom the main action full width, as Build
  // the trip's 'Plan the route': Export GPX (an older run's too, D208), or when out of date 'Plan the route' with, under
  // it, that the stints will be cleared (D428) and Export GPX as a secondary (D259), also on a Previous route once the
  // trip changed since the failed run (D337). Under Couldn't plan the status reads 'Previous route'. No Edit trip: the
  // step '1 Build the trip' goes back to the trip.
  // An earlier plan (`old`, D503, D504 2) is the same card read-only: "Plan of {when}", the dashed line that it is an
  // earlier plan, no status and no change box, its own '⚠ N' without Search again, the Back action as the main action
  // and Export GPX as a secondary. 'History' sits in the title row whenever the panel offers it.
  import type { Snippet } from 'svelte';
  import ChangeBox from './ChangeBox.svelte';
  import CheckDialog from './CheckDialog.svelte';
  import StatusBadge from './StatusBadge.svelte';
  import type { PlanLook } from './planState';
  import { planWhen } from './planWhen';
  import type { PlanRunDetail, Stint } from './api';
  import { durationText } from './duration';
  import { legKmText } from './legKm';
  import { clearedLine, stintsText } from './stintLayout';

  let {
    run,
    look,
    previous = false,
    exportUrl,
    onplan,
    stoppedWithoutRun = false,
    stints = [],
    onreoptimise = () => {},
    stintsControl,
    history,
    old,
    children,
  }: {
    run: PlanRunDetail;
    /** The status of the plan: the badge of the summary, but for a previous route. */
    look: PlanLook;
    previous?: boolean;
    /** The export address of this run; undefined while a job is active. */
    exportUrl: string | undefined;
    /** Plan again; offered as the main action when the route is out of date. */
    onplan?: () => void;
    /** The last plan ended with no run: over an out-of-date route the card says so (D359). */
    stoppedWithoutRun?: boolean;
    /** The stints of the run on show (D426). */
    stints?: Stint[];
    /** Plan again ignoring the earlier answer: Search again in the Check dialog. */
    onreoptimise?: () => void;
    /** The stints button ('Split into stints' / 'Edit stints') and its dialog, in the title row. */
    stintsControl?: Snippet;
    /** The History button, in the title row, when the panel offers it. */
    history?: Snippet;
    /** An earlier plan, read-only: the Back action's words and what it does. */
    old?: { back: string; onback: () => void };
    /** The itinerary, between the summary and the main action. */
    children?: Snippet;
  } = $props();

  const totals = $derived(run.totals ?? null);
  // What changed since the last ready route, on Your route fresh or out of date (D502, D513 7); not on the previous
  // route under Couldn't plan.
  const changes = $derived(previous || old ? null : (run.changes ?? null));
  const outOfDate = $derived(!old && look.state === 'stale');
  const planOffered = $derived(outOfDate && onplan !== undefined);
  const parts = $derived.by((): string => {
    if (!totals) return '';
    const line = [
      `Road ${legKmText(totals.road_km)} ${durationText(totals.road_s)}`,
      `Off-road ${legKmText(totals.offroad_km)} ${durationText(totals.offroad_s)}`,
    ];
    if (totals.stop_s) line.push(`stops ${durationText(totals.stop_s)}`);
    if (stints.length > 0) line.push(stintsText(stints.length));
    return line.join(' · ');
  });
</script>

{#snippet status()}
  {#if old}{:else if previous}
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
{/snippet}

<div class="route">
  <div class="bar">
    <h3 id="route-heading">
      {old ? `Plan of ${run.created_at ? planWhen(run.created_at) : ''}` : 'Your route'}
    </h3>
    <span class="tools">
      <CheckDialog {run} stints={stints.length} onsearchagain={old ? undefined : onreoptimise} />
      {#if !old}{@render stintsControl?.()}{/if}
      {@render history?.()}
    </span>
  </div>
  {#if old}
    <p class="ro">An earlier plan, read-only. Its trip may differ from today's.</p>
  {/if}
  {#if totals}
    <div class="summary" role="group" aria-label="Totals">
      <p class="headline">
        <strong>{legKmText(totals.total_km)} · {durationText(totals.total_s)}</strong>
        {@render status()}
      </p>
      <p class="parts">{parts}</p>
    </div>
  {:else}
    <p class="headline">{@render status()}</p>
  {/if}
  {#if outOfDate && stoppedWithoutRun}
    <p class="stopped">
      The plan stopped before a new route was found. Your route below is from before the last
      changes.
    </p>
  {/if}
  {#if changes}
    <ChangeBox {changes} />
  {/if}
  {@render children?.()}
  {#if old}
    <div class="main-action">
      <button type="button" class="primary" onclick={old.onback}>{old.back}</button>
      {#if exportUrl}
        <a class="button" href={exportUrl}>Export GPX</a>
      {/if}
    </div>
  {:else if planOffered || exportUrl}
    <div class="main-action">
      {#if planOffered}
        <button type="button" class="primary" onclick={onplan}>Plan the route</button>
        {#if stints.length > 0}
          <p class="cleared">{clearedLine(stints.length)}</p>
        {/if}
      {/if}
      {#if exportUrl}
        <a class={planOffered ? 'button' : 'button primary'} href={exportUrl}>Export GPX</a>
      {/if}
    </div>
  {/if}
</div>

<style>
  .route {
    display: grid;
    gap: var(--space-2);
  }
  /* The title row, as Your trip's (TripList): the heading left, its buttons right. */
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
  }
  h3 {
    margin: var(--space-2) 0;
  }
  .tools {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
  }
  p {
    margin: 0;
  }
  .headline {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1) var(--space-2);
  }
  .headline strong {
    font-size: var(--text-lg);
  }
  /* An earlier plan, read-only (sketch v1 section 4): a dashed, muted line under the title row. */
  .ro {
    padding: var(--space-2) var(--space-3);
    border: 1px dashed var(--color-text-muted);
    border-radius: var(--radius-md);
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .parts,
  .cleared {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .main-action {
    gap: var(--space-2);
  }
</style>
