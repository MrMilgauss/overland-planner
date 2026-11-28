<script lang="ts">
  // The trip's list (D283, D107): the places and trails of the project, a Start and an End tag on the places that are
  // one, and on every row a menu: a place "Set as start" / "Set as end" / "Remove", a trail "Remove" (which asks first,
  // inside the menu). The menu opens in the page flow, as a block under its row, so that no scrolling panel clips it.
  // The anchors call takes both ids, so a choice made while the other is not yet chosen is kept here with the tag "not
  // saved yet" and sent once both are (a project that has the other saved sends the new one with it). Slice 04 (D329,
  // D332): a filter (All, Trails, Places) with the count line, the "In plan" switch on every row but the Start/End's
  // (which has the anchor line instead), "Excluded" on an item out of the plan, and Select mode, whose bar excludes or
  // includes the ticked items at once. An item the latest failed run could not reach, while still in the plan, reads
  // "Not reached" with "Exclude it". Read-only while the trip is planned: no switch, no Select, no menu. A place chosen
  // as Start or End and not saved yet is an anchor row already. The bar counts and sends only the ticked items that are
  // still in the list and not an anchor; the focus never stays on a control that goes away or turns disabled.
  import { tick, type Snippet } from 'svelte';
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
    children,
  }: {
    items: Item[];
    readonly?: boolean;
    /** The items outside the planner's road map (tagged, and kept); empty while the map is unknown. */
    outsideIds?: string[];
    /** The items the latest failed run could not reach (by id, D336): tagged "Not reached" while still in the plan. */
    unreachedIds?: string[];
    /** The anchors call with both ids; true once the planner has taken it. */
    onanchors?: (startId: string, endId: string) => Promise<boolean>;
    /** Takes the item off the trip and reads the trip again; rejects with the planner's refusal. */
    onremove?: (item: Item) => Promise<void>;
    /** Puts the item in the plan or takes it out and reads the trip again; rejects with the planner's refusal. */
    onswitch?: (item: Item, included: boolean) => Promise<void>;
    /** The same for the ticked items at once (their ids in list order). */
    onmany?: (itemIds: string[], included: boolean) => Promise<void>;
    /** What stands beside the heading (the Add control). */
    children?: Snippet;
  } = $props();

  const TYPE_LABELS: Record<Item['type'], string> = { track: 'Trail', poi: 'Place' };
  const ANCHOR_LINE =
    'Start and End are always in the plan. Set another Start or End to exclude this one.';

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
  let barRefusal = $state('');
  let sending = $state(false);

  let pending = $state<{ start?: string; end?: string }>({});
  let menuOf = $state<string | undefined>();
  let toggles: Record<string, HTMLButtonElement | undefined> = {};
  let switches: Record<string, HTMLButtonElement | undefined> = {};
  let selectButton = $state<HTMLButtonElement | undefined>();
  let doneButton = $state<HTMLButtonElement | undefined>();
  let list = $state<HTMLElement | undefined>();
  let confirming = $state<string | undefined>(); // the item whose removal the open menu is asking about
  let removing = $state(false);
  let refused = $state<{ id: string; text: string } | undefined>();
  let heading = $state<HTMLElement | undefined>();
  let cancel = $state<HTMLButtonElement | undefined>();

  const ofFilter = (choice: Filter): Item[] =>
    choice === 'all' ? items : items.filter((i) => i.type === choice);
  const shown = $derived(ofFilter(filter));
  const countLine = $derived(
    `${shown.filter((i) => i.included).length} of ${shown.length}${COUNTED[filter]} in the plan`,
  );
  /** Saved as Start or End, or chosen as one and not saved yet: always in the plan, no switch, no tick box. */
  const isAnchor = (item: Item): boolean =>
    item.anchor !== null || pending.start === item.id || pending.end === item.id;
  const tickedIds = $derived(
    items.filter((i) => !isAnchor(i) && ticked.includes(i.id)).map((i) => i.id),
  ); // in list order
  const barIdle = $derived(sending || tickedIds.length === 0); // nothing the bar can send now

  $effect(() => {
    // A ticked item removed meanwhile, or become an anchor, is forgotten: it does not come back ticked.
    if (tickedIds.length !== ticked.length) ticked = tickedIds;
  });

  /** After the change the focus is on the row's switch (Exclude it goes away with its tag). */
  async function switchItem(item: Item): Promise<void> {
    refused = undefined;
    try {
      await onswitch?.(item, !item.included);
    } catch (error) {
      refused = { id: item.id, text: failureText(error) };
      return;
    }
    await tick();
    switches[item.id]?.focus();
  }

  /** The focus goes to the first tick box, else to Done. */
  async function startSelecting(): Promise<void> {
    selecting = true;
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
    barRefusal = '';
    try {
      await onmany?.(ids, included);
      outcome = `${ids.length} ${included ? 'included' : 'excluded'}`;
      ticked = [];
    } catch (error) {
      barRefusal = failureText(error);
    }
    sending = false;
    await tick();
    doneButton?.focus(); // Exclude and Include are disabled now or were while sending
  }

  async function done(): Promise<void> {
    selecting = false;
    ticked = [];
    outcome = '';
    barRefusal = '';
    await tick();
    selectButton?.focus();
  }

  const saved = $derived({
    start: items.find((i) => i.anchor === 'start' || i.anchor === 'start_end')?.id,
    end: items.find((i) => i.anchor === 'end' || i.anchor === 'start_end')?.id,
  });
  const chosen = $derived({
    start: pending.start ?? saved.start,
    end: pending.end ?? saved.end,
  });

  function tagsOf(item: Item): { text: string; unsaved: boolean }[] {
    return (['start', 'end'] as Role[])
      .filter((role) => chosen[role] === item.id)
      .map((role) => ({
        text: role === 'start' ? 'Start' : 'End',
        unsaved: pending[role] === item.id,
      }));
  }

  async function choose(item: Item, role: Role): Promise<void> {
    menuOf = undefined;
    const next = { ...chosen, [role]: item.id };
    pending = { ...pending, [role]: item.id };
    await tick();
    toggles[item.id]?.focus();
    if (next.start === undefined || next.end === undefined) return;
    if (await onanchors?.(next.start, next.end)) pending = {};
  }

  function toggleMenu(item: Item): void {
    confirming = undefined;
    refused = undefined;
    menuOf = menuOf === item.id ? undefined : item.id;
  }

  async function askToRemove(item: Item): Promise<void> {
    confirming = item.id;
    await tick();
    cancel?.focus();
  }

  async function cancelRemoval(item: Item): Promise<void> {
    confirming = undefined;
    await tick();
    toggles[item.id]?.focus();
  }

  /** After a removal the focus goes to the next row's menu button, else the previous row's, else the heading. */
  async function remove(item: Item): Promise<void> {
    if (removing) return;
    const at = items.findIndex((i) => i.id === item.id);
    const neighbour = items[at + 1] ?? items[at - 1];
    removing = true;
    refused = undefined;
    try {
      await onremove?.(item);
    } catch (error) {
      refused = { id: item.id, text: failureText(error) };
      removing = false;
      return;
    }
    removing = false;
    confirming = undefined;
    menuOf = undefined;
    await tick();
    (neighbour ? toggles[neighbour.id] : undefined)?.focus();
    if (!neighbour) heading?.focus();
  }
