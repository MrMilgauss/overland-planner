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
  // Export GPX is a button (D524, D537): without stints it downloads the whole trip at once, reading "Preparing the
  // file…" while it waits; with stints it opens the export list (ExportDialog). A refusal is a red line under it.
  import type { Snippet } from 'svelte';
  import ChangeBox from './ChangeBox.svelte';
  import CheckDialog from './CheckDialog.svelte';
  import EarlierPlanNote from './EarlierPlanNote.svelte';
  import ExportDialog from './ExportDialog.svelte';
  import StatusBadge from './StatusBadge.svelte';
  import { cornerNotes, cornersText, type PlanLook } from './planState';
  import { storedPlanWhen } from './planWhen';
  import { downloadGpx, failureText, type PlanRunDetail, type Stint } from './api';
  import { durationText } from './duration';
  import { legKmText } from './legKm';
  import { surfaceKmText } from './surfaceKm';
  import { clearedLine, stintsText } from './stintText';
  import { townsAdded } from './stintLayout';

  /** What a plan that kept no surface at all says, so an older plan still reads (owner 2026-12-30). */
  const NO_SURFACE_LINE =
    'On the roads: this plan did not record unpaved km. Plan again to see them.';
  /** The same plan on a map whose tileset carries no list of unknown surfaces: no plan made on that map can record
   * the figures, so asking for another plan would send the rider in a circle (host, 2027-01-01, from the
   * examination). It names the one thing that helps, in the words of the dialog's own refusal. */
  const NO_LIST_LINE =
    'On the roads: unpaved km not known. Update the road map first: this map does not say which surfaces are unknown.';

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
    mapListsSurfaces = undefined,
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
    /** Whether the serving map says which surfaces are unknown, as the page read it; undefined while it has not read
     * it, and then a plan with no figures reads as an older plan. */
    mapListsSurfaces?: boolean | undefined;
    /** The itinerary, between the summary and the main action. */
    children?: Snippet;
  } = $props();

  const totals = $derived(run.totals ?? null);
  // What changed since the last ready route, on Your route fresh or out of date (D502, D513 7); not on the previous
  // route under Couldn't plan.
  const changes = $derived(previous || old ? null : (run.changes ?? null));
  const outOfDate = $derived(!old && look.state === 'stale');
  // Planning again clears the nights the planner added at the cuts with the stints (D6), so the line names both.
  const towns = $derived(townsAdded(run.stops));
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

  // The surface of the roads of the whole plan, under the parts (D586, D587, owner 2026-12-30): the unpaved km and
  // the km nobody could check, 0 as 0 so the rider sees that the plan read its roads. A plan that read no road at
  // all says so, which every plan stored before this was kept does; on a map with no list of unknown surfaces it
  // asks for the map update instead, because no new plan on that map would record the figures either.
  const surface = $derived.by((): string => {
    if (!totals) return '';
    const unpaved = totals.unpaved_km ?? null;
    const unknown = totals.unknown_km ?? null;
    if (unpaved === null || unknown === null)
      return mapListsSurfaces === false ? NO_LIST_LINE : NO_SURFACE_LINE;
    return `On the roads: ${surfaceKmText(unpaved)} unpaved · ${surfaceKmText(unknown)} surface unknown`;
  });

  // What a Most corners route cost and bought, under the parts of the totals (D33); nothing for any other goal.
  const corners = $derived(cornersText(run.corners));
  // What the rider must read about his extra-time limit, each sentence on its own line under that figures line (D68).
  const notes = $derived(cornerNotes(run.corners));

  let preparing = $state(false);
  let refusal = $state('');
  /** The address of the whole trip while the export list is open (outside the sticky main action, D521). */
  let listing = $state<string | undefined>();

  async function exportGpx(href: string): Promise<void> {
    refusal = '';
    if (stints.length > 0) {
      listing = href;
      return;
    }
    preparing = true;
    try {
      await downloadGpx(href);
    } catch (error) {
      refusal = failureText(error);
    } finally {
      preparing = false;
    }
  }
</script>

{#snippet exportAction(href: string, primary: boolean)}
  <button
    type="button"
    class={primary ? 'primary' : undefined}
    disabled={preparing}
    onclick={() => exportGpx(href)}
  >
    {preparing ? 'Preparing the file…' : 'Export GPX'}
  </button>
  {#if refusal}
    <p role="alert">{refusal}</p>
  {/if}
{/snippet}

{#snippet cornerNoteLines()}
  {#each notes as note (note)}
    <p class="corner-note">{note}</p>
  {/each}
{/snippet}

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
      {old ? `Plan of ${storedPlanWhen(run.created_at)}` : 'Your route'}
    </h3>
    <span class="tools">
      <CheckDialog {run} stints={stints.length} onsearchagain={old ? undefined : onreoptimise} />
      {#if !old}{@render stintsControl?.()}{/if}
      {@render history?.()}
    </span>
  </div>
  {#if old}
    <EarlierPlanNote />
  {/if}
  {#if totals}
    <div class="summary" role="group" aria-label="Totals">
      <p class="headline">
        <strong>{legKmText(totals.total_km)} · {durationText(totals.total_s)}</strong>
        {@render status()}
      </p>
      <p class="parts">{parts}</p>
      <p class="parts">{surface}</p>
      {#if corners}
        <p class="parts">{corners}</p>
      {/if}
      {@render cornerNoteLines()}
    </div>
  {:else}
    <p class="headline">{@render status()}</p>
    {#if corners}
      <p class="parts">{corners}</p>
    {/if}
    {@render cornerNoteLines()}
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
        {@render exportAction(exportUrl, false)}
      {/if}
    </div>
  {:else if planOffered || exportUrl}
    <div class="main-action">
      {#if planOffered}
        <button type="button" class="primary" onclick={onplan}>Plan the route</button>
        {#if stints.length > 0}
          <p class="cleared">{clearedLine(stints.length, towns)}</p>
        {/if}
      {/if}
      {#if exportUrl}
        {@render exportAction(exportUrl, !planOffered)}
      {/if}
    </div>
  {/if}
  {#if listing}
    <ExportDialog {run} {stints} wholeTrip={listing} onclose={() => (listing = undefined)} />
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
  /* Each sentence of the extra-time limit on its own line under the figures line (D68). */
  .parts,
  .corner-note,
  .cleared {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .main-action {
    gap: var(--space-2);
  }
</style>
