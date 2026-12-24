<script lang="ts">
  // The "Road map" screen (US-27; slice 12d phases, D559): the phase controller. A step bar says where Marco is; Your map
  // shows what is loaded (count and size, the map date with its age, the last change, the regions read-only, or "Map
  // coverage unknown" before the first rebuild from the app) with "Change regions" and "Refresh map data", and the roads
  // the planner remembers in their own closed panel. Choose changes (RegionDraftList) holds the changes in a draft and asks
  // the planner nothing until "Review changes". Review (ChangeSummary) shows the planner's size and time for exactly the
  // draft's regions, or for "Refresh map data" the same regions, and plans it now or tonight; "Back to changes" keeps the
  // draft. Applying (ApplyingPanel) shows a planned or running change with its steps and Cancel, and nothing that edits
  // the regions; the page asks the planner again every 10 seconds, so any device opened later shows the same panel. Done
  // and Not applied (ChangeEndedPanel) stay until Marco acts, on every device (D564): "See road map" and "Discard
  // changes" close the ended change on the planner, "Try again" plans the kept change's regions once more, "Edit
  // changes" opens them as the draft. The served list is never touched until a rebuild ends well.
  import {
    PlannerError,
    endChange,
    failureText,
    planChange,
    previewChange,
    readRoadMap,
    readTownLookup,
    searchRegions,
    setTownLookup,
    type ChangePreview,
    type LastRoadMapChange,
    type RoadMapChange,
    type RoadMapLimits,
    type ServedRoadMap,
    type TownLookup,
  } from './api';
  import ApplyingPanel from './ApplyingPanel.svelte';
  import ChangeEndedPanel from './ChangeEndedPanel.svelte';
  import ChangeSummary from './ChangeSummary.svelte';
  import KnownRoadsBox from './KnownRoadsBox.svelte';
  import RegionDraftList from './RegionDraftList.svelte';
  import RoadMapStepBar from './RoadMapStepBar.svelte';
  import { ageText, lastChangeText, RegionDraft, type Offer } from './roadMapDraft';
  import { onDestroy } from 'svelte';
  import {
    keepsPolling,
    mapDateText,
    phaseOf,
    POLL_MS,
    regionLine,
    regionsText,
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
  // The download Review gave for the change just applied (the planner gives its size again only while downloading).
  let appliedBytes = $state<number | null>(null);
  let refreshing = $state(false);
  let shownChange = $state<RoadMapChange | undefined>(); // the planner's change, whatever its state
  let lastChange = $state<LastRoadMapChange | null>(null);
  let choosing = $state(false);
  let reviewing = $state(false);
  let draft = $state.raw<RegionDraft | undefined>();
  // What Review asks the planner about and plans: exactly the draft's regions (none for "Refresh map data"), and the
  // removed regions the draft replaces with the region holding them.
  let reviewKeys = $state.raw<string[] | undefined>();
  let insideOf = $state.raw<Record<string, string>>({});
  let asked = 0;

  // The switch over the planner's town lookup (D21; words under it D12): the owner keeps the road map on this
  // screen and the towns are read from that map, so his town lookup is one more box here. The screen shows the
  // choice the planner kept, never a guess of its own, so the box appears once that choice has been read.
  let townLookup = $state<TownLookup | undefined>();
  let lookupBusy = $state(false);
  let lookupFailure = $state('');

  readTownLookup()
    .then((choice) => (townLookup = choice))
    .catch(() => {});

  /** The switch Marco just pressed: the planner keeps it, and the screen then shows what it really kept. */
  async function switchTownLookup(on: boolean): Promise<void> {
    lookupBusy = true;
    lookupFailure = '';
    try {
      townLookup = await setTownLookup(on ? 'on' : 'off');
    } catch (error) {
      lookupFailure = failureText(error);
      townLookup = on ? 'off' : 'on'; // nothing was kept, so the switch goes back to the choice that still holds
    }
    lookupBusy = false;
  }

  // The planner is asked once on open, and again every 10 seconds while a change is planned or running. Only the answer
  // to the latest read is shown (an earlier one answering late never undoes it), and only that answer sets the one timer.
  let nextRead: ReturnType<typeof setTimeout> | undefined;
  let latestRead = 0;
  let gone = false;
  onDestroy(() => {
    gone = true;
    clearTimeout(nextRead);
  });

  function readAgainLater(): void {
    clearTimeout(nextRead);
    if (planned && !gone) nextRead = setTimeout(() => void read(), POLL_MS);
  }

  function read(): Promise<void> {
    clearTimeout(nextRead);
    const mine = ++latestRead;
    return readRoadMap().then(
      (answer) => {
        if (mine !== latestRead) return;
        failure = '';
        now = Date.now();
        backAt = answer.planning_back_at;
        served = answer.served;
        limits = answer.limits;
        piOffset = answer.server_utc_offset_minutes;
        shownChange = answer.change;
        lastChange = answer.last_change ?? null;
        planned = answer.change && keepsPolling(answer.change.state) ? answer.change : undefined;
        readAgainLater();
      },
      (error: unknown) => {
        if (mine !== latestRead) return;
        failure = failureText(error);
        // a change that is planned or running goes on whatever one read says: the next read may answer
        readAgainLater();
      },
    );
  }
  read();

  /** A draft of the loaded regions, nothing changed yet. */
  const loadedDraft = (regions: ServedRoadMap['served']['regions']): RegionDraft =>
    new RegionDraft(
      regions.map((region) => ({ key: region.key, name: region.name, bytes: region.bytes ?? 0 })),
    );

  /** The change not applied as a draft of the loaded regions: each added region as the list of regions answers it beside
   * the loaded ones (its size, and the regions it replaces), the other removed regions marked Removing. */
  async function keptDraft(kept: RoadMapChange): Promise<RegionDraft> {
    const regions = served?.regions ?? [];
    const again = loadedDraft(regions);
    const loadedKeys = regions.map((region) => region.key);
    const replaced: string[] = [];
    for (const region of kept.added) {
      const offer = await offerOf(region, loadedKeys);
      replaced.push(...offer.replaces.map(({ key }) => key));
      again.add(offer);
    }
    for (const region of kept.removed) if (!replaced.includes(region.key)) again.remove(region.key);
    return again;
  }

  /** The region as the list of regions answers it beside `draftKeys`: its size and whether it may be added are the
   * planner's. A search the planner refuses, a region it no longer lists, one it cannot size or may not add is
   * refused in its words: the kept change is never opened, nor planned, with a region of unknown size. */
  async function offerOf(
    region: { key: string; name: string },
    draftKeys: string[],
  ): Promise<Offer> {
    const found = await searchRegions(region.name, draftKeys);
    const answer = found.find((result) => result.key === region.key);
    if (!answer) throw new PlannerError(`${region.name} is not in the list of regions any more`);
    if (answer.bytes === null)
      throw new PlannerError(
        `The size of ${region.name} cannot be told right now - try again later`,
      );
    if (!answer.can_add) throw new PlannerError(`${region.name} cannot be added to these changes`);
    return { ...answer, bytes: answer.bytes };
  }

  // "Try again": the kept change's regions planned once more, now (a refresh plans the refresh again). The road map is
  // read again either way: another device may have planned or closed a change meanwhile.
  async function tryAgain(): Promise<void> {
    if (!shownChange) return;
    const refresh = shownChange.added.length === 0 && shownChange.removed.length === 0;
    try {
      await planChange(refresh ? undefined : (await keptDraft(shownChange)).keys());
      appliedBytes = null;
      clearChoice();
    } finally {
      await read();
    }
  }

  // "Edit changes": the kept change opens as the draft in Choose changes; the ended change stays until it is replaced.
  async function editKept(): Promise<void> {
    if (!shownChange) return;
    draft = await keptDraft(shownChange);
    choosing = true;
  }

  // "See road map" and "Discard changes": the planner closes the ended change (204); the map and the last change stay.
  // The road map is read again either way: another device may have closed it first (409).
  async function close(): Promise<void> {
    try {
      await endChange();
      clearChoice();
    } finally {
      await read();
    }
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

  const phase = $derived(phaseOf({ change: shownChange }, { choosing, reviewing }));

  // "Change regions": a draft of the loaded regions, nothing changed yet.
  function chooseChanges(): void {
    if (!served) return;
    draft = loadedDraft(served.regions);
    choosing = true;
  }

  // "Review changes": the planner is asked the size and time of exactly the draft's regions, the first request of the
  // whole workflow; the draft is kept for "Back to changes".
  function review(): void {
    if (!draft) return;
    reviewKeys = draft.keys();
    insideOf = Object.fromEntries(
      draft
        .rows()
        .flatMap(({ region, mark }) => (mark.kind === 'replaced' ? [[region.key, mark.by]] : [])),
    );
    choosing = false;
    reviewing = true;
    check(reviewKeys);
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
    appliedBytes = summary?.download_bytes ?? null;
    clearChoice();
    await read();
  }

  // Cancel on Applying: the planner's answer (or its refusal) is the panel's to say; the road map is read again either way.
  async function cancel(): Promise<'stopping' | 'ended'> {
    try {
      return await endChange();
    } finally {
      await read();
    }
  }
</script>

<h1>Road map</h1>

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
        <ul aria-label="Loaded regions">
          {#each served.regions as region (region.key)}
            <li>
              <span class="where">{regionLine(region.name, region.parent_name, region.bytes)}</span>
            </li>
          {/each}
        </ul>
      {/if}
      {#if unavailable}
        <p role="status">{unavailable}</p>
      {:else}
        <div class="actions">
          {#if served.known}
            <button type="button" class="primary" onclick={chooseChanges}> Change regions </button>
          {/if}
          <button type="button" onclick={refresh}>Refresh map data</button>
        </div>
      {/if}
    </section>
    <KnownRoadsBox />
    {#if townLookup}
      <section class="box" aria-label="Towns the planner may look up">
        <h2>Towns the planner may look up</h2>
        <p class="sub">
          At the end of each stint, the planner can offer the nearby towns for that night, so you
          can look for a hotel. It reads the towns from the road map loaded on this planner, so it
          asks nothing outside the house. Switch it off and no stint asks about towns.
        </p>
        <label class="switch">
          <input
            type="checkbox"
            checked={townLookup === 'on'}
            disabled={lookupBusy}
            onchange={(event) => void switchTownLookup(event.currentTarget.checked)}
          />
          Offer a nearby town at the end of each stint
        </label>
        {#if lookupFailure}
          <p role="alert">{lookupFailure}</p>
        {/if}
      </section>
    {/if}
  {:else if phase === 'choose' && draft}
    <RegionDraftList {draft} discard={clearChoice} {review} />
  {:else if phase === 'review'}
    {@render reviewPhase()}
  {:else if phase === 'applying' && planned}
    <ApplyingPanel
      change={planned}
      downloadBytes={appliedBytes}
      {backAt}
      {now}
      {piOffset}
      {cancel}
    />
  {:else if (phase === 'done' || phase === 'failed') && shownChange}
    <ChangeEndedPanel
      change={shownChange}
      {served}
      {lastChange}
      seeMap={close}
      {tryAgain}
      edit={editKept}
      discard={close}
    />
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
  .box {
    margin: var(--space-4) 0;
    padding: var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  .sub {
    color: var(--color-text-muted);
  }
  .switch {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  /* The app's own box, not the browser's: a field's border and radius, touch-sized on a phone. */
  .switch input[type='checkbox'] {
    appearance: none;
    flex: none;
    width: var(--target-min);
    height: var(--target-min);
    margin: 0;
    padding: 0;
    cursor: pointer;
  }
  .switch input[type='checkbox']:checked {
    border-color: var(--color-accent);
    background: var(--color-accent)
      url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M5 12.5l4.5 4.5L19 7.5' fill='none' stroke='white' stroke-width='3' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E")
      center / 70% no-repeat;
  }
  .switch input[type='checkbox']:disabled {
    border-style: dashed;
    cursor: default;
  }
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
