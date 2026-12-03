<script lang="ts">
  // "⚠ N" on Your route's title row (D441, D444: sketch v7; read "Check before you go, N"): amber, absent when there is
  // nothing to check; it opens "Check before you go", one box per thing that applies, in this order: Not fully
  // optimised (why, from the run's own reason, with "Search again", which plans again ignoring the earlier answer and
  // says the stints will be cleared), the roads not confirmed (the run's count, the itinerary marks them
  // "Unconfirmed"), the import warnings of the items in the plan ("{name}: {text}", D394), and the straight-line
  // estimate of a run on the offline road map (D267). N is the number of boxes.
  import Modal from './Modal.svelte';
  import { clearedLine } from './stintLayout';
  import type { NotFullyOptimised, PlanRunDetail } from './api';

  let {
    run,
    stints,
    onsearchagain,
  }: {
    run: PlanRunDetail;
    /** How many stints the run has: Search again clears them. */
    stints: number;
    /** Plan again, ignoring the earlier answer (a reused run would give back the same order). */
    onsearchagain: () => void;
  } = $props();

  const BETTER = 'A better order may exist.';
  const WHY: Record<NotFullyOptimised, string> = {
    time_limit: `The planner hit its time limit. ${BETTER}`,
    optimizer_failed: `The optimizer failed before it finished. ${BETTER}`,
    stopped: `The planning was stopped early. ${BETTER}`,
  };
  const ESTIMATE = 'Road legs are straight-line guesses, not real roads.';
  const UNCONFIRMED = 'Shown as "Unconfirmed" on their stops in the itinerary.';

  const uid = $props.id();
  let open = $state(false);

  const why = $derived(run.not_fully_optimised ? WHY[run.not_fully_optimised] : undefined);
  const unconfirmed = $derived(run.report?.unconfirmed_legs ?? 0);
  const warnings = $derived(run.report?.warnings ?? []);
  const count = $derived(
    [why !== undefined, unconfirmed > 0, warnings.length > 0, run.estimate === true].filter(Boolean)
      .length,
  );
  const cleared = $derived(clearedLine(stints));

  function searchAgain(): void {
    open = false;
    onsearchagain();
  }
</script>

{#if count > 0}
  <button
    type="button"
    class="check"
    aria-haspopup="dialog"
    aria-label={`Check before you go, ${count}`}
    onclick={() => (open = true)}><span aria-hidden="true">⚠</span> {count}</button
  >
{/if}

{#if open}
  <Modal title="Check before you go" onclose={() => (open = false)}>
    {#if why}
      <section class="box" role="group" aria-labelledby={`${uid}-optimised`}>
        <h3 id={`${uid}-optimised`}>Not fully optimised</h3>
        <p>{why}</p>
        <div class="again">
          <button type="button" onclick={searchAgain}>Search again</button>
          {#if cleared}
            <span class="cleared">{cleared}</span>
          {/if}
        </div>
      </section>
    {/if}
    {#if unconfirmed > 0}
      <section class="box" role="group" aria-labelledby={`${uid}-unconfirmed`}>
        <h3 id={`${uid}-unconfirmed`}>
          {unconfirmed}
          {unconfirmed === 1 ? 'road' : 'roads'} not confirmed
        </h3>
        <p>{UNCONFIRMED}</p>
      </section>
    {/if}
    {#if warnings.length > 0}
      <section class="box" role="group" aria-labelledby={`${uid}-warnings`}>
        <h3 id={`${uid}-warnings`}>Import warnings</h3>
        <ul>
          {#each warnings as warning, at (at)}
            <li>{warning.name}: {warning.text}</li>
          {/each}
        </ul>
      </section>
    {/if}
    {#if run.estimate}
      <section class="box" role="group" aria-labelledby={`${uid}-estimate`}>
        <h3 id={`${uid}-estimate`}>Straight-line estimate</h3>
        <p>{ESTIMATE}</p>
      </section>
    {/if}
  </Modal>
{/if}

<style>
  .check {
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
    border-color: var(--color-warning-fg);
    font-weight: 600;
  }
  .box {
    display: grid;
    gap: var(--space-1);
    padding: var(--space-2) var(--space-3);
    border-left: 3px solid var(--color-warning-fg);
    background: var(--color-warning-bg);
    overflow-wrap: anywhere;
  }
  h3,
  p {
    margin: 0;
  }
  h3 {
    font-size: var(--text-base);
    font-weight: 700;
  }
  ul {
    display: grid;
    gap: var(--space-1);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .again {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
    margin-top: var(--space-1);
  }
  .cleared {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
</style>
