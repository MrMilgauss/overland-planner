<script lang="ts">
  // The trip's list (D283, D107) as the grid of one-line rows (D357, the owner's D343 sketch): this keeps the data,
  // the filter, the Select state, the pending anchors and the calls; TripRow draws each row (type tag, cut name, one
  // status icon, the in/out circle or the anchor's lock, the S and E discs, the bin with its in-place question). The
  // anchors call takes both ids, so a disc chosen while the other is not yet chosen is kept here, drawn half filled,
  // and sent once both are (a project that has the other saved sends the new one with it). The toolbar is one line:
  // the filter (All, Trails, Places) with counts, "N of M in plan" and Select; in Select mode the bulk bar takes the
  // same line, with Merge for 2 or more ticked trails (D399; places are not counted; the merge dialog opens from
  // here). A refusal of a change is told on one alert line under the toolbar, naming the item, so no row grows.
  // Read-only while the trip is planned: no row button, no Select. The bar counts and sends only the ticked items that
  // are still in the list and not an anchor; the focus never stays on a control that goes away.
  import { tick, type Snippet } from 'svelte';
  import TripRow from './TripRow.svelte';
  import MergeDialog from './MergeDialog.svelte';
  import { failureText, type Item } from './api';

  type Role = 'start' | 'end';
  let {
    items,
    readonly = false,
    outsideIds = [],
    unreachedIds = [],
    onanchors,
    onremove,
    onswitch,
    onmany,
    onmerge,
    onopen,
    children,
  }: {
    items: Item[];
    readonly?: boolean;
    /** The items outside the planner's road map (marked, and kept); empty while the map is unknown. */
    outsideIds?: string[];
    /** The items the latest failed run could not reach (by id, D336): "Not reached" while still in the plan. */
    unreachedIds?: string[];
    /** The anchors call with both ids; true once the planner has taken it. */
    onanchors?: (startId: string, endId: string) => Promise<boolean>;
    /** Takes the item off the trip and reads the trip again; rejects with the planner's refusal. */
    onremove?: (item: Item) => Promise<void>;
    /** Puts the item in the plan or takes it out and reads the trip again; rejects with the planner's refusal. */
    onswitch?: (item: Item, included: boolean) => Promise<void>;
    /** The same for the ticked items at once (their ids in list order). */
    onmany?: (itemIds: string[], included: boolean) => Promise<void>;
    /** Merges trails of one file, their ids in the order of the file; rejects with the planner's refusal (D399). */
    onmerge?: (itemIds: string[]) => Promise<void>;
    /** Opens an item's details from its name (D399); not while read-only. */
    onopen?: (item: Item) => void;
    /** What stands beside the heading (the Add control). */
    children?: Snippet;
  } = $props();

  type Filter = 'all' | Item['type'];
  const FILTERS: [Filter, string][] = [
    ['all', 'All'],
    ['track', 'Trails'],
    ['poi', 'Places'],
  ];
  const COUNTED: Record<Filter, string> = { all: '', track: ' trails', poi: ' places' };

  let filter = $state<Filter>('all');
  let selecting = $state(false);
  let ticked = $state<string[]>([]);
  let outcome = $state(''); // what the bar's last Exclude or Include did, until Done
  let sending = $state(false);
  let alert = $state(''); // the one refusal line under the toolbar

  let pending = $state<{ start?: string; end?: string }>({});
  let selectButton = $state<HTMLButtonElement | undefined>();
  let doneButton = $state<HTMLButtonElement | undefined>();
  let list = $state<HTMLElement | undefined>();
  let heading = $state<HTMLElement | undefined>();

  const ofFilter = (choice: Filter): Item[] =>
    choice === 'all' ? items : items.filter((i) => i.type === choice);
  const shown = $derived(ofFilter(filter));
  const countLine = $derived(
    `${shown.filter((i) => i.included).length} of ${shown.length}${COUNTED[filter]} in plan`,
  );
  /** Saved as Start or End, or chosen as one and not saved yet: always in the plan, the lock, no tick box. */
  const isAnchor = (item: Item): boolean =>
    item.anchor !== null || pending.start === item.id || pending.end === item.id;
  const tickedIds = $derived(
    items.filter((i) => !isAnchor(i) && ticked.includes(i.id)).map((i) => i.id),
  ); // in list order
  const barIdle = $derived(sending || tickedIds.length === 0); // nothing the bar can send now
  const tickedTrails = $derived(
    items.filter((i) => i.type === 'track' && tickedIds.includes(i.id)),
  );
  let merging = $state<Item[] | undefined>(); // the trails in the merge dialog while it is open

  $effect(() => {
    // A ticked item removed meanwhile, or become an anchor, is forgotten: it does not come back ticked.
    if (tickedIds.length !== ticked.length) ticked = tickedIds;
  });

  const saved = $derived({
    start: items.find((i) => i.anchor === 'start' || i.anchor === 'start_end')?.id,
    end: items.find((i) => i.anchor === 'end' || i.anchor === 'start_end')?.id,
  });
  const chosen = $derived({
    start: pending.start ?? saved.start,
    end: pending.end ?? saved.end,
  });

  function roleOf(item: Item, role: Role): 'saved' | 'pending' | null {
    if (chosen[role] !== item.id) return null;
    return pending[role] === item.id ? 'pending' : 'saved';
  }

  function statusOf(item: Item): 'unreached' | 'outside' | null {
    if (item.included && unreachedIds.includes(item.id)) return 'unreached';
    return outsideIds.includes(item.id) ? 'outside' : null;
  }

  /** The refusal line names the item, so that it can stay one line under the toolbar. */
  const refusalOf = (item: Item, error: unknown): string => `${item.name}: ${failureText(error)}`;

  async function switchItem(item: Item): Promise<void> {
    alert = '';
    try {
      await onswitch?.(item, !item.included);
    } catch (error) {
      alert = refusalOf(item, error);
    }
  }

  async function choose(item: Item, role: Role): Promise<void> {
    alert = '';
    const next = { ...chosen, [role]: item.id };
    pending = { ...pending, [role]: item.id };
    if (next.start === undefined || next.end === undefined) return;
    if (await onanchors?.(next.start, next.end)) pending = {};
  }

  const binOf = (item: Item | undefined): HTMLElement | null | undefined =>
    [...(list?.querySelectorAll<HTMLElement>('li[data-item-id]') ?? [])]
      .find((li) => li.dataset.itemId === item?.id)
      ?.querySelector<HTMLElement>('[data-bin]');

  /** After a removal the focus goes to the next row's bin, else the previous row's, else the heading. */
  async function remove(item: Item): Promise<boolean> {
    const at = shown.findIndex((i) => i.id === item.id);
    const neighbour = shown[at + 1] ?? shown[at - 1];
    alert = '';
    try {
      await onremove?.(item);
    } catch (error) {
      alert = refusalOf(item, error);
      return false;
    }
    await tick();
    (binOf(neighbour) ?? heading)?.focus();
    return true;
  }

  /** The focus goes to the first tick box, else to Done. */
  async function startSelecting(): Promise<void> {
    selecting = true;
    alert = '';
    await tick();
    (list?.querySelector<HTMLInputElement>('input[type="checkbox"]') ?? doneButton)?.focus();
  }

  function toggleTick(item: Item): void {
    outcome = '';
    ticked = ticked.includes(item.id)
      ? ticked.filter((id) => id !== item.id)
      : [...ticked, item.id];
  }

  async function sendTicked(included: boolean): Promise<void> {
    if (barIdle) return;
    const ids = tickedIds;
    sending = true;
    alert = '';
    try {
      await onmany?.(ids, included);
      outcome = `${ids.length} ${included ? 'included' : 'excluded'}`;
      ticked = [];
    } catch (error) {
      alert = failureText(error);
    }
    sending = false;
    await tick();
    doneButton?.focus(); // Exclude and Include are disabled now or were while sending
  }

  async function done(): Promise<void> {
    selecting = false;
    ticked = [];
    outcome = '';
    alert = '';
    await tick();
    selectButton?.focus();
  }
