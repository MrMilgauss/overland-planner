<script lang="ts">
  // "⚠ N" on Your route's title row (D441, D444: sketch v7; read "Check before you go, N"): amber, absent when there is
  // nothing to check; it opens "Check before you go", one box per thing that applies, in this order: Not fully
  // optimised (why, from the run's own reason, with "Search again", which plans again ignoring the earlier answer and
  // says the stints will be cleared), the roads to check on the ground (every stop with a `check`, retraces included,
  // in route order: its disc, name and the planner's sentence; D460), the import warnings of the items in the plan
  // ("{name}: {text}", D394), and the straight-line estimate of a run on the offline road map (D267). N is the number
  // of boxes.
  import Modal from './Modal.svelte';
  import { discKind, discText } from './StopRow.svelte';
  import { clearedLine } from './stintText';
  import { townsAdded } from './stintLayout';
  import type { NotFullyOptimised, PlanRunDetail } from './api';

  let {
    run,
    stints,
    onsearchagain,
  }: {
    run: PlanRunDetail;
    /** How many stints the run has: Search again clears them. */
    stints: number;
    /** Plan again, ignoring the earlier answer (a reused run would give back the same order); absent on an earlier
     * plan, read-only, which offers no Search again (D503). */
    onsearchagain?: () => void;
  } = $props();

  const BETTER = 'A better order may exist.';
  const WHY: Record<NotFullyOptimised, string> = {
    time_limit: `The planner hit its time limit. ${BETTER}`,
    optimizer_failed: `The optimizer failed before it finished. ${BETTER}`,
    stopped: `The planning was stopped early. ${BETTER}`,
  };
  const ESTIMATE = 'Road legs are straight-line guesses, not real roads.';
  const MAYBE =
    'The planner found no open road for these. They may be fine, or not drivable at all.';

  const uid = $props.id();
  let open = $state(false);

  const why = $derived(run.not_fully_optimised ? WHY[run.not_fully_optimised] : undefined);
  /** The stops to check, in route order, each with its disc as the map has it. */
  const toCheck = $derived(
    run.stops.flatMap((stop, row) =>
      stop.check
        ? [
            {
              disc: discText(row, run.stops.length),
              kind: discKind(stop),
              name: stop.name,
              sentence: stop.check.sentence,
            },
          ]
        : [],
    ),
  );
  const warnings = $derived(run.report?.warnings ?? []);
  const count = $derived(
    [why !== undefined, toCheck.length > 0, warnings.length > 0, run.estimate === true].filter(
      Boolean,
    ).length,
  );
  // Search again plans again, so it clears the nights the planner added at the cuts with the stints (D6): the same
  // sentence as the plan panel and the route card, read off this run's own stops.
  const cleared = $derived(clearedLine(stints, townsAdded(run.stops)));

  function searchAgain(): void {
    open = false;
    onsearchagain?.();
  }
</script>

{#if count > 0}
  <button
    type="button"
    class="check"
    aria-haspopup="dialog"
    aria-label={`Check before you go, ${count}`}
    onclick={() => (open = true)}
  >
    <span aria-hidden="true">⚠</span>
    {count}
  </button>
{/if}

{#if open}
  <Modal title="Check before you go" onclose={() => (open = false)}>
    {#if why}
      <section class="box" role="group" aria-labelledby={`${uid}-optimised`}>
        <h3 id={`${uid}-optimised`}>Not fully optimised</h3>
        <p>{why}</p>
        {#if onsearchagain}
          <div class="again">
            <button type="button" onclick={searchAgain}>Search again</button>
            {#if cleared}
              <span class="cleared">{cleared}</span>
            {/if}
          </div>
        {/if}
      </section>
    {/if}
    {#if toCheck.length > 0}
      <section class="box" role="group" aria-labelledby={`${uid}-check`}>
        <h3 id={`${uid}-check`}>
          {toCheck.length}
          {toCheck.length === 1 ? 'road' : 'roads'} to check on the ground
        </h3>
        <ul>
          {#each toCheck as road, at (at)}
            <li class="road">
              <span class="disc" data-kind={road.kind}>{road.disc}</span>
              <span><strong>{road.name}</strong> {road.sentence}</span>
            </li>
          {/each}
        </ul>
        <p class="muted">{MAYBE}</p>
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
  .road {
    display: grid;
    grid-template-columns: 1.5rem minmax(0, 1fr);
    gap: var(--space-2);
    align-items: start;
  }
  /* The stop row's disc (StopRow): a trail green, a place blue. */
  .disc {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.5rem;
    height: 1.5rem;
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
  .muted {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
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
