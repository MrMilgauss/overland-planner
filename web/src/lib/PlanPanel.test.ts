// The plan of a project (slices 01b and 02, the phases of 12b): Plan the route, polling every 500 ms, the Itinerary with its Totals and Export
// GPX, each job state, each refusal and a Failed run's report. The fetch stub stands in for the planner's HTTP API (the port of the page); only setTimeout is faked,
// so the polling clock is the test's.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, steps 04-10 and 05-11); the job's states are property-tested on
// the server (steps 04-04, 04-09), and the journey runs in a real browser (test_slice_01b.py). Slice 03 (06-11): Stop, the
// labels, messages and notices, and Re-optimise are pinned by examples here; the invariants behind them are the property
// tests of steps 06-06 to 06-10. Slice avoid-unpaved: the unpaved and unknown km of a plan and of each stop, the card
// of a run that found no paved road, and a run that names a place with no paved road beside a place no road reaches at
// all, each place reading the reason of its own, with the road-map regions named once and nothing said twice.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import PlanPanel from './PlanPanel.svelte';
import { planWhen } from './planWhen';
import type { Item } from './api';

// Export GPX is a button calling downloadGpx (D524, D537); every other call goes through the fetch stub.
const api = vi.hoisted(() => ({
  downloadGpx: vi.fn<(href: string, fallbackName?: string) => Promise<void>>(async () => {}),
}));
vi.mock('./api', async (actual) => ({ ...(await actual<typeof import('./api')>()), ...api }));

type Reply = { status: number; body: unknown } | 'network down';
type Routes = Record<string, Reply | Reply[]>;
type PlannerStub = (url: string, init?: RequestInit) => Promise<Response>;

const RUNS = '/api/projects/p1/plan-runs';
const JOB = '/api/plan-jobs/j1';
const NO_RUNS: Reply = { status: 200, body: [] };
const ACCEPTED: Reply = { status: 202, body: { job_id: 'j1' } };
const CASA = { name: 'Casa Marco, Torino', type: 'poi', leg_km: null, entry: null, exit: null };

function job(state: string, fields: Record<string, unknown> = {}): Reply {
  return {
    status: 200,
    body: { state, reason: null, message: null, plan_run_id: null, elapsed_s: 1.5, ...fields },
  };
}

function listed(...runs: [string, number, string][]): Reply {
  return { status: 200, body: runs.map(([id, number, status]) => ({ id, number, status })) };
}

const TOTALS = {
  road_km: 412.25,
  road_s: 34_800,
  offroad_km: 98.75,
  offroad_s: 29_400,
  total_km: 511.0,
  total_s: 64_200,
};

function readyRun(
  id: string,
  number: number,
  stopName = 'Briancon',
  totals: typeof TOTALS | null = null,
  fields: Record<string, unknown> = {},
): Reply {
  const stop = { ...CASA, name: stopName, leg_km: 12.25 };
  return {
    status: 200,
    body: {
      id,
      project_id: 'p1',
      number,
      status: 'ready',
      failure_reason: null,
      stops: [CASA, stop],
      totals,
      report: null,
      estimate: false,
      ...fields,
    },
  };
}

/** A Failed run names its code; one stored before the report (05-08) has none, one stored before the messages none. */
function failedRun(
  id: string,
  number: number,
  code: string,
  report: string | null = null,
  messages?: string[],
): Reply {
  return {
    status: 200,
    body: {
      id,
      project_id: 'p1',
      number,
      status: 'failed',
      failure_reason: code,
      stops: [],
      totals: null,
      report: report === null ? null : { reason: report },
      estimate: false,
      ...(messages === undefined ? {} : { messages }),
    },
  };
}

/** A planner answering by "METHOD path"; a list of replies answers in turn and then keeps repeating its last. */
function stubPlanner(routes: Routes): string[] {
  const calls: string[] = [];
  const turns: Record<string, number> = {};
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const key = `${init.method ?? 'GET'} ${url}`;
      calls.push(key);
      const route = routes[key];
      let reply: Reply = { status: 404, body: { code: 'not_found', message: `unexpected ${key}` } };
      if (Array.isArray(route)) {
        const turn = turns[key] ?? 0;
        turns[key] = turn + 1;
        reply = route[Math.min(turn, route.length - 1)];
      } else if (route) reply = route;
      if (reply === 'network down') throw new TypeError('Failed to fetch');
      return new Response(JSON.stringify(reply.body), { status: reply.status });
    }),
  );
  return calls;
}

function count(calls: string[], key: string): number {
  return calls.filter((call) => call === key).length;
}

/** Lets every answer already on its way arrive, so that what follows reads the page as it now is. */
async function settled(): Promise<void> {
  for (let turn = 0; turn < 10; turn += 1) await new Promise((done) => setImmediate(done));
}

/** Plan the route, from Build the trip; on a ready route Marco first goes back to the step Build the trip (D445). */
async function clickCalculate(): Promise<void> {
  await settled();
  const edit = screen.queryByRole('button', { name: 'Build the trip' });
  if (edit) await fireEvent.click(edit);
  await fireEvent.click(screen.getByRole('button', { name: 'Plan the route' }));
}

async function pressCalculate(): Promise<void> {
  await clickCalculate();
  await settled();
}

async function tick(ms = 500): Promise<void> {
  await vi.advanceTimersByTimeAsync(ms);
  await settled();
}

function exportLink(): HTMLElement | null {
  return screen.queryByRole('button', { name: 'Export GPX' });
}

