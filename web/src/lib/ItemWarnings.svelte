<script lang="ts">
  // An item's open import warnings in its details (D393, owner sketch D402): each in an amber box with Dismiss, which
  // takes it off the row's icon and out of the next route.
  import type { ItemWarning } from './api';

  let {
    warnings,
    ondismiss,
  }: { warnings: ItemWarning[]; ondismiss: (warningId: number) => Promise<void> } = $props();
</script>

{#if warnings.length === 0}
  <p class="empty">No warnings.</p>
{:else}
  <ul>
    {#each warnings as warning (warning.id)}
      <li>
        <span>{warning.text}</span>
        <button type="button" onclick={() => ondismiss(warning.id)}>Dismiss</button>
      </li>
    {/each}
  </ul>
{/if}

<style>
  ul {
    display: grid;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--color-warning-fg);
    border-radius: var(--radius-sm);
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
  }
  span {
    flex: 1 1 12rem;
    overflow-wrap: anywhere;
  }
  .empty {
    margin: 0;
    color: var(--color-text-muted);
  }
</style>
