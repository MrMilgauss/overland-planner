<script lang="ts">
  // A place's details (D399, owner sketch D402, section 6): opened from the row's name. Its open warnings first, each
  // in an amber box with Dismiss, and "Remove this place"; then the fields Marco edits: name, category (the seven of
  // D390), visit time (it adds to the trip time) and notes. Save sends one PATCH with only the fields changed; Cancel
  // calls nothing. The page does the calls (each rejects with the planner's refusal) and reads the trip again.
  import Modal from './Modal.svelte';
  import ItemWarnings from './ItemWarnings.svelte';
  import { minutesFrom, minutesText } from './minutes';
  import { failureText, type ItemChange, type ItemDetails } from './api';

  let {
    load,
    save,
    dismiss,
    remove,
    onchanged,
    onclose,
  }: {
    load: () => Promise<ItemDetails>;
    save: (change: ItemChange) => Promise<unknown>;
    dismiss: (warningId: number) => Promise<void>;
    remove: () => Promise<void>;
    onchanged: () => void;
    onclose: () => void;
  } = $props();

  const CATEGORIES: [string, string][] = [
    ['city', 'City'],
    ['park', 'Park'],
    ['viewpoint', 'Viewpoint'],
    ['campsite', 'Campsite'],
    ['fuel', 'Fuel'],
    ['food', 'Food and drink'],
    ['other', 'Other'],
  ];

  const uid = $props.id();
  let item = $state<ItemDetails | undefined>();
  let name = $state('');
  let category = $state('');
  let visit = $state('');
  let notes = $state('');
  let problem = $state('');
  let busy = $state(false);

  async function open(): Promise<void> {
    try {
      const first = await load();
      name = first.name;
      category = first.category ?? '';
      visit = first.visit_min ? minutesText(first.visit_min) : '';
      notes = first.notes ?? '';
      item = first;
    } catch (error) {
      problem = failureText(error);
    }
  }
  open();

  /** Only the fields Marco changed; undefined when what he wrote cannot be read. */
  function changes(shown: ItemDetails): ItemChange | undefined {
    const minutes = minutesFrom(visit);
    if (minutes === undefined) {
      problem = 'Write the visit time as hours:minutes, for example 1:30';
      return undefined;
    }
    const change: ItemChange = {};
    if (name !== shown.name) change.name = name;
    if (category !== (shown.category ?? '')) change.category = category === '' ? null : category;
    if ((minutes ?? 0) !== (shown.visit_min ?? 0)) change.visit_min = minutes;
    if (notes !== (shown.notes ?? '')) change.notes = notes === '' ? null : notes;
    return change;
  }

  async function submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (!item || busy) return;
    problem = '';
    const change = changes(item);
    if (change === undefined) return;
    if (Object.keys(change).length === 0) return onclose();
    await act(() => save(change));
  }

  /** A change the planner took: the page reads the trip again and the dialog goes. */
  async function act(action: () => Promise<unknown>): Promise<void> {
    busy = true;
    try {
      await action();
      onchanged();
      onclose();
    } catch (error) {
      problem = failureText(error);
    } finally {
      busy = false;
    }
  }

  async function dismissed(warningId: number): Promise<void> {
    problem = '';
    try {
      await dismiss(warningId);
      item = await load();
      onchanged();
    } catch (error) {
      problem = failureText(error);
    }
  }
</script>

{#if item}
  <Modal title={item.name} {onclose}>
    {#if item.warnings?.length}
      <ItemWarnings warnings={item.warnings} ondismiss={dismissed} />
    {/if}
    <form onsubmit={submit} aria-label={`Details of ${item.name}`}>
      <label>Name <input type="text" bind:value={name} /></label>
      <label>
        Category
        <select bind:value={category}>
          <option value="">Not set</option>
          {#each CATEGORIES as [value, label] (value)}
            <option {value}>{label}</option>
          {/each}
        </select>
      </label>
      <div class="field">
        <label for={`${uid}-visit`}>Visit time</label>
        <input
          id={`${uid}-visit`}
          type="text"
          inputmode="numeric"
          placeholder="h:mm"
          aria-describedby={`${uid}-visit-hint`}
          bind:value={visit}
        />
        <span class="hint" id={`${uid}-visit-hint`}>Adds to the trip time</span>
      </div>
      <label>Notes <textarea rows="3" bind:value={notes}></textarea></label>
      {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
      <div class="buttons">
        <button type="button" class="remove" disabled={busy} onclick={() => act(remove)}>
          Remove this place
        </button>
        <button type="button" onclick={onclose}>Cancel</button>
        <button type="submit" class="primary" disabled={busy}>Save</button>
      </div>
    </form>
  </Modal>
{:else if problem}
  <Modal title="Details" {onclose}>
    <p class="problem" role="alert">{problem}</p>
  </Modal>
{/if}

<style>
  form {
    display: grid;
    gap: var(--space-3);
  }
  label,
  .field {
    display: grid;
    gap: var(--space-1);
    font-weight: 600;
  }
  input,
  select,
  textarea {
    box-sizing: border-box;
    width: 100%;
    font-weight: 400;
  }
  .hint {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
    font-weight: 400;
  }
  p {
    margin: 0;
  }
  .problem {
    padding: var(--space-2);
    border-radius: var(--radius-sm);
    background: var(--color-danger-bg);
    color: var(--color-danger-fg);
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
  .remove {
    margin-right: auto;
    color: var(--color-danger-fg);
  }
  .primary {
    background: var(--color-accent);
    color: var(--color-on-accent);
  }
</style>
