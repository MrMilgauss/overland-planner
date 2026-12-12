<script lang="ts">
  // Choose changes of the Road map screen (slice 12d, D559, D561): the regions after the change, each marked Kept,
  // Removing, Adding or "Replaced by <region>" with its Remove or Undo (the last region left is never offered for
  // removal), "Add a region" beside them, the one line saying why regions are replaced, and the sticky change bar with
  // Discard and "Review changes". Whether a region contains or lies inside another is the planner's answer to the search
  // (D561); nothing here asks the planner for a preview or a plan: the page does, on "Review changes".
  import type { CatalogueRegion } from './api';
  import RegionSearch from './RegionSearch.svelte';
  import { sizeText } from './roadMapView';
  import type { Mark, RegionDraft } from './roadMapDraft';

  let { draft, discard, review }: { draft: RegionDraft; discard: () => void; review: () => void } =
    $props();

  // The draft is a plain object: each change of it bumps `version`, which the rows and the bar are read after.
  let version = $state(0);
  const seen = <T,>(read: () => T): T => {
    void version;
    return read();
  };
  const rows = $derived(seen(() => draft.rows()));
  const keys = $derived(seen(() => draft.keys()));
  const replaced = $derived(seen(() => draft.replacedLine()));
  const barText = $derived(seen(() => draft.barText()));
  const changed = $derived(seen(() => draft.hasChanges()));

  function changing(change: () => void): void {
    change();
    version += 1;
  }

  // A result shown before the changes moved on may already be in them: it is not added twice.
  function add(region: CatalogueRegion): void {
    if (keys.includes(region.key)) return;
    changing(() => draft.add({ ...region, bytes: region.bytes ?? 0 }));
  }

  const MARK_WORDS: Record<Mark['kind'], string> = {
    kept: 'Kept',
    removing: 'Removing',
    adding: 'Adding',
    replaced: 'Replaced by',
  };
  const markText = (mark: Mark): string =>
    mark.kind === 'replaced' ? `Replaced by ${mark.by}` : MARK_WORDS[mark.kind];
</script>

<section class="choose" aria-label="Choose changes">
  <div class="columns">
    <div>
      <h2>Regions after the change</h2>
      <ul aria-label="Regions after the change">
        {#each rows as row (row.region.key)}
          <li class={row.mark.kind}>
            <span class="where">
              <span class="name">{row.region.name}</span>
              <span class="size">{sizeText(row.region.bytes)}</span>
            </span>
            <span class="mark">{markText(row.mark)}</span>
            {#if row.canRemove}
              <button
                type="button"
                aria-label={`Remove ${row.region.name}`}
                onclick={() => changing(() => draft.remove(row.region.key))}
              >
                Remove
              </button>
            {:else if row.canUndo}
              <button
                type="button"
                aria-label={`Undo ${row.region.name}`}
                onclick={() => changing(() => draft.undo(row.region.key))}
              >
                Undo
              </button>
            {/if}
          </li>
        {/each}
      </ul>
      {#if replaced}
        <p class="why">{replaced}</p>
      {/if}
    </div>
    <section aria-label="Add a region">
      <h2>Add a region</h2>
      <RegionSearch draft={keys} {add} />
    </section>
  </div>

  <section class="bar" aria-label="Change bar">
    <p>{barText}</p>
    <div class="buttons">
      <button type="button" onclick={discard}>Discard</button>
      <button type="button" class="primary" disabled={!changed} onclick={review}>
        Review changes
      </button>
    </div>
  </section>
</section>

<style>
  .columns {
    display: grid;
    gap: var(--space-4);
  }
  @media (min-width: 900px) {
    .columns {
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      align-items: start;
    }
  }
  h2 {
    margin: var(--space-4) 0 var(--space-2);
  }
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
    gap: var(--space-2);
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  .where {
    display: flex;
    flex: 1 1 10rem;
    flex-wrap: wrap;
    gap: var(--space-2);
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .size {
    color: var(--color-text-muted);
  }
  .mark {
    padding: 0 var(--space-2);
    border-radius: var(--radius-pill);
    font-size: var(--text-sm);
    color: var(--color-text-muted);
  }
  .removing .mark,
  .replaced .mark {
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
  }
  .removing .name,
  .replaced .name {
    text-decoration: line-through;
  }
  .adding .mark {
    background: var(--color-info-bg);
    color: var(--color-info-fg);
  }
  .why {
    margin: var(--space-2) 0;
    color: var(--color-text-muted);
  }
  .bar {
    position: sticky;
    bottom: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
    margin-top: var(--space-4);
    padding: var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-bg);
  }
  .bar p {
    margin: 0;
    font-weight: 600;
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
  button {
    min-height: var(--target-min);
  }
</style>
