<script lang="ts">
  // The plan of a project, one phase at a time (D283, tripPhase): Build the trip with 'Plan the route', Planning with the
  // running job's state (polled every 500 ms) and Stop, then Your route (D444): the latest ready run's title row ('⚠ N'
  // and 'Split into stints' or 'Edit stints', D428, D441), its summary, its Itinerary and its main action; the step
  // 'Build the trip' goes back to the trip (D445).
  // Every refusal shows the planner's own message, verbatim.
  //
  // Export GPX is not offered while a job of this panel is active; the earlier run stays on show meanwhile, and its link
  // returns when the job ends without a new ready run (D208). The limit: the panel knows only the job it started, so after
  // a page reload during a job it offers the latest ready run's export, since nothing on the page says a job runs.
  //
  // While the job is stoppable (ADR-015) 'Stop and use best so far' is offered, and posted once per job; polling then
  // shows how the job ended. The run's messages (run time, label, reuse, a Failed run's failure) and the job's notices
  // are the planner's lines, shown verbatim: the web composes no wording (D211, D223 b), but for a Failed run stored
  // before its messages, which names its reason. A ready run's engine details (run number, provider, objective, its
  // messages, what it included) are not shown (D442): what Marco must check before driving is in the Check dialog.
  //
  // History (D493, D503) sits in the title row of Your route, of Couldn't plan and of an earlier plan, when the trip has a
  // run and no job of this panel is active; it lists the run list the panel reads. An earlier plan (`viewedRun`) is shown
  // read-only, as phase 'route', and named to the page so that the map draws it; Back, a phase change (Build the trip, a
  // new plan) or a page reload close it, while a finished poll and `reload()` re-read the runs and leave it open (D513 7).
  // Back reads 'Back to your route' with a ready route, else 'Back to your trip' (D504 2), and reads the runs again. An
  // earlier failed plan shows only what it stored (D513 2): the coverage lines are the latest failed run's only.
  import { onMount, type Snippet } from 'svelte';
  import ConsideredList from './ConsideredList.svelte';
  import EarlierPlanNote from './EarlierPlanNote.svelte';
  import HistoryDialog from './HistoryDialog.svelte';
  import Itinerary from './Itinerary.svelte';
  import PhaseSteps from './PhaseSteps.svelte';
  import { planWhen, storedPlanWhen } from './planWhen';
  import RouteCard from './RouteCard.svelte';
  import StatusBadge from './StatusBadge.svelte';
  import StintsDialog from './StintsDialog.svelte';
  import {
    checkingSurfacesLine,
    failureLines,
    lookingUpLine,
    namesTooFar,
    planState,
    storedFailureOf,
    storedFailureSentences,
    type LookUpCounts,
    type SurfaceCheckCounts,
  } from './planState';
  import { tripPhase, type TripPhase } from './tripPhase';
  import { durationText } from './duration';
  import { legKmText } from './legKm';
  import { pausedLine } from './roadMapView';
  import { stintsOf, townsAdded } from './stintLayout';
  import { clearedLine } from './stintText';
  import {
    failureText,
    listPlanRuns,
    PlannerError,
    readRoadMap,
    type Incumbent,
    type Item,
    type Objective,
    planRunExportUrl,
    readPlanJob,
    readPlanRun,
    startPlan,
    stopPlanJob,
    type PlanJob,
    type PlanJobState,
    type PlanRun,
    type PlanRunDetail,
  } from './api';

  const POLL_MS = 500;
  const UNREACHABLE = 'unreachable'; // the failure code of a run with an item no road reaches
  const STATE_TEXTS: Partial<Record<PlanJobState, string>> = {
    queued: 'Queued',
    waiting_for_optimizer: 'Waiting for the optimizer',
    solving: 'Solving',
    drawing_roads: 'Drawing the roads',
    finalising: 'Finalising',
  };
  const PHASE_NAMES = {
    loading: 'Your trip',
    build: 'Build the trip',
    planning: 'Planning',
    route: 'Your route',
  };

  let {
    projectId,
    items = undefined,
    objective = 'distance',
    onrunshown,
    onplaceschanged,
    onphase,
    build,
    trip,
    selectedStop = undefined,
    onselectstop,
    planningPaused = false,
    planningBackAt = null,
    onunreached,
    onplanpressed,
    outsideIds = [],
    coverageKnown = false,
    townLookup = true,
    mapListsSurfaces = undefined,
  }: {
    projectId: string;
    /** The trip's items, to tell why Plan the route is not offered yet; left out, the button is always offered. */
    items?: Item[];
    objective?: Objective;
    /** The ready run on show (Your route), for the page's map, and whether it is an estimate; undefined otherwise. */
    onrunshown?: (planRunId: string | undefined, estimate: boolean) => void;
    /** The places of the trip changed by an answer of the stints dialog: the planner added a town at a cut, or took
     * one away with the cut it belonged to; or a plan was asked for, which clears every night the planner had added
     * (D6). The page holds the one list of places, so it reads it again. */
    onplaceschanged?: () => void;
    /** The phase on show, for the page: the map may not add places while the trip is planned. */
    onphase?: (phase: TripPhase) => void;
    /** What Build the trip holds above its main action: the trip's list and the controls that change it. */
    build?: Snippet;
    /** What Planning shows of the trip: a read-only list, no control. */
    trip?: Snippet;
    /** The stop selected on the itinerary or on the map (the page holds it), and what a press on a step tells. */
    selectedStop?: number | undefined;
    onselectstop?: (stop: number) => void;
    /** The planner is not planning (a rebuild of the road map is building or switching), and when it is back. */
    planningPaused?: boolean;
    planningBackAt?: string | null;
    /** The items the latest failed run could not reach, by id from its report (none for a run that listed nothing). */
    onunreached?: (itemIds: string[]) => void;
    /** A press on "Plan the route": the page asks what to plan for and then asks for the plan itself (card t-1224).
     * Left out, the press asks for the plan at once. */
    onplanpressed?: () => void;
    /** The trip's items outside the served road map, and whether the planner could tell (the page reads the coverage). */
    outsideIds?: string[];
    coverageKnown?: boolean;
    /** The owner's town lookup switch, as the page read it: the cut asks about towns only while it is on (D21). */
    townLookup?: boolean;
    /** Whether the serving map says which surfaces are unknown, as the page read it; the card of a plan with no
     * unpaved km reads it to know whether another plan would help (undefined: not read yet). */
    mapListsSurfaces?: boolean | undefined;
  } = $props();

  let pressing = $state(false);
  let editing = $state(false); // back to Build the trip from a ready route and no plan accepted since
  let jobFailed = $state(false); // the last job ended without a run: failed or timed out
  let watchedJobId = $state<string | undefined>();
  let jobState = $state<PlanJobState>('queued');
  let problem = $state('');
  let pollProblem = $state(''); // the job may well still run: polling goes on
  let readyRun = $state<PlanRunDetail | undefined>();
  let readyRunStale = $state(false); // from the run list: the project changed since the run was computed
  let failedRun = $state<PlanRunDetail | undefined>();
  let failedRunStale = $state(false); // the trip changed since the failed run: the failure is Out of date
  let roadMapRegions = $state<string[]>([]); // the served regions' names, read when a run failed for want of a road
  let stoppable = $state(false);
  let stopPressed = $state(false);
  let notices = $state<string[]>([]);
  let incumbent = $state<Incumbent | undefined>();
  let unreadable = $state(false); // the last read of the run list failed: the page does not know whether runs exist
  let firstRead = $state(true); // the run list has not been read yet: the state is Loading
  let endedWithoutRun = $state(''); // a job stopped before the solve: what it did, not a problem
  let jobStopped = $state(false); // the last job ended with no run: failed, timed out or stopped (D359)
  let lookUp = $state<LookUpCounts>({}); // the running job's roads, from its poll (D353)
  let surfaceCheck = $state<SurfaceCheckCounts>({}); // the drives read for their surface, from its poll (D593)
  let runs = $state<PlanRun[]>([]); // the run list as last read: the plan history
  let viewedRun = $state<PlanRunDetail | undefined>(); // an earlier plan on show, read-only (D503)
  let historyOpen = $state(false);
  let viewing = 0; // bumped by every move away from an earlier plan: a read that arrives after one is dropped (D513 7)

  let nextPoll: ReturnType<typeof setTimeout> | undefined;
  let gone = false;

  const NOT_READY_EMPTY = 'Add a trail or place first.';
  const NOT_READY_NO_START = 'Set a Start: press S on a place.';
  // One reason at a time: the trip's own first (Marco can act on it), then the pause of a rebuild (D298, D309). The
  // planner's own refusal words (D211) stay for a race.
  const notReady = $derived.by((): string => {
    if (items === undefined) return planningPaused ? pausedLine(planningBackAt) : '';
    if (items.length === 0) return NOT_READY_EMPTY;
    const hasStart = items.some((item) => item.anchor === 'start' || item.anchor === 'start_end');
    if (!hasStart) return NOT_READY_NO_START;
    return planningPaused ? pausedLine(planningBackAt) : '';
  });

  const jobActive = $derived(pressing || watchedJobId !== undefined); // through a lost connection too: it may still run
  const unreachedNames = $derived(
    (failedRun?.report?.considered ?? [])
      .filter((item) => item.status === 'failed')
      .map((item) => ({ id: item.item_id, name: item.name, off_road_m: item.off_road_m })),
  );
  const unreached = $derived(unreachedNames.map((item) => item.id));
  const coverage = $derived({ outsideIds, known: coverageKnown, regions: roadMapRegions });
  // A run no road reaches whose report names a place too far from a road: those lines stand in for the failure (D489).
  const tooFar = $derived(
    failedRun?.failure_reason === UNREACHABLE &&
      namesTooFar(unreachedNames, coverage, failedRun.report ?? {}),
  );
  const phase = $derived(
    viewedRun
      ? 'route'
      : tripPhase({
          loading: firstRead,
          jobActive,
          readyRun: readyRun !== undefined,
          editing,
        }),
  );
  const historyOffered = $derived(runs.length > 0 && !jobActive);
  // The plan on show: the earlier one, else Your route's ready run, else the latest failed run under Couldn't plan.
  const shownRunId = $derived(viewedRun?.id ?? (phase === 'route' ? readyRun?.id : failedRun?.id));
  const backLabel = $derived(readyRun ? 'Back to your route' : 'Back to your trip');
  const look = $derived(
    planState({
      loading: firstRead,
      planning: jobActive,
      failed: jobFailed || (failedRun !== undefined && !failedRunStale),
      stale:
        (readyRun !== undefined && readyRunStale) || (failedRun !== undefined && failedRunStale),
      readyRunNumber: readyRun?.number,
      unreadable,
      stoppedWithoutRun: jobStopped,
    }),
  );
  // A ready route is on show under a failed plan; a plan stopped with no run over an Out of date route leaves it Out of
  // date (D359), its own card.
  const previous = $derived(failedRun !== undefined || (jobFailed && look.state !== 'stale'));
  // Your route shows the badge only under a failed plan; the other phases show it whenever the state is known.
  // The stints of the ready run on show (D426): planning again clears them, as the line beside Plan the route says.
  const shownStints = $derived(readyRun ? stintsOf(readyRun).items : []);
  // The nights the planner added to that same route: planning again clears them with the stints (D6), and the line
  // beside Plan the route names both.
  const shownTowns = $derived(readyRun ? townsAdded(readyRun.stops) : 0);
  const showsBadge = $derived(
    !viewedRun && (phase === 'route' ? previous : look.state !== 'unknown'),
  );
  // Couldn't plan with no route on show: History beside its status, as its title row.
  const historyBesideBadge = $derived(
    historyOffered && !viewedRun && phase !== 'route' && (failedRun !== undefined || jobFailed),
  );

  function closeEarlierPlan(): void {
    viewing += 1;
    viewedRun = undefined;
  }

  function showRoute(): void {
    closeEarlierPlan();
    editing = false;
  }

  function toBuild(): void {
    closeEarlierPlan();
    editing = true;
  }

  /** A plan of the history: the one on show only closes the dialog; Your route's or the latest failed one is shown as
   * such; any other is read and shown read-only. */
  async function openRun(runId: string): Promise<void> {
    historyOpen = false;
    if (runId === readyRun?.id || runId === failedRun?.id) {
      showRoute();
      return;
    }
    const request = ++viewing;
    try {
      const run = await readPlanRun(runId);
      if (request === viewing) viewedRun = run;
    } catch (error) {
      if (request === viewing) problem = failureText(error);
    }
  }

  /** Back from an earlier plan to the phase on show before, the runs read again (a plan may have finished meanwhile). */
  async function back(): Promise<void> {
    showRoute();
    await showLatestRuns();
  }

  function highestNumbered(runs: PlanRun[]): PlanRun | undefined {
    return runs.reduce<PlanRun | undefined>(
      (best, run) => (best === undefined || run.number > best.number ? run : best),
      undefined,
    );
  }

  /** Only to explain an unreachable item: without the answer the sentence names no region. */
  async function readRoadMapRegions(): Promise<void> {
    try {
      const { served } = await readRoadMap();
      roadMapRegions = served.known ? served.regions.map((region) => region.name) : [];
    } catch {
      roadMapRegions = [];
    }
  }

  /** The highest-numbered ready run stays on show under the failure of a later run. */
  async function showLatestRuns(): Promise<void> {
    try {
      runs = await listPlanRuns(projectId);
      const latest = highestNumbered(runs);
      const ready = highestNumbered(runs.filter((run) => run.status === 'ready'));
      failedRun = latest && latest !== ready ? await readPlanRun(latest.id) : undefined;
      failedRunStale = failedRun !== undefined && latest?.stale === true;
      if (failedRun?.failure_reason === UNREACHABLE) await readRoadMapRegions();
      readyRun = ready ? await readPlanRun(ready.id) : undefined;
      readyRunStale = ready?.stale === true;
      unreadable = false;
    } catch (error) {
      problem = failureText(error);
      unreadable = true;
    }
    firstRead = false;
  }

  /** A change of the trip made elsewhere on the page (a place added on the map) takes Marco back to building. */
  /** Asks for the plan: the page's dialog has the goal it is to be planned for (card t-1224). */
  export async function plan(): Promise<void> {
    await calculate();
  }

  /** A press on "Plan the route", in Build the trip or on an out-of-date route: the page is asked what to plan for. */
  function planPressed(): void {
    if (onplanpressed) {
      onplanpressed();
      return;
    }
    void calculate();
  }

  export function edit(): void {
    toBuild();
  }

  /** The latest ready route of the trip, on show or behind Build the trip: the one that holds the planner's towns. */
  export function routeId(): string | undefined {
    return readyRun?.id;
  }

  /** The page asks for the runs again, e.g. after a POI added on the map, so that the latest shows Stale at once. */
  export async function reload(): Promise<void> {
    await showLatestRuns();
  }

  /** The best route so far: road seconds as a duration for `time`, road metres as km for `distance`. */
  function bestSoFar(found: Incumbent): string {
    return objective === 'time' ? durationText(found.objective) : legKmText(found.objective / 1000);
  }

  function stopWatching(): void {
    clearTimeout(nextPoll);
    watchedJobId = undefined;
    pollProblem = '';
    stoppable = false;
  }

  function pollSoon(jobId: string): void {
    nextPoll = setTimeout(() => void poll(jobId), POLL_MS);
  }

  function watch(jobId: string): void {
    stopWatching();
    if (gone) return;
    watchedJobId = jobId;
    jobState = 'queued';
    stopPressed = false;
    pollSoon(jobId);
  }

  async function showJob(jobId: string, job: PlanJob): Promise<void> {
    pollProblem = '';
    jobState = job.state;
    stoppable = job.stoppable === true;
    incumbent = job.incumbent ?? undefined;
    if (job.notices && job.notices.length > 0) notices = job.notices;
    lookUp = { legs_total: job.legs_total, legs_new: job.legs_new, legs_cached: job.legs_cached };
    surfaceCheck = { drives_total: job.drives_total, drives_checked: job.drives_checked };
    if (job.state === 'failed' || job.state === 'timed_out') {
      stopWatching();
      jobFailed = true;
      jobStopped = true;
      problem = job.message ?? failureText(undefined);
    } else if (job.state === 'cancelled') {
      stopWatching();
      jobStopped = true;
      endedWithoutRun = job.message ?? '';
    } else if (job.state === 'done') {
      await showLatestRuns(); // still watching, so that the earlier run's export does not come back meanwhile
      stopWatching();
    } else {
      pollSoon(jobId);
    }
  }

  function showPollFailure(jobId: string, error: unknown): void {
    if (error instanceof PlannerError && error.status === 404) {
      stopWatching();
      problem = failureText(error);
    } else {
      pollProblem = failureText(error);
      pollSoon(jobId);
    }
  }

  async function poll(jobId: string): Promise<void> {
    try {
      const job = await readPlanJob(jobId);
      if (jobId === watchedJobId) await showJob(jobId, job);
    } catch (error) {
      if (jobId === watchedJobId) showPollFailure(jobId, error);
    }
  }

  async function calculate(ignoreMemo = false): Promise<void> {
    // The planner clears the nights it added to the route on show before it answers this press, whether it plans or
    // refuses (D6), so the page is told to read the trip's places again once the press is over.
    const clearsTowns = shownTowns > 0;
    pressing = true;
    jobFailed = false;
    jobStopped = false;
    lookUp = {};
    surfaceCheck = {};
    problem = '';
    endedWithoutRun = '';
    notices = [];
    failedRun = undefined;
    closeEarlierPlan();
    incumbent = undefined;
    let refused = false;
    try {
      const accepted = await startPlan(projectId, ignoreMemo);
      notices = accepted.notices ?? [];
      editing = false;
      watch(accepted.job_id);
    } catch (error) {
      problem = failureText(error);
      refused = true;
    }
    if (clearsTowns) {
      // A refused press leaves the route on show in front of Marco, and the nights are already gone from it, so that
      // route is read again; an accepted press shows the trip, and its job's own run is read when the job ends.
      if (refused) await showLatestRuns();
      onplaceschanged?.();
    }
    pressing = false;
  }

  /** Once per job: the button stays disabled after the press, and polling shows how the job ends. */
  async function stop(): Promise<void> {
    const jobId = watchedJobId;
    if (jobId === undefined || stopPressed) return;
    stopPressed = true;
    try {
      await stopPlanJob(jobId);
    } catch (error) {
      if (jobId === watchedJobId) {
        stopPressed = false;
        problem = failureText(error);
      }
    }
  }

  $effect(() => {
    // The route is on the map only on Your route: while the trip is built or planned the map shows the trip's items.
    if (firstRead) return; // the runs are not read yet: nothing to say, the page's map waits for it
    const route = phase === 'route' ? readyRun : undefined;
    const shown = viewedRun ? (viewedRun.status === 'ready' ? viewedRun : undefined) : route;
    onrunshown?.(shown?.id, shown?.estimate === true);
  });

  $effect(() => {
    onphase?.(phase);
  });

  $effect(() => {
    onunreached?.(unreached);
  });

  onMount(() => {
    void showLatestRuns();
    return () => {
      gone = true;
      stopWatching();
    };
  });
