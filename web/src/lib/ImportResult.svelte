<script lang="ts" module>
  import type { ImportOutcome } from './api';

  /** The Add dialog's title on this step: "Added 4 trails from 3 files", "Added 1 trail". */
  export function resultTitle(outcome: ImportOutcome, files: number): string {
    const count = outcome.added.length;
    const trails = `Added ${count} ${count === 1 ? 'trail' : 'trails'}`;
    return files > 1 ? `${trails} from ${files} files` : trails;
  }
</script>

<script lang="ts">
  // The GPX result step of the Add dialog (D399, owner sketch D402): what each file brought, after the import. Per
  // trail its name with a Loop or "N warning(s)" badge, the stats line, each warning as "{file}: {warning}" and, for the
  // parts of one file, where it came from; per refused file "Not added" and its reason. Done is its only button, so
  // nothing can be added twice (D375 intent). Warnings never stop an import.
  import { climbText, durationLine, kmText } from './itemText';
  import type { Item } from './api';

  let { outcome, ondone }: { outcome: ImportOutcome; ondone: () => void } = $props();

  const fileOf = (item: Item): string => item.source_file_name ?? '';
  const partsOf = (item: Item): number =>
    outcome.added.filter((other) => fileOf(other) !== '' && fileOf(other) === fileOf(item)).length;
  const mergeable = $derived(outcome.added.some((item) => partsOf(item) > 1));

  function badge(item: Item): string {
    const count = item.warnings?.length ?? 0;
    if (count > 0) return `${count} ${count === 1 ? 'warning' : 'warnings'}`;
    return item.loop ? 'Loop' : '';
  }

  function stats(item: Item): string {
    const climb = climbText(item);
    const parts = [kmText(item.length_m ?? 0), climb === 'n/a' ? 'climb n/a' : `climb ${climb}`];
    if (item.estimated_min != null) parts.push(durationLine(item));
    return parts.join(' · ');
  }
</script>

<ul class="result">
  {#each outcome.added as item (item.id)}
    <li>
      <span class="head">
        <span class="name">{item.name}</span>{#if badge(item)}<span
            class="badge"
            class:warn={(item.warnings?.length ?? 0) > 0}
          >
            {badge(item)}
          </span>{/if}
      </span>
      <span class="stats">{stats(item)}</span>
      {#each item.warnings ?? [] as warning (warning.id)}
        <span class="warning">⚠ {fileOf(item)}: {warning.text}</span>
      {/each}
      {#if partsOf(item) > 1}
        <span class="from">from {fileOf(item)}, {item.segment_label}</span>
      {/if}
    </li>
  {/each}
  {#each outcome.refused as refused (refused.file)}
    <li class="refused">
      <span class="head">
        <span class="name">{refused.file}</span><span class="badge bad">Not added</span>
      </span>
      <span class="stats">{refused.reason}</span>
    </li>
  {/each}
</ul>
{#if mergeable}
  <p class="hint">
    Two parts of one file can be merged: tick them in the trip list and press Merge.
  </p>
{/if}
<div class="buttons">
  <button type="button" class="primary" data-autofocus onclick={ondone}>Done</button>
</div>

<style>
  .result {
    display: grid;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: grid;
    gap: 2px;
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
  .name {
    font-weight: 600;
    overflow-wrap: anywhere;
  }
  .badge {
    padding: 0 var(--space-2);
    border-radius: var(--radius-pill);
    background: var(--color-success-bg);
    color: var(--color-success-fg);
    font-size: var(--text-sm);
  }
  .badge.warn {
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
  }
  .badge.bad {
    background: var(--color-danger-bg);
    color: var(--color-danger-fg);
  }
  .stats {
    font-size: var(--text-sm);
  }
  .warning {
    color: var(--color-warning-fg);
    font-size: var(--text-sm);
  }
  .from,
  .hint {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .hint {
    margin: 0;
  }
  .buttons {
    display: flex;
    justify-content: flex-end;
  }
  .primary {
    background: var(--color-accent);
    color: var(--color-on-accent);
  }
</style>
