<script lang="ts">
  // Workspace of one project: the map of the trip, and the phase panel. Build the trip holds the one list of stops and
  // trails with its Add menu (upload GPX trails, click on the map, type coordinates), Start and End from a place's row
  // menu; what a plan is made for is asked by the dialog of "Plan the route" (card t-1224). Every refusal of the
  // planner is shown with its own message, verbatim.
  import { onDestroy } from 'svelte';
  import AddDialog from './AddDialog.svelte';
  import CoverageBox, { joinedNames } from './CoverageBox.svelte';
  import { alertTextOutside, newlyOutside } from './coverageAlerts';
  import { objectiveWords } from './objectives';
  import PlanDialog from './PlanDialog.svelte';
  import PlanPanel from './PlanPanel.svelte';
  import TripList from './TripList.svelte';
  import TripIcons from './TripIcons.svelte';
  import TrackDetailsDialog from './TrackDetailsDialog.svelte';
  import PlaceDetailsDialog from './PlaceDetailsDialog.svelte';
  import TripMap from './TripMap.svelte';
  import TripSettingsDialog from './TripSettingsDialog.svelte';
  import { keepsPolling, plannedText, POLL_MS } from './roadMapView';
  import {
    addPlace,
    changeItem,
    changeTripSettings,
    deleteTownOfRun,
    dismissWarning,
    failureText,
    PlannerError,
    importTracks,
    listItems,
    mergeTracks,
    openProject,
    readCoverage,
    readMapConfig,
    readTownLookup,
    readItem,
    readRoadMap,
    removeItem,
    reverseTrack,
    setAnchors,
    setItemIncluded,
    setItemsIncluded,
    setObjective,
    type UnpavedRoads,
    type ImportOutcome,
    type NewPlace,
    type Objective,
    type Item,
    type Project,
    type TripCoverage,
    type TripSettings,
  } from './api';

  let { projectId }: { projectId: string } = $props();

  let project = $state<Project | undefined>();
  let items = $state<Item[]>([]);
  let itemsRead = $state(false); // the trip is known and the panel has read the runs: the map draws once, not first empty
  let runsRead = $state(false);
  let problem = $state('');
  let shownRunId = $state<string | undefined>(); // the ready run the panel shows (Your route): the map draws it
  let shownRunIsEstimate = $state(false); // its roads are the offline road map: the map's chip says so
  let selectedStop = $state<number | undefined>(); // the itinerary step or the map's number marker picked, on the shown run
  let coverage = $state<TripCoverage | undefined>(); // undefined until read; unreadable counts as unknown, never as a guess
  let servedDate = $state<string | null>(null); // the served map's day: after a rebuild it is the new one
  let servedNames = $state<string[]>([]); // the loaded regions in the road map's own order (the coverage lists them by name)
  let coverageRead = $state(false);
  let placeSearch = $state(false); // the map settings offer "Search for a place"; unreadable counts as not offered
  // Whether the map loaded on this planner says which surfaces are unknown, so that a plan can avoid unpaved roads
  // and record its unpaved km (D586); undefined until the settings are read, and an unreadable setting stays
  // undefined: the dialog then counts it as cannot, and the card of a plan with no figures keeps its own words.
  let mapListsSurfaces = $state<boolean | undefined>(undefined);
  // The owner's town lookup switch, read with the settings the page already reads and handed to the cut (D21): a
  // switch that cannot be read leaves the question at a cut, which the planner then refuses itself.
  let townLookup = $state(true);
  let outsideWarned: string[] = []; // the items already known to be outside: only a new one is warned about
  let warnings = $state<{ id: string; text: string }[]>([]);
  let coverageReads = 0;
  let plannedLine = $state(''); // a rebuild of the road map is planned: when, in Marco's time
  let planningPaused = $state(false); // the planner says it is not planning, from the build to the end of the switch
  let planningBackAt = $state<string | null>(null);
  let rebuildBusy = false; // the last answer had a change planned or running
  let nextRoadMapRead: ReturnType<typeof setTimeout> | undefined;
  let gone = false;
  let stage = $state<HTMLElement | undefined>();
  let unreachedIds = $state<string[]>([]); // what the latest failed run could not reach, for the trip list
  let panel = $state<
    | {
        reload: () => Promise<void>;
        edit: () => void;
        plan: () => Promise<void>;
        routeId: () => string | undefined;
      }
    | undefined
  >();

  const objective = $derived<Objective>(project?.objective ?? 'distance');
  // The extra driving time the trip allows Most corners, as the planner answered it (50 percent until it says).
  const cornerExtra = $derived<number>(project?.corner_extra_pct ?? 50);
  // The trip's answer about unpaved roads, as the planner answered it (allowed until the trip says, D585).
  const unpavedRoads = $derived<UnpavedRoads>(project?.unpaved_roads ?? 'allowed');
  // Whether the trip has an End: without one the planner can make no plan, so the dialog says so instead of
  // starting one (the Start is the trip page's own reason, beside "Plan the route").
  const hasEnd = $derived(
    items.some((item) => item.anchor === 'end' || item.anchor === 'start_end'),
  );

  async function refresh(): Promise<void> {
    items = await listItems(projectId);
  }

  /** The panel says the trip's places changed: an answer of the stints dialog added a town at a cut or took one away
   * with the cut it belonged to (D17), or a plan was asked for, which clears every night the planner had added (D6).
   * The page holds the one list, so it reads that list again and nothing else: the route is already the panel's.
   * A failed read shows on the page. */
  function placesChanged(): void {
    refresh().catch((error: unknown) => (problem = failureText(error)));
  }

  /** The road map's rebuild, read on open and again every 10 seconds while a change is planned or running: the page tells
   * what the planner says (planning_paused) and never works it out from the step. A failure leaves what was known. */
  async function watchRoadMap(): Promise<void> {
    clearTimeout(nextRoadMapRead);
    const answer = await readRoadMap().catch(() => undefined);
    if (gone) return;
    if (!answer) {
      // a failed read leaves what was known, and while a rebuild is busy the next read still comes
      if (rebuildBusy) nextRoadMapRead = setTimeout(() => void watchRoadMap(), POLL_MS);
      return;
    }
    planningPaused = answer.planning_paused;
    planningBackAt = answer.planning_back_at;
    plannedLine =
      answer.change.state === 'planned'
        ? plannedText(answer.change.start_at, answer.server_utc_offset_minutes)
        : '';
    const busy = keepsPolling(answer.change.state);
    const over = rebuildBusy && !busy;
    rebuildBusy = busy;
    if (busy) nextRoadMapRead = setTimeout(() => void watchRoadMap(), POLL_MS);
    // The change is over: the map served may be another now, so the coverage, the box and the panel's sentence are read once more.
    if (over) {
      await readCoverageOfTrip(false);
      await panel?.reload();
    }
  }

  const outsideIds = $derived(coverage?.known ? coverage.outside_item_ids : []);

  /** A warning for each of these items that is still in the trip, naming the regions the road map holds. */
  function outsideWarnings(ids: string[], regionNames: string[]): { id: string; text: string }[] {
    const where = joinedNames(regionNames);
    return ids.flatMap((id) => {
      const item = items.find((i) => i.id === id);
      return item ? [{ id, text: alertTextOutside(item.name, where) }] : [];
    });
  }

  /** The trip's coverage, read after every change of it and never blocking: a failure is an unknown map. With `warn`, an
   * item that has become outside since the last reading is warned about once (each warning can be dismissed). */
  async function readCoverageOfTrip(warn: boolean): Promise<void> {
    const mine = ++coverageReads;
    const [read, served] = await Promise.all([
      readCoverage(projectId).catch(() => undefined),
      readRoadMap().catch(() => undefined),
    ]);
    if (mine !== coverageReads) return; // a later reading is on its way or done
    coverage = read;
    servedDate = served?.served.map_date ?? null;
    servedNames = served?.served.known ? served.served.regions.map((r) => r.name) : [];
    coverageRead = true;
    if (!read?.known) return; // a map the page cannot read changes nothing of what was warned
    const outside = read.outside_item_ids;
    if (warn) {
      warnings = [
        ...warnings,
        ...outsideWarnings(
          newlyOutside(outsideWarned, outside),
          servedNames.length ? servedNames : read.regions,
        ),
      ];
    }
    outsideWarned = outside;
    warnings = warnings.filter((w) => outside.includes(w.id));
  }

  /** A step pressed: the map goes to the stop and, on a phone where the map is above the list, comes into view. */
  function stepPressed(stop: number): void {
    selectedStop = stop;
    if (window.matchMedia?.('(max-width: 1023px)').matches)
      stage?.scrollIntoView({ block: 'nearest' });
  }

  /** The trip changed: its list and the panel's runs (the shown route may be out of date now) are read again. */
  async function changed(): Promise<void> {
    await refresh();
    await readCoverageOfTrip(true);
    await panel?.reload();
  }

  async function attempt(action: () => Promise<unknown>): Promise<boolean> {
    problem = '';
    try {
      await action();
      await changed();
      return true;
    } catch (error) {
      problem = failureText(error);
      return false;
    }
  }

  async function open(): Promise<void> {
    try {
      project = await openProject(projectId);
      await refresh();
      await readCoverageOfTrip(false);
    } catch (error) {
      problem = failureText(error);
    }
    itemsRead = true;
  }

  /** A refusal goes to the Add dialog, which shows it, not to the page; so do the files refused beside the added. */
  async function upload(files: File[]): Promise<ImportOutcome> {
    const outcome = await importTracks(projectId, files);
    readAgain();
    return outcome;
  }

  /** A refusal goes to the Add dialog, which shows it, not to the page. */
  async function typedPlace(place: NewPlace): Promise<void> {
    await addPlace(projectId, place);
    readAgain();
  }

  /** The planner took the item: the Add dialog closes at once and the page reads the trip again behind it; a failed read
   * shows on the page. */
  function readAgain(): void {
    problem = '';
    changed().catch((error: unknown) => (problem = failureText(error)));
  }

  /** Merged trails replace their parts: the list, the coverage and the panel's runs follow; a refusal rejects to the
   * merge dialog, which tells it. */
  async function merge(itemIds: string[]): Promise<void> {
    await mergeTracks(projectId, itemIds);
    await changed();
  }

  /** The trip settings dialog is open (from the settings button beside Add). */
  let settingsOpen = $state(false);

  /** The planner's project after the change; a refusal rejects to the dialog. The loop labels may change: read again. */
  async function saveSettings(change: TripSettings): Promise<void> {
    project = await changeTripSettings(projectId, change);
    await changed();
  }

  /** The item whose details dialog is open (from its row's name, D399). */
  let opened = $state<Item | undefined>();

  const chooseStartAndEnd = (startId: string, endId: string): Promise<boolean> =>
    attempt(() => setAnchors(projectId, startId, endId));

  /** The row's refusal is shown beside the row by the list, so this one rejects; the list and the panel's runs follow.
   * The call is chosen here from the mark on the item (D41): a town the planner added leaves the trip's route by the
   * planning delete, every other place leaves by the catalog delete. */
  async function removeFromTrip(item: Item): Promise<void> {
    if (!(item.added_by_planner && (await leftTheRoute(item))))
      await removeItem(projectId, item.id);
    await changed();
  }

  /** Whether the planner took the town out of the trip's route, which Build the trip does not show but still has.
   * False when there is no route, or the route holds no such town (404): then it is a place like any other. */
  async function leftTheRoute(town: Item): Promise<boolean> {
    const routeId = panel?.routeId();
    if (!routeId) return false;
    try {
      await deleteTownOfRun(routeId, town.id);
      return true;
    } catch (error) {
      if (error instanceof PlannerError && error.status === 404) return false;
      throw error;
    }
  }

  /** In the plan or out (D330): the list shows a refusal beside the row or in its bar, so these reject; the list and the
   * panel's runs follow (the route goes Out of date by the revision, as for a removal); no plan starts. */
  async function switchItem(item: Item, included: boolean): Promise<void> {
    await setItemIncluded(projectId, item.id, included);
    await changed();
  }

  async function switchMany(itemIds: string[], included: boolean): Promise<void> {
    await setItemsIncluded(projectId, itemIds, included);
    await changed();
  }

  /** The dialog that asks what to plan for is open (a press on "Plan the route", card t-1224). */
  let planAsked = $state(false);

  /** Start planning, from the dialog: the planner takes the goal only now, and only when it is another one; a refusal
   * is rejected to the dialog, which shows it and stays open, so the trip keeps the goal it had and no plan is asked
   * for. Once the goal is kept the dialog goes and the panel asks for the plan. */
  async function startPlanning(
    choice: Objective,
    cornerExtraPct: number,
    unpaved: UnpavedRoads,
  ): Promise<void> {
    problem = '';
    const asksCorners = choice === 'corners';
    const cornerChanged = asksCorners && cornerExtraPct !== cornerExtra;
    const unpavedChanged = unpaved !== unpavedRoads;
    if (choice !== objective || cornerChanged || unpavedChanged) {
      project = await setObjective(
        projectId,
        choice,
        asksCorners ? cornerExtraPct : undefined,
        unpavedChanged ? unpaved : undefined,
      );
    }
    planAsked = false;
    await panel?.plan();
  }

  /** A place added on the map changes the project: the item list and the panel's runs (now Stale) are read again. */
  readMapConfig()
    .then((config) => {
      placeSearch = config.place_search === true;
      mapListsSurfaces = config.unpaved_roads_can_be_avoided === true;
    })
    .catch(() => {});

  readTownLookup()
    .then((choice) => (townLookup = choice === 'on'))
    .catch(() => {});

  open();
  void watchRoadMap();
  onDestroy(() => {
    gone = true;
    clearTimeout(nextRoadMapRead);
  });