</script>

<svelte:window
  onkeydown={(event) => {
    if (event.key !== 'Escape' || menuOf === undefined) return;
    const toggle = toggles[menuOf];
    menuOf = undefined;
    confirming = undefined;
    toggle?.focus();
  }}
/>

<div class="bar">
  <h3 id="trip-heading" tabindex="-1" bind:this={heading}>Your trip</h3>
  {@render children?.()}
</div>
{#if items.length === 0}
  <p>No trails or places yet.</p>
{:else}
  <div class="tools">
    <div class="filter" role="radiogroup" aria-label="Show">
      {#each FILTERS as [value, label] (value)}
        <label class:chosen={filter === value}>
          <input type="radio" name="trip-filter" {value} bind:group={filter} />
          {label}
          {ofFilter(value).length}
        </label>
      {/each}
    </div>
    {#if !readonly && !selecting}
      <button type="button" bind:this={selectButton} onclick={startSelecting}>Select</button>
    {/if}
  </div>
  <p class="count">{countLine}</p>
  {#if selecting && !readonly}
    <div class="select-bar" role="group" aria-label="Selected items">
      <span>{outcome || `${tickedIds.length} selected`}</span>
      <button type="button" disabled={barIdle} onclick={() => sendTicked(false)}>Exclude</button>
      <button type="button" disabled={barIdle} onclick={() => sendTicked(true)}>Include</button>
      <button type="button" bind:this={doneButton} onclick={done}>Done</button>
      {#if barRefusal}<p role="alert">{barRefusal}</p>{/if}
    </div>
  {/if}
  <ul aria-labelledby="trip-heading" bind:this={list}>
    {#each shown as item (item.id)}
      <li>
        {#if selecting && !readonly && !isAnchor(item)}
          <input
            type="checkbox"
            aria-label={`Select ${item.name}`}
            checked={tickedIds.includes(item.id)}
            onchange={() => toggleTick(item)}
          />
        {/if}
        <span class="name" class:excluded={!item.included}>{item.name}</span>
        <span class="type">{TYPE_LABELS[item.type]}</span>
        {#if readonly || isAnchor(item)}
          {#if !item.included && !isAnchor(item)}<span class="state">Excluded</span>{/if}
        {:else}
          <button
            type="button"
            role="switch"
            class="in-plan"
            aria-label="In plan"
            aria-checked={item.included}
            bind:this={switches[item.id]}
            onclick={() => switchItem(item)}><span class="knob" aria-hidden="true"></span></button
          >
          <span class="state">{item.included ? 'In plan' : 'Excluded'}</span>
        {/if}
        {#if outsideIds.includes(item.id)}<span class="outside">Outside road map</span>{/if}
        {#if item.included && unreachedIds.includes(item.id)}
          <span class="unreached">Not reached</span>
          {#if !readonly}
            <button type="button" onclick={() => switchItem(item)}>Exclude it</button>
          {/if}
        {/if}
        {#each tagsOf(item) as tag (tag.text)}
          <span class="tag">{tag.text}</span>
          {#if tag.unsaved}<span class="unsaved">not saved yet</span>{/if}
        {/each}
        {#if !readonly}
          <button
            type="button"
            class="dots"
            aria-label={`Actions for ${item.name}`}
            bind:this={toggles[item.id]}
            aria-expanded={menuOf === item.id}
            aria-controls={`actions-${item.id}`}
            onclick={() => toggleMenu(item)}><span aria-hidden="true">⋯</span></button
          >
          {#if refused?.id === item.id && menuOf !== item.id}
            <p class="row-alert" role="alert">{refused.text}</p>
          {/if}
          {#if menuOf === item.id}
            <div class="actions" id={`actions-${item.id}`}>
              {#if confirming === item.id}
                <p>Remove '{item.name}' from the trip?</p>
                <div class="choices">
                  <button type="button" disabled={removing} onclick={() => remove(item)}
                    >Remove</button
                  >
                  <button
                    type="button"
                    bind:this={cancel}
                    disabled={removing}
                    onclick={() => cancelRemoval(item)}>Cancel</button
                  >
                </div>
              {:else}
                {#if item.type === 'poi'}
                  <button type="button" onclick={() => choose(item, 'start')}>Set as start</button>
                  <button type="button" onclick={() => choose(item, 'end')}>Set as end</button>
                {/if}
                <button type="button" onclick={() => askToRemove(item)}>Remove</button>
              {/if}
              {#if refused?.id === item.id}
                <p role="alert">{refused.text}</p>
              {/if}
            </div>
          {/if}
        {/if}
        {#if isAnchor(item) && !readonly}
          <p class="anchor-line">{ANCHOR_LINE}</p>
        {/if}
      </li>
    {/each}
  </ul>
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
  li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-2) 0;
    border-bottom: 1px solid var(--color-border);
  }
  .name {
    flex: 1 1 10rem;
    font-weight: 600;
  }
  .type {
    color: var(--color-text-muted);
  }
  .tag {
    padding: 0.1rem var(--space-2);
    border: 1px solid var(--color-info-fg);
    border-radius: var(--radius-sm);
    background: var(--color-info-bg);
    color: var(--color-info-fg);
    font-size: var(--text-sm);
    font-weight: 700;
  }
  .outside {
    padding: 0.1rem var(--space-2);
    border: 1px solid var(--color-warning-fg);
    border-radius: var(--radius-sm);
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
    font-size: var(--text-sm);
    font-weight: 700;
  }
  .unreached {
    padding: 0.1rem var(--space-2);
    border: 1px solid var(--color-danger-fg);
    border-radius: var(--radius-sm);
    background: var(--color-danger-bg);
    color: var(--color-danger-fg);
    font-size: var(--text-sm);
    font-weight: 700;
  }
  .name.excluded,
  .state {
    color: var(--color-text-muted);
  }
  .name.excluded {
    font-weight: 400;
  }
  .state {
    font-size: var(--text-sm);
  }
  .tools,
  .select-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
  .tools {
    justify-content: space-between;
  }
  .filter {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1);
  }
  /* The filter: radios drawn as a segmented row, each a 44 px target. */
  .filter label {
    display: inline-flex;
    align-items: center;
    min-height: var(--target-min);
    padding: 0 var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-pill);
    cursor: pointer;
  }
  .filter label.chosen {
    border-color: var(--color-accent);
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
    outline-offset: 2px;
  }
  .count {
    margin: var(--space-2) 0 0;
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .select-bar {
    margin-top: var(--space-2);
    padding: var(--space-2);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  .select-bar span {
    flex: 1 1 6rem;
    font-weight: 600;
  }
  .select-bar p {
    flex: 1 0 100%;
    margin: 0;
  }
  li input[type='checkbox'] {
    width: var(--target-min);
    height: var(--target-min);
    margin: 0;
  }
  /* The "In plan" switch: a 44 px target holding a track with a knob, at the right while on. */
  .in-plan {
    position: relative;
    width: calc(var(--target-min) * 1.5);
    padding: 0;
    border-radius: var(--radius-pill);
    background: var(--color-surface);
  }
  .in-plan[aria-checked='true'] {
    border-color: var(--color-accent);
    background: var(--color-accent);
  }
  .knob {
    position: absolute;
    top: 50%;
    left: var(--space-1);
    width: calc(var(--target-min) - var(--space-4));
    height: calc(var(--target-min) - var(--space-4));
    border: 1px solid var(--color-border);
    border-radius: 50%;
    background: var(--color-bg);
    transform: translateY(-50%);
  }
  .in-plan[aria-checked='true'] .knob {
    left: auto;
    right: var(--space-1);
  }
  .anchor-line,
  .row-alert {
    flex: 1 0 100%;
    margin: 0;
    font-size: var(--text-sm);
  }
  .anchor-line {
    color: var(--color-text-muted);
  }
  .unsaved {
    color: var(--color-warning-fg);
    font-size: var(--text-sm);
  }
  .dots {
    margin-left: auto; /* at the right end of its line */
  }
  /* The menu is a block of the page flow under its row, full width: nothing is clipped or covered. */
  .actions {
    flex: 1 0 100%;
    display: grid;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-bg);
  }
  .actions > button {
    border: 0;
    border-radius: 0;
    background: transparent;
    text-align: left;
  }
  .actions > button + button {
    border-top: 1px solid var(--color-border);
  }
  .actions p {
    margin: 0;
    padding: var(--space-2);
  }
  .choices {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    padding: 0 var(--space-2) var(--space-2);
  }
</style>
