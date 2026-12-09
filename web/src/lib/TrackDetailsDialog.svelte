<script lang="ts">
  // A trail's details (D399, owner sketch D402): one dialog opened from the row's name, three tabs. Trail: the facts
  // (length and Loop, climb or "n/a", which way it is driven in the reverse dialog's words, the estimate or Marco's own
  // duration beside it, the file and segment), then the fields Marco edits (name, difficulty with its D390 words, own
  // duration, notes). Save sends one PATCH with only the fields changed; Cancel calls nothing. Warnings: each with
  // Dismiss. History: newest first. "Reverse direction…" opens the reverse dialog over this one; a 409
  // `direction_changed` reads the details again and keeps that dialog open with the planner's reason. A reading that
  // fails after a reverse is told in plain words, never thrown. The page does the calls (each rejects with the
  // planner's refusal) and reads the trip again on `onchanged`.
  import Modal from './Modal.svelte';
  import ReverseDialog from './ReverseDialog.svelte';
  import ItemWarnings from './ItemWarnings.svelte';
  import { climbText, directionText, durationLine, kmText } from './itemText';
  import { minutesFrom, minutesText } from './minutes';
  import { failureText, PlannerError, type ItemChange, type ItemDetails } from './api';

  let {
    load,
    save,
    reverse,
    dismiss,
    onchanged,
    onclose,
  }: {
    load: () => Promise<ItemDetails>;
    save: (change: ItemChange) => Promise<unknown>;
    reverse: (directionVersion: number) => Promise<unknown>;
    dismiss: (warningId: number) => Promise<void>;
    onchanged: () => void;
    onclose: () => void;
  } = $props();

  const DIFFICULTIES = ['Easy', 'Moderate', 'Hard', 'Very hard', 'Extreme'];
  const TABS = [
    ['trail', 'Trail'],
    ['warnings', 'Warnings'],
    ['history', 'History'],
  ] as const;
  type Tab = (typeof TABS)[number][0];

  const uid = $props.id();
  let item = $state<ItemDetails | undefined>();
  let tab = $state<Tab>('trail');
  let name = $state('');
  let difficulty = $state('');
  let duration = $state('');
  let notes = $state('');
  let problem = $state('');
  let busy = $state(false);
  let reversing = $state(false);
  let reverseProblem = $state('');

  const history = $derived(
    [...(item?.history ?? [])].sort((a, b) => Date.parse(b.at) - Date.parse(a.at)),
  );

  async function open(): Promise<void> {
    try {
      const first = await load();
      name = first.name;
      difficulty = first.difficulty == null ? '' : String(first.difficulty);
      duration = minutesText(first.duration_override_min ?? null);
      notes = first.notes ?? '';
      item = first;
    } catch (error) {
      problem = failureText(error);
    }
  }
  open();

  /** Only the fields Marco changed; undefined when what he wrote cannot be read. */
  function changes(shown: ItemDetails): ItemChange | undefined {
    const minutes = minutesFrom(duration);
    if (minutes === undefined) {
      problem = 'Write the duration as hours:minutes, for example 2:30';
      return undefined;
    }
    const change: ItemChange = {};
    if (name !== shown.name) change.name = name;
    const level = difficulty === '' ? null : Number(difficulty);
    if (level !== (shown.difficulty ?? null)) change.difficulty = level;
    if (minutes !== (shown.duration_override_min ?? null)) change.duration_override_min = minutes;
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
    busy = true;
    try {
      await save(change);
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

  /** Reads the details again; the reason it could not, in Marco's words, or '' when it did. */
  async function reload(): Promise<string> {
    try {
      item = await load();
      return '';
    } catch (error) {
      return `Could not refresh the details: ${failureText(error)}`;
    }
  }

  async function reverseIt(): Promise<void> {
    if (!item) return;
    reverseProblem = '';
    try {
      await reverse(item.direction_version ?? 0);
    } catch (error) {
      const reason = failureText(error);
      const changed = error instanceof PlannerError && error.code === 'direction_changed';
      const unread = changed ? await reload() : '';
      reverseProblem = unread ? `${reason.replace(/\.$/, '')}. ${unread}` : reason;
      return;
    }
    reversing = false;
    reverseProblem = '';
    onchanged();
    const unread = await reload();
    if (unread) problem = `Reversed. ${unread}`;
  }

  function when(at: string): string {
    return new Date(at).toLocaleString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  }
</script>

{#if item}
  <Modal title={item.name} {onclose} wide>
    <div class="tabs" role="tablist" aria-label="Details">
      {#each TABS as [value, label] (value)}
        <button
          type="button"
          role="tab"
          id={`${uid}-${value}`}
          aria-selected={tab === value}
          aria-controls={`${uid}-panel`}
          onclick={() => (tab = value)}
        >
          {label}
        </button>
      {/each}
    </div>
    <form onsubmit={submit} aria-label={`Details of ${item.name}`}>
      <div role="tabpanel" id={`${uid}-panel`} aria-labelledby={`${uid}-${tab}`}>
        {#if tab === 'trail'}
          <dl class="facts">
            <dt>Length</dt>
            <dd>{kmText(item.length_m ?? 0)}{item.loop ? ' · Loop' : ''}</dd>
            <dt>Climb</dt>
            <dd>{climbText(item)}</dd>
            <dt>Driven</dt>
            <dd>{directionText(item.orientation, item)}</dd>
            <dt>Estimate</dt>
            <dd>{durationLine(item)}</dd>
            {#if item.source_file_name}
              <dt>File</dt>
              <dd>
                {item.segment_label
                  ? `${item.source_file_name}, ${item.segment_label}`
                  : item.source_file_name}
              </dd>
            {/if}
          </dl>
          <div class="fields">
            <label>Name <input type="text" bind:value={name} /></label>
            <label>
              Difficulty
              <select bind:value={difficulty}>
                <option value="">Not set</option>
                {#each DIFFICULTIES as word, index (word)}
                  <option value={String(index + 1)}>{index + 1} {word}</option>
                {/each}
              </select>
            </label>
            <div class="field">
              <label for={`${uid}-own`}>My duration</label>
              <input
                id={`${uid}-own`}
                type="text"
                inputmode="numeric"
                placeholder="h:mm"
                aria-describedby={`${uid}-duration`}
                bind:value={duration}
              />
              <span class="hint" id={`${uid}-duration`}>Empty: the estimate is used</span>
            </div>
            <label>Notes <textarea rows="3" bind:value={notes}></textarea></label>
          </div>
        {:else if tab === 'warnings'}
          <ItemWarnings warnings={item.warnings ?? []} ondismiss={dismissed} />
        {:else if history.length === 0}
          <p class="empty">Nothing yet.</p>
        {:else}
          <ul class="history">
            {#each history as entry, index (index)}
              <li>
                <time datetime={entry.at}>{when(entry.at)}</time>
                <span class="text">{entry.text}</span>
              </li>
            {/each}
          </ul>
        {/if}
      </div>
      {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
      <div class="buttons">
        <button type="button" class="reverse" onclick={() => (reversing = true)}>
          Reverse direction…
        </button>
        <span class="keep">
          <button type="button" onclick={onclose}>Cancel</button>
          <button type="submit" class="primary" disabled={busy}>Save</button>
        </span>
      </div>
    </form>
  </Modal>
  {#if reversing}
    <ReverseDialog
      {item}
      problem={reverseProblem}
      onreverse={reverseIt}
      oncancel={() => {
        reversing = false;
        reverseProblem = '';
      }}
    />
  {/if}
{:else if problem}
  <Modal title="Details" {onclose}>
    <p class="problem" role="alert">{problem}</p>
  </Modal>
{/if}

<style>
  .tabs {
    display: flex;
    gap: var(--space-1);
    border-bottom: 1px solid var(--color-border);
  }
  [role='tab'] {
    border: 0;
    border-bottom: 3px solid transparent;
    border-radius: 0;
    background: transparent;
  }
  [role='tab'][aria-selected='true'] {
    border-bottom-color: var(--color-accent);
    font-weight: 600;
  }
  form,
  .fields {
    display: grid;
    gap: var(--space-3);
  }
  .facts {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--space-1) var(--space-3);
    margin: 0 0 var(--space-3);
  }
  dt {
    color: var(--color-text-muted);
  }
  dd {
    margin: 0;
    overflow-wrap: anywhere;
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
  .hint,
  .empty {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
    font-weight: 400;
  }
  .history {
    display: grid;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .history li {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--space-3);
  }
  time {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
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
  .reverse {
    margin-right: auto;
  }
  /* Cancel and Save stay side by side, at the right, also when a phone wraps them under Reverse (Pi gate, D415). */
  .keep {
    display: flex;
    gap: var(--space-2);
    margin-left: auto;
  }
  .primary {
    background: var(--color-accent);
    color: var(--color-on-accent);
  }
</style>