/** Presses Export GPX and checks it downloads the file at `href` (D544 4: Export GPX was a link with this href). */
async function expectDownloadOf(href: string): Promise<void> {
  const button = exportLink();
  expect(button).toBeInTheDocument();
  api.downloadGpx.mockClear();
  await fireEvent.click(button as HTMLElement);
  expect(api.downloadGpx).toHaveBeenCalledOnce();
  expect(api.downloadGpx.mock.calls[0][0]).toBe(href);
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

function tripItem(name: string, anchor: Item['anchor'] = null): Item {
  return {
    id: name,
    type: 'poi',
    name,
    included: true,
    anchor,
    location: { lat: 45.07, lon: 7.68 },
    entry: null,
    exit: null,
    length_m: null,
  };
}

describe('Plan panel: when the trip is not ready to plan', () => {
  it.each<[string, Item[], string]>([
    ['the trip is empty', [], 'Add a trail or place first.'],
    ['no Start is set', [tripItem('Casa Marco')], 'Set a Start: press S on a place.'],
  ])('disables Plan the route and says why when %s', async (_case, items, reason) => {
    stubPlanner({ [`GET ${RUNS}`]: NO_RUNS });
    render(PlanPanel, { props: { projectId: 'p1', items } });
    await settled();

    const button = screen.getByRole('button', { name: 'Plan the route' });
    expect(button).toBeDisabled();
    expect(button).toHaveAccessibleDescription(reason);
  });

  it.each<Item['anchor']>(['start', 'start_end'])(
    'enables Plan the route, with no reason, when the Start is set (%s)',
    async (anchor) => {
      stubPlanner({ [`GET ${RUNS}`]: NO_RUNS });
      render(PlanPanel, {
        props: { projectId: 'p1', items: [tripItem('Casa Marco', anchor)] },
      });
      await settled();

      const button = screen.getByRole('button', { name: 'Plan the route' });
      expect(button).toBeEnabled();
      expect(button).not.toHaveAttribute('aria-describedby');
      expect(screen.queryByText(/first\.|Set a Start/)).not.toBeInTheDocument();
    },
  );
});

describe('Plan panel: while the road map is being rebuilt', () => {
  const START = [tripItem('Casa Marco', 'start_end')];
  const PAUSED_LINE = 'The road map is being rebuilt; planning is back at about';

  it('disables Plan the route during the build and says in one line when planning is back', async () => {
    stubPlanner({ [`GET ${RUNS}`]: NO_RUNS });
    render(PlanPanel, {
      props: {
        projectId: 'p1',
        items: START,
        planningPaused: true,
        planningBackAt: '2026-11-27T21:48:00Z',
      },
    });
    await settled();

    const button = screen.getByRole('button', { name: 'Plan the route' });
    expect(button).toBeDisabled();
    expect(button).toHaveAccessibleDescription(
      /^The road map is being rebuilt; planning is back at about \d\d:\d\d\.$/,
    );
  });

  it('keeps Plan the route on during the download, and says nothing, as the planner does not pause', async () => {
    stubPlanner({ [`GET ${RUNS}`]: NO_RUNS });
    render(PlanPanel, {
      props: { projectId: 'p1', items: START, planningPaused: false, planningBackAt: null },
    });
    await settled();

    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
    expect(screen.queryByText(PAUSED_LINE, { exact: false })).not.toBeInTheDocument();
  });

  it('gives the trip\u2019s own reason first when it is not ready either', async () => {
    stubPlanner({ [`GET ${RUNS}`]: NO_RUNS });
    render(PlanPanel, {
      props: {
        projectId: 'p1',
        items: [],
        planningPaused: true,
        planningBackAt: '2026-11-27T21:48:00Z',
      },
    });
    await settled();

    expect(screen.getByRole('button', { name: 'Plan the route' })).toHaveAccessibleDescription(
      'Add a trail or place first.',
    );
  });
});

describe('Plan panel: calculating', () => {
  it.each([
    ['queued', 'Queued'],
    ['computing_legs', 'Looking up roads'],
    ['checking_surfaces', 'Checking the surface of the roads'],
    ['waiting_for_optimizer', 'Waiting for the optimizer'],
    ['solving', 'Solving'],
    ['drawing_roads', 'Drawing the roads'],
    ['finalising', 'Finalising'],
  ])('shows the running state %s as %s, with the planning phase open', async (state, text) => {
    stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job(state),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();

    expect(screen.getByRole('status')).toHaveTextContent(text);
    expect(screen.queryByRole('button', { name: 'Plan the route' })).not.toBeInTheDocument();
    expect(exportLink()).not.toBeInTheDocument();
  });

  it('asks for the job every 500 ms while it runs', async () => {
    const calls = stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('solving'),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    screen.getByRole('status');
    await tick(499);
    expect(count(calls, `GET ${JOB}`)).toBe(0);
    await tick(1);
    expect(count(calls, `GET ${JOB}`)).toBe(1);
    await tick(500);
    expect(count(calls, `GET ${JOB}`)).toBe(2);
  });

  it('shows the stops and offers Export GPX when the job ends with a ready run, and stops asking', async () => {
    const calls = stubPlanner({
      [`GET ${RUNS}`]: [NO_RUNS, listed(['r1', 1, 'ready'])],
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: [job('solving'), job('done', { plan_run_id: 'r1' })],
      'GET /api/plan-runs/r1': readyRun('r1', 1),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();
    await tick();

    const itinerary = screen.getByRole('list', { name: 'Itinerary' });
    expect(within(itinerary).getAllByRole('listitem')).toHaveLength(2);
    expect(itinerary).toHaveTextContent('Briancon');
    await expectDownloadOf('/api/plan-runs/r1/export.gpx');
    expect(screen.getByRole('button', { name: 'Build the trip' })).toBeEnabled();
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    const asked = count(calls, `GET ${JOB}`);
    await tick(2000);
    expect(count(calls, `GET ${JOB}`)).toBe(asked);
  });

  it('stops asking when the page goes away, also if it leaves before the job is accepted', async () => {
    const calls = stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('solving'),
    });
    const running = render(PlanPanel, { props: { projectId: 'p1' } });
    await pressCalculate();
    screen.getByRole('status');
    await tick();
    const asked = count(calls, `GET ${JOB}`);
    expect(asked).toBe(1);

    running.unmount();
    await tick(2000);
    expect(count(calls, `GET ${JOB}`)).toBe(asked);

    const leaving = render(PlanPanel, { props: { projectId: 'p1' } });
    await clickCalculate();
    leaving.unmount();
    await tick(2000);
    expect(count(calls, `GET ${JOB}`)).toBe(asked);
  });
});

describe('Plan panel: refusals and failures', () => {
  it.each([
    [422, 'missing_anchor', 'Set a Start and an End first'],
    [409, 'job_active', 'A calculation is already running for this project'],
    [503, 'optimizer_unavailable', 'The optimizer is not available right now'],
  ])(
    'shows a %d refusal verbatim and leaves Plan the route usable',
    async (status, code, message) => {
      const calls = stubPlanner({
        [`GET ${RUNS}`]: NO_RUNS,
        [`POST ${RUNS}`]: { status, body: { code, message } },
      });
      render(PlanPanel, { props: { projectId: 'p1' } });

      await pressCalculate();

      expect(screen.getByRole('alert')).toHaveTextContent(message);
      expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
      expect(screen.queryByRole('status')).not.toBeInTheDocument();
      await tick(2000);
      expect(count(calls, `GET ${JOB}`)).toBe(0);
    },
  );

  it('shows the message of a job in state failed, offers no export and stops asking', async () => {
    const message = 'The plan could not be calculated - nothing was changed';
    const calls = stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('failed', { reason: 'internal', message }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();

    expect(screen.getByRole('alert')).toHaveTextContent(message);
    expect(exportLink()).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
    await tick(2000);
    expect(count(calls, `GET ${JOB}`)).toBe(1);
  });

  it('shows a Failed run with its reason and offers no export', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: [NO_RUNS, listed(['r1', 1, 'failed'])],
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('done', { reason: 'no_valid_route_found', plan_run_id: 'r1' }),
      'GET /api/plan-runs/r1': failedRun('r1', 1, 'no_valid_route_found'),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();

    expect(screen.getByRole('alert')).toHaveTextContent('This plan failed (no_valid_route_found).');
    expect(exportLink()).not.toBeInTheDocument();
    expect(screen.queryByRole('list', { name: 'Itinerary' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
  });

  // The planner's words for a Failed run (run_messages._FAILED), shown verbatim instead of the composed line.
  it.each([
    ['timeout', 'No valid route found within the time limit.'],
    ['stopped', 'stopped before a valid route was found'],
  ])('shows the words of a Failed %s run on a done job, not its code', async (code, words) => {
    stubPlanner({
      [`GET ${RUNS}`]: [NO_RUNS, listed(['r2', 2, 'failed'])],
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('done', { reason: code, message: words, plan_run_id: 'r2' }),
      'GET /api/plan-runs/r2': failedRun('r2', 2, code, null, [words]),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();

    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent(words);
    expect(alert).not.toHaveTextContent('This plan failed');
    expect(alert).not.toHaveTextContent(`(${code})`);
    expect(exportLink()).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
  });

  it('reads a Failed run by its report reason rather than its code', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'failed']),
      'GET /api/plan-runs/r1': failedRun(
        'r1',
        1,
        'invariant_violation',
        'internal invariant violation',
      ),
    });

    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('This plan failed (internal invariant violation).');
    expect(alert).not.toHaveTextContent('invariant_violation');
  });

  it('sums up the ready run: "{km} · {time}" and the road and off-road parts', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS),
    });

    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    const totals = screen.getByLabelText('Totals');
    expect(totals).toHaveTextContent('511.0 km · 17h50');
    expect(totals).toHaveTextContent('Road 412.2 km 9h40 · Off-road 98.8 km 8h10');
  });

  it('gives the page the selected stop, and the stop of the step pressed back to it', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS),
    });
    const onselectstop = vi.fn();

    const { rerender } = render(PlanPanel, {
      props: { projectId: 'p1', selectedStop: undefined, onselectstop },
    });
    await settled();
    const steps = within(screen.getByRole('list', { name: 'Itinerary' })).getAllByRole('button');
    expect(steps.map((step) => step.getAttribute('aria-current'))).toEqual([null, null]);

    await fireEvent.click(steps[1]);
    expect(onselectstop).toHaveBeenCalledExactlyOnceWith(2);

    await rerender({ projectId: 'p1', selectedStop: 2, onselectstop });
    expect(steps.map((step) => step.getAttribute('aria-current'))).toEqual([null, 'step']);
  });

  it('keeps asking through a lost connection, with Plan the route usable, until the job answers again', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: [NO_RUNS, listed(['r1', 1, 'ready'])],
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: [
        'network down',
        job('solving'),
        'network down',
        job('done', { plan_run_id: 'r1' }),
      ],
      'GET /api/plan-runs/r1': readyRun('r1', 1),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();
    expect(screen.getByRole('alert')).toHaveTextContent('Could not load the plan.');

    await tick();
    screen.getByText('Solving');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Plan the route' })).not.toBeInTheDocument();

    await tick();
    await tick();
    expect(screen.getByRole('list', { name: 'Itinerary' })).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('stops asking when the job has expired, shows why and leaves Plan the route usable', async () => {
    const message = 'No plan job j1';
    const calls = stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: { status: 404, body: { code: 'not_found', message } },
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();

    expect(screen.getByRole('alert')).toHaveTextContent(message);
    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    await tick(2000);
    expect(count(calls, `GET ${JOB}`)).toBe(1);
  });
});

describe('Plan panel: Export GPX during a recalculation', () => {
  const FIRST_RUN_READ = { 'GET /api/plan-runs/r1': readyRun('r1', 1) };

  function showsTheOldRunWithoutExport(state: string): void {
    expect(screen.getByRole('status')).toHaveTextContent(state);
    expect(exportLink()).not.toBeInTheDocument(); // nowhere on the page while a job runs (D208 F2)
    expect(screen.getByRole('region', { name: 'Planning' })).toBeInTheDocument();
  }

  /** Holds back the planner's answers to `url` until the returned function is called. */
  function holdAnswersTo(url: string): () => void {
    const planner = vi.mocked(fetch);
    const answer = planner.getMockImplementation() as unknown as PlannerStub;
    let arrive = (): void => {};
    const arrived = new Promise<void>((done) => {
      arrive = done;
    });
    const held: PlannerStub = async (asked, init) => {
      if (asked === url) await arrived;
      return answer(asked, init);
    };
    planner.mockImplementation(held as unknown as typeof fetch);
    return arrive;
  }

  it('offers no export while a job runs, then shows and offers the new run', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: [listed(['r1', 1, 'ready']), listed(['r1', 1, 'ready'], ['r2', 2, 'ready'])],
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: [job('queued'), job('solving'), job('done', { plan_run_id: 'r2' })],
      ...FIRST_RUN_READ,
      'GET /api/plan-runs/r2': readyRun('r2', 2, 'Aosta'),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    await expectDownloadOf('/api/plan-runs/r1/export.gpx');

    await pressCalculate();
    showsTheOldRunWithoutExport('Queued');
    await tick();
    showsTheOldRunWithoutExport('Queued');
    await tick();
    showsTheOldRunWithoutExport('Solving');
    await tick();

    expect(screen.getByRole('list', { name: 'Itinerary' })).toHaveTextContent('Aosta');
    await expectDownloadOf('/api/plan-runs/r2/export.gpx');
  });

  it('does not offer the old run while the new one is being read', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: [listed(['r1', 1, 'ready']), listed(['r1', 1, 'ready'], ['r2', 2, 'ready'])],
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('done', { plan_run_id: 'r2' }),
      ...FIRST_RUN_READ,
      'GET /api/plan-runs/r2': readyRun('r2', 2),
    });
    const arrive = holdAnswersTo('/api/plan-runs/r2');
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();
    expect(exportLink()).not.toBeInTheDocument();

    arrive();
    await settled();
    await expectDownloadOf('/api/plan-runs/r2/export.gpx');
  });

  it.each<[string, Reply | Reply[], Routes]>([
    [
      'a job in state failed',
      job('failed', { message: 'The plan could not be calculated - nothing was changed' }),
      {},
    ],
    [
      'a job that ended with a Failed run',
      job('done', { reason: 'no_valid_route_found', plan_run_id: 'r2' }),
      {
        [`GET ${RUNS}`]: [
          listed(['r1', 1, 'ready']),
          listed(['r1', 1, 'ready'], ['r2', 2, 'failed']),
        ],
        'GET /api/plan-runs/r2': failedRun('r2', 2, 'no_valid_route_found'),
      },
    ],
    ['a job that has expired', { status: 404, body: { code: 'not_found', message: 'No job' } }, {}],
  ])('offers the older ready run again after %s', async (_ending, jobReply, routes) => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: jobReply,
      ...FIRST_RUN_READ,
      ...routes,
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    expect(exportLink()).not.toBeInTheDocument();
    await tick();

    expect(screen.getByRole('list', { name: 'Itinerary' })).toBeInTheDocument();
    await expectDownloadOf('/api/plan-runs/r1/export.gpx');
  });

  it('offers no export through a lost connection: the job may well still run', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: 'network down',
      ...FIRST_RUN_READ,
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();

    expect(screen.getByRole('alert')).toHaveTextContent('Could not load the plan.');
    expect(exportLink()).not.toBeInTheDocument();
  });

  it('stays on Build the trip, with no export, when Plan the route is refused', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      [`POST ${RUNS}`]: { status: 409, body: { code: 'job_active', message: 'Already running' } },
      ...FIRST_RUN_READ,
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();

    expect(screen.getByRole('alert')).toHaveTextContent('Already running');
    expect(screen.getByRole('region', { name: 'Build the trip' })).toBeInTheDocument();
    expect(exportLink()).not.toBeInTheDocument();
  });
});

