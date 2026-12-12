<script lang="ts">
  // The step bar of the Road map screen (slice 12d, D559): the five phases in order, the current one marked; after a
  // rebuild that was not applied the last step reads "Not applied". The steps are words, not buttons: each phase is
  // reached by its own action.
  import { phaseSteps, type RoadMapPhase } from './roadMapView';

  let { phase }: { phase: RoadMapPhase } = $props();
</script>

<nav aria-label="Road map steps">
  <ol>
    {#each phaseSteps(phase) as step (step.label)}
      <li class:current={step.current} aria-current={step.current ? 'step' : undefined}>
        {step.label}
      </li>
    {/each}
  </ol>
</nav>

<style>
  ol {
    display: flex;
    gap: var(--space-1);
    margin: 0 0 var(--space-3);
    padding: 0;
    list-style: none;
  }
  li {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 2.75rem;
    border-bottom: 3px solid var(--color-border);
    color: var(--color-text-muted);
    font-size: var(--text-sm);
    text-align: center;
    overflow-wrap: anywhere;
  }
  li.current {
    border-bottom-color: var(--color-accent);
    color: var(--color-text);
    font-weight: 700;
  }
</style>
