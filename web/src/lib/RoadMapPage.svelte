<script lang="ts">
  // The "Road map" screen (US-27; slice 12d phases, D559): the phase controller. A step bar says where Marco is; Your map
  // shows what is loaded (count and size, the map date with its age, the last change, the regions read-only, or "Map
  // coverage unknown" before the first rebuild from the app) with "Change regions" and "Refresh map data", and the roads
  // the planner remembers in their own closed panel. Choose changes (RegionDraftList) holds the changes in a draft and asks
  // the planner nothing until "Review changes". Review (ChangeSummary) shows the planner's size and time for exactly the
  // draft's regions, or for "Refresh map data" the same regions, and plans it now or tonight; "Back to changes" keeps the
  // draft. Applying, Done and Not applied still show the slice 12c area until their own steps build them; the served list
  // is never touched until a rebuild ends well.
  import {
    cancelChange,
    failureText,
    planChange,
    previewChange,
    readRoadMap,
    type ChangePreview,
    type LastRoadMapChange,
    type RoadMapChange,
    type RoadMapLimits,
    type ServedRoadMap,
  } from './api';
  import ChangeSummary from './ChangeSummary.svelte';
  import KnownRoadsBox from './KnownRoadsBox.svelte';
  import RebuildProgress from './RebuildProgress.svelte';
  import RegionDraftList from './RegionDraftList.svelte';
  import RoadMapStepBar from './RoadMapStepBar.svelte';
  import { ageText, lastChangeText, RegionDraft } from './roadMapDraft';
  import { onDestroy } from 'svelte';
  import {
    keepsPolling,
    mapDateText,
    phaseOf,
    plannedText,
    POLL_MS,
    resultOf,
    sizeText,
  } from './roadMapView';

  let served = $state<ServedRoadMap['served'] | undefined>();
  let failure = $state('');
  let summary = $state<ChangePreview | undefined>();
  let limits = $state<RoadMapLimits | undefined>();
  let piOffset = $state(0);
  let refusal = $state('');
  let planned = $state<RoadMapChange | undefined>();
  let backAt = $state<string | null>(null);
  let now = $state(Date.now());
  let cancelRefusal = $state('');
  let refreshing = $state(false);
  let ended = $state<ReturnType<typeof resultOf>>(null);
  let change_ = $state<RoadMapChange | undefined>();
  let lastChange = $state<LastRoadMapChange | null>(null);
  let choosing = $state(false);
  let reviewing = $state(false);
  let draft = $state.raw<RegionDraft | undefined>();
  // What Review asks the planner about and plans: exactly the draft's regions (none for "Refresh map data"), and the
  // removed regions the draft replaces with the region holding them.
  let reviewKeys = $state.raw<string[] | undefined>();
  let insideOf = $state.raw<Record<string, string>>({});
  let seeded = false;
  let asked = 0;

  // The planner is asked once on open, and again every 10 seconds while a change is planned or running.
  let nextRead: ReturnType<typeof setTimeout> | undefined;
  let gone = false;
  onDestroy(() => {
    gone = true;
    clearTimeout(nextRead);
  });

  function read(): Promise<void> {
    clearTimeout(nextRead);
    return readRoadMap().then(
      (answer) => {
        failure = '';
        now = Date.now();
        backAt = answer.planning_back_at;
        served = answer.served;
        limits = answer.limits;
        piOffset = answer.server_utc_offset_minutes;
        change_ = answer.change;
        lastChange = answer.last_change ?? null;
        planned = answer.change && keepsPolling(answer.change.state) ? answer.change : undefined;
        ended = answer.change ? resultOf(answer.change) : null;
        if (!seeded) {
          seeded = true;
          if (answer.change?.state === 'failed') keepChange(answer.change);
        }
        if (planned && !gone) nextRead = setTimeout(() => void read(), POLL_MS);
      },
      (error: unknown) => {
        failure = failureText(error);
        // a change that is planned or running goes on whatever one read says: the next read may answer
        if (planned && !gone) nextRead = setTimeout(() => void read(), POLL_MS);
      },
    );
  }
  read();

  /** A draft of the loaded regions, nothing changed yet. */
  const loadedDraft = (regions: ServedRoadMap['served']['regions']): RegionDraft =>
    new RegionDraft(
      regions.map((region) => ({ key: region.key, name: region.name, bytes: region.bytes ?? 0 })),
    );

  // A failed rebuild keeps its change: it comes back as the draft on Review, so it can be applied again.
  function keepChange(kept: RoadMapChange): void {
    if (!served || (kept.added.length === 0 && kept.removed.length === 0)) return;
    const again = loadedDraft(served.regions);
    for (const region of kept.removed) again.remove(region.key);
    for (const region of kept.added)
      again.add({ ...region, bytes: 0, inside: null, replaces: [], can_add: true });
    draft = again;
    review(again);
  }

  function clearChoice(): void {
    choosing = false;
    reviewing = false;
    refreshing = false;
    draft = undefined;
    reviewKeys = undefined;
    insideOf = {};
    summary = undefined;
    refusal = '';
  }

  const phase = $derived(phaseOf({ change: change_ }, { choosing, reviewing }));

  // "Change regions": a draft of the loaded regions, nothing changed yet.
  function chooseChanges(): void {
    if (!served) return;
    draft = loadedDraft(served.regions);
    choosing = true;
  }

  // "Review changes": the planner is asked the size and time of exactly the draft's regions, the first request of the
  // whole workflow; the draft is kept for "Back to changes".
  function review(changes: RegionDraft): void {
    reviewKeys = changes.keys();
    insideOf = Object.fromEntries(
      changes
        .rows()
        .flatMap(({ region, mark }) => (mark.kind === 'replaced' ? [[region.key, mark.by]] : [])),
    );
    choosing = false;
    reviewing = true;
    check(reviewKeys);
  }

  function reviewChanges(): void {
    if (draft) review(draft);
  }

  // "Back to changes": the draft as it was; "Cancel" of a refresh: back to Your map.
  function back(): void {
    if (refreshing || !draft) {
      clearChoice();
      return;
    }
    reviewing = false;
    choosing = true;
    summary = undefined;
    refusal = '';
  }

  // Why no change is offered: the planner has no folder for changes (a Pi without the helper is refused on Review).
  const unavailable = $derived(
    limits && !limits.changes_available ? "Changing the road map isn't available right now" : '',
  );

  async function check(keys: string[] | undefined): Promise<void> {
    const mine = ++asked;
    refusal = '';
    summary = undefined;
    try {
      const preview = await previewChange(keys);
      if (mine !== asked) return;
      summary = preview; // no maximum download size (D574): only the Pi's disk check refuses for size
    } catch (error) {
      if (mine === asked) refusal = failureText(error); // no figures shown: nothing to apply
    }
  }

  // "Refresh map data": straight to Review with the same regions.
  function refresh(): void {
    refreshing = true;
    reviewing = true;
    reviewKeys = undefined;
    insideOf = {};
    check(undefined);
  }

  // Only the planner knows whether this change may be kept; its refusal is shown as it words it.
  async function apply(startAt: string | null): Promise<void> {
    refusal = '';
    try {
      await planChange(reviewKeys, startAt ?? undefined);
    } catch (error) {
      refusal = failureText(error);
      return;
    }
    clearChoice();
    cancelRefusal = '';
    await read();
  }

  async function cancel(): Promise<void> {
    cancelRefusal = '';
    try {
      await cancelChange();
    } catch (error) {
      cancelRefusal = failureText(error);
    }
    await read();
  }

  /** "8 regions · 6.4 GB". */
  const regionsText = (count: number, bytes: number): string =>
    `${count} ${count === 1 ? 'region' : 'regions'} · ${sizeText(bytes)}`;

  const where = (name: string, parent: string | null, bytes: number | null): string =>
    [name, parent, sizeText(bytes)].filter((part) => part !== null && part !== '').join(', ');
