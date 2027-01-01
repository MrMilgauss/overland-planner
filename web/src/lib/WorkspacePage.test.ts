// Workspace of one project (step 03-10, 12-04): the Add menu (import trails, type a place's decimal degrees), Start and
// End from the list's rows. The fetch
// stub stands in for the planner's HTTP API (the port of the page); every error envelope message is shown verbatim.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); coordinate ranges and anchor rules are
// property-tested at the domain level (steps 03-08, 03-09).
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import WorkspacePage from './WorkspacePage.svelte';
import type { Item } from './api';

// The map has its own tests (TripMap.svelte.test.ts, tests/e2e/run-map.spec.ts); here it draws nothing and records its props.
const map = vi.hoisted(() => ({
  props: undefined as
    | {
        planRunId?: string;
        items: Item[];
        onplaceadded?: () => void;
        clickMode?: boolean;
        canAdd?: boolean;
        selectedStop?: number;
        onselectstop?: (stop: number | undefined) => void;
      }
    | undefined,
}));
vi.mock('./TripMap.svelte', () => ({
  default: (_anchor: unknown, props: NonNullable<typeof map.props>) => {
    map.props = props;
  },
}));

type Reply = { status: number; body: unknown };
type Call = { method: string; url: string; body: unknown };

const PROJECT = { id: 'p1', name: 'Alpi Occidentali giugno 2027', revision: 1 };

function place(id: string, name: string, anchor: Item['anchor'] = null): Item {
  return {
    id,
    type: 'poi',
    name,
    included: true,
    anchor,
    location: { lat: 45.0703, lon: 7.6869 },
    entry: null,
    exit: null,
    length_m: null,
  };
}

/** A planner whose item list is `items`; `replies` answers the write calls by "METHOD path". */
function stubPlanner(items: Item[][], replies: Record<string, Reply | Reply[]> = {}): Call[] {
  const calls: Call[] = [];
  let itemReads = 0;
  const served: Record<string, number> = {};
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const method = init.method ?? 'GET';
      calls.push({ method, url, body: init.body });
      const key = `${method} ${url}`;
      let reply: Reply;
      if (key in replies) {
        const given = replies[key];
        const at = (served[key] = (served[key] ?? -1) + 1); // a list answers in turn, the last one stays
        reply = Array.isArray(given) ? given[Math.min(at, given.length - 1)] : given;
      } else if (key === 'GET /api/projects/p1') reply = { status: 200, body: PROJECT };
      else if (key === 'GET /api/projects/p1/items') {
        reply = { status: 200, body: items[Math.min(itemReads, items.length - 1)] };
        itemReads += 1;
      } else if (key === 'GET /api/projects/p1/plan-runs') reply = { status: 200, body: [] };
      else reply = { status: 404, body: { code: 'not_found', message: `unexpected ${key}` } };
      return new Response(JSON.stringify(reply.body), { status: reply.status });
    }),
  );
  return calls;
}

function writes(calls: Call[]): Call[] {
  return calls.filter((call) => call.method !== 'GET');
}

async function fill(label: string, value: string): Promise<void> {
  await fireEvent.input(screen.getByLabelText(label), { target: { value } });
}

/** One of the three ways of the Add dialog (D375). */
async function chooseWay(way: string): Promise<void> {
  await fireEvent.click(await screen.findByRole('button', { name: 'Add' }));
  await fireEvent.click(
    within(screen.getByRole('dialog')).getByRole('button', { name: new RegExp(`^${way}`) }),
  );
}

async function typeAPlace(name: string, lat: string, lon: string): Promise<void> {
  await chooseWay('Enter coordinates');
  await fill('Name', name);
  await fill('Latitude', lat);
  await fill('Longitude', lon);
  await fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Add' }));
}

async function uploadFiles(files: File[]): Promise<void> {
  await chooseWay('Add a GPX file');
  await fireEvent.change(screen.getByLabelText('GPX files'), { target: { files } });
  await fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: /^Add/ }));
}

/** The row's S or E disc (D357). */
async function setFromTheRow(place: string, choice: 'Start' | 'End'): Promise<void> {
  await fireEvent.click(screen.getByRole('button', { name: `${choice}: ${place}` }));
}

/** The trip list's entry for `name`. */
async function itemNamed(name: string): Promise<HTMLElement> {
  return within(await screen.findByRole('list', { name: 'Your trip' })).getByText(name);
}

afterEach(() => {
  vi.unstubAllGlobals();
  map.props = undefined;
});

