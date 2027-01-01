<script lang="ts">
  // What a Failed plan run considered (US-08, D331, D332): every item of the trip once, grouped Not reached, Not planned
  // (the plan failed) and Excluded, each row with its state. A ready run shows no such list since D442. The count line
  // names only the parts that are not zero. "Find an item" narrows the rows by name, whatever the case and accents. A
  // run stored before the planner listed what it considered says so instead.
  import type { ConsideredItem, PlanRunDetail } from './api';

  let { run }: { run: PlanRunDetail } = $props();

  type Status = ConsideredItem['status'];
  type Group = { name: string; rows: { item: ConsideredItem; state: string }[] };
  /** One part of the list: the items of a status, under their heading, and their words in the count line. */
  type Part = { status: Status; heading: string; counted: string };

  const PARTS: Part[] = [
    { status: 'failed', heading: 'Not reached', counted: 'not reached' },
    { status: 'included', heading: 'Not planned (the plan failed)', counted: 'not planned' },
    { status: 'excluded', heading: 'Excluded', counted: 'excluded' },
  ];
  const MADE_BEFORE = 'This plan was made before the planner listed what it considered.';

  let find = $state('');

  const heading = 'What this plan considered';
  const considered = $derived(run.report?.considered ?? null);
  const headingId = $derived(`considered-${run.id}`);

  const folded = (text: string): string =>
    text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

  const STATES: Record<Status, string> = {
    excluded: 'Excluded',
    failed: 'No road reaches it',
    included: 'In, not planned',
  };
  /** What one row says of itself: a place a plan that avoids unpaved roads could not reach, or could not leave, says
   * "No paved road" (D594). The row does not say which road it was, because the failure card names it; "reaches it"
   * would be wrong for a Start and for the end of a trail, whose road away fails. Every other row keeps the words of
   * its status. */
  const stateOf = (item: ConsideredItem): string =>
    item.reason === 'no_paved_road' ? 'No paved road' : STATES[item.status];
  const ofStatus = (items: ConsideredItem[], status: Status): ConsideredItem[] =>
    items.filter((i) => i.status === status);
  const counted = $derived.by((): string => {
    const all = considered ?? [];
    const shown = PARTS.map((part) => ({
      n: ofStatus(all, part.status).length,
      words: part.counted,
    }))
      .filter(({ n }) => n > 0)
      .map(({ n, words }) => `${n} ${words}`);
    return `${all.length} items: ${shown.join(', ')}`;
  });

  const groups = $derived.by((): Group[] => {
    const wanted = folded(find.trim());
    const found = (considered ?? []).filter((i) => folded(i.name).includes(wanted));
    return PARTS.map((part) => ({ name: part.heading, items: ofStatus(found, part.status) }))
      .filter(({ items }) => items.length > 0)
      .map(({ name, items }) => ({
        name,
        rows: items.map((item) => ({ item, state: stateOf(item) })),
      }));
  });
</script>

<section class="considered" aria-labelledby={headingId}>
  <h3 id={headingId}>{heading}</h3>
  {#if considered === null}
    <p class="muted">{MADE_BEFORE}</p>
  {:else}
    <p class="count">{counted}</p>
    <input type="search" aria-label="Find an item" placeholder="Find an item" bind:value={find} />
    {#each groups as group (group.name)}
      <section class="group" aria-label={group.name}>
        <h4>{group.name}</h4>
        <ul>
          {#each group.rows as { item, state } (item.item_id)}
            <li>
              <span class="name">{item.name}</span>
              <span class="state" class:warning={item.status === 'failed'}>{state}</span>
            </li>
          {/each}
        </ul>
      </section>
    {/each}
  {/if}
</section>

<style>
  .considered {
    display: grid;
    gap: var(--space-2);
    min-width: 0;
  }
  h3,
  h4,
  p {
    margin: 0;
  }
  h3 {
    font-size: var(--text-lg);
  }
  h4 {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .count {
    font-weight: 600;
  }
  .muted,
  .state {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .state.warning {
    color: var(--color-danger-fg);
    font-weight: 600;
  }
  input {
    box-sizing: border-box;
    width: 100%;
    min-height: var(--target-min);
  }
  .group {
    display: grid;
    gap: var(--space-1);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: var(--space-2);
    padding: var(--space-1) 0;
    border-bottom: 1px solid var(--color-border);
  }
  .name {
    flex: 1 1 8rem;
    min-width: 0;
    overflow-wrap: anywhere;
  }
</style>
