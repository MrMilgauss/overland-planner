<script lang="ts">
  // The merge dialog (D399, owner sketch D402), opened from the Select bar: the ticked parts of one GPX file in the
  // order of the file (whatever order they were ticked in) with their lengths, one sentence on how they are joined,
  // Cancel and Merge. The merged trail takes the name of the file's track (the planner's rule), so there is no name
  // field. Parts of different files are refused up front ("Can't merge these", OK); a refusal of the planner is told
  // inside the dialog, which stays open, and the trip list is left as it was.
  import Modal from './Modal.svelte';
  import { failureText, type Item } from './api';
  import { legKmText } from './legKm';

  let {
    parts,
    onmerge,
    onclose,
  }: {
    parts: Item[];
    /** Merges the ids in the order of the file; rejects with the planner's refusal. */
    onmerge: (itemIds: string[]) => Promise<void>;
    onclose: () => void;
  } = $props();

  let busy = $state(false);
  let problem = $state('');

  /** "track 1, segment 2" as [1, 2]; [] when the part's place in the file is not known. */
  const placeInFile = (item: Item): number[] =>
    (item.segment_label ?? '').match(/\d+/g)?.map(Number) ?? [];
  /** A total order: by place in the file (a known place first, a shorter one before its longer), then by name. The
   * planner joins the parts in file order whatever is sent; this is the order Marco reads. */
  function compare(a: Item, b: Item): number {
    const [at, bt] = [placeInFile(a), placeInFile(b)];
    if ((at.length === 0) !== (bt.length === 0)) return at.length === 0 ? 1 : -1;
    const longer = at.length >= bt.length ? at : bt;
    const byPlace = longer.map((_, i) => (at[i] ?? -1) - (bt[i] ?? -1)).find((d) => d !== 0) ?? 0;
    return byPlace !== 0 ? byPlace : a.name.localeCompare(b.name);
  }

  const ordered = $derived([...parts].sort(compare));
  const files = $derived([...new Set(parts.map((p) => p.source_file_name ?? ''))]);
  const oneFile = $derived(files.length === 1);
  /** "A and B", "A, B and C". */
  const names = $derived(
    `${parts
      .slice(0, -1)
      .map((p) => p.name)
      .join(', ')} and ${parts[parts.length - 1].name}`,
  );

  async function merge(): Promise<void> {
    if (busy) return;
    busy = true;
    problem = '';
    try {
      await onmerge(ordered.map((p) => p.id));
      onclose();
    } catch (error) {
      problem = failureText(error);
    }
    busy = false;
  }
</script>

{#if oneFile}
  <Modal title={`Merge ${parts.length} parts into one trail`} {onclose}>
    <ol class="parts">
      {#each ordered as item (item.id)}
        <li>
          <span class="name">{item.name}</span>
          {#if item.length_m !== null}<span class="km">{legKmText(item.length_m / 1000)}</span>{/if}
        </li>
      {/each}
    </ol>
    <p class="note">
      One trail, joined in the order of the file {files[0]}. A gap between the parts counts in its
      length.
    </p>
    {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
    <div class="buttons">
      <button type="button" onclick={onclose}>Cancel</button>
      <button type="button" class="primary" disabled={busy} onclick={merge}>Merge</button>
    </div>
  </Modal>
{:else}
  <Modal title="Can't merge these" {onclose}>
    <p class="problem">
      Only segments of the same file can be merged. {names} come from different files.
    </p>
    <div class="buttons">
      <button type="button" class="primary" onclick={onclose}>OK</button>
    </div>
  </Modal>
{/if}

<style>
  p {
    margin: 0;
  }
  .parts {
    display: grid;
    gap: var(--space-1);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .parts li {
    display: flex;
    gap: var(--space-2);
    justify-content: space-between;
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    background: var(--color-surface);
  }
  .name {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .km {
    flex: none;
    color: var(--color-text-muted);
  }
  .note {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .problem {
    padding: var(--space-2);
    border-radius: var(--radius-sm);
    background: var(--color-danger-bg);
    color: var(--color-danger-fg);
  }
  .buttons {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
  }
  .primary {
    background: var(--color-accent);
    color: var(--color-on-accent);
  }
</style>