</script>

<div class="bar">
  <h3 id="trip-heading" tabindex="-1" bind:this={heading}>Your trip</h3>
  {@render children?.()}
</div>
{#if items.length === 0}
  <p>No trails or places yet.</p>
{:else}
  <div class="tools" role="group" aria-label="Trip list tools">
    {#if selecting && !readonly}
      <span class="selected">{outcome || `${tickedIds.length} selected`}</span>
      {#if onmerge}
        <button
          type="button"
          disabled={sending || tickedTrails.length < 2}
          onclick={() => (merging = tickedTrails)}
        >
          Merge
        </button>
      {/if}
      <button type="button" disabled={barIdle} onclick={() => sendTicked(false)}>Exclude</button>
      <button type="button" disabled={barIdle} onclick={() => sendTicked(true)}>Include</button>
      <button type="button" bind:this={doneButton} onclick={done}>Done</button>
    {:else}
      <div class="filter" role="radiogroup" aria-label="Show">
        {#each FILTERS as [value, label] (value)}
          <label class:chosen={filter === value}>
            <input type="radio" name="trip-filter" {value} bind:group={filter} />
            {label}
            {ofFilter(value).length}
          </label>
        {/each}
      </div>
      <span class="count">{countLine}</span>
      {#if !readonly}
        <button type="button" bind:this={selectButton} onclick={startSelecting}>Select</button>
      {/if}
    {/if}
  </div>
  {#if alert}<p class="alert" role="alert" data-trip-alert>{alert}</p>{/if}
  <ul aria-labelledby="trip-heading" bind:this={list}>
    {#each shown as item (item.id)}
      <TripRow
        {item}
        anchor={isAnchor(item)}
        start={roleOf(item, 'start')}
        end={roleOf(item, 'end')}
        status={statusOf(item)}
        {readonly}
        {selecting}
        ticked={tickedIds.includes(item.id)}
        ontoggle={() => switchItem(item)}
        onrole={(role) => choose(item, role)}
        onremove={() => remove(item)}
        ontick={() => toggleTick(item)}
        onopen={onopen && !readonly ? () => onopen(item) : undefined}
      />
    {/each}
  </ul>
{/if}
{#if merging && onmerge}
  <MergeDialog
    parts={merging}
    onmerge={async (ids) => {
      await onmerge(ids);
      ticked = [];
    }}
    onclose={() => (merging = undefined)}
  />
{/if}

<style>
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
  }
  h3 {
    margin: var(--space-2) 0;
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  /* The toolbar, and the bulk bar in its place: one 40 px line. min-width: 0 because the one unbroken line would
     otherwise be its minimum width, and the panel's column grows to it on a 390 px phone (the page scrolls sideways). */
  .tools {
    min-width: 0;
    display: flex;
    flex-wrap: nowrap;
    align-items: center;
    gap: var(--space-2);
    box-sizing: border-box;
    height: 40px;
    white-space: nowrap;
  }
  .tools button {
    min-width: 0;
    min-height: 0;
    height: 32px;
    padding: 0 var(--space-3);
    font-size: var(--text-sm);
  }
  .filter {
    display: inline-flex;
    flex: none;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    overflow: hidden;
  }
  /* The filter: radios drawn as one segmented control. */
  .filter label {
    display: inline-flex;
    align-items: center;
    height: 30px;
    padding: 0 var(--space-2);
    font-size: var(--text-sm);
    cursor: pointer;
  }
  .filter label + label {
    border-left: 1px solid var(--color-border);
  }
  .filter label.chosen {
    background: var(--color-accent);
    color: var(--color-on-accent);
  }
  .filter input {
    position: absolute;
    opacity: 0;
    width: 1px;
    height: 1px;
    min-height: 0;
  }
  .filter label:has(input:focus-visible) {
    outline: 3px solid var(--color-focus);
    outline-offset: -3px;
  }
  .count {
    flex: 1 1 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    text-align: right;
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .selected {
    flex: 1 1 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    font-weight: 600;
  }
  .alert {
    margin: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: var(--text-sm);
  }
</style>