describe('Plan panel: reopening a project', () => {
  it('shows nothing of a plan when the project has no runs', async () => {
    stubPlanner({ [`GET ${RUNS}`]: NO_RUNS });

    render(PlanPanel, { props: { projectId: 'p1' } });

    await settled();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
    expect(screen.queryByRole('list', { name: 'Itinerary' })).not.toBeInTheDocument();
    expect(exportLink()).not.toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('shows the highest-numbered ready run, whatever the order of the list', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready'], ['r3', 3, 'ready'], ['r2', 2, 'failed']),
      'GET /api/plan-runs/r3': readyRun('r3', 3, 'Aosta'),
    });

    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    const itinerary = screen.getByRole('list', { name: 'Itinerary' });
    expect(within(itinerary).getByText('Aosta')).toBeInTheDocument();
    await expectDownloadOf('/api/plan-runs/r3/export.gpx');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('keeps showing the ready run under the failure of a later run', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready'], ['r2', 2, 'failed']),
      'GET /api/plan-runs/r1': readyRun('r1', 1),
      'GET /api/plan-runs/r2': failedRun('r2', 2, 'optimizer_failed'),
    });

    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.getByRole('list', { name: 'Itinerary' })).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent('This plan failed (optimizer_failed).');
    expect(screen.getByText('Previous route')).toBeInTheDocument();
    await expectDownloadOf('/api/plan-runs/r1/export.gpx'); // the older run keeps its export (D208)
  });

  it('shows the message when the runs cannot be read, and Plan the route stays usable', async () => {
    const message = 'The planner is restarting';
    stubPlanner({ [`GET ${RUNS}`]: { status: 500, body: { code: 'internal', message } } });

    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.getByRole('alert')).toHaveTextContent(message);
    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
  });
});

describe('Plan panel: Stop and use best so far', () => {
  const STOP = `POST ${JOB}/stop`;
  const STOPPED_LABEL = 'not fully optimised (stopped)';

  function stopButton(): HTMLElement | null {
    return screen.queryByRole('button', { name: 'Stop and use best so far' });
  }

  it('offers Stop while the job is stoppable, posts it once, then shows the run', async () => {
    const calls = stubPlanner({
      [`GET ${RUNS}`]: [NO_RUNS, listed(['r1', 1, 'ready'])],
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: [
        job('solving', { stoppable: true }),
        job('done', { plan_run_id: 'r1', stoppable: false }),
      ],
      [STOP]: job('solving', { stoppable: true }),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', null, {
        not_fully_optimised: 'stopped',
        messages: ['Planned 5 items in 2.4 s', STOPPED_LABEL],
      }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    expect(stopButton()).not.toBeInTheDocument();
    await tick();
    const stop = stopButton();
    expect(stop).toBeEnabled();

    await fireEvent.click(stop as HTMLElement);
    await fireEvent.click(stop as HTMLElement);
    await settled();
    expect(count(calls, STOP)).toBe(1);
    expect(stop).toBeDisabled();

    await tick();
    expect(screen.getByRole('button', { name: 'Check before you go, 1' })).toBeInTheDocument(); // Not fully optimised (D441)
    expect(stopButton()).not.toBeInTheDocument();
    await expectDownloadOf('/api/plan-runs/r1/export.gpx');
  });

  it('does not offer Stop once the job is no longer stoppable', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('finalising', { stoppable: false }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    await tick();

    expect(screen.getByRole('status')).toHaveTextContent('Finalising');
    expect(stopButton()).not.toBeInTheDocument();
  });

  it.each([
    ['cancelled', 'Stopped - nothing was changed'],
    ['timed_out', 'No valid route found within the time limit - nothing was changed'],
  ])(
    'shows the message of a job that ended %s without a run, and stops asking',
    async (state, message) => {
      const calls = stubPlanner({
        [`GET ${RUNS}`]: NO_RUNS,
        [`POST ${RUNS}`]: ACCEPTED,
        [`GET ${JOB}`]: [job('computing_legs', { stoppable: true }), job(state, { message })],
        [STOP]: job('computing_legs', { stoppable: true }),
      });
      render(PlanPanel, { props: { projectId: 'p1' } });

      await pressCalculate();
      await tick();
      await fireEvent.click(stopButton() as HTMLElement);
      await tick();

      expect(screen.getByText(message)).toBeInTheDocument();
      expect(stopButton()).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
      const asked = count(calls, `GET ${JOB}`);
      await tick(2000);
      expect(count(calls, `GET ${JOB}`)).toBe(asked);
    },
  );
});

describe('Plan panel: labels, messages and notices', () => {
  it.each([
    ['optimizer_failed', 'not fully optimised (optimizer failed)'],
    ['time_limit', 'not fully optimised (time limit)'],
    ['stopped', 'not fully optimised (stopped)'],
  ])(
    'puts a run %s in the Check dialog, and shows none of the planner lines (D441)',
    async (code, label) => {
      stubPlanner({
        [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
        'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', null, {
          not_fully_optimised: code,
          messages: ['Planned 5 items in 2.4 s', label],
        }),
      });

      render(PlanPanel, { props: { projectId: 'p1' } });
      await settled();

      expect(screen.queryByText('Not fully optimised')).not.toBeInTheDocument();
      await fireEvent.click(screen.getByRole('button', { name: 'Check before you go, 1' }));
      const dialog = screen.getByRole('dialog', { name: 'Check before you go' });
      expect(within(dialog).getByRole('group', { name: 'Not fully optimised' })).toBeVisible();
      expect(screen.queryByText('Planned 5 items in 2.4 s')).not.toBeInTheDocument();
      expect(screen.queryByText(label)).not.toBeInTheDocument();
    },
  );

  it("shows the job's notices while it runs and beside the run it made", async () => {
    const notice = 'Large project - calculation may take longer than 3 minutes';
    stubPlanner({
      [`GET ${RUNS}`]: [NO_RUNS, listed(['r1', 1, 'ready'])],
      [`POST ${RUNS}`]: { status: 202, body: { job_id: 'j1', notices: [notice] } },
      [`GET ${JOB}`]: [
        job('solving', { notices: [notice] }),
        job('done', { plan_run_id: 'r1', notices: [notice] }),
      ],
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', null, {
        messages: ['Planned 5 items in 2.4 s'],
      }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });

    await pressCalculate();
    expect(screen.getByText(notice)).toBeInTheDocument();
    await tick();
    expect(screen.getByText(notice)).toBeInTheDocument();
    await tick();

    expect(screen.getAllByText(notice)).toHaveLength(1);
    expect(screen.getByText(notice)).toBeVisible(); // the planner's notice stays in view
  });
});

describe('Plan panel: Search again a run not fully optimised (D441)', () => {
  it('plans again ignoring the earlier answer from the Check dialog', async () => {
    const calls = stubPlanner({
      [`GET ${RUNS}`]: listed(['r2', 2, 'ready']),
      [`POST ${RUNS}?ignore_memo=true`]: ACCEPTED,
      [`GET ${JOB}`]: job('solving', { stoppable: true }),
      'GET /api/plan-runs/r2': readyRun('r2', 2, 'Briancon', null, {
        memo_hit: true,
        not_fully_optimised: 'time_limit',
        messages: ['Planned 5 items in 0.1 s', 'Reused the identical plan of run #1'],
      }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    expect(screen.queryByText('Reused the identical plan of run #1')).not.toBeInTheDocument();

    await fireEvent.click(screen.getByRole('button', { name: 'Check before you go, 1' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Search again' }));
    await settled();

    expect(count(calls, `POST ${RUNS}?ignore_memo=true`)).toBe(1);
    expect(count(calls, `POST ${RUNS}`)).toBe(0);
    await tick();
    expect(screen.getByRole('status')).toHaveTextContent('Solving');
  });
});

describe('Plan panel: provider header, objective and the engine messages', () => {
  const HEADER = 'Provider: Valhalla (map data 2026-11-01) / profile: 4x4';
  const UNREACHABLE = 'The road map service cannot be reached right now';
  const NOT_READY = 'The road map service is still loading its map';
  const OLD_RUN = readyRun('r1', 1, 'Briancon', TOTALS);

  it('shows neither the provider header nor the objective label (D442)', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS, {
        provider_header: HEADER,
        objective: 'time',
        objective_label: 'Minimised road time',
      }),
    });

    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.getByRole('list', { name: 'Itinerary' })).toBeInTheDocument();
    expect(screen.queryByText(HEADER)).not.toBeInTheDocument();
    expect(screen.queryByText('Minimised road time')).not.toBeInTheDocument();
  });

  it('shows a run stored before the header with neither line and no "undefined"', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': OLD_RUN,
    });

    const { container } = render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.getByRole('list', { name: 'Itinerary' })).toBeInTheDocument();
    expect(container).not.toHaveTextContent('undefined');
    expect(container.querySelector('.provider, .objective')).toBeNull();
  });

  it.each([
    ['routing_engine_unreachable', UNREACHABLE],
    ['routing_engine_not_ready', NOT_READY],
  ])('shows the %s refusal as it is and stays on Build the trip', async (code, message) => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': OLD_RUN,
      [`POST ${RUNS}`]: { status: 503, body: { code, message } },
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await pressCalculate();

    expect(screen.getByRole('alert')).toHaveTextContent(message);
    expect(screen.getByRole('region', { name: 'Build the trip' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
  });

  it.each([
    ['routing_engine_unreachable', UNREACHABLE],
    ['routing_engine_not_ready', NOT_READY],
  ])(
    'shows the message of a job that failed with %s and keeps the last run',
    async (reason, message) => {
      stubPlanner({
        [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
        'GET /api/plan-runs/r1': OLD_RUN,
        [`POST ${RUNS}`]: ACCEPTED,
        [`GET ${JOB}`]: job('failed', { reason, message }),
      });
      render(PlanPanel, { props: { projectId: 'p1' } });
      await pressCalculate();
      await tick();

      expect(screen.getByRole('alert')).toHaveTextContent(message);
      expect(screen.getByRole('list', { name: 'Itinerary' })).toBeInTheDocument();
    },
  );

  it.each([
    ['time', 'Best so far: 3h25', 12_300],
    ['distance', 'Best so far: 412.3 km', 412_300],
  ])('shows the best so far for %s as %s while solving', async (objective, line, value) => {
    stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('solving', {
        incumbent: { unconfirmed_legs: 0, retraces: 0, objective: value, found_at_s: 2 },
      }),
    });
    render(PlanPanel, {
      props: { projectId: 'p1', objective: objective as 'time' | 'distance' },
    });

    await pressCalculate();
    await tick();

    expect(screen.getByText(line)).toBeInTheDocument();
  });
});

