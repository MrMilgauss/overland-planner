<script lang="ts">
  // The "Road map" screen (US-27; slice 12d phases, D559): the phase controller. A step bar says where Marco is; Your map
  // shows what is loaded (count and size, the map date with its age, the last change, the regions read-only, or "Map
  // coverage unknown" before the first rebuild from the app) with "Change regions" and "Refresh map data", and the roads
  // the planner remembers in their own closed panel. Choose changes (RegionDraftList) holds the changes in a draft and asks
  // the planner nothing until "Review changes". The later phases still show the slice 12c area until their own steps build
  // them: the changes as a pending choice held here, the preview with the choice's size and time, the plan and its
  // result; the served list is never touched until a rebuild ends well.
  import {
    cancelChange,
    failureText,
    planChange,
    previewChange,
    readRoadMap,
    type CatalogueRegion,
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
  import RegionSearch from './RegionSearch.svelte';
  import RoadMapStepBar from './RoadMapStepBar.svelte';
  import { ageText, lastChangeText, RegionDraft } from './roadMapDraft';
  import { onDestroy } from 'svelte';
  import {
    keepsPolling,
    mapDateText,
    pendingKeys,
    phaseOf,
    plannedText,
    POLL_MS,
    resultOf,
    sizeText,
  } from './roadMapView';

  let served = $state<ServedRoadMap['served'] | undefined>();
  let failure = $state('');
  let removed = $state<string[]>([]);
  let added = $state<CatalogueRegion[]>([]);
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
  let startAt: string | null = null;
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

  // A failed rebuild keeps its change: it comes back as the pending choice, so "Rebuild road map" can be pressed again.
  function keepChange(kept: RoadMapChange): void {
    if (kept.added.length === 0 && kept.removed.length === 0) return;
    removed = kept.removed.map((region) => region.key);
    added = kept.added.map((region) => ({
      key: region.key,
      name: region.name,
      parent_name: null,
      bytes: null,
      inside: null,
      replaces: [],
      can_add: true,
    }));
    change();
  }

  function clearChoice(): void {
    removed = [];
    added = [];
    choosing = false;
    reviewing = false;
    draft = undefined;
  }

  const phase = $derived(
    phaseOf({ change: change_ }, { choosing, reviewing: refreshing || reviewing }),
  );

  // "Change regions": a draft of the loaded regions, nothing changed yet.
  function chooseChanges(): void {
    if (!served) return;
    draft = new RegionDraft(
      served.regions.map((region) => ({
        key: region.key,
        name: region.name,
        bytes: region.bytes ?? 0,
      })),
    );
    choosing = true;
  }

  // "Review changes": the draft becomes the choice the planner is asked about (its size and time), the first request of
  // the whole workflow.
  function reviewChanges(): void {
    if (!draft) return;
    const after = draft.keys();
    removed = servedKeys.filter((key) => !after.includes(key));
    added = draft
      .rows()
      .filter((row) => row.mark.kind === 'adding')
      .map(({ region }) => ({
        ...region,
        parent_name: null,
        inside: null,
        replaces: [],
        can_add: true,
      }));
    choosing = false;
    reviewing = true;
    change();
  }

  // Why no change is offered: the planner says so (no folder for changes, or a helper not seen for five minutes).
  const unavailable = $derived(
    !limits
      ? ''
      : !limits.changes_available
        ? "Changing the road map isn't available right now"
        : !limits.rebuilds_set_up
          ? "Rebuilds aren't set up on the Pi yet"
          : '',
  );

  const addedKeys = $derived(added.map((region) => region.key));
  // a rebuild needs a region to hold: removing every region is refused by the planner, so it is not offered
  const leavesNone = $derived(
    served !== undefined &&
      served.known &&
      pendingKeys(
        served.regions.map((region) => region.key),
        removed,
        addedKeys,
      ).length === 0,
  );
  const servedKeys = $derived(served?.regions.map((region) => region.key) ?? []);

  async function check(keys: string[]): Promise<void> {
    const mine = ++asked;
    refusal = '';
    if (removed.length === 0 && added.length === 0 && !refreshing) {
      summary = undefined;
      startAt = null;
      return;
    }
    try {
      const preview = await previewChange(refreshing && keys.length === 0 ? undefined : keys);
      if (mine !== asked) return;
      summary = preview; // no maximum download size (D574): only the Pi's disk check refuses for size
    } catch (error) {
      if (mine === asked) {
        refusal = failureText(error);
        summary = undefined; // the size and time of this choice were never shown: no rebuild until a preview succeeds
        startAt = null;
      }
    }
  }

  function change(): void {
    if (served) check(pendingKeys(servedKeys, removed, addedKeys));
  }

  function addRegion(region: CatalogueRegion): void {
    if (!addedKeys.includes(region.key)) added = [...added, region];
    change();
  }

  function dropAddition(key: string): void {
    added = added.filter((region) => region.key !== key);
    change();
  }

  // "Refresh map data": the same regions again, asked and shown as a change made by hand.
  function refresh(): void {
    refreshing = true;
    check([]);
  }

  function dropRefresh(): void {
    refreshing = false;
    summary = undefined;
    refusal = '';
  }

  // Only the planner knows whether this change may be kept; its refusal is shown as it words it.
  async function rebuild(): Promise<void> {
    refusal = '';
    const asRefresh = refreshing && removed.length === 0 && added.length === 0;
    const keys = pendingKeys(servedKeys, removed, addedKeys);
    try {
      await planChange(asRefresh ? undefined : keys, startAt ?? undefined);
    } catch (error) {
      refusal = failureText(error);
      return;
    }
    clearChoice();
    refreshing = false;
    summary = undefined;
    startAt = null;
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
  {:else}
    {#if served.known}
      <section aria-label="What is loaded">
        <h2>Regions with roads</h2>
        <ul aria-label="Loaded regions">
          {#each served.regions as region (region.key)}
            {@const going = removed.includes(region.key)}
            <li>
              <span class="where">{where(region.name, region.parent_name, region.bytes)}</span>
              {#if going}<span class="tag">to be removed</span>{/if}
            </li>
          {/each}
        </ul>
        <p>Total: {sizeText(served.total_bytes)}</p>
        {#if !unavailable}{@render refreshButton()}{/if}
      </section>
    {:else}
      <section aria-label="What is loaded">
        <p>Map coverage unknown</p>
        <p class="muted">
          The map was built before the app kept the regions of a map, so they cannot be listed.
          Refreshing the map data builds the same regions again.
        </p>
        {#if !unavailable}{@render refreshButton()}{/if}
      </section>
    {/if}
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

    {#if !unavailable}
      {#if refreshing}
        <section aria-label="Refresh">
          <p>
            The map data of the same regions is fetched again.
            <button type="button" onclick={dropRefresh}>Don't refresh</button>
          </p>
        </section>
      {/if}
      {#if served.known && added.length > 0}
        <section aria-label="Changes to apply">
          <h2>Pending changes</h2>
          <ul aria-label="Pending changes">
            {#each added as region (region.key)}
              <li>
                <span class="where">{where(region.name, region.parent_name, region.bytes)}</span>
                <span class="tag">to be added</span>
                <button
                  type="button"
                  aria-label={`Don't add ${region.name}`}
                  onclick={() => dropAddition(region.key)}
                >
                  Don't add
                </button>
              </li>
            {/each}
          </ul>
        </section>
      {/if}
      {#if summary && limits}
        <ChangeSummary
          {summary}
          {limits}
          serverOffsetMinutes={piOffset}
          choose={(chosen) => (startAt = chosen)}
          {rebuild}
          canRebuild={!leavesNone}
        />
      {/if}
      {#if refusal}
        <p role="alert">{refusal}</p>
      {/if}
      {#if served.known}
        <section aria-label="Find a region">
          <h2>Add a region</h2>
          <RegionSearch draft={pendingKeys(servedKeys, removed, addedKeys)} add={addRegion} />
        </section>
      {/if}
    {/if}
  {/if}
{/if}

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
  .tag {
    padding: 0 var(--space-2);
    border-radius: var(--radius-pill);
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
    font-size: var(--text-sm);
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