</script>

<div class="workspace">
  <div class="heading">
    {#if project}
      <h1>{project.name}</h1>
    {/if}
    {#if plannedLine}
      <p class="summary" role="status">{plannedLine}</p>
    {/if}
    {#if problem}
      <p role="alert">{problem}</p>
    {/if}
  </div>

  {#if project}
    <div class="stage" bind:this={stage}>
      {#if itemsRead && runsRead}
        <TripMap
          planRunId={shownRunId}
          {items}
          estimate={shownRunIsEstimate}
          {selectedStop}
          onselectstop={(stop) => (selectedStop = stop)}
        />
      {/if}
    </div>

    <div class="panel">
      <PlanPanel
        bind:this={panel}
        {projectId}
        items={itemsRead ? items : undefined}
        {objective}
        {selectedStop}
        onselectstop={stepPressed}
        onrunshown={(id, estimate) => {
          if (id !== shownRunId) selectedStop = undefined;
          shownRunId = id;
          shownRunIsEstimate = estimate;
          runsRead = true;
        }}
        onplaceschanged={placesChanged}
        {townLookup}
        onunreached={(ids) => (unreachedIds = ids)}
        {outsideIds}
        coverageKnown={coverage?.known === true}
        {planningPaused}
        {planningBackAt}
        onplanpressed={() => (planAsked = true)}
        {mapListsSurfaces}
        {build}
        {trip}
      />
    </div>
  {/if}
</div>

{#if planAsked}
  <PlanDialog
    {objective}
    cornerExtraPct={cornerExtra}
    {unpavedRoads}
    canAvoidUnpaved={mapListsSurfaces === true}
    {hasEnd}
    onstart={startPlanning}
    onclose={() => (planAsked = false)}
  />
{/if}

{#snippet trip()}
  <p class="summary">Your trip cannot be changed while it is planned.</p>
  <!-- Read-only but for the bin of a town the planner added, which the row itself draws (D40). -->
  <TripList {items} readonly onremove={removeFromTrip} />
  <p class="summary">Plan for: {objectiveWords(objective)}</p>
{/snippet}

{#snippet build()}
  {#each warnings as warning (warning.id)}
    <div class="warning" role="alert">
      <span>{warning.text}</span>
      <button
        type="button"
        onclick={() => (warnings = warnings.filter((w) => w.id !== warning.id))}
      >
        Dismiss
      </button>
    </div>
  {/each}
  {#if coverageRead}
    <CoverageBox
      known={coverage?.known ?? false}
      regions={servedNames.length ? servedNames : (coverage?.regions ?? [])}
      mapDate={servedDate ?? coverage?.map_date ?? null}
      groups={coverage?.known ? coverage.groups : []}
    />
  {/if}
  <TripList
    {items}
    {outsideIds}
    {unreachedIds}
    onanchors={chooseStartAndEnd}
    onremove={removeFromTrip}
    onswitch={switchItem}
    onmany={switchMany}
    onmerge={merge}
    onopen={(item) => (opened = item)}
  >
    <span class="header-tools">
      <button
        type="button"
        class="settings"
        aria-label="Trip settings"
        title="Trip settings"
        onclick={() => (settingsOpen = true)}
      >
        <TripIcons name="settings" />
      </button>
      <AddDialog onupload={upload} onplace={typedPlace} {placeSearch} />
    </span>
  </TripList>
  {#if settingsOpen && project}
    <TripSettingsDialog
      {project}
      loops={items.filter((i) => i.type === 'track' && i.loop === true).length}
      save={saveSettings}
      onclose={() => (settingsOpen = false)}
    />
  {/if}
  {#if opened}
    {@const id = opened.id}
    {#key id}
      {#if opened.type === 'track'}
        <TrackDetailsDialog
          load={() => readItem(projectId, id)}
          save={(change) => changeItem(projectId, id, change)}
          reverse={(version) => reverseTrack(projectId, id, version)}
          dismiss={(warningId) => dismissWarning(projectId, warningId)}
          onchanged={readAgain}
          onclose={() => (opened = undefined)}
        />
      {:else}
        <PlaceDetailsDialog
          load={() => readItem(projectId, id)}
          save={(change) => changeItem(projectId, id, change)}
          dismiss={(warningId) => dismissWarning(projectId, warningId)}
          remove={() => removeItem(projectId, id)}
          onchanged={readAgain}
          onclose={() => (opened = undefined)}
        />
      {/if}
    {/key}
  {/if}
{/snippet}

<style>
  /* One column below 1024 px: title, map (phone 45dvh, tablet 50dvh), the phase panel, whose main action is pinned to
     the bottom of the screen. Laptop: the map fills the main column, the panel has its own width and scrolls on its own,
     its main action pinned to the panel's bottom (D264, D289). */
  .workspace {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-4);
    padding: var(--space-4);
  }
  .stage {
    height: 45dvh;
    min-height: 16rem;
  }
  .panel {
    min-width: 0;
  }
  .summary {
    margin: 0;
    color: var(--color-text-muted);
  }
  .warning {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-2);
    border: 1px solid var(--color-warning-fg);
    border-radius: var(--radius-md);
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
  }
  .warning span {
    flex: 1 1 12rem;
  }
  .header-tools {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
  }
  .settings {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 2.75rem;
    padding: 0;
  }
  h1 {
    margin: var(--space-2) 0;
  }

  @media (min-width: 600px) {
    .stage {
      height: 50dvh;
    }
  }

  @media (min-width: 1024px) {
    .workspace {
      grid-template-columns: minmax(0, 1fr) var(--panel-width);
      grid-template-rows: auto minmax(0, 1fr);
      gap: 0;
      height: calc(100dvh - var(--header-height));
      padding: 0;
    }
    .stage {
      grid-column: 1;
      grid-row: 1 / span 2;
      height: auto;
      min-height: 0;
    }
    .heading {
      grid-column: 2;
      grid-row: 1;
      padding: 0 var(--space-4);
    }
    .panel {
      grid-column: 2;
      grid-row: 2;
      overflow-y: auto;
      padding: 0 var(--space-4);
      border-left: 1px solid var(--color-border);
    }
  }
</style>