describe('Plan panel: the run the page shows on its map', () => {
  const stale = (value: boolean): Reply => ({
    status: 200,
    body: [{ id: 'r1', number: 1, status: 'ready', stale: value }],
  });

  it('tells the page which ready run it shows, and none when there is none', async () => {
    stubPlanner({ [`GET ${RUNS}`]: NO_RUNS });
    const shown = vi.fn();
    render(PlanPanel, { props: { projectId: 'p1', onrunshown: shown } });
    await settled();
    expect(shown).toHaveBeenLastCalledWith(undefined, false);

    cleanup();
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1),
    });
    render(PlanPanel, { props: { projectId: 'p1', onrunshown: shown } });
    await settled();

    expect(shown).toHaveBeenLastCalledWith('r1', false);

    cleanup();
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', null, { estimate: true }),
    });
    render(PlanPanel, { props: { projectId: 'p1', onrunshown: shown } });
    await settled();

    expect(shown).toHaveBeenLastCalledWith('r1', true); // the map's chip follows the run on show
  });

  it('reads the plan runs again when the page asks, and shows the latest run as Stale at once', async () => {
    const calls = stubPlanner({
      [`GET ${RUNS}`]: [stale(false), stale(true)],
      'GET /api/plan-runs/r1': readyRun('r1', 1),
    });
    const { component } = render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    expect(screen.queryByText('Out of date, plan again')).not.toBeInTheDocument();

    await component.reload();
    await settled();

    expect(count(calls, `GET ${RUNS}`)).toBe(2);
    expect(screen.getByText('Out of date, plan again')).toBeInTheDocument();
  });
});

function badge(): HTMLElement {
  const found = document.querySelectorAll<HTMLElement>('[data-plan-state]');
  expect(found).toHaveLength(1); // exactly one state badge at a time (D266)
  return found[0];
}

describe('Plan panel: one plan state at a time', () => {
  it('is Loading, as an outline badge that is busy, while the runs are first read', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>(() => {})),
    );
    render(PlanPanel, { props: { projectId: 'p1' } });

    expect(badge()).toHaveTextContent('Loading');
    expect(badge()).toHaveAttribute('aria-busy', 'true');
    expect(screen.queryByText('No plan yet')).not.toBeInTheDocument();
  });

  it('offers no main action and no current step while the runs are first read (no flash of Build the trip)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>(() => {})),
    );
    render(PlanPanel, { props: { projectId: 'p1' } });

    expect(screen.queryByRole('button', { name: 'Plan the route' })).not.toBeInTheDocument();
    expect(document.querySelector('[aria-current="step"]')).toBeNull();
  });

  it('claims neither a state nor No plan yet when the run list cannot be read', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: {
        status: 503,
        body: { code: 'unavailable', message: 'Planner is starting up' },
      },
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.getByRole('alert')).toHaveTextContent('Planner is starting up');
    expect(document.querySelector('[data-plan-state]')).toBeNull();
    expect(screen.queryByText('No plan yet')).not.toBeInTheDocument();
  });

  it('says No plan yet, on Build the trip with Plan the route as its one main action, when the project has no run', async () => {
    stubPlanner({ [`GET ${RUNS}`]: NO_RUNS });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(badge()).toHaveTextContent('No plan yet');
    expect(badge()).not.toHaveAttribute('aria-busy');
    expect(screen.getByRole('region', { name: 'Build the trip' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toHaveClass('primary');
    expect(screen.queryByText(/Press Calculate/)).not.toBeInTheDocument();
    expect(exportLink()).not.toBeInTheDocument();
  });

  it('is Planning with a progress bar, the job line and Stop while a job runs', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('solving', { stoppable: true }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await pressCalculate();
    await tick();

    expect(badge()).toHaveTextContent('Planning…');
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Solving');
    expect(screen.getByRole('button', { name: 'Stop and use best so far' })).toBeEnabled();
  });

  it('is Route ready, in the card, with the check glyph hidden from readers', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(badge()).toHaveTextContent('Route ready');
    expect(screen.getByRole('region', { name: 'Your route' })).toContainElement(badge());
    expect(badge().querySelector('[aria-hidden="true"]')).toHaveTextContent('\u2713');
    expect(exportLink()).toBeInTheDocument();
  });

  it("is Couldn't plan, in the planner words, with the ready run kept as the Previous route", async () => {
    const words = 'No valid route found within the time limit.';
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready'], ['r2', 2, 'failed']),
      'GET /api/plan-runs/r1': readyRun('r1', 1),
      'GET /api/plan-runs/r2': failedRun('r2', 2, 'timeout', null, [words]),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(badge()).toHaveTextContent("Couldn't plan");
    expect(badge().querySelector('[aria-hidden="true"]')).toHaveTextContent('\u2715');
    expect(screen.getByRole('alert')).toHaveTextContent(words);
    expect(screen.getByText('Previous route')).toBeInTheDocument();
    await expectDownloadOf('/api/plan-runs/r1/export.gpx');
  });

  describe('a failed run no road reaches (D360)', () => {
    const BASE = 'No road reaches these from your other stops.';
    const served = (names: string[], known = true): Reply => ({
      status: 200,
      body: {
        served: {
          known,
          map_date: null,
          total_bytes: 0,
          regions: names.map((name, index) => ({
            key: `r${index}`,
            name,
            parent_name: null,
            bytes: 1,
          })),
        },
        change: { state: 'none' },
      },
    });
    const considered = (failed: string[]) =>
      ['Casa', ...failed].map((name) => ({
        item_id: name,
        name,
        type: 'poi',
        status: failed.includes(name) ? 'failed' : 'included',
        positions: [],
        reason: null,
      }));
    const unreachable = (road: Reply | 'network down', failed: string[]) => {
      // The run's own lines name the places its report names: the planner writes both from the same run.
      const lines = failed.map((name) => `'${name}' cannot be connected to any other stop.`);
      const line = lines[0];
      const run = failedRun('r2', 2, 'unreachable', null, lines) as {
        status: number;
        body: Record<string, unknown>;
      };
      run.body.report = { reason: 'unreachable', considered: considered(failed) };
      stubPlanner({
        [`GET ${RUNS}`]: listed(['r2', 2, 'failed']),
        'GET /api/plan-runs/r2': run,
        'GET /api/road-map': road,
      });
      return line;
    };

    it.each<[string, string[], string[], boolean, string]>([
      [
        'all inside',
        ['Rifugio'],
        [],
        true,
        `${BASE.slice(0, -1)}, though they are inside the road map. Exclude them, or check where they start and end.`,
      ],
      [
        'one outside',
        ['Giglio'],
        ['Giglio'],
        true,
        `${BASE} Giglio is outside the road map (Italy): add its region on the Road map screen, or exclude it.`,
      ],
      [
        'two outside',
        ['Giglio', 'Capraia'],
        ['Giglio', 'Capraia'],
        true,
        `${BASE} Giglio and Capraia are outside the road map (Italy): add their region on the Road map screen, or exclude them.`,
      ],
      ['coverage unknown', ['Giglio'], [], false, BASE],
    ])(
      'says why under the run lines: %s',
      async (_case, failed, outsideIds, coverageKnown, sentence) => {
        const line = unreachable(served(['Italy']), failed);
        render(PlanPanel, { props: { projectId: 'p1', outsideIds, coverageKnown } });
        await settled();

        const alert = screen.getByRole('alert');
        expect(alert).toHaveTextContent(line);
        expect(alert).toHaveTextContent(sentence);
        if (!coverageKnown) expect(alert).not.toHaveTextContent(/road map/);
      },
    );

    it.each<[string, string[] | undefined]>([
      ['with the planner lines', ["'Lago Nero' cannot be connected to any other stop."]],
      ['without them', undefined],
    ])(
      'names each place too far with its distance, then the limit once, in place of the failure sentence (D459, D483, D489): %s',
      async (_case, messages) => {
        const run = failedRun('r2', 2, 'unreachable', null, messages) as {
          status: number;
          body: Record<string, unknown>;
        };
        const far: Record<string, number> = { 'Lago Nero': 1501, 'Rifugio Barbara': 0 };
        run.body.report = {
          reason: 'unreachable',
          bridge_m: 1500,
          search_m: 10_000,
          considered: considered(Object.keys(far)).map((row) => ({
            ...row,
            off_road_m: far[row.name] ?? null,
          })),
        };
        stubPlanner({
          [`GET ${RUNS}`]: listed(['r2', 2, 'failed']),
          'GET /api/plan-runs/r2': run,
          'GET /api/road-map': served(['Italy']),
        });
        render(PlanPanel, { props: { projectId: 'p1', outsideIds: [], coverageKnown: true } });
        await settled();

        const alert = screen.getByRole('alert');
        expect(alert).not.toHaveTextContent(/plan run|#2|confidence level|unreachable/i);
        expect(within(alert).getByText('Lago Nero is 1.6 km from the nearest road.')).toBeVisible();
        expect(
          within(alert).getByText('Rifugio Barbara is more than 10 km from the nearest road.'),
        ).toBeVisible();
        expect(
          within(alert).getAllByText(
            'The planner can bridge up to 1.5 km. Move them closer to a road, or exclude them.',
          ),
        ).toHaveLength(1);
        expect(alert).not.toHaveTextContent('inside the road map');
      },
    );

    it('says nothing of the road map when the run failed for another reason', async () => {
      stubPlanner({
        [`GET ${RUNS}`]: listed(['r2', 2, 'failed']),
        'GET /api/plan-runs/r2': failedRun('r2', 2, 'timeout', null, [
          'No valid route found within the time limit.',
        ]),
        'GET /api/road-map': served(['Italy']),
      });
      render(PlanPanel, { props: { projectId: 'p1', coverageKnown: true } });
      await settled();

      expect(screen.getByRole('alert')).toHaveTextContent(
        'No valid route found within the time limit.',
      );
      expect(screen.queryByText(/No road reaches/)).not.toBeInTheDocument();
    });
  });

  it('is Out of date, plan again, with Plan the route as the main action and the export kept', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [{ id: 'r1', number: 1, status: 'ready', stale: true }],
      },
      'GET /api/plan-runs/r1': readyRun('r1', 1),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(badge()).toHaveTextContent('Out of date, plan again');
    expect(screen.getByRole('button', { name: 'Plan the route' })).toHaveClass('primary');
    expect(exportLink()).not.toHaveClass('primary');
    await expectDownloadOf('/api/plan-runs/r1/export.gpx');
  });

  it('plans again from the card of an out-of-date route', async () => {
    const calls = stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [{ id: 'r1', number: 1, status: 'ready', stale: true }],
      },
      'GET /api/plan-runs/r1': readyRun('r1', 1),
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('solving'),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    await fireEvent.click(screen.getByRole('button', { name: 'Plan the route' }));
    await settled();

    expect(count(calls, `POST ${RUNS}`)).toBe(1);
    expect(badge()).toHaveTextContent('Planning…');
  });

  it('offers Plan the route again under Out of date when a plan stops without a run over an out-of-date route (D359)', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [{ id: 'r1', number: 1, status: 'ready', stale: true }],
      },
      'GET /api/plan-runs/r1': readyRun('r1', 1),
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('failed', {
        reason: 'routing_engine_unreachable',
        message: 'Engine down',
      }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    await fireEvent.click(screen.getByRole('button', { name: 'Plan the route' }));
    await tick();

    const card = document.querySelector('.route') as HTMLElement;
    expect(within(card).getByText(/^Out of date/)).toBeInTheDocument();
    expect(card).toHaveTextContent(
      'The plan stopped before a new route was found. Your route below is from before the last changes.',
    );
    expect(within(card).getByRole('button', { name: 'Plan the route' })).toHaveClass('primary');
    expect(within(card).queryByText('Previous route')).not.toBeInTheDocument();
  });

  it('keeps the Previous route card with Export GPX first when a plan stops over an up-to-date route', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1),
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('failed', {
        reason: 'routing_engine_unreachable',
        message: 'Engine down',
      }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await pressCalculate();
    await tick();

    expect(exportLink()).toHaveClass('primary');
    expect(screen.queryByText(/The plan stopped before/)).not.toBeInTheDocument();
  });
});

