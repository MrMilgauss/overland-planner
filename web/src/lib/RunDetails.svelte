<script lang="ts">
  // The engine's details of a ready run (D285), behind one closed Details at the end of Your route: its number, the
  // provider line, the objective, the planner's own lines verbatim and in its order, and Re-optimise when the plan was
  // reused. The web neither parses nor rewords a line (D211). It is closed again whenever another run is shown. The
  // Roads row comes from the run's own counts (D353): a run stored before they were counted has none. Re-optimise also
  // starts a new run, so it says too that the run's stints will be cleared (D428).
  import type { PlanRunDetail } from './api';
  import { planRunLabel, roadsLine } from './planState';
  import { clearedLine, stintsOf } from './stintLayout';

  let { run, onreoptimise }: { run: PlanRunDetail; onreoptimise: () => void } = $props();

  const roadsRow = $derived(roadsLine(run));
  const cleared = $derived(clearedLine(stintsOf(run).items.length));
</script>

{#key run.id}
  <details>
    <summary>Details</summary>
    <div class="body">
      <p class="run">{planRunLabel(run.number)}</p>
      {#if run.provider_header}
        <p class="provider">{run.provider_header}</p>
      {/if}
      {#if run.objective_label}
        <p class="objective">{run.objective_label}</p>
      {/if}
      {#if roadsRow}
        <p class="roads">Roads: {roadsRow}</p>
      {/if}
      {#each run.messages ?? [] as message, index (index)}
        <p class="message">{message}</p>
      {/each}
      {#if run.memo_hit}
        <div class="reoptimise">
          <button type="button" onclick={onreoptimise}>Re-optimise (ignore previous result)</button>
          {#if cleared}
            <span class="cleared">{cleared}</span>
          {/if}
        </div>
      {/if}
    </div>
  </details>
{/key}

<style>
  details {
    padding-top: var(--space-2);
  }
  summary {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-height: var(--target-min);
    padding: 0 var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    color: var(--color-accent);
    cursor: pointer;
    list-style: none;
  }
  summary::-webkit-details-marker {
    display: none;
  }
  /* The empty alternative text keeps the glyph out of the accessible name ("Details"). */
  summary::before {
    content: '\25b8' / '';
  }
  details[open] > summary::before {
    content: '\25be' / '';
  }
  .body {
    display: grid;
    gap: var(--space-1);
    justify-items: start;
    padding-bottom: var(--space-2);
  }
  p {
    margin: 0;
  }
  .reoptimise {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
  }
  .cleared {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .run {
    font-weight: 600;
  }
</style>
