<script lang="ts">
  // What a plan run considered (US-07b, US-08, D331, D332): every item of the trip once, grouped In the plan (in
  // itinerary order), Not reached, Not planned (the plan failed) and Excluded, each row with its state. A stop reads as
  // its disc on the itinerary and the map: the report's positions are 1-based rows, so position p is disc(p - 1): S,
  // then the row number, E. The count line names only the parts that are not zero; the run's label (the planner's own
  // words) and its Unconfirmed roads head the list. "Find an item" narrows the rows by name, whatever the case and
  // accents. A run stored before the planner listed what it considered says so instead.
  import type { ConsideredItem, PlanRunDetail } from './api';

  let { run }: { run: PlanRunDetail } = $props();

  type Group = { name: string; rows: { item: ConsideredItem; state: string }[] };

  const MADE_BEFORE = 'This plan was made before the planner listed what it considered.';
  const LABEL_START = 'not fully optimised';

  let find = $state('');

  const failed = $derived(run.status === 'failed');
  const heading = $derived(
    failed ? `What plan #${run.number} considered` : 'What this plan included',
  );
  const considered = $derived(run.report?.considered ?? null);
  const label = $derived(
    run.not_fully_optimised
      ? (run.messages ?? []).find((line) => line.startsWith(LABEL_START))
      : undefined,
  );
  const unconfirmed = $derived(run.report?.unconfirmed_legs ?? null);
  const headingId = $derived(`considered-${run.id}`);

  const folded = (text: string): string =>
    text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

  function disc(position: number): string {
    if (position === 0) return 'S';
    return position === run.stops.length - 1 ? 'E' : String(position + 1);
  }

  function stateOf(item: ConsideredItem): string {
    if (item.status === 'excluded') return 'Excluded';
    if (item.status === 'failed') return 'No road reaches it';
    if (item.positions.length === 0) return 'In, not planned';
    const last = run.stops.length;
    const start = item.positions.includes(1);
    const end = item.positions.includes(last);
    if (start && end) return 'Start and End';
    if (start) return 'Start';
    if (end) return 'End';
    return `Stop ${disc(item.positions[0] - 1)}`;
  }

  const counted = $derived.by((): string => {
    const all = considered ?? [];
    const of = (status: ConsideredItem['status']) => all.filter((i) => i.status === status).length;
    const parts: [number, string][] = failed
      ? [
          [of('failed'), 'not reached'],
          [of('included'), 'not planned'],
          [of('excluded'), 'excluded'],
        ]
      : [
          [of('included'), 'in the plan'],
          [of('excluded'), 'excluded'],
        ];
    const shown = parts.filter(([n]) => n > 0).map(([n, words]) => `${n} ${words}`);
    return `${all.length} items: ${shown.join(', ')}`;
  });

  const groups = $derived.by((): Group[] => {
    const wanted = folded(find.trim());
    const rows = (considered ?? []).filter((i) => folded(i.name).includes(wanted));
    const ofStatus = (status: ConsideredItem['status']) => rows.filter((i) => i.status === status);
    const inPlan = [...ofStatus('included')].sort(
      (a, b) => (a.positions[0] ?? 0) - (b.positions[0] ?? 0),
    );
    const list: [string, ConsideredItem[]][] = failed
      ? [
          ['Not reached', ofStatus('failed')],
          ['Not planned (the plan failed)', ofStatus('included')],
          ['Excluded', ofStatus('excluded')],
        ]
      : [
          ['In the plan', inPlan],
          ['Excluded', ofStatus('excluded')],
        ];
    return list
      .filter(([, items]) => items.length > 0)
      .map(([name, items]) => ({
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
    {#if label}<p class="label">{label}</p>{/if}
    {#if unconfirmed !== null}<p class="muted">Unconfirmed roads: {unconfirmed}</p>{/if}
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
  .label {
    color: var(--color-warning-fg);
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