</script>

{#snippet stintsControl()}
  {#if readyRun}
    <StintsDialog
      runId={readyRun.id}
      {projectId}
      stops={readyRun.stops}
      stints={stintsOf(readyRun)}
      {townLookup}
      onstints={(stints) => {
        if (readyRun) readyRun = { ...readyRun, stints };
      }}
      onrun={(run) => {
        readyRun = run;
        // The dialog answers with a route only where it changed the trip's places: a town picked at a cut, or the
        // town a joined-back cut took with it. The page reads its places again (D17).
        onplaceschanged?.();
      }}
      onnewer={showLatestRuns}
    />
  {/if}
{/snippet}

{#snippet outsideTheRoadMap(run: PlanRunDetail)}
  {#if run.failure_reason === UNREACHABLE}
    {#each failureLines(unreachedNames, coverage, run.report ?? {}) as line, index (index)}
      <p>{line}</p>
    {/each}
  {/if}
{/snippet}

{#snippet historyButton()}
  <button type="button" aria-haspopup="dialog" onclick={() => (historyOpen = true)}>History</button>
{/snippet}

{#snippet badge()}
  <StatusBadge
    tone={look.role}
    fill={look.fill}
    glyph={look.glyph}
    label={look.label}
    data-plan-state={look.state}
    aria-busy={look.state === 'loading' ? 'true' : undefined}
  />
{/snippet}

{#snippet earlierPlan(run: PlanRunDetail)}
  {#if run.status === 'ready'}
    <RouteCard
      {run}
      {look}
      exportUrl={planRunExportUrl(run.id)}
      stints={stintsOf(run).items}
      history={historyOffered ? historyButton : undefined}
      old={{ back: backLabel, onback: back }}
      {mapListsSurfaces}
    >
      <Itinerary
        stops={run.stops}
        stints={stintsOf(run).items}
        selected={selectedStop}
        onselect={onselectstop}
      />
    </RouteCard>
  {:else}
    <div class="bar">
      <h3>Plan of {storedPlanWhen(run.created_at)}</h3>
      {#if historyOffered}{@render historyButton()}{/if}
    </div>
    <EarlierPlanNote />
    <div class="failed">
      <p><strong>Couldn't plan</strong></p>
      {#each storedFailureSentences(storedFailureOf(run)) as line, index (index)}
        <p>{line}</p>
      {/each}
    </div>
    <ConsideredList {run} />
    <div class="main-action">
      <button type="button" class="primary" onclick={back}>{backLabel}</button>
    </div>
  {/if}
{/snippet}

<div class="plan">
  <PhaseSteps
    {phase}
    canShowRoute={readyRun !== undefined && !jobActive}
    onshowroute={showRoute}
    onbuild={toBuild}
  />

  <section class="phase" aria-label={PHASE_NAMES[phase]}>
    {#if historyBesideBadge}
      <div class="bar">
        {#if showsBadge}{@render badge()}{/if}
        {@render historyButton()}
      </div>
    {:else if showsBadge}
      {@render badge()}
    {/if}
    {#if phase === 'planning'}
      <div class="progress" role="progressbar" aria-label="Planning" data-testid="plan-progress">
        <span></span>
      </div>
    {/if}

    {#if watchedJobId && jobState === 'computing_legs'}
      <p role="status">{lookingUpLine(lookUp)}</p>
    {:else if watchedJobId && jobState === 'checking_surfaces'}
      <p role="status">{checkingSurfacesLine(surfaceCheck)}</p>
    {:else if watchedJobId && STATE_TEXTS[jobState]}
      <p role="status">{STATE_TEXTS[jobState]}</p>
    {/if}
    {#if watchedJobId && incumbent}
      <p class="best">Best so far: {bestSoFar(incumbent)}</p>
    {/if}
    {#each notices as notice (notice)}
      <p class="notice">{notice}</p>
    {/each}
    {#if endedWithoutRun}
      <p>{endedWithoutRun}</p>
    {/if}
    {#if problem}
      <p role="alert">{problem}</p>
    {/if}
    {#if pollProblem}
      <p role="alert">{pollProblem}</p>
    {/if}
    {#if viewedRun}
      {@render earlierPlan(viewedRun)}
    {:else if failedRun && failedRunStale}
      <p>
        The trip changed since {failedRun.created_at
          ? `the plan of ${planWhen(failedRun.created_at)}`
          : 'this plan'} failed. Plan the route again.
      </p>
    {:else if failedRun && tooFar}
      <div role="alert">
        {@render outsideTheRoadMap(failedRun)}
      </div>
    {:else if failedRun}
      <div role="alert">
        {#each storedFailureSentences(storedFailureOf(failedRun)) as line, index (index)}
          <p>{line}</p>
        {/each}
        {@render outsideTheRoadMap(failedRun)}
      </div>
    {/if}
    {#if failedRun && !viewedRun}
      <ConsideredList run={failedRun} />
    {/if}

    {#if viewedRun}
      <!-- the earlier plan above is the whole body -->
    {:else if phase === 'build'}
      {@render build?.()}
      <div class="main-action">
        <button
          type="button"
          class="primary"
          disabled={notReady !== ''}
          aria-describedby={notReady ? 'plan-not-ready' : undefined}
          onclick={planPressed}
        >
          Plan the route
        </button>
        {#if notReady}
          <p id="plan-not-ready" class="not-ready">{notReady}</p>
        {/if}
        {#if shownStints.length > 0}
          <p class="cleared">{clearedLine(shownStints.length, shownTowns)}</p>
        {/if}
      </div>
    {:else if phase === 'planning'}
      {@render trip?.()}
      {#if watchedJobId && stoppable}
        <div class="main-action">
          <button type="button" class="danger" disabled={stopPressed} onclick={stop}>
            Stop and use best so far
          </button>
        </div>
      {/if}
    {:else if phase === 'route' && readyRun}
      <RouteCard
        run={readyRun}
        {look}
        {previous}
        exportUrl={planRunExportUrl(readyRun.id)}
        onplan={planPressed}
        onreoptimise={() => calculate(true)}
        stoppedWithoutRun={jobStopped}
        stints={shownStints}
        stintsControl={readyRun.stops.length > 0 ? stintsControl : undefined}
        history={historyOffered ? historyButton : undefined}
        {mapListsSurfaces}
      >
        <Itinerary
          stops={readyRun.stops}
          stints={shownStints}
          selected={selectedStop}
          onselect={onselectstop}
        />
      </RouteCard>
    {/if}
  </section>
</div>

{#if historyOpen}
  <HistoryDialog
    {runs}
    shownId={shownRunId}
    onopen={(runId) => void openRun(runId)}
    onclose={() => (historyOpen = false)}
  />
{/if}

<style>
  .plan {
    display: grid;
    gap: var(--space-3);
    min-height: 100%;
    align-content: start;
  }
  .phase {
    display: grid;
    gap: var(--space-2);
    align-content: start;
  }
  .phase > :global(*) {
    justify-self: start;
  }
  .phase > :global(p),
  .phase > :global(div),
  .phase > :global(ul),
  .phase > :global(ol),
  .phase > :global(section) {
    justify-self: stretch;
  }
  p {
    margin: 0;
  }
  .progress {
    height: var(--space-1);
    overflow: hidden;
    border-radius: var(--radius-pill);
    background: var(--color-info-bg);
  }
  .progress span {
    display: block;
    width: 40%;
    height: 100%;
    background: var(--color-info-fg);
    animation: slide 1.4s ease-in-out infinite alternate;
  }
  @keyframes slide {
    to {
      transform: translateX(150%);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .progress span {
      width: 100%;
      animation: none;
    }
  }
  /* The title row of Couldn't plan and of an earlier failed plan, as Your route's: the status or heading left,
     History right. */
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
  .failed {
    display: grid;
    gap: var(--space-1);
    padding: var(--space-2) var(--space-3);
    border-left: 3px solid var(--color-danger-fg);
    background: var(--color-danger-bg);
    overflow-wrap: anywhere;
  }
  .not-ready,
  .cleared {
    margin-top: var(--space-1);
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .best,
  .notice {
    margin: var(--space-1) 0;
  }
  .notice {
    color: var(--color-warning-fg);
  }
</style>