// The card of a plan that failed because unpaved roads are avoided (D594, the approved screens of the Request, and
// the examination X5): the rider reads the whole approved text under "Couldn't plan", not only the planner's one
// line, whether the plan has just failed or the page read it again from the store. The sentences themselves are
// checked in noPavedRoad.test.ts; this file checks the card shows them.
describe('Plan panel: a plan that failed over unpaved roads', () => {
  type Surface = {
    direction: string;
    unpaved_m: number | null;
    by_kind_m?: number;
    kinds?: string[];
  };
  const CLOSING = 'Plan again with unpaved roads allowed, or exclude these stops.';
  /** The road map the page reads to name the region of a place that lies outside it. */
  const ROAD_MAP_OF_PIEMONTE: Reply = {
    status: 200,
    body: {
      served: {
        known: true,
        map_date: null,
        total_bytes: 0,
        regions: [{ key: 'r0', name: 'Piemonte', parent_name: null, bytes: 0, item_count: 0 }],
      },
    },
  };

  /** A Failed run of an avoided plan: each named stop with the road the planner first proposed for it. */
  function noPavedRoadRun(named: [string, Surface][], others: string[] = []): Reply {
    const messages = [
      ...named.map(([name]) => `'${name}' has no paved road.`),
      ...others.map((name) => `'${name}' cannot be connected to any other stop.`),
    ];
    const run = failedRun('r2', 2, 'no_paved_road', null, messages) as {
      status: number;
      body: Record<string, unknown>;
    };
    run.body.report = {
      reason: 'no_paved_road',
      considered: [
        {
          item_id: 'casa',
          name: 'Casa Marco, Torino',
          type: 'poi',
          status: 'included',
          positions: [],
          reason: null,
        },
        ...named.map(([name, surface]) => ({
          item_id: name,
          name,
          type: 'poi',
          status: 'failed',
          positions: [],
          reason: 'no_paved_road',
          surface,
        })),
        ...others.map((name) => ({
          item_id: name,
          name,
          type: 'poi',
          status: 'failed',
          positions: [],
          reason: 'unreachable',
        })),
      ],
    };
    return run;
  }

  const THREE: [string, Surface][] = [
    ['Colle dell\u2019Assietta', { direction: 'to_it', unpaved_m: 9200 }],
    ['Alpe X', { direction: 'to_it', unpaved_m: 1400, by_kind_m: 1100, kinds: ['unread_track'] }],
    ['Trail Y', { direction: 'away_from_its_end', unpaved_m: 600 }],
  ];

  /** The card right after the plan failed, and the card of the same run read again by a new page; `props` are the
   * trip's coverage as the page knows it today (the road map's regions and the places outside it). */
  async function cardOf(
    run: Reply,
    fresh: boolean,
    props: Record<string, unknown> = {},
  ): Promise<HTMLElement> {
    stubPlanner({
      [`GET ${RUNS}`]: fresh ? [NO_RUNS, listed(['r2', 2, 'failed'])] : listed(['r2', 2, 'failed']),
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('done', { reason: 'no_paved_road', plan_run_id: 'r2' }),
      'GET /api/plan-runs/r2': run,
      'GET /api/road-map': ROAD_MAP_OF_PIEMONTE,
    });
    render(PlanPanel, { props: { projectId: 'p1', ...props } });
    if (fresh) {
      await pressCalculate();
      await tick();
    } else {
      await settled();
    }
    return screen.getByRole('alert');
  }

  it.each<[string, boolean]>([
    ['right after planning', true],
    ['read again from the store', false],
  ])('names every stop with no paved road and what to do, %s', async (_case, fresh) => {
    const alert = await cardOf(noPavedRoadRun(THREE), fresh);

    expect(screen.getByText("Couldn't plan")).toBeInTheDocument();
    expect(alert).toHaveTextContent('Unpaved roads are avoided, and 3 stops have no paved road.');
    expect(alert).toHaveTextContent('Colle dell\u2019Assietta: the road to it has 9.2 km unpaved.');
    expect(alert).toHaveTextContent(
      'Alpe X: the road to it has 1.4 km unpaved. The map does not record the surface of 1.1 km of that; it is a track, so it counts as unpaved.',
    );
    expect(alert).toHaveTextContent('Trail Y: the road away from its end has 0.6 km unpaved.');
    expect(alert).toHaveTextContent(CLOSING);
  });

  it('counts one stop as one stop', async () => {
    const alert = await cardOf(noPavedRoadRun([THREE[0]]), true);

    expect(alert).toHaveTextContent('Unpaved roads are avoided, and 1 stop has no paved road.');
    expect(alert).not.toHaveTextContent('stops have no paved road');
    expect(alert).toHaveTextContent(CLOSING);
  });

  it('keeps the planner line of a stop no order joins beside the approved sentences', async () => {
    const alert = await cardOf(noPavedRoadRun([THREE[0]], ['Ruta']), true);

    expect(alert).toHaveTextContent('Unpaved roads are avoided, and 1 stop has no paved road.');
    expect(alert).toHaveTextContent("'Ruta' cannot be connected to any other stop.");
    expect(alert).toHaveTextContent(CLOSING);
  });

  // A mixed failure (acceptance 5, the examination of 2027-01-01): the run failed because stops have no paved road,
  // and another place of the same trip could not be reached at all. That place must read what it reads when it fails
  // alone: where it lies outside the road map, the region to add; how far it is from a road, with the bridge limit.
  it.each<[string, boolean]>([
    ['right after planning', true],
    ['read again from the store', false],
  ])('tells a place outside the road map what to do, %s', async (_case, fresh) => {
    const alert = await cardOf(noPavedRoadRun([THREE[0]], ['Firenze']), fresh, {
      outsideIds: ['Firenze'],
      coverageKnown: true,
      roadMapRegions: ['Piemonte'],
    });

    expect(alert).toHaveTextContent('Unpaved roads are avoided, and 1 stop has no paved road.');
    expect(alert).toHaveTextContent(
      'Firenze is outside the road map (Piemonte): add its region on the Road map screen, or exclude it.',
    );
    expect(alert).toHaveTextContent("'Firenze' cannot be connected to any other stop.");
    expect(alert).toHaveTextContent(CLOSING);
    expect(
      alert.textContent?.match(/No road reaches these from your other stops/g) ?? [],
      'the sentence of the road map is said once',
    ).toHaveLength(1);
  });

  it('tells how far from a road a place of a mixed failure lies, with the bridge limit', async () => {
    const run = noPavedRoadRun([THREE[0]], ['Rifugio']) as {
      body: { report: Record<string, unknown> };
    };
    const considered = run.body.report.considered as Record<string, unknown>[];
    run.body.report.bridge_m = 2000;
    run.body.report.search_m = 5000;
    for (const item of considered) if (item.name === 'Rifugio') item.off_road_m = 2400;

    const alert = await cardOf(run as unknown as Reply, true, { coverageKnown: true });

    expect(alert).toHaveTextContent('Unpaved roads are avoided, and 1 stop has no paved road.');
    expect(alert).toHaveTextContent('Rifugio is 2.4 km from the nearest road.');
    expect(alert).toHaveTextContent('The planner can bridge up to 2 km.');
    expect(alert).not.toHaveTextContent("'Rifugio' cannot be connected to any other stop.");
    expect(alert).toHaveTextContent(CLOSING);
  });

  it('gives two places of one name each the line of its own reason', async () => {
    // Two places of a trip can carry one name: the card reads the reason each place holds, never the name's.
    const run = noPavedRoadRun([['Colle', { direction: 'to_it', unpaved_m: 9200 }]], ['Colle']) as {
      body: { report: { considered: Record<string, unknown>[] } };
    };
    const rows = run.body.report.considered;
    rows[1].item_id = 'colle-unpaved';
    rows[2].item_id = 'colle-no-road';

    const alert = await cardOf(run as unknown as Reply, true, { coverageKnown: true });

    expect(alert).toHaveTextContent('Colle: the road to it has 9.2 km unpaved.');
    expect(alert).toHaveTextContent("'Colle' cannot be connected to any other stop.");
    expect(alert).toHaveTextContent(CLOSING);
  });

  it('says nothing twice when a run no road reaches names a place outside the road map', async () => {
    const run = failedRun('r2', 2, 'unreachable', null, [
      "'Firenze' cannot be connected to any other stop.",
    ]) as { body: Record<string, unknown> };
    run.body.report = {
      reason: 'unreachable',
      considered: [
        {
          item_id: 'Firenze',
          name: 'Firenze',
          type: 'poi',
          status: 'failed',
          positions: [],
          reason: 'unreachable',
        },
      ],
    };

    const alert = await cardOf(run as unknown as Reply, true, {
      outsideIds: ['Firenze'],
      coverageKnown: true,
      roadMapRegions: ['Piemonte'],
    });

    expect(alert).toHaveTextContent('No road reaches these from your other stops.');
    expect(
      alert.textContent?.match(/No road reaches these from your other stops/g) ?? [],
    ).toHaveLength(1);
    expect(alert).toHaveTextContent('Firenze is outside the road map (Piemonte)');
  });
});

describe('Plan panel: the roads looked up (D353)', () => {
  it('counts the new roads as they are found while the plan is made', async () => {
    const counts = { legs_total: 132, legs_cached: 110 };
    stubPlanner({
      [`GET ${RUNS}`]: [NO_RUNS, listed(['r1', 1, 'ready'])],
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', null, {
        legs_new: 22,
        legs_cached: 110,
      }),
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: [
        job('computing_legs', { ...counts, legs_new: 5 }),
        job('computing_legs', { ...counts, legs_new: 22 }),
        job('done', { ...counts, legs_new: 22, plan_run_id: 'r1' }),
      ],
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await pressCalculate();

    await tick();
    expect(screen.getByRole('status')).toHaveTextContent(
      'Looking up roads: 5 of 22 new, 110 already known',
    );
    await tick();
    expect(screen.getByRole('status')).toHaveTextContent(
      'Looking up roads: 22 new, 110 already known',
    );
  });
});