</script>

<h1>Road map</h1>

{#snippet refreshButton()}
  <button type="button" onclick={refresh}>Refresh map data</button>
{/snippet}

{#snippet regionList(regions: NonNullable<typeof served>['regions'])}
  <ul aria-label="Loaded regions">
    {#each regions as region (region.key)}
      <li><span class="where">{where(region.name, region.parent_name, region.bytes)}</span></li>
    {/each}
  </ul>
{/snippet}

{#snippet mapDate(isoDate: string, age: string | null)}
  <p>
    <span>Map data: {mapDateText(isoDate)}</span>{#if age}<span>{` · ${age}`}</span>{/if}
  </p>
{/snippet}

{#if failure}
  <p role="alert">{failure}</p>
{:else if !served}
  <p>Loading...</p>
{:else}
  <RoadMapStepBar {phase} />
  {#if phase === 'map'}
    <section aria-label="Your map">
      {#if served.known}
        <h2>{regionsText(served.regions.length, served.total_bytes)}</h2>
      {:else}
        <p>Map coverage unknown</p>
        <p class="muted">
          The map was built before the app kept the regions of a map, so they cannot be listed.
          Refreshing the map data builds the same regions again.
        </p>
      {/if}
      {#if served.map_date}
        {@render mapDate(served.map_date, ageText(served.map_date, Date.now()))}
      {/if}
      {#if lastChange}
        <p>{lastChangeText(lastChange)}</p>
      {/if}
      {#if served.known}
        {@render regionList(served.regions)}
      {/if}
      {#if unavailable}
        <p role="status">{unavailable}</p>
      {:else}
        <div class="actions">
          {#if served.known}
            <button type="button" class="primary" onclick={chooseChanges}> Change regions </button>
          {/if}
          {@render refreshButton()}
        </div>
      {/if}
    </section>
    <KnownRoadsBox />
  {:else if phase === 'choose' && draft}
    <RegionDraftList {draft} discard={clearChoice} review={reviewChanges} />
  {:else if phase === 'review'}
    {@render reviewPhase()}
  {:else}
    <!-- Applying, Done and Not applied: the slice 12c area until their own steps (21-09, 21-10) build them. -->
    <section aria-label="What is loaded">
      {#if served.known}
        <h2>Regions with roads</h2>
        {@render regionList(served.regions)}
        <p>Total: {sizeText(served.total_bytes)}</p>
      {:else}
        <p>Map coverage unknown</p>
      {/if}
    </section>
    {#if served.map_date}
      {@render mapDate(served.map_date, null)}
    {/if}

    {#if ended}
      <section aria-label="Rebuild result" class={ended.kind}>
        <p role={ended.kind === 'failed' ? 'alert' : 'status'}>{ended.text}</p>
      </section>
    {/if}
    {#if unavailable}
      <p role="status">{unavailable}</p>
    {/if}
    {#if planned}
      <section aria-label="Planned rebuild">
        {#if planned.state === 'running'}
          <p>The rebuild has started</p>
          <RebuildProgress
            step={planned.step ?? null}
            stepsDone={planned.steps_done ?? 0}
            {backAt}
            {now}
          />
        {:else}
          <p>{plannedText(planned.start_at, piOffset)}</p>
          <button type="button" onclick={cancel}>Cancel</button>
        {/if}
        {#if cancelRefusal}
          <p role="alert">{cancelRefusal}</p>
        {/if}
      </section>
    {/if}
    {#if phase === 'failed' && reviewing && !unavailable}
      {@render reviewPhase()}
    {/if}
  {/if}
{/if}

{#snippet reviewPhase()}
  {#if summary && limits}
    <ChangeSummary
      {summary}
      regionCount={reviewKeys?.length ?? (served?.known ? served.regions.length : null)}
      refresh={refreshing}
      {insideOf}
      {limits}
      serverOffsetMinutes={piOffset}
      {apply}
      {back}
    />
  {:else if !refusal}
    <p>Asking the planner what this costs...</p>
  {/if}
  {#if refusal}
    <p role="alert">{refusal}</p>
    {#if !summary}
      <button type="button" onclick={back}>{refreshing ? 'Cancel' : 'Back to changes'}</button>
    {/if}
  {/if}
{/snippet}

<style>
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
  }
  .where {
    flex: 1 1 10rem;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  section[aria-label='Rebuild result'].failed {
    border-color: var(--color-warning-fg);
  }
  section[aria-label='Planned rebuild'],
  section[aria-label='Rebuild result'] {
    margin: var(--space-4) 0;
    padding: var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }
  .muted {
    color: var(--color-text-muted);
  }
  p {
    margin: var(--space-2) 0;
  }
</style>