describe('Workspace page', () => {
  it('removes an item on confirm: one DELETE, then the list and the map are read again', async () => {
    const calls = stubPlanner(
      [[place('i1', 'Briancon'), place('i2', 'Susa')], [place('i2', 'Susa')]],
      {
        'DELETE /api/projects/p1/items/i1': { status: 204, body: undefined },
      },
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await itemNamed('Briancon');

    await fireEvent.click(screen.getByRole('button', { name: 'Remove Briancon' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Remove Briancon: yes' }));

    await vi.waitFor(() => expect(screen.queryByText('Briancon')).not.toBeInTheDocument());
    expect(writes(calls).map((c) => `${c.method} ${c.url}`)).toEqual([
      'DELETE /api/projects/p1/items/i1',
    ]);
    expect(map.props?.items.map((i) => i.name)).toEqual(['Susa']);
  });

  it('shows the project name and its items', async () => {
    stubPlanner([[place('i1', 'Briancon')]]);

    render(WorkspacePage, { props: { projectId: 'p1' } });

    expect(
      await screen.findByRole('heading', { level: 1, name: PROJECT.name }),
    ).toBeInTheDocument();
    const list = await screen.findByRole('list', { name: 'Your trip' });
    expect(within(list).getByText('Briancon')).toBeInTheDocument();
  });

  it('adds a place by decimal degrees and lists it', async () => {
    const calls = stubPlanner([[], [place('i1', 'Briancon')]], {
      'POST /api/projects/p1/pois': { status: 201, body: place('i1', 'Briancon') },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByRole('heading', { level: 1, name: PROJECT.name });
    await screen.findByRole('button', { name: 'Plan the route' }); // Build the trip shows once the runs are read

    await typeAPlace('Briancon', '44.8990', '6.6430');

    const list = await screen.findByRole('list', { name: 'Your trip' });
    expect(await within(list).findByText('Briancon')).toBeInTheDocument();
    expect(writes(calls).map((c) => [c.method, c.url, JSON.parse(String(c.body))])).toEqual([
      ['POST', '/api/projects/p1/pois', { name: 'Briancon', lat: 44.899, lon: 6.643 }],
    ]);
  });

  it('imports the chosen GPX files and lists the trail', async () => {
    const assietta = { ...place('t1', "Strada dell'Assietta"), type: 'track' as const };
    const calls = stubPlanner([[], [assietta]], {
      'POST /api/projects/p1/tracks': { status: 201, body: { added: [assietta], refused: [] } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByRole('heading', { level: 1, name: PROJECT.name });
    await screen.findByRole('button', { name: 'Plan the route' }); // Build the trip shows once the runs are read
    const file = new File(['<gpx/>'], 'assietta.gpx', { type: 'application/gpx+xml' });

    await uploadFiles([file]);

    expect(await screen.findByText("Strada dell'Assietta")).toBeInTheDocument();
    const [upload] = writes(calls);
    expect([upload.method, upload.url]).toEqual(['POST', '/api/projects/p1/tracks']);
    expect((upload.body as FormData).getAll('files').map((f) => (f as File).name)).toEqual([
      'assietta.gpx',
    ]);
  });

  it('lists the trails added and names each file refused on the result step of the Add dialog (D149, D399)', async () => {
    const assietta = { ...place('t1', "Strada dell'Assietta"), type: 'track' as const };
    const refused = [{ file: 'notes.gpx', reason: 'notes.gpx is not a valid GPX file' }];
    stubPlanner([[], [assietta]], {
      'POST /api/projects/p1/tracks': { status: 201, body: { added: [assietta], refused } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByRole('button', { name: 'Plan the route' }); // Build the trip shows once the runs are read
    const files = ['assietta.gpx', 'notes.gpx'].map((n) => new File(['<gpx/>'], n));

    await uploadFiles(files);

    const list = await screen.findByRole('list', { name: 'Your trip' });
    expect(await within(list).findByText("Strada dell'Assietta")).toBeInTheDocument();
    const dialog = screen.getByRole('dialog', { name: 'Added 1 trail from 2 files' });
    expect(dialog).toHaveTextContent('notes.gpxNot added notes.gpx is not a valid GPX file');
  });

  it('reads an import answer that is not {added, refused} as a failed write', async () => {
    stubPlanner([[]], { 'POST /api/projects/p1/tracks': { status: 201, body: [] } });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByRole('button', { name: 'Plan the route' });

    await uploadFiles([new File(['<gpx/>'], 'assietta.gpx')]);

    expect(await within(screen.getByRole('dialog')).findByRole('alert')).toHaveTextContent(
      'The planner could not do this. Please try again.',
    );
  });

  it('sets the chosen places as Start and End', async () => {
    const casa = place('i1', 'Casa Marco, Torino');
    const calls = stubPlanner(
      [
        [casa, place('i2', 'Aosta')],
        [place('i1', casa.name, 'start_end'), place('i2', 'Aosta')],
      ],
      {
        'PUT /api/projects/p1/anchors': { status: 200, body: { ...PROJECT, revision: 2 } },
      },
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await itemNamed('Aosta');

    await setFromTheRow('Casa Marco, Torino', 'Start');
    await setFromTheRow('Casa Marco, Torino', 'End');

    await vi.waitFor(() =>
      expect(screen.getByRole('button', { name: 'End: Casa Marco, Torino' })).not.toHaveAttribute(
        'data-pending',
      ),
    );
    expect(screen.getByRole('button', { name: 'End: Casa Marco, Torino' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(writes(calls).map((c) => [c.method, c.url, JSON.parse(String(c.body))])).toEqual([
      ['PUT', '/api/projects/p1/anchors', { start_item_id: 'i1', end_item_id: 'i1' }],
    ]);
  });

  it.each([
    [
      'adding a place',
      'POST /api/projects/p1/pois',
      'Latitude must be between -90 and 90',
      async () => {
        await typeAPlace('Briancon', '144.8990', '6.6430');
      },
    ],
    [
      'importing a file',
      'POST /api/projects/p1/tracks',
      'notes.gpx is not a valid GPX file',
      async () => {
        const notes = new File(['hello'], 'notes.gpx');
        await uploadFiles([notes]);
      },
    ],
    [
      'setting Start and End',
      'PUT /api/projects/p1/anchors',
      'Only places (POIs) can be the Start or End',
      async () => {
        await setFromTheRow('Casa Marco, Torino', 'Start');
        await setFromTheRow('Casa Marco, Torino', 'End');
      },
    ],
  ])('shows the planner message verbatim when %s is refused', async (_case, call, message, act) => {
    stubPlanner([[place('i1', 'Casa Marco, Torino')]], {
      [call]: { status: 422, body: { code: 'validation_error', message } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await itemNamed('Casa Marco, Torino');

    await act();

    expect(await screen.findByRole('alert')).toHaveTextContent(message);
    expect(
      within(screen.getByRole('list', { name: 'Your trip' })).getAllByRole('listitem'),
    ).toHaveLength(1);
  });

  it('shows the planner message verbatim when the project cannot be opened', async () => {
    stubPlanner([[]], {
      'GET /api/projects/p1': {
        status: 404,
        body: { code: 'not_found', message: 'No project p1' },
      },
    });

    render(WorkspacePage, { props: { projectId: 'p1' } });

    expect(await screen.findByRole('alert')).toHaveTextContent('No project p1');
  });
});

describe('Workspace page: what counts (slice 04, D330)', () => {
  const via = { ...place('i1', 'Via del Sale'), type: 'track' as const, location: null };
  const viaOut = { ...via, included: false };
  const home = place('i0', 'Casa Marco, Torino', 'start_end');

  it('turns an item out of the plan with one PATCH of the item, then reads the trip and the runs again', async () => {
    const calls = stubPlanner(
      [
        [home, via],
        [home, viaOut],
      ],
      {
        'PATCH /api/projects/p1/items/i1': { status: 200, body: viaOut },
      },
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await itemNamed('Via del Sale');
    const runReads = (): number =>
      calls.filter((c) => c.url === '/api/projects/p1/plan-runs').length;
    const before = runReads();

    await fireEvent.click(screen.getByRole('button', { name: 'In plan: Via del Sale' }));

    await vi.waitFor(() =>
      expect(screen.getByRole('button', { name: 'In plan: Via del Sale' })).toHaveAttribute(
        'aria-pressed',
        'false',
      ),
    );
    expect(writes(calls).map((c) => [`${c.method} ${c.url}`, JSON.parse(String(c.body))])).toEqual([
      ['PATCH /api/projects/p1/items/i1', { included: false }],
    ]);
    await vi.waitFor(() => expect(runReads()).toBeGreaterThan(before));
    expect(map.props?.items.find((i) => i.id === 'i1')?.included).toBe(false);
  });

  it('excludes the ticked items with one PATCH of the list, then reads the trip again', async () => {
    const jafferau = { ...via, id: 'i2', name: 'Jafferau loop' };
    const after = [home, viaOut, { ...jafferau, included: false }];
    const calls = stubPlanner([[home, via, jafferau], after], {
      'PATCH /api/projects/p1/items': { status: 200, body: after },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await itemNamed('Via del Sale');

    await fireEvent.click(screen.getByRole('button', { name: 'Select' }));
    for (const box of screen.getAllByRole('checkbox')) await fireEvent.click(box);
    await fireEvent.click(screen.getByRole('button', { name: 'Exclude' }));

    expect(await screen.findByText('2 excluded')).toBeInTheDocument();
    expect(writes(calls).map((c) => [`${c.method} ${c.url}`, JSON.parse(String(c.body))])).toEqual([
      ['PATCH /api/projects/p1/items', { item_ids: ['i1', 'i2'], included: false }],
    ]);
    await vi.waitFor(() =>
      expect(screen.getAllByRole('button', { name: /^In plan: /, pressed: false })).toHaveLength(2),
    );
  });

  it("shows the planner's refusal of a list change in its words", async () => {
    stubPlanner([[home, via]], {
      'PATCH /api/projects/p1/items': {
        status: 422,
        body: { code: 'anchor_always_included', message: 'Start and End are always in the plan.' },
      },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await itemNamed('Via del Sale');

    await fireEvent.click(screen.getByRole('button', { name: 'Select' }));
    await fireEvent.click(screen.getByRole('checkbox'));
    await fireEvent.click(screen.getByRole('button', { name: 'Exclude' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Start and End are always in the plan.',
    );
  });
});

describe('Workspace page: the dialog that asks what to plan for', () => {
  const RUNS = 'POST /api/projects/p1/plan-runs';
  const ACCEPTED: Reply = { status: 202, body: { job_id: 'j1' } };
  const SOLVING: Reply = {
    status: 200,
    body: { state: 'solving', reason: null, message: null, plan_run_id: null, elapsed_s: 1.5 },
  };
  const saved = (objective: string) => ({ ...PROJECT, objective });

  /** The planner of a trip saved with `objective`, which accepts the plan and keeps solving it. The trip holds one
   * place as its Start and its End, so the dialog has nothing to tell the rider and starts the plan he asks for;
   * what the dialog says of a trip with no End is read by tests/e2e/plan-dialog.spec.ts. */
  function planner(objective: string, replies: Record<string, Reply | Reply[]> = {}): Call[] {
    return stubPlanner([[place('i1', 'Casa Marco', 'start_end')]], {
      'GET /api/projects/p1': { status: 200, body: saved(objective) },
      [RUNS]: ACCEPTED,
      'GET /api/plan-jobs/j1': SOLVING,
      ...replies,
    });
  }

  /** Presses "Plan the route" and answers the dialog it opens. */
  async function press(name: string): Promise<void> {
    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));
    await fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name }));
  }

  const written = (calls: Call[]) =>
    writes(calls).map((call) => [
      call.method,
      call.url,
      call.body ? JSON.parse(String(call.body)) : null,
    ]);

  // The goals of the dialog, not its answers about unpaved roads and not the trip list's own radio buttons behind it.
  const goals = () =>
    within(screen.getByRole('dialog'))
      .getAllByRole('radio', { name: /Shortest|Most corners/ })
      .map((radio) => [
        radio.getAttribute('aria-label') ?? radio.getAttribute('value'),
        (radio as HTMLInputElement).checked,
      ]);

  it('asks what to plan for and marks the goal the trip was saved with, Shortest distance', async () => {
    const calls = planner('distance');
    render(WorkspacePage, { props: { projectId: 'p1' } });

    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));

    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByRole('heading')).toHaveTextContent('Plan the route');
    expect(goals()).toEqual([
      ['Shortest distance', true],
      ['Shortest time', false],
      ['Most corners', false],
    ]);
    expect(within(dialog).getByRole('button', { name: 'Start planning' })).toBeEnabled();
    expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeEnabled();
    expect(screen.queryByRole('group', { name: 'Plan for' })).toBeNull();
    expect(written(calls)).toEqual([]);
  });

  it('asks what to plan for and marks the goal the trip was saved with, Shortest time', async () => {
    const calls = planner('time');
    render(WorkspacePage, { props: { projectId: 'p1' } });

    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));

    await screen.findByRole('dialog');
    expect(goals()).toEqual([
      ['Shortest distance', false],
      ['Shortest time', true],
      ['Most corners', false],
    ]);
    expect(written(calls)).toEqual([]);
  });

  it('posts the plan alone when the goal stays the saved one', async () => {
    const calls = planner('distance');
    render(WorkspacePage, { props: { projectId: 'p1' } });

    await press('Start planning');

    await vi.waitFor(() =>
      expect(written(calls)).toEqual([['POST', '/api/projects/p1/plan-runs', null]]),
    );
    await screen.findByRole('region', { name: 'Planning' });
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('saves the chosen goal and only then posts the plan', async () => {
    const calls = planner('distance', {
      'PATCH /api/projects/p1': { status: 200, body: { ...saved('time'), revision: 2 } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));

    await fireEvent.click(screen.getByRole('radio', { name: 'Shortest time' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Start planning' }));

    await vi.waitFor(() =>
      expect(written(calls)).toEqual([
        ['PATCH', '/api/projects/p1', { objective: 'time' }],
        ['POST', '/api/projects/p1/plan-runs', null],
      ]),
    );
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('keeps Most corners with the extra driving time the dialog asked for, then plans', async () => {
    const calls = planner('time', {
      'PATCH /api/projects/p1': {
        status: 200,
        body: { ...saved('corners'), corner_extra_pct: 25, revision: 2 },
      },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));

    await fireEvent.click(screen.getByRole('radio', { name: 'Most corners' }));
    await fireEvent.input(
      screen.getByLabelText('How much longer than the fastest route may the whole trip take?'),
      { target: { value: '25' } },
    );
    await fireEvent.click(screen.getByRole('radio', { name: 'Avoided' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Start planning' }));

    await vi.waitFor(() =>
      expect(written(calls)).toEqual([
        [
          'PATCH',
          '/api/projects/p1',
          { objective: 'corners', corner_extra_pct: 25, unpaved_roads: 'avoided' },
        ],
        ['POST', '/api/projects/p1/plan-runs', null],
      ]),
    );
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('keeps the dialog open with the planner words when the goal is not taken', async () => {
    const calls = planner('distance', {
      'PATCH /api/projects/p1': {
        status: 422,
        body: { code: 'validation_error', message: 'Unknown objective' },
      },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));

    await fireEvent.click(screen.getByRole('radio', { name: 'Shortest time' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Start planning' }));

    expect(await within(screen.getByRole('dialog')).findByRole('alert')).toHaveTextContent(
      'Unknown objective',
    );
    expect(written(calls)).toEqual([['PATCH', '/api/projects/p1', { objective: 'time' }]]);
    expect(goals()).toEqual([
      ['Shortest distance', false],
      ['Shortest time', true],
      ['Most corners', false],
    ]);
  });

  it('closes the dialog and shows a refused plan in the panel', async () => {
    planner('distance', {
      [RUNS]: { status: 409, body: { code: 'conflict', message: 'A plan is already being made.' } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });

    await press('Start planning');

    expect(await screen.findByRole('alert')).toHaveTextContent('A plan is already being made.');
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('writes nothing when the dialog is left by Cancel, by the Close button or by Escape', async () => {
    const calls = planner('distance');
    render(WorkspacePage, { props: { projectId: 'p1' } });
    const left: string[] = [];

    for (const way of ['Cancel', 'Close', 'Escape']) {
      await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));
      await fireEvent.click(screen.getByRole('radio', { name: 'Shortest time' }));
      if (way === 'Escape') await fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Escape' });
      else
        await fireEvent.click(
          within(screen.getByRole('dialog')).getByRole('button', { name: way }),
        );
      if (screen.queryByRole('dialog') === null) left.push(way);
      await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));
      const marked = goals().find(([, checked]) => checked)?.[0];
      await fireEvent.click(
        within(screen.getByRole('dialog')).getByRole('button', { name: 'Cancel' }),
      );
      if (marked === 'Shortest distance') left.push(`${way}: the saved goal is marked again`);
    }

    expect(left).toEqual([
      'Cancel',
      'Cancel: the saved goal is marked again',
      'Close',
      'Close: the saved goal is marked again',
      'Escape',
      'Escape: the saved goal is marked again',
    ]);
    expect(written(calls)).toEqual([]);
  });

  it('posts one plan when Start planning is pressed twice', async () => {
    const calls = planner('distance', {
      'PATCH /api/projects/p1': { status: 200, body: { ...saved('time'), revision: 2 } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));
    await fireEvent.click(screen.getByRole('radio', { name: 'Shortest time' }));

    const start = screen.getByRole('button', { name: 'Start planning' });
    await Promise.all([fireEvent.click(start), fireEvent.click(start)]);

    await vi.waitFor(() =>
      expect(written(calls)).toEqual([
        ['PATCH', '/api/projects/p1', { objective: 'time' }],
        ['POST', '/api/projects/p1/plan-runs', null],
      ]),
    );
  });

  it('tells which goal the plan that is being made was asked for while it is planned', async () => {
    planner('distance', {
      'PATCH /api/projects/p1': { status: 200, body: { ...saved('time'), revision: 2 } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));
    await fireEvent.click(screen.getByRole('radio', { name: 'Shortest time' }));

    await fireEvent.click(screen.getByRole('button', { name: 'Start planning' }));

    expect(await screen.findByText('Plan for: Shortest time')).toBeInTheDocument();
  });

  it('opens with the marked goal focused', async () => {
    planner('time');
    render(WorkspacePage, { props: { projectId: 'p1' } });

    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));

    await screen.findByRole('dialog');
    expect(screen.getByRole('radio', { name: 'Shortest time' })).toHaveFocus();
  });

  it('keeps the dialog until the planner has answered, so a refusal is never lost', async () => {
    const calls = planner('distance', {
      'PATCH /api/projects/p1': {
        status: 422,
        body: { code: 'validation_error', message: 'Unknown objective' },
      },
    });
    // The planner has the goal and has not answered yet: every write waits for `letThePlannerAnswer`.
    const answer = globalThis.fetch;
    let letThePlannerAnswer!: () => void;
    const answering = new Promise<void>((resolve) => (letThePlannerAnswer = resolve));
    vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
      if ((init.method ?? 'GET') !== 'GET') await answering;
      return answer(url, init);
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Plan the route' }));
    const dialog = await screen.findByRole('dialog');
    await fireEvent.click(within(dialog).getByRole('radio', { name: 'Shortest time' }));
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Start planning' }));

    await fireEvent.keyDown(dialog, { key: 'Escape' });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Close' }));

    expect(
      screen.getByRole('dialog'),
      'the dialog that will hold the refusal is not left while the plan is starting',
    ).toBeInTheDocument();

    letThePlannerAnswer();

    expect(await within(screen.getByRole('dialog')).findByRole('alert')).toHaveTextContent(
      'Unknown objective',
    );
    expect(written(calls)).toEqual([['PATCH', '/api/projects/p1', { objective: 'time' }]]);
    await fireEvent.click(
      within(screen.getByRole('dialog')).getByRole('button', { name: 'Cancel' }),
    );
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});

describe('Workspace page: the map as the main column', () => {
  const RUN_LIST: Reply = { status: 200, body: [{ id: 'r1', number: 1, status: 'ready' }] };
  const RUN: Reply = {
    status: 200,
    body: { id: 'r1', project_id: 'p1', number: 1, status: 'ready', stops: [], estimate: false },
  };

  it('offers the phase steps Build the trip, Planning and Your route in that order, with one main action', async () => {
    stubPlanner([[]]);
    render(WorkspacePage, { props: { projectId: 'p1' } });

    const steps = within(await screen.findByRole('list', { name: 'Steps' })).getAllByRole(
      'listitem',
    );
    await screen.findByRole('button', { name: 'Plan the route' });

    expect(steps.map((step) => step.textContent?.replace(/^\d\s*/, '').trim())).toEqual([
      'Build the trip',
      'Planning',
      'Your route',
    ]);
    expect(screen.getByRole('region', { name: 'Build the trip' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toHaveClass('primary');
  });

  it("draws the trip's items on the map, with no placeholder, while no run is ready", async () => {
    stubPlanner([[place('i1', 'Susa')]]);
    render(WorkspacePage, { props: { projectId: 'p1' } });

    await vi.waitFor(() => expect(map.props?.items.map((item) => item.name)).toEqual(['Susa']));
    expect(map.props?.planRunId).toBeUndefined();
    expect(
      screen.queryByText('The map shows the plan once one is computed.'),
    ).not.toBeInTheDocument();
  });

  it('draws the ready run the panel shows', async () => {
    stubPlanner([[]], {
      'GET /api/projects/p1/plan-runs': RUN_LIST,
      'GET /api/plan-runs/r1': RUN,
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await vi.waitFor(() => expect(map.props?.planRunId).toBe('r1'));
    expect(
      screen.queryByText('The map shows the plan once one is computed.'),
    ).not.toBeInTheDocument();
  });
});

describe('Workspace page: a stop selected on the itinerary or on the map (D286)', () => {
  const STOP = {
    type: 'poi',
    leg_km: 10,
    leg_s: 600,
    cumulative_km: null,
    cumulative_s: null,
    track_km: null,
    offroad_s: null,
    entry: null,
    exit: null,
  };
  const READY: Record<string, Reply> = {
    'GET /api/projects/p1/plan-runs': {
      status: 200,
      body: [{ id: 'r1', number: 1, status: 'ready' }],
    },
    'GET /api/plan-runs/r1': {
      status: 200,
      body: {
        id: 'r1',
        project_id: 'p1',
        number: 1,
        status: 'ready',
        estimate: false,
        totals: null,
        stops: [
          { ...STOP, name: 'Torino' },
          { ...STOP, name: 'Susa' },
          { ...STOP, name: 'Briancon' },
        ],
      },
    },
  };

  const steps = () =>
    within(screen.getByRole('list', { name: 'Itinerary' })).getAllByRole('button');
  const current = () => steps().map((step) => step.getAttribute('aria-current'));

  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn(); // jsdom has none
  });

  async function openReadyRoute(): Promise<void> {
    stubPlanner([[]], READY);
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await vi.waitFor(() => expect(map.props?.planRunId).toBe('r1'));
  }

  function phone(matches: boolean): ReturnType<typeof vi.fn> {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    vi.stubGlobal(
      'matchMedia',
      vi.fn(() => ({ matches })),
    );
    return scrolled;
  }

  it('hands the map the stop of the step pressed, and the step the stop picked on the map', async () => {
    await openReadyRoute();
    expect(map.props?.selectedStop).toBeUndefined();

    await fireEvent.click(steps()[2]);
    await vi.waitFor(() => expect(map.props?.selectedStop).toBe(3));
    expect(current()).toEqual([null, null, 'step']);

    map.props?.onselectstop?.(2);
    await vi.waitFor(() => expect(current()).toEqual([null, 'step', null]));
    expect(map.props?.selectedStop).toBe(2);

    map.props?.onselectstop?.(undefined); // Show whole route
    await vi.waitFor(() => expect(current()).toEqual([null, null, null]));
  });

  it('forgets the selection when the route goes out of the map', async () => {
    await openReadyRoute();
    await fireEvent.click(steps()[1]);
    await vi.waitFor(() => expect(map.props?.selectedStop).toBe(2));

    await fireEvent.click(screen.getByRole('button', { name: 'Build the trip' }));

    await vi.waitFor(() => expect(map.props?.planRunId).toBeUndefined());
    expect(map.props?.selectedStop).toBeUndefined();
  });

  it.each([
    [true, 1],
    [false, 0],
  ])(
    'on a phone (%s) a step press brings the map into view: %i scroll(s)',
    async (isPhone, count) => {
      const scrolled = phone(isPhone);
      await openReadyRoute();

      await fireEvent.click(steps()[1]);

      await vi.waitFor(() => expect(map.props?.selectedStop).toBe(2));
      expect(scrolled).toHaveBeenCalledTimes(count);
      if (isPhone) {
        expect(scrolled).toHaveBeenCalledWith({ block: 'nearest' });
        expect(scrolled.mock.contexts[0]).toHaveClass('stage');
      }
    },
  );
});

// US-28: the coverage of the trip is read after every change of it; what lies outside is tagged, and warned once when it
// became outside; a map the page cannot read invents nothing.
const REGIONS = ['Italy', 'Spain'];
const covered = (outside: string[], known = true): Reply => ({
  status: 200,
  body: {
    known,
    map_date: '2026-11-27T12:00:00Z',
    regions: known ? REGIONS : [],
    outside_item_ids: outside,
    groups: [],
  },
});
const coverageReads = (calls: Call[]): number =>
  calls.filter((c) => c.method === 'GET' && c.url === '/api/projects/p1/coverage').length;
const WARNING =
  "Chefchaouen is outside the planner's road map (Italy and Spain). It is kept, but it can't be planned unless its region is added on the Road map screen";

describe('Workspace page: coverage', () => {
  it('shows the box on opening, with no alert for what was outside before', async () => {
    stubPlanner([[place('i1', 'Chefchaouen')]], {
      'GET /api/projects/p1/coverage': {
        ...covered(['i1']),
        body: { ...(covered(['i1']).body as object), regions: ['Spain', 'Italy'] }, // by name
      },
      'GET /api/road-map': {
        status: 200,
        body: {
          served: { known: true, map_date: null, regions: [{ name: 'Italy' }, { name: 'Spain' }] },
          change: { state: 'none', start_at: null, added: [], removed: [] },
        },
      },
    });

    render(WorkspacePage, { props: { projectId: 'p1' } });

    // the road map's own order, not the coverage's
    expect(await screen.findByText('Roads loaded for: Italy and Spain')).toBeInTheDocument();
    expect(screen.getByText('Map data: 27 November 2026')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'Outside the road map' })).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('reads the coverage again after a change and warns once for the item that became outside, dismissibly', async () => {
    const calls = stubPlanner([[], [place('i1', 'Chefchaouen')]], {
      'GET /api/projects/p1/coverage': [covered([]), covered(['i1'])],
      'POST /api/projects/p1/pois': { status: 201, body: place('i1', 'Chefchaouen') },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByText('Roads loaded for: Italy and Spain');
    expect(coverageReads(calls)).toBe(1);

    await typeAPlace('Chefchaouen', '35.1688', '-5.2636');

    expect(await screen.findByRole('alert')).toHaveTextContent(WARNING);
    expect(screen.getByRole('img', { name: 'Outside the road map' })).toBeInTheDocument();
    expect(coverageReads(calls)).toBe(2);
    await fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'Outside the road map' })).toBeInTheDocument();
  });

  it('keeps a dismissed warning dismissed when a later reading fails and the next one still has the item outside', async () => {
    const chefchaouen = place('i1', 'Chefchaouen');
    const calls = stubPlanner([[], [chefchaouen], [chefchaouen], [chefchaouen]], {
      'GET /api/projects/p1/coverage': [
        covered([]),
        covered(['i1']),
        { status: 500, body: { code: 'x', message: 'no' } },
        covered(['i1']),
      ],
      'POST /api/projects/p1/pois': { status: 201, body: chefchaouen },
      'PUT /api/projects/p1/anchors': { status: 200, body: { ...PROJECT, revision: 2 } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByText('Roads loaded for: Italy and Spain');
    await typeAPlace('Chefchaouen', '35.1688', '-5.2636');
    await fireEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));

    await setFromTheRow('Chefchaouen', 'Start');
    await setFromTheRow('Chefchaouen', 'End'); // this reading fails
    await vi.waitFor(() => expect(coverageReads(calls)).toBe(3));
    await setFromTheRow('Chefchaouen', 'Start');
    await setFromTheRow('Chefchaouen', 'End'); // the next one has the item outside again
    await vi.waitFor(() => expect(coverageReads(calls)).toBe(4));

    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it.each([
    { case: 'a map without a record', reply: covered(['i1'], false) },
    {
      case: 'a coverage the page cannot read',
      reply: { status: 500, body: { code: 'x', message: 'no' } },
    },
  ])('$case: says "Map coverage unknown" at most, no list, no tag, no alert', async ({ reply }) => {
    stubPlanner([[place('i1', 'Chefchaouen')]], { 'GET /api/projects/p1/coverage': reply });

    render(WorkspacePage, { props: { projectId: 'p1' } });
    await itemNamed('Chefchaouen');

    expect(await screen.findByText('Map coverage unknown')).toBeInTheDocument();
    expect(screen.queryByText(/Roads loaded for/)).not.toBeInTheDocument();
    expect(screen.queryByRole('img', { name: 'Outside the road map' })).not.toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('warns once for each outside trail of a file import', async () => {
    const trail = (id: string, name: string) => ({ ...place(id, name), type: 'track' as const });
    const trails = [trail('t1', 'algarve'), trail('t2', 'lisboa')];
    stubPlanner([[], trails], {
      'GET /api/projects/p1/coverage': [covered([]), covered(['t1', 't2'])],
      'POST /api/projects/p1/tracks': { status: 201, body: { added: trails, refused: [] } },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByText('Roads loaded for: Italy and Spain');
    const files = ['algarve.gpx', 'lisboa.gpx'].map((n) => new File(['<gpx/>'], n));

    await uploadFiles(files);

    const alerts = await screen.findAllByRole('alert');
    expect(alerts.map((a) => a.textContent)).toEqual([
      expect.stringContaining('algarve is outside the planner'),
      expect.stringContaining('lisboa is outside the planner'),
    ]);
  });

  it.each([
    {
      case: 'two land groups: Build the trip warns',
      groups: [
        { regions: ['Italy', 'Spain'], item_ids: ['i1'] },
        { regions: ['Utah'], item_ids: ['i2'] },
      ],
      warned: true,
    },
    {
      case: 'one land group: nothing',
      groups: [{ regions: ['Italy'], item_ids: ['i1'] }],
      warned: false,
    },
  ])('$case', async ({ groups, warned }) => {
    stubPlanner([[place('i1', 'Torino'), place('i2', 'Moab')]], {
      'GET /api/projects/p1/coverage': {
        status: 200,
        body: { ...(covered([]).body as object), groups },
      },
    });

    render(WorkspacePage, { props: { projectId: 'p1' } });

    await screen.findByText('Roads loaded for: Italy and Spain');
    expect(screen.queryByText(/not linked by land/) !== null).toBe(warned);
  });
});

describe('Workspace page: search for a place (US-29)', () => {
  const settings = (place_search: boolean): Reply => ({
    status: 200,
    body: {
      tile_url: 'x',
      attribution: 'x',
      max_zoom: 17,
      base_style_url: 'x',
      base_attribution: 'x',
      place_search,
    },
  });
  const ways = async (): Promise<[string | null | undefined, boolean][]> => {
    await fireEvent.click(await screen.findByRole('button', { name: 'Add' }));
    return within(screen.getByRole('dialog'))
      .getAllByRole('listitem')
      .map((item) => within(item).getByRole('button'))
      .map((b) => [b.querySelector('.way')?.textContent, (b as HTMLButtonElement).disabled]);
  };

  it('offers the three ways to add, search on, when the map settings say place search is on', async () => {
    stubPlanner([[]], { 'GET /api/config/map': settings(true) });
    render(WorkspacePage, { props: { projectId: 'p1' } });

    await vi.waitFor(async () => {
      expect(await ways()).toEqual([
        ['Search for a place', false],
        ['Enter coordinates', false],
        ['Add a GPX file', false],
      ]);
    });
  });

  it('shows search greyed when the map settings say place search is off', async () => {
    stubPlanner([[]], { 'GET /api/config/map': settings(false) });
    render(WorkspacePage, { props: { projectId: 'p1' } });

    expect(await ways()).toEqual([
      ['Search for a place', true],
      ['Enter coordinates', false],
      ['Add a GPX file', false],
    ]);
  });

  it('adds a found place through the add-place call, and the dialog closes: no search is left on the page', async () => {
    const calls = stubPlanner([[], [place('i1', 'Gorges du Verdon')]], {
      'GET /api/config/map': settings(true),
      'GET /api/places/search?q=Gorges%20du%20Verdon': {
        status: 200,
        body: [
          {
            name: 'Gorges du Verdon',
            region: 'PACA',
            country: 'France',
            lat: 43.7686,
            lon: 6.3322,
          },
        ],
      },
      'POST /api/projects/p1/pois': { status: 201, body: place('i1', 'Gorges du Verdon') },
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByRole('button', { name: 'Plan the route' });
    await vi.waitFor(async () => {
      await chooseWay('Search for a place');
      expect(screen.getByLabelText('Place name')).toBeInTheDocument();
    });
    await fireEvent.input(screen.getByLabelText('Place name'), {
      target: { value: 'Gorges du Verdon' },
    });
    await fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    const row = await screen.findByText('PACA, France');

    await fireEvent.click(within(row.closest('li')!).getByRole('button', { name: 'Add' }));

    expect(await itemNamed('Gorges du Verdon')).toBeInTheDocument();
    expect(writes(calls).map((c) => JSON.parse(c.body as string))).toEqual([
      { name: 'Gorges du Verdon', lat: 43.7686, lon: 6.3322 },
    ]);
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(screen.queryByLabelText('Place name')).not.toBeInTheDocument();
  });
});

describe('Workspace page while the road map changes', () => {
  const SERVED = { known: true, map_date: '2026-11-27T12:00:00Z', regions: [], total_bytes: 0 };
  const LIMITS = {
    changes_available: true,
    rebuilds_set_up: true,
    helper_seen_at: null,
  };
  const roadMap = (change: unknown, back: string | null): Record<string, Reply> => ({
    'GET /api/road-map': {
      status: 200,
      body: {
        served: SERVED,
        change,
        limits: LIMITS,
        planning_paused: back !== null,
        planning_back_at: back,
        server_utc_offset_minutes: 0,
      },
    },
  });
  const TRIP = [place('i1', 'Torino', 'start_end')];

  it('tells a planned rebuild on the project and keeps Plan the route on', async () => {
    stubPlanner(
      [TRIP],
      roadMap({ state: 'planned', start_at: '2030-12-02T01:00:00Z', added: [], removed: [] }, null),
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });

    expect(await screen.findByText(/^Rebuild planned for /)).toBeVisible();
    expect(await screen.findByRole('button', { name: 'Plan the route' })).toBeEnabled();
  });

  it('disables Plan the route from the build to the switch, with the line', async () => {
    stubPlanner(
      [TRIP],
      roadMap(
        {
          state: 'running',
          step: 'building',
          steps_done: 2,
          start_at: null,
          added: [],
          removed: [],
        },
        '2026-11-27T21:48:00Z',
      ),
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });

    const line = await screen.findAllByText(
      /^The road map is being rebuilt; planning is back at about \d\d:\d\d\.$/,
    );
    expect(line.length).toBeGreaterThan(0);
    expect(await screen.findByRole('button', { name: 'Plan the route' })).toBeDisabled();
    expect(await itemNamed('Torino')).toBeVisible();
  });

  it('asks the planner again every 10 seconds while a change runs, and enables planning when it ends', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    try {
      const building = {
        state: 'running',
        step: 'building',
        steps_done: 2,
        start_at: null,
        added: [],
        removed: [],
      };
      const replies = roadMap(building, '2026-11-27T21:48:00Z');
      stubPlanner([TRIP], replies);
      render(WorkspacePage, { props: { projectId: 'p1' } });
      await vi.advanceTimersByTimeAsync(0);
      await vi.waitFor(() =>
        expect(screen.getByRole('button', { name: 'Plan the route' })).toBeDisabled(),
      );

      stubPlanner([TRIP], roadMap({ state: 'none', start_at: null, added: [], removed: [] }, null));
      await vi.advanceTimersByTimeAsync(10_000);
      await vi.waitFor(() =>
        expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled(),
      );
    } finally {
      vi.useRealTimers();
    }
  });

  it('keeps asking every 10 seconds after a failed read while a change runs, and enables planning when it ends', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    try {
      const building = {
        state: 'running',
        step: 'building',
        steps_done: 2,
        start_at: null,
        added: [],
        removed: [],
      };
      stubPlanner([TRIP], roadMap(building, '2026-11-27T21:48:00Z'));
      render(WorkspacePage, { props: { projectId: 'p1' } });
      await vi.advanceTimersByTimeAsync(0);
      await vi.waitFor(() =>
        expect(screen.getByRole('button', { name: 'Plan the route' })).toBeDisabled(),
      );

      stubPlanner([TRIP], { 'GET /api/road-map': { status: 503, body: {} } });
      await vi.advanceTimersByTimeAsync(10_000);
      stubPlanner([TRIP], roadMap({ state: 'none', start_at: null, added: [], removed: [] }, null));
      await vi.advanceTimersByTimeAsync(10_000);
      await vi.waitFor(() =>
        expect(screen.getByRole('button', { name: 'Plan the route' })).toBeEnabled(),
      );
    } finally {
      vi.useRealTimers();
    }
  });

  it('reads the coverage and the road map once more when the change ends, so the box names the new regions and date', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    try {
      const running = {
        state: 'running',
        step: 'switching',
        steps_done: 3,
        start_at: null,
        added: [],
        removed: [],
      };
      const body = (served: unknown, change: unknown) => ({
        status: 200,
        body: {
          served,
          change,
          limits: LIMITS,
          planning_paused: false,
          planning_back_at: null,
          server_utc_offset_minutes: 0,
        },
      });
      const old = { known: true, map_date: '2026-11-27T12:00:00Z', regions: [{ name: 'Italy' }] };
      stubPlanner([TRIP], {
        'GET /api/road-map': body(old, running),
        'GET /api/projects/p1/coverage': covered([]),
      });
      render(WorkspacePage, { props: { projectId: 'p1' } });
      await vi.advanceTimersByTimeAsync(0);
      await vi.waitFor(() => expect(screen.getByText('Roads loaded for: Italy')).toBeVisible());

      const now = {
        known: true,
        map_date: '2026-11-28T01:00:00Z',
        regions: [{ name: 'Italy' }, { name: 'Portugal' }],
      };
      const calls = stubPlanner([TRIP], {
        'GET /api/projects/p1/coverage': covered([]),
        'GET /api/road-map': body(now, {
          state: 'done',
          start_at: null,
          added: [],
          removed: [],
          result: { code: null, message: 'Road map rebuilt', finished_at: '2026-11-28T01:56:00Z' },
        }),
      });
      await vi.advanceTimersByTimeAsync(10_000);
      await vi.waitFor(() =>
        expect(screen.getByText('Roads loaded for: Italy and Portugal')).toBeVisible(),
      );
      expect(screen.getByText('Map data: 28 November 2026')).toBeVisible();
      const reads = () => calls.filter((c) => c.url === '/api/road-map').length;
      const before = reads();
      await vi.advanceTimersByTimeAsync(60_000);
      expect(reads()).toBe(before);
    } finally {
      vi.useRealTimers();
    }
  });
});

// Slice 04 US-08 (D336): the ids the latest failed run could not reach go from the plan panel to the trip list.
describe('Workspace page: what the last plan could not reach', () => {
  it('marks the item the failed run names by id Not reached, and its in/out circle sends one PATCH of that item', async () => {
    const home = place('i0', 'Casa Marco, Torino', 'start_end');
    const giglio = place('i1', 'Isola del Giglio');
    const considered = [
      {
        item_id: 'i0',
        name: home.name,
        type: 'poi',
        status: 'included',
        positions: [],
        reason: null,
      },
      {
        item_id: 'i1',
        name: giglio.name,
        type: 'poi',
        status: 'failed',
        positions: [],
        reason: 'unreachable',
      },
    ];
    const calls = stubPlanner(
      [
        [home, giglio],
        [home, { ...giglio, included: false }],
      ],
      {
        'GET /api/projects/p1/plan-runs': {
          status: 200,
          body: [{ id: 'r6', number: 6, status: 'failed' }],
        },
        'GET /api/plan-runs/r6': {
          status: 200,
          body: {
            id: 'r6',
            project_id: 'p1',
            number: 6,
            status: 'failed',
            failure_reason: 'unreachable',
            stops: [],
            totals: null,
            report: { reason: 'unreachable', considered, unconfirmed_legs: null },
            estimate: true,
          },
        },
        'PATCH /api/projects/p1/items/i1': { status: 200, body: { ...giglio, included: false } },
      },
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });
    const list = await screen.findByRole('list', { name: 'Your trip' });

    expect(await within(list).findAllByRole('img', { name: 'Not reached' })).toHaveLength(1);
    expect(within(list).queryByRole('button', { name: 'Exclude it' })).toBeNull();
    await fireEvent.click(within(list).getByRole('button', { name: 'In plan: Isola del Giglio' }));

    await vi.waitFor(() =>
      expect(within(list).queryByRole('img', { name: 'Not reached' })).toBeNull(),
    );
    expect(writes(calls).map((c) => [`${c.method} ${c.url}`, JSON.parse(String(c.body))])).toEqual([
      ['PATCH /api/projects/p1/items/i1', { included: false }],
    ]);
  });
});

// A town the planner adds at a stint cut, and the same town once the owner joins that stint back (slice closest
// town): the page holds the trip's places, so the list it shows has to follow the route the planner answers. The
// owner reads the list here, through the page, with the real list, rows and dialog over the planner's HTTP API.
describe('Workspace page: the places of a trip the planner added a town to', () => {
  const STOPS = [
    { name: 'Casa Marco, Torino', type: 'poi', leg_km: null, entry: null, exit: null },
    { name: 'Briancon', type: 'poi', leg_km: 180, entry: null, exit: null },
    { name: 'Lago del Moncenisio', type: 'poi', leg_km: 60, entry: null, exit: null },
    { name: 'Via del Sale', type: 'poi', leg_km: 90, entry: null, exit: null },
  ];
  const POTES = { name: 'Potes', lat: 43.15, lon: -4.62, distance_km: 12 };
  const WITH_POTES = [
    STOPS[0],
    STOPS[1],
    STOPS[2],
    { ...STOPS[3], name: 'Potes', leg_km: 20, added_by_planner: true },
    STOPS[3],
  ];
  const CUT = {
    version: 1,
    items: [
      { starts_at: 0, name: null },
      { starts_at: 3, name: null },
    ],
  };
  const CUT_WITH_POTES = {
    version: 2,
    items: [
      { starts_at: 0, name: null },
      { starts_at: 4, name: null },
    ],
  };
  const JOINED = { version: 3, items: [] };
  const potes = { ...place('t1', 'Potes'), added_by_planner: true } as Item;

  function route(stops: unknown[], stints: unknown): Reply {
    return {
      status: 200,
      body: {
        id: 'r1',
        project_id: 'p1',
        number: 1,
        status: 'ready',
        failure_reason: null,
        stops,
        totals: null,
        report: null,
        estimate: false,
        stints,
      },
    };
  }

  const RUNS: Reply = { status: 200, body: [{ id: 'r1', number: 1, status: 'ready' }] };
  const PLANNED_AGAIN: Reply = {
    status: 200,
    body: [
      { id: 'r1', number: 1, status: 'ready' },
      { id: 'r2', number: 2, status: 'ready' },
    ],
  };

  /** The owner leaves the route and opens his trip again, which is where his places are listed. */
  async function backToTheTrip(): Promise<HTMLElement> {
    await fireEvent.click(screen.getByRole('button', { name: 'Build the trip' }));
    return screen.findByRole('list', { name: 'Your trip' });
  }

  it('lists the town the planner added as soon as the owner picks it, marked as the planner added it', async () => {
    const calls = stubPlanner(
      [
        [place('i1', 'Briancon'), place('i2', 'Lago del Moncenisio')],
        [place('i1', 'Briancon'), place('i2', 'Lago del Moncenisio'), potes],
      ],
      {
        'GET /api/projects/p1/plan-runs': RUNS,
        'GET /api/plan-runs/r1': route(STOPS, CUT),
        'GET /api/plan-runs/r1/cuts/3/towns': { status: 200, body: [POTES] },
        'POST /api/plan-runs/r1/cuts/3/town': {
          status: 200,
          body: {
            stints: CUT_WITH_POTES,
            run: route(WITH_POTES, CUT_WITH_POTES).body,
          },
        },
      },
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Edit stints' }));
    const dialog = screen.getByRole('dialog', { name: 'Split into stints' });
    await fireEvent.click(
      within(dialog).getByRole('button', { name: 'Add a nearby town to stint 1' }),
    );
    await within(dialog).findByRole('list', { name: 'Towns near the end of stint 1' });

    await fireEvent.click(within(dialog).getByRole('button', { name: 'Add Potes to stint 1' }));
    await vi.waitFor(() => expect(within(dialog).getByText('Potes')).toBeInTheDocument());
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));

    const list = await backToTheTrip();
    await vi.waitFor(() =>
      expect(
        within(list).getByText('Potes'),
        'the night the planner added is one of the places of the trip, in the list the owner reads',
      ).toBeInTheDocument(),
    );
    expect(within(list).getByText(/added by the planner/)).toBeInTheDocument();
    expect(writes(calls).map((c) => `${c.method} ${c.url}`)).toEqual([
      'POST /api/plan-runs/r1/cuts/3/town',
    ]);
  });

  it('takes the town out of the list when the owner joins that stint back and saves the stints', async () => {
    const calls = stubPlanner(
      [
        // Briancon is the Start and the End of this trip: without an End the dialog starts no plan.
        [place('i1', 'Briancon', 'start_end'), place('i2', 'Lago del Moncenisio'), potes],
        [place('i1', 'Briancon', 'start_end'), place('i2', 'Lago del Moncenisio')],
      ],
      {
        'GET /api/projects/p1/plan-runs': RUNS,
        'GET /api/plan-runs/r1': route(WITH_POTES, CUT_WITH_POTES),
        'PUT /api/plan-runs/r1/stints': { status: 200, body: JOINED },
      },
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Edit stints' }));
    const dialog = screen.getByRole('dialog', { name: 'Split into stints' });

    await fireEvent.click(within(dialog).getByRole('button', { name: 'Join back stint 2' }));
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Save stints' }));
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());

    const list = await backToTheTrip();
    await vi.waitFor(() =>
      expect(
        within(list).queryByText('Potes'),
        'the night went with the cut, so it is no place of the trip any more in the list the owner reads',
      ).toBeNull(),
    );
    expect(within(list).getByText('Briancon')).toBeInTheDocument();
    expect(writes(calls).map((c) => `${c.method} ${c.url}`)).toEqual([
      'PUT /api/plan-runs/r1/stints',
    ]);
  });

  async function removePotes(): Promise<HTMLElement> {
    render(WorkspacePage, { props: { projectId: 'p1' } });
    const waiting = await screen.findByRole('button', { name: /Build the trip|Plan the route/ });
    if (waiting.textContent?.includes('Build the trip')) await fireEvent.click(waiting);
    const list = await screen.findByRole('list', { name: 'Your trip' });
    await fireEvent.click(await within(list).findByRole('button', { name: 'Remove Potes' }));
    await fireEvent.click(within(list).getByRole('button', { name: 'Remove Potes: yes' }));
    return list;
  }
  const BRIANCON = place('i1', 'Briancon', 'start_end');

  it('removes a town of the route from the list of Build the trip, where no route is on show', async () => {
    const calls = stubPlanner([[BRIANCON, potes], [BRIANCON]], {
      'GET /api/projects/p1/plan-runs': RUNS,
      'GET /api/plan-runs/r1': [route(WITH_POTES, CUT_WITH_POTES), route(STOPS, CUT)],
      'DELETE /api/plan-runs/r1/towns/t1': {
        status: 200,
        body: { stints: CUT, run: route(STOPS, CUT).body },
      },
    });

    const list = await removePotes();

    await vi.waitFor(() => expect(within(list).queryByText('Potes')).toBeNull());
    expect(screen.queryByText(/cannot remove this town/)).toBeNull();
    expect(writes(calls).map((c) => `${c.method} ${c.url}`)).toEqual([
      'DELETE /api/plan-runs/r1/towns/t1',
    ]);
  });

  it('removes a town the route holds no more as any other place of the trip', async () => {
    const calls = stubPlanner([[BRIANCON, potes], [BRIANCON]], {
      'GET /api/projects/p1/plan-runs': RUNS,
      'GET /api/plan-runs/r1': route(STOPS, CUT),
      'DELETE /api/plan-runs/r1/towns/t1': {
        status: 404,
        body: { code: 'not_found', message: 'not found' },
      },
      'DELETE /api/projects/p1/items/t1': { status: 204, body: undefined },
    });

    const list = await removePotes();

    await vi.waitFor(() => expect(within(list).queryByText('Potes')).toBeNull());
    expect(writes(calls).map((c) => `${c.method} ${c.url}`)).toEqual([
      'DELETE /api/plan-runs/r1/towns/t1',
      'DELETE /api/projects/p1/items/t1',
    ]);
  });

  it('removes a town of a trip that has no route, as a copied trip has none', async () => {
    const calls = stubPlanner([[BRIANCON, potes], [BRIANCON]], {
      'DELETE /api/projects/p1/items/t1': { status: 204, body: undefined },
    });

    const list = await removePotes();

    await vi.waitFor(() => expect(within(list).queryByText('Potes')).toBeNull());
    expect(writes(calls).map((c) => `${c.method} ${c.url}`)).toEqual([
      'DELETE /api/projects/p1/items/t1',
    ]);
  });

  it('keeps the town and says why when the planner cannot take it out of the route now', async () => {
    const calls = stubPlanner([[BRIANCON, potes]], {
      'GET /api/projects/p1/plan-runs': RUNS,
      'GET /api/plan-runs/r1': route(WITH_POTES, CUT_WITH_POTES),
      'DELETE /api/plan-runs/r1/towns/t1': {
        status: 503,
        body: {
          code: 'road_unavailable',
          message: 'The road to the town cannot be worked out now.',
        },
      },
    });

    const list = await removePotes();

    expect(
      await screen.findByText(/The road to the town cannot be worked out now\./),
    ).toBeInTheDocument();
    expect(within(list).getByText('Potes')).toBeInTheDocument();
    expect(writes(calls)).toHaveLength(1);
  });

  // Planning again flushes the towns the planner added (D6, promise P4): the list the owner reads on the page loses
  // them with the new route, and the places he entered himself stay.
  it('takes the town the planner added out of the list when the owner plans the route again', async () => {
    const calls = stubPlanner(
      [
        // Briancon is the Start and the End of this trip: without an End the dialog starts no plan.
        [place('i1', 'Briancon', 'start_end'), place('i2', 'Lago del Moncenisio'), potes],
        [place('i1', 'Briancon', 'start_end'), place('i2', 'Lago del Moncenisio')],
      ],
      {
        'GET /api/projects/p1/plan-runs': [RUNS, PLANNED_AGAIN],
        'GET /api/plan-runs/r1': route(WITH_POTES, CUT_WITH_POTES),
        'GET /api/plan-runs/r2': route(STOPS, JOINED),
        'POST /api/projects/p1/plan-runs': { status: 202, body: { job_id: 'j1' } },
        'GET /api/plan-jobs/j1': {
          status: 200,
          body: {
            state: 'done',
            reason: null,
            message: null,
            plan_run_id: 'r2',
            elapsed_s: 2,
          },
        },
      },
    );
    render(WorkspacePage, { props: { projectId: 'p1' } });
    await screen.findByRole('button', { name: 'Build the trip' }); // the route is read
    const listed = await backToTheTrip();
    await vi.waitFor(() => expect(within(listed).getByText('Potes')).toBeInTheDocument());

    // The press asks what to plan for (card t-1224): the plan starts from the dialog.
    await fireEvent.click(screen.getByRole('button', { name: 'Plan the route' }));
    await fireEvent.click(
      within(await screen.findByRole('dialog')).getByRole('button', { name: 'Start planning' }),
    );
    await vi.waitFor(
      () => expect(calls.some((call) => call.url === '/api/plan-runs/r2')).toBe(true),
      { timeout: 3000 }, // the plan ended and the new route is the one the page reads
    );

    const list = await backToTheTrip();
    await vi.waitFor(
      () =>
        expect(
          within(list).queryByText('Potes'),
          'the plan flushed the night the planner added, so the list the owner reads holds it no more',
        ).toBeNull(),
      { timeout: 3000 },
    );
    expect(within(list).getByText('Briancon')).toBeInTheDocument();
    expect(within(list).getByText('Lago del Moncenisio')).toBeInTheDocument();
  });
});

// The switch the page reads with the settings it already reads (slice closest town): the page holds the one value of
// the owner's town lookup and hands it down to the cut, so the dialog it opens says nothing about towns while the
// owner has the lookup switched off.
describe('Workspace page: the town lookup the owner switched off', () => {
  const STOPS = [
    { name: 'Casa Marco, Torino', type: 'poi', leg_km: null, entry: null, exit: null },
    { name: 'Briancon', type: 'poi', leg_km: 180, entry: null, exit: null },
    { name: 'Lago del Moncenisio', type: 'poi', leg_km: 60, entry: null, exit: null },
  ];
  const CUT = {
    version: 1,
    items: [
      { starts_at: 0, name: null },
      { starts_at: 2, name: null },
    ],
  };
  const READY_ROUTE: Reply = {
    status: 200,
    body: {
      id: 'r1',
      project_id: 'p1',
      number: 1,
      status: 'ready',
      failure_reason: null,
      stops: STOPS,
      totals: null,
      report: null,
      estimate: false,
      stints: CUT,
    },
  };

  it('opens a cut that says nothing about towns while the owner has the lookup off', async () => {
    const calls = stubPlanner([[place('i1', 'Briancon'), place('i2', 'Lago del Moncenisio')]], {
      'GET /api/config/town-lookup': { status: 200, body: { town_lookup: 'off' } },
      'GET /api/projects/p1/plan-runs': {
        status: 200,
        body: [{ id: 'r1', number: 1, status: 'ready' }],
      },
      'GET /api/plan-runs/r1': READY_ROUTE,
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });

    await fireEvent.click(await screen.findByRole('button', { name: 'Edit stints' }));

    const dialog = screen.getByRole('dialog', { name: 'Split into stints' });
    expect(
      within(dialog).queryAllByRole('button', { name: /nearby town/ }),
      'the page read the owner\u2019s switch and handed it to the cut',
    ).toHaveLength(0);
    expect(
      calls.filter((call) => call.url.includes('/towns')),
      'nothing about the stop he cut after leaves the house while the lookup is off',
    ).toEqual([]);
    expect(
      calls.filter((call) => call.url === '/api/config/town-lookup'),
      'the page reads the switch from the planner, never a value of its own',
    ).not.toHaveLength(0);
  });
});

// The serving map's list of unknown surfaces reaches the route card through the page (the examination, X12): the page
// is the one reader of the map settings, so only it can tell the card whether another plan could record the figures.
describe('Workspace page: a map that does not say which surfaces are unknown', () => {
  const TOTALS = {
    road_km: 240.0,
    road_s: 18_000,
    offroad_km: 0,
    offroad_s: 0,
    total_km: 240.0,
    total_s: 18_000,
  };
  const ROUTE: Reply = {
    status: 200,
    body: {
      id: 'r1',
      project_id: 'p1',
      number: 1,
      status: 'ready',
      failure_reason: null,
      stops: [
        { name: 'Casa Marco, Torino', type: 'poi', leg_km: null, entry: null, exit: null },
        { name: 'Briancon', type: 'poi', leg_km: 180, entry: null, exit: null },
      ],
      totals: TOTALS,
      report: null,
      estimate: false,
    },
  };

  it.each<[string, boolean, string]>([
    [
      'no list',
      false,
      'On the roads: unpaved km not known. Update the road map first: this map does not say which surfaces are unknown.',
    ],
    [
      'the list',
      true,
      'On the roads: this plan did not record unpaved km. Plan again to see them.',
    ],
  ])('tells the card that the map has %s', async (_case, canAvoid, sentence) => {
    stubPlanner([[place('i1', 'Briancon')]], {
      'GET /api/config/map': {
        status: 200,
        body: { place_search: false, unpaved_roads_can_be_avoided: canAvoid },
      },
      'GET /api/projects/p1/plan-runs': {
        status: 200,
        body: [{ id: 'r1', number: 1, status: 'ready' }],
      },
      'GET /api/plan-runs/r1': ROUTE,
    });
    render(WorkspacePage, { props: { projectId: 'p1' } });

    expect(
      await screen.findByText(sentence),
      'the page read the map settings and the card says what helps',
    ).toBeInTheDocument();
  });
});