/** The Check dialog's boxes by title, opened from the route card; none when there is no Check button. */
async function checkBoxes(): Promise<string[]> {
  const check = screen.queryByRole('button', { name: /^Check before you go, \d+$/ });
  if (!check) return [];
  await fireEvent.click(check);
  const dialog = screen.getByRole('dialog', { name: 'Check before you go' });
  return within(dialog)
    .getAllByRole('group')
    .map((box) => box.getAttribute('aria-labelledby') ?? '')
    .map((id) => document.getElementById(id)?.textContent?.trim() ?? '');
}

describe('Plan panel: the straight-line estimate (D267, D441)', () => {
  const ESTIMATED = [
    'Briancon',
    null,
    { estimate: true, provider_header: 'Road legs: offline map' },
  ] as const;

  it('is a box of the Check dialog, not a badge, when the run says estimate', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, ...ESTIMATED),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.queryByRole('note')).not.toBeInTheDocument();
    expect(screen.queryByText('Road legs: offline map')).not.toBeInTheDocument();
    expect(await checkBoxes()).toEqual(['Straight-line estimate']);
  });

  it('is not there for a run on real roads, which says nothing of its roads', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', null, { provider_header: 'Valhalla' }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.queryByText('Real roads')).not.toBeInTheDocument();
    expect(screen.queryByText('Valhalla')).not.toBeInTheDocument();
    expect(await checkBoxes()).toEqual([]);
  });

  it('stays beside Stale', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [{ id: 'r1', number: 1, status: 'ready', stale: true }],
      },
      'GET /api/plan-runs/r1': readyRun('r1', 1, ...ESTIMATED),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(badge()).toHaveTextContent('Out of date, plan again');
    expect(await checkBoxes()).toEqual(['Straight-line estimate']);
  });

  it('is never on a Failed run; the older ready run keeps its own Check and its export', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r4', 4, 'ready'], ['r5', 5, 'failed']),
      'GET /api/plan-runs/r4': readyRun('r4', 4, ...ESTIMATED),
      'GET /api/plan-runs/r5': failedRun('r5', 5, 'timeout', null, ['Run 5 failed']),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(badge()).toHaveTextContent("Couldn't plan");
    await expectDownloadOf('/api/plan-runs/r4/export.gpx');
    expect(screen.getAllByRole('button', { name: 'Export GPX' })).toHaveLength(1);
    expect(screen.getAllByRole('button', { name: /^Check before you go, \d+$/ })).toHaveLength(1);
    expect(await checkBoxes()).toEqual(['Straight-line estimate']);
  });

  it('is not shown for a Failed run that says estimate, when no run is ready', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r5', 5, 'failed']),
      'GET /api/plan-runs/r5': {
        status: 200,
        body: { ...(failedRun('r5', 5, 'timeout') as { body: object }).body, estimate: true },
      },
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(badge()).toHaveTextContent("Couldn't plan");
    expect(await checkBoxes()).toEqual([]);
  });
});

describe('Plan panel: one phase at a time (D283)', () => {
  it('opens a project with a ready route on Your route, and the step Build the trip goes back to building (D445)', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1),
    });
    render(PlanPanel, { props: { projectId: 'p1', build: undefined } });
    await settled();

    expect(screen.getByRole('region', { name: 'Your route' })).toBeInTheDocument();
    expect(document.querySelector('[aria-current="step"]')).toHaveTextContent('Your route');
    expect(screen.queryByRole('button', { name: 'Edit trip' })).not.toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: 'Build the trip' }));

    expect(screen.getByRole('region', { name: 'Build the trip' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Export GPX' })).not.toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: 'Your route' }));
    expect(screen.getByRole('region', { name: 'Your route' })).toBeInTheDocument();
  });

  it('is Planning with Stop as its only main action, no export and no way back while the job runs', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('solving', { stoppable: true }),
      'GET /api/plan-runs/r1': readyRun('r1', 1),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await pressCalculate();
    await tick();

    const panel = screen.getByRole('region', { name: 'Planning' });
    expect(within(panel).getAllByRole('button')).toHaveLength(1);
    expect(within(panel).getByRole('button')).toHaveTextContent('Stop and use best so far');
    expect(screen.queryByRole('button', { name: 'Your route' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Export GPX/ })).not.toBeInTheDocument();
  });

  it("returns to Build the trip with the planner's words when a plan ends without any ready route", async () => {
    const message = 'Routing engine unreachable - nothing was changed. Try again later.';
    stubPlanner({
      [`GET ${RUNS}`]: NO_RUNS,
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('failed', { reason: 'routing_engine_unreachable', message }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await pressCalculate();
    await tick();

    expect(screen.getByRole('region', { name: 'Build the trip' })).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(message);
    expect(badge()).toHaveTextContent("Couldn't plan");
    expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled();
  });
});

// Slice 04 (D331, D336): the run's report under the itinerary, or under the failure lines; the ids the latest failed
// run could not reach go up to the page; a failed run the trip changed since reads Out of date.
describe('Plan panel: what the plan considered', () => {
  const ISLAND = "'Isola del Giglio' cannot be connected to any other stop.";
  const considered = [
    {
      item_id: 'casa',
      name: 'Casa Marco, Torino',
      type: 'poi',
      status: 'included',
      positions: [],
      reason: null,
    },
    {
      item_id: 'giglio',
      name: 'Isola del Giglio',
      type: 'poi',
      status: 'failed',
      positions: [],
      reason: 'unreachable',
    },
  ];
  function unreachable(stale = false, rows: unknown[] | null = considered): Routes {
    const failed = failedRun('r6', 6, 'unreachable', null, [ISLAND]) as {
      status: number;
      body: object;
    };
    return {
      [`GET ${RUNS}`]: { status: 200, body: [{ id: 'r6', number: 6, status: 'failed', stale }] },
      'GET /api/plan-runs/r6': {
        status: 200,
        body: {
          ...failed.body,
          report: { reason: 'unreachable', considered: rows, unconfirmed_legs: null },
        },
      },
    };
  }
  const state = () => document.querySelector('[data-plan-state]');

  it('shows no report of what a ready run included (D442)', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r4', 4, 'ready']),
      'GET /api/plan-runs/r4': readyRun('r4', 4, 'Briancon', null, {
        report: { reason: null, considered: [], unconfirmed_legs: 0 },
      }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.getByRole('list', { name: 'Itinerary' })).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'What this plan included' })).toBeNull();
    expect(screen.queryByText('Unconfirmed roads: 0')).toBeNull();
    expect(screen.queryByRole('searchbox', { name: 'Find an item' })).toBeNull();
    expect(screen.queryByText('Details')).toBeNull();
  });

  it('shows a failed run’s report under its failure lines and tells the page the ids not reached', async () => {
    stubPlanner(unreachable());
    const onunreached = vi.fn();
    render(PlanPanel, { props: { projectId: 'p1', onunreached } });
    await settled();

    const alert = screen.getByRole('alert');
    const report = screen.getByRole('region', { name: 'What this plan considered' });
    expect(alert).toHaveTextContent(ISLAND);
    expect(alert.compareDocumentPosition(report) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(onunreached).toHaveBeenLastCalledWith(['giglio']);
    expect(state()).toHaveAttribute('data-plan-state', 'failed');
  });

  it('tells the page nothing is not reached when the failed run listed nothing it considered', async () => {
    stubPlanner(unreachable(false, null));
    const onunreached = vi.fn();
    render(PlanPanel, { props: { projectId: 'p1', onunreached } });
    await settled();

    expect(onunreached).toHaveBeenLastCalledWith([]);
  });

  it('reads Out of date once the trip has changed since the failed run', async () => {
    stubPlanner(unreachable(true));
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(state()).toHaveAttribute('data-plan-state', 'stale');
    expect(screen.getByRole('region', { name: 'What this plan considered' })).toBeInTheDocument();
  });

  it('says the trip changed since the plan of its day and time failed, in place of its failure alert, and keeps its report and Not reached ids (D500, D501)', async () => {
    const routes = unreachable(true);
    const detail = routes['GET /api/plan-runs/r6'] as { status: number; body: object };
    routes['GET /api/plan-runs/r6'] = {
      ...detail,
      body: { ...detail.body, created_at: '2025-11-12T08:15:00+00:00' },
    };
    stubPlanner(routes);
    const savedZone = process.env.TZ;
    process.env.TZ = 'Europe/Rome';
    const onunreached = vi.fn();
    try {
      render(PlanPanel, { props: { projectId: 'p1', onunreached } });
      await settled();

      expect(screen.queryByRole('alert')).not.toBeInTheDocument();
      expect(screen.queryByText(ISLAND)).not.toBeInTheDocument();
      expect(
        screen.getByText(
          'The trip changed since the plan of 12 Nov 2025, 09:15 failed. Plan the route again.',
        ),
      ).toBeInTheDocument();
    } finally {
      if (savedZone === undefined) delete process.env.TZ;
      else process.env.TZ = savedZone;
    }
    expect(screen.getByRole('region', { name: 'What this plan considered' })).toBeInTheDocument();
    expect(onunreached).toHaveBeenLastCalledWith(['giglio']);
  });

  it('offers Plan the route as the main action on the Previous route once the trip changed since the failed run (D337)', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [
          { id: 'r1', number: 1, status: 'ready', stale: true },
          { id: 'r2', number: 2, status: 'failed', stale: true },
        ],
      },
      'GET /api/plan-runs/r1': readyRun('r1', 1),
      'GET /api/plan-runs/r2': failedRun('r2', 2, 'timeout', null, [
        'No valid route found within the time limit.',
      ]),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(state()).toHaveAttribute('data-plan-state', 'stale');
    expect(screen.getByText('Previous route')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toHaveClass('primary');
    await expectDownloadOf('/api/plan-runs/r1/export.gpx');
    expect(exportLink()).not.toHaveClass('primary');
  });

  it.each([
    [1, 'Your 1 stint will be cleared.'],
    [2, 'Your 2 stints will be cleared.'],
  ])(
    'shows the stints of the route on show and, beside Plan the route while the trip is built, that %i will be cleared',
    async (n, line) => {
      const items = Array.from({ length: n }, (_, i) => ({ starts_at: i, name: null }));
      stubPlanner({
        [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
        'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS, {
          stops: [
            { ...CASA, cumulative_s: 0 },
            { ...CASA, name: 'Briancon', leg_km: 12.25, leg_s: 10_800, cumulative_s: 10_800 },
          ],
          stints: { version: 1, items },
        }),
      });
      render(PlanPanel, { props: { projectId: 'p1' } });
      await settled();

      expect(screen.getByLabelText('Totals')).toHaveTextContent(
        n === 1 ? '· 1 stint' : '· 2 stints',
      );
      expect(screen.getAllByRole('heading', { name: /^Stint \d/ })).toHaveLength(n);
      await fireEvent.click(screen.getByRole('button', { name: 'Build the trip' }));
      const plan = screen.getByRole('button', { name: 'Plan the route' });
      expect(plan.parentElement).toHaveTextContent(line);
    },
  );

  it.each([
    [{ version: 0, items: [] }, 'Split into stints'],
    [{ version: 1, items: [{ starts_at: 0, name: null }] }, 'Edit stints'],
  ])(
    'offers in the title row, right of "Your route", not as the primary button, %j as "%s"',
    async (stints, label) => {
      stubPlanner({
        [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
        'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS, { stints }),
      });
      render(PlanPanel, { props: { projectId: 'p1' } });
      await settled();

      const button = screen.getByRole('button', { name: label });
      const itinerary = screen.getByRole('list', { name: 'Itinerary' });
      expect(itinerary.compareDocumentPosition(button)).toBe(Node.DOCUMENT_POSITION_PRECEDING);
      const heading = screen.getByRole('heading', { name: 'Your route' });
      expect(heading.parentElement).toContainElement(button);
      expect(button).not.toHaveClass('primary');
      expect(screen.getAllByRole('button', { name: /stints$/ })).toHaveLength(1);
    },
  );

  it('after "A newer route exists" shows the newest route as Your route, and the dialog its stints', async () => {
    const sentence = 'A newer route exists. Stints can be changed on the latest route only.';
    const newer = { version: 2, items: [{ starts_at: 0, name: 'Lake days' }] };
    const calls = stubPlanner({
      [`GET ${RUNS}`]: [listed(['r1', 1, 'ready']), listed(['r1', 1, 'ready'], ['r2', 2, 'ready'])],
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS),
      'GET /api/plan-runs/r2': readyRun('r2', 2, 'Lago del Moncenisio', TOTALS, { stints: newer }),
      'PUT /api/plan-runs/r1/stints': {
        status: 409,
        body: { code: 'stints_not_latest', message: sentence },
      },
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    await fireEvent.click(screen.getByRole('button', { name: 'Split into stints' }));
    const dialog = screen.getByRole('dialog', { name: 'Split into stints' });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Save stints' }));
    await settled();

    const itinerary = screen.getByRole('list', { name: 'Itinerary' });
    expect(itinerary).toHaveTextContent('Lago del Moncenisio');
    expect(itinerary).not.toHaveTextContent('Briancon');
    expect(within(dialog).getByRole('alert')).toHaveTextContent(sentence);
    expect(within(dialog).getByLabelText('Name of stint 1')).toHaveValue('Lake days');
    expect(count(calls, 'GET /api/plan-runs/r2')).toBe(1);
  });

  it('offers no stints button for a Failed run nor for a run with no rows', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready'], ['r2', 2, 'failed']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS, { stops: [] }),
      'GET /api/plan-runs/r2': failedRun('r2', 2, 'unreachable'),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    expect(screen.queryByRole('button', { name: /stints$/ })).toBeNull();
  });

  it('says beside Plan the route that the towns the planner added will be cleared with the stints', async () => {
    const town = (name: string, km: number, cumulative: number) => ({
      ...CASA,
      name,
      leg_km: km,
      leg_s: 1_200,
      cumulative_s: cumulative,
      added_by_planner: true,
    });
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS, {
        stops: [
          { ...CASA, cumulative_s: 0 },
          town('Bardonecchia', 20, 10_800),
          { ...CASA, name: 'Lago del Moncenisio', leg_km: 60, leg_s: 3_600, cumulative_s: 14_400 },
          town('Susa', 20, 18_000),
          { ...CASA, leg_km: 120, leg_s: 7_200, cumulative_s: 25_200 },
        ],
        stints: {
          version: 1,
          items: [
            { starts_at: 0, name: null },
            { starts_at: 2, name: null },
            { starts_at: 4, name: null },
          ],
        },
      }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    await fireEvent.click(screen.getByRole('button', { name: 'Build the trip' }));

    const plan = screen.getByRole('button', { name: 'Plan the route' });
    expect(plan.parentElement).toHaveTextContent('3 stints');
    expect(plan.parentElement).toHaveTextContent('2 towns the planner added');
  });

  it('says nothing of clearing stints when the route on show has none', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS, {
        stints: { version: 0, items: [] },
      }),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    await fireEvent.click(screen.getByRole('button', { name: 'Build the trip' }));

    expect(screen.queryByText(/will be cleared/)).not.toBeInTheDocument();
  });

  it('takes the night the planner added out of the route on show when the plan is refused', async () => {
    const stop = (name: string, cumulative: number, planner = false) => ({
      ...CASA,
      name,
      leg_km: 20,
      leg_s: 1_200,
      cumulative_s: cumulative,
      ...(planner ? { added_by_planner: true } : {}),
    });
    const withTheNight = readyRun('r1', 1, 'Briancon', TOTALS, {
      stops: [
        stop('Casa Marco, Torino', 0),
        stop('Bardonecchia', 10_800, true),
        stop('Lago del Moncenisio', 14_400),
        stop('Briancon', 25_200),
      ],
    });
    const withoutIt = readyRun('r1', 1, 'Briancon', TOTALS, {
      stops: [
        stop('Casa Marco, Torino', 0),
        stop('Lago del Moncenisio', 14_400),
        stop('Briancon', 25_200),
      ],
    });
    stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [{ id: 'r1', number: 1, status: 'ready', stale: true }],
      },
      // The planner cleared the night before it refused, so a second reading of the same route holds it no more.
      'GET /api/plan-runs/r1': [withTheNight, withoutIt],
      [`POST ${RUNS}`]: {
        status: 422,
        body: { code: 'missing_anchor', message: 'Set the Start before calculating' },
      },
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    expect(
      within(screen.getByRole('list', { name: 'Itinerary' })).getByText('Bardonecchia'),
      'the route on show holds the night the planner added',
    ).toBeInTheDocument();

    await fireEvent.click(screen.getByRole('button', { name: 'Plan the route' }));
    await settled();

    expect(screen.getByRole('alert')).toHaveTextContent('Set the Start before calculating');
    const itinerary = screen.getByRole('list', { name: 'Itinerary' });
    expect(
      within(itinerary).queryByText('Bardonecchia'),
      'the refused plan cleared the night the planner added, so the route Marco reads holds it no more',
    ).toBeNull();
    expect(
      within(itinerary).getByText('Lago del Moncenisio'),
      'every stop Marco entered himself is still in the route he reads',
    ).toBeInTheDocument();
    expect(within(itinerary).getByText('Briancon')).toBeInTheDocument();
  });
});

