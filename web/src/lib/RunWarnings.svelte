<script lang="ts">
  // The Warnings section of Your route (D394, owner sketch D402): closed, its title with an amber count, one line
  // "{name}: {text}" per open import warning of the items in this plan; absent when there are none, and for a run
  // stored before warnings (null).
  import type { RunWarning } from './api';

  let { warnings }: { warnings: RunWarning[] | null | undefined } = $props();

  const shown = $derived(warnings ?? []);
</script>

{#if shown.length > 0}
  <details class="warnings" aria-label="Warnings">
    <summary>
      Warnings
      <span
        class="count"
        aria-label={`${shown.length} ${shown.length === 1 ? 'warning' : 'warnings'}`}
        >{shown.length}</span
      >
    </summary>
    <ul>
      {#each shown as warning, at (at)}
        <li>{warning.name}: {warning.text}</li>
      {/each}
    </ul>
  </details>
{/if}

<style>
  .warnings {
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  summary {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-height: 2.75rem;
    font-weight: 600;
    cursor: pointer;
  }
  .count {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 1.5rem;
    height: 1.5rem;
    padding: 0 var(--space-1);
    box-sizing: border-box;
    border-radius: var(--radius-pill);
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
    border: 1px solid var(--color-warning-fg);
    font-size: var(--text-sm);
  }
  ul {
    display: grid;
    gap: var(--space-2);
    margin: var(--space-2) 0 0;
    padding: 0;
    list-style: none;
    overflow-wrap: anywhere;
  }
</style>