// Slice 10 (D493, D495, D499, D503, D504 2, D513 2 and 7): History in the title rows, an earlier plan read-only.
describe('Plan panel: the plan history and an earlier plan', () => {
  const MADE = [
    '2026-12-03T08:15:00+00:00',
    '2026-12-04T09:00:00+00:00',
    '2026-12-05T17:52:00+00:00',
  ];
  const ISLAND = 'Isola del Giglio';
  const ISLAND_LINE = `'${ISLAND}' cannot be connected to any other stop.`;
  const OUTSIDE = /outside the road map/;
  const READ_ONLY = "An earlier plan, read-only. Its trip may differ from today's.";
  const ROAD_MAP: Reply = {
    status: 200,
    body: {
      served: {
        known: true,
        map_date: null,
        total_bytes: 0,
        regions: [{ key: 'it', name: 'Italy', parent_name: null, bytes: 1 }],
      },
      change: { state: 'none' },
    },
  };
  const islandFailure = {
    reason: 'unreachable',
    messages: [ISLAND_LINE],
    report_reason: 'unreachable',
    failed: [{ item_id: 'giglio', name: ISLAND, off_road_m: null }],
    bridge_m: null,
    search_m: null,
  };
  const considered = ['Casa', ISLAND].map((name) => ({
    item_id: name === ISLAND ? 'giglio' : 'casa',
    name,
    type: 'poi',
    status: name === ISLAND ? 'failed' : 'included',
    positions: [],
    reason: null,
  }));

  function row(id: string, number: number, status: string, made: string, fields = {}) {
    return { id, number, status, created_at: made, ...fields };
  }

  function islandRun(id: string, number: number, made: string): Reply {
    const run = failedRun(id, number, 'unreachable', null, [ISLAND_LINE]) as {
      status: number;
      body: Record<string, unknown>;
    };
    run.body.created_at = made;
    run.body.report = { reason: 'unreachable', considered };
    return run;
  }

  /** Two routes and a failed plan between them: r1 (with Via del Sale), r2 failed, r3 the latest route. */
  function twoRoutes(): string[] {
    return stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [
          row('r1', 1, 'ready', MADE[0], { total_km: 388, total_s: 34_800, to_check: 1 }),
          row('r2', 2, 'failed', MADE[1], { failure: islandFailure }),
          row('r3', 3, 'ready', MADE[2], { total_km: 236, total_s: 20_880, to_check: 0 }),
        ],
      },
      'GET /api/plan-runs/r1': readyRun('r1', 1, 'Via del Sale', TOTALS, { created_at: MADE[0] }),
      'GET /api/plan-runs/r3': readyRun('r3', 3, 'Briancon', TOTALS, { created_at: MADE[2] }),
      'GET /api/road-map': ROAD_MAP,
    });
  }

  async function openFromHistory(when: string): Promise<void> {
    if (!screen.queryByRole('dialog', { name: 'Plan history' }))
      await fireEvent.click(screen.getByRole('button', { name: 'History' }));
    const dialog = screen.getByRole('dialog', { name: 'Plan history' });
    const rows = within(dialog).getAllByRole('listitem');
    const pressed = rows.find((r) => r.querySelector('.when')?.textContent === planWhen(when));
    await fireEvent.click(within(pressed as HTMLElement).getByRole('button'));
    await settled();
  }

  it('opens an earlier route read-only on the map, and Back to your route shows the latest again', async () => {
    twoRoutes();
    const shown = vi.fn();
    const phase = vi.fn();
    render(PlanPanel, { props: { projectId: 'p1', onrunshown: shown, onphase: phase } });
    await settled();
    expect(shown).toHaveBeenLastCalledWith('r3', false);

    await openFromHistory(MADE[0]);

    expect(screen.getByRole('heading', { name: `Plan of ${planWhen(MADE[0])}` })).toBeVisible();
    expect(screen.getByText(READ_ONLY)).toBeVisible();
    expect(screen.getByRole('list', { name: 'Itinerary' })).toHaveTextContent('Via del Sale');
    await expectDownloadOf('/api/plan-runs/r1/export.gpx');
    expect(shown).toHaveBeenLastCalledWith('r1', false);
    expect(phase).toHaveBeenLastCalledWith('route');
    expect(screen.getByRole('button', { name: 'History' })).toBeVisible();
    await fireEvent.click(screen.getByRole('button', { name: 'Back to your route' }));
    await settled();

    expect(screen.getByRole('heading', { name: 'Your route' })).toBeVisible();
    expect(screen.queryByText(READ_ONLY)).not.toBeInTheDocument();
    expect(shown).toHaveBeenLastCalledWith('r3', false);
  });

  it('keeps the earlier plan open when the runs are read again, as when a plan finishes (D513 7)', async () => {
    const calls = twoRoutes();
    const { component } = render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    await openFromHistory(MADE[0]);

    await component.reload();
    await settled();

    expect(count(calls, `GET ${RUNS}`)).toBe(2);
    expect(screen.getByRole('heading', { name: `Plan of ${planWhen(MADE[0])}` })).toBeVisible();
  });

  // The card of an earlier failed plan carries the same heading as the fresh one, so the approved sentences of a
  // plan that avoided unpaved roads are read there too (the examination, X5).
  it('shows the approved sentences of an earlier plan that failed over unpaved roads', async () => {
    const paved = failedRun('r2', 2, 'no_paved_road', null, [`'${ISLAND}' has no paved road.`]) as {
      status: number;
      body: Record<string, unknown>;
    };
    paved.body.created_at = MADE[1];
    paved.body.report = {
      reason: 'no_paved_road',
      considered: considered.map((item) =>
        item.name === ISLAND
          ? {
              ...item,
              reason: 'no_paved_road',
              surface: { direction: 'to_it', unpaved_m: 9200 },
            }
          : item,
      ),
    };
    stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [
          row('r2', 2, 'failed', MADE[1]),
          row('r3', 3, 'ready', MADE[2], { total_km: 236, total_s: 20_880, to_check: 0 }),
        ],
      },
      'GET /api/plan-runs/r2': paved,
      'GET /api/plan-runs/r3': readyRun('r3', 3, 'Briancon', TOTALS, { created_at: MADE[2] }),
      'GET /api/road-map': ROAD_MAP,
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();

    await openFromHistory(MADE[1]);

    const card = screen.getByText("Couldn't plan").closest('div') as HTMLElement;
    expect(card).toHaveTextContent('Unpaved roads are avoided, and 1 stop has no paved road.');
    expect(card).toHaveTextContent(`${ISLAND}: the road to it has 9.2 km unpaved.`);
    expect(card).toHaveTextContent(
      'Plan again with unpaved roads allowed, or exclude these stops.',
    );
  });

  it('closes the earlier plan when Marco goes to Build the trip', async () => {
    twoRoutes();
    const shown = vi.fn();
    render(PlanPanel, { props: { projectId: 'p1', onrunshown: shown } });
    await settled();
    await openFromHistory(MADE[0]);

    await fireEvent.click(screen.getByRole('button', { name: 'Build the trip' }));
    await settled();

    expect(screen.getByRole('region', { name: 'Build the trip' })).toBeInTheDocument();
    expect(screen.queryByText(READ_ONLY)).not.toBeInTheDocument();
    expect(shown).toHaveBeenLastCalledWith(undefined, false);
  });

  it("offers History on Couldn't plan and not while a plan is being made, nor before any plan", async () => {
    stubPlanner({
      [`GET ${RUNS}`]: [NO_RUNS, { status: 200, body: [row('r1', 1, 'failed', MADE[0])] }],
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: [job('solving'), job('done', { plan_run_id: 'r1' })],
      'GET /api/plan-runs/r1': failedRun('r1', 1, 'timeout', null, [
        'No valid route found within the time limit.',
      ]),
    });
    render(PlanPanel, { props: { projectId: 'p1' } });
    await settled();
    expect(screen.queryByRole('button', { name: 'History' })).not.toBeInTheDocument();

    await pressCalculate();
    await tick();
    expect(screen.queryByRole('button', { name: 'History' })).not.toBeInTheDocument();
    await tick();

    expect(badge()).toHaveTextContent("Couldn't plan");
    expect(screen.getByRole('button', { name: 'History' })).toBeVisible();
  });

  it('shows an earlier failed plan by what it stored only, reading no road map, and Back to your trip with no route (D504 2, D513 2)', async () => {
    const calls = stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [
          row('r1', 1, 'failed', MADE[0], { failure: islandFailure }),
          row('r2', 2, 'failed', MADE[1], { failure: islandFailure }),
        ],
      },
      'GET /api/plan-runs/r1': islandRun('r1', 1, MADE[0]),
      'GET /api/plan-runs/r2': islandRun('r2', 2, MADE[1]),
      'GET /api/road-map': ROAD_MAP,
    });
    const phase = vi.fn();
    render(PlanPanel, {
      props: { projectId: 'p1', outsideIds: ['giglio'], coverageKnown: true, onphase: phase },
    });
    await settled();
    expect(screen.getByRole('alert')).toHaveTextContent(OUTSIDE); // the latest failed run keeps its coverage lines
    expect(count(calls, 'GET /api/road-map')).toBe(1);

    await fireEvent.click(screen.getByRole('button', { name: 'History' }));
    const dialog = screen.getByRole('dialog', { name: 'Plan history' });
    expect(dialog).not.toHaveTextContent(OUTSIDE);
    await openFromHistory(MADE[0]);

    expect(screen.getByRole('heading', { name: `Plan of ${planWhen(MADE[0])}` })).toBeVisible();
    expect(screen.getByText("Couldn't plan")).toBeVisible();
    expect(screen.getByText(ISLAND_LINE)).toBeVisible();
    expect(document.body).not.toHaveTextContent(OUTSIDE);
    expect(screen.getByRole('region', { name: 'What this plan considered' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Back to your trip' })).toHaveClass('primary');
    expect(screen.queryByRole('button', { name: 'Plan the route' })).not.toBeInTheDocument();
    expect(phase).toHaveBeenLastCalledWith('route');
    expect(count(calls, 'GET /api/road-map')).toBe(1);
  });

  /** Holds the read of one run until the test lets it arrive: Marco acts while it is on its way. */
  function holdRead(runId: string): () => Promise<void> {
    const answer = vi.mocked(fetch);
    const planner = answer.getMockImplementation() as PlannerStub;
    let arrive: () => void = () => {};
    const held = new Promise<void>((done) => (arrive = done));
    answer.mockImplementation(async (url, init) => {
      if (url === `/api/plan-runs/${runId}`) await held;
      return planner(url as string, init);
    });
    return async () => {
      arrive();
      await settled();
    };
  }

  async function pressHistoryRow(when: string): Promise<void> {
    await fireEvent.click(screen.getByRole('button', { name: 'History' }));
    const dialog = screen.getByRole('dialog', { name: 'Plan history' });
    const rows = within(dialog).getAllByRole('listitem');
    const pressed = rows.find((r) => r.querySelector('.when')?.textContent === planWhen(when));
    await fireEvent.click(within(pressed as HTMLElement).getByRole('button'));
  }

  it('drops an earlier plan read that arrives after Marco went to Build the trip (D513 7)', async () => {
    twoRoutes();
    const phase = vi.fn();
    render(PlanPanel, { props: { projectId: 'p1', onphase: phase } });
    await settled();
    const arrive = holdRead('r1');
    await pressHistoryRow(MADE[0]);

    await fireEvent.click(screen.getByRole('button', { name: 'Build the trip' }));
    await arrive();

    expect(screen.getByRole('region', { name: 'Build the trip' })).toBeInTheDocument();
    expect(screen.queryByText(READ_ONLY)).not.toBeInTheDocument();
    expect(phase).toHaveBeenLastCalledWith('build');
  });

  it('drops an earlier plan read that arrives while a plan is being made (D513 7)', async () => {
    stubPlanner({
      [`GET ${RUNS}`]: {
        status: 200,
        body: [row('r1', 1, 'failed', MADE[0]), row('r2', 2, 'failed', MADE[1])],
      },
      [`POST ${RUNS}`]: ACCEPTED,
      [`GET ${JOB}`]: job('solving'),
      'GET /api/plan-runs/r1': islandRun('r1', 1, MADE[0]),
      'GET /api/plan-runs/r2': islandRun('r2', 2, MADE[1]),
      'GET /api/road-map': ROAD_MAP,
    });
    const phase = vi.fn();
    render(PlanPanel, { props: { projectId: 'p1', onphase: phase } });
    await settled();
    const arrive = holdRead('r1');
    await pressHistoryRow(MADE[0]);

    await fireEvent.click(screen.getByRole('button', { name: 'Plan the route' }));
    await settled();
    await arrive();

    expect(screen.getByRole('region', { name: 'Planning' })).toBeInTheDocument();
    expect(screen.queryByText(READ_ONLY)).not.toBeInTheDocument();
    expect(phase).toHaveBeenLastCalledWith('planning');
  });
});

// The owner's town lookup switch on its way to the cut (slice closest town): the page reads the switch and the panel
// hands it to the stints dialog, so a cut asks about towns only while the owner has the lookup on.
describe('PlanPanel: the town lookup the owner set', () => {
  const CUT_ROUTE = {
    stops: [
      { ...CASA, cumulative_s: 0 },
      { ...CASA, name: 'Briancon', leg_km: 180, leg_s: 10_800, cumulative_s: 10_800 },
      { ...CASA, name: 'Lago del Moncenisio', leg_km: 60, leg_s: 3600, cumulative_s: 14_400 },
    ],
    stints: {
      version: 1,
      items: [
        { starts_at: 0, name: null },
        { starts_at: 2, name: null },
      ],
    },
  };

  it.each([
    [false, 0],
    [true, 1],
  ])(
    'asks for a nearby town at the end of a stint only while the lookup is on (%s)',
    async (on, questions) => {
      stubPlanner({
        [`GET ${RUNS}`]: listed(['r1', 1, 'ready']),
        'GET /api/plan-runs/r1': readyRun('r1', 1, 'Briancon', TOTALS, CUT_ROUTE),
      });
      render(PlanPanel, { props: { projectId: 'p1', townLookup: on } });
      await settled();

      await fireEvent.click(screen.getByRole('button', { name: 'Edit stints' }));

      const dialog = screen.getByRole('dialog', { name: 'Split into stints' });
      expect(
        within(dialog).queryAllByRole('button', { name: /nearby town/ }),
        'the panel hands the owner\u2019s switch to the cut instead of asking about towns whatever he chose',
      ).toHaveLength(questions);
    },
  );
});
