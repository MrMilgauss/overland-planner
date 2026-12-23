// The "Split into stints" dialog (D428, sketch v5 D423, D444): the stops as the itinerary's own flat rows with their figures, a
// "+ Start new stint here" between two rows but none right after the Start (D427), "New stint starts here · ✕ join back"
// on a cut, a name per stint ("Stint n" until typed) and its live "stint total". Cancel and Escape call nothing; Save
// stints sends one PUT with the version the dialog opened with; a refusal stays in the dialog (role="alert"), and on
// stints_changed the run is read again and the dialog shows the stints stored; on stints_not_latest the page is asked
// to read its runs again (PlanPanel.test.ts shows the newest route then). The fetch stub is the planner's API.
// Each stint that ends at a cut asks "Add a nearby town?" at its own end, under its last stop and above the line of
// the stint that follows, never the stint that ends at the End Marco chose and never the Start: a yes reads the towns
// of that cut from the planner and lists at most three of them with their distance; a no leaves the small link
// "Add a nearby town" at the end of that stint; a closed list, an empty answer and a planner that cannot look towns up
// now all leave the stops and the cuts exactly as Marco made them. A stint that already ends in a town the planner
// added asks nothing, and that town's row carries the two buttons that pick another town or take this one out.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); the stint arithmetic is property-tested in
// stintLayout.test.ts; one example per behaviour here.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import StintsDialog from './StintsDialog.svelte';
import type { PlanStop, RunStints } from './api';

const H = 3600;
const CUT = '+ Start new stint here';

function stop(name: string, leg_s: number | null, cumulative_s: number | null): PlanStop {
  return {
    name,
    type: 'poi',
    leg_km: leg_s === null ? null : 10,
    entry: null,
    exit: null,
    leg_s,
    cumulative_s,
  } as PlanStop;
}

// The owner's example (D423): 3h00, 1h00, 8h00, 2h00 after the Start.
const STOPS = [
  stop('Casa Marco, Torino', null, 0),
  stop('Briancon', 3 * H, 3 * H),
  stop('Lago del Moncenisio', 1 * H, 4 * H),
  stop('Via del Sale', 8 * H, 12 * H),
  stop('Casa Marco, Torino', 2 * H, 14 * H),
];
/** The same example with "Via del Sale" as Marco drives it: 1h30 of road to it and 6h30 on the trail (D423). */
const WITH_THE_TRAIL: PlanStop[] = STOPS.map((row, index) =>
  index === 3
    ? ({ ...row, type: 'track', leg_s: 1.5 * H, offroad_s: 6.5 * H, track_km: 40 } as PlanStop)
    : row,
);
const NONE: RunStints = { version: 0, items: [] };

type Reply = { status: number; body: unknown };

function stubPlanner(replies: Record<string, Reply>): ReturnType<typeof vi.fn> {
  const fetch = vi.fn(async (url: string, init: RequestInit = {}) => {
    const reply = replies[`${init.method ?? 'GET'} ${url}`] ?? {
      status: 404,
      body: { code: 'not_found', message: 'unexpected' },
    };
    return new Response(JSON.stringify(reply.body), { status: reply.status });
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

function show(props: Record<string, unknown> = {}) {
  const all = {
    runId: 'r1',
    projectId: 'p1',
    stops: STOPS,
    stints: NONE,
    onstints: vi.fn(),
    onnewer: vi.fn(async () => {}),
    ...props,
  };
  render(StintsDialog, { props: all });
  return all;
}

const dialog = (): HTMLElement => screen.getByRole('dialog', { name: 'Split into stints' });
const cuts = (): HTMLElement[] => within(dialog()).queryAllByRole('button', { name: CUT });
const cards = (): HTMLElement[] => [...dialog().querySelectorAll<HTMLElement>('.stop-row')];

async function open(label = 'Split into stints'): Promise<HTMLElement> {
  const opener = screen.getByRole('button', { name: label });
  opener.focus();
  await fireEvent.click(opener);
  return opener;
}

/** Presses "+ Start new stint here" right before the card at `row`. */
async function cutBefore(row: number): Promise<void> {
  const card = cards()[row];
  const before = cuts().filter(
    (cut) => cut.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
  await fireEvent.click(before[before.length - 1]);
}

/** The question at the end of a stint, and the towns the planner then offers for it. */
const TOWN_QUESTION = 'Add a nearby town?';
const TOWNS_OF_STINT_ONE = 'Towns near the end of stint 1';
/** "Yes", and the small link a no leaves behind: both ask the planner for the towns of that stint's cut. */
const asked = (stint: number): HTMLElement =>
  within(dialog()).getByRole('button', { name: `Add a nearby town to stint ${stint}` });
const askedOrNone = (stint: number): HTMLElement | null =>
  within(dialog()).queryByRole('button', { name: `Add a nearby town to stint ${stint}` });
const toolOrNone = (name: string): HTMLElement | null =>
  within(dialog()).queryByRole('button', { name });
/** The planner answers a town picked or deleted with the run and the stints it now holds. */
const townReply = (stops: PlanStop[], stints: RunStints) => ({
  status: 200,
  body: { stints, run: { id: 'r1', stops, stints } },
});

afterEach(() => vi.unstubAllGlobals());

describe('StintsDialog', () => {
  it('offers no new stint right after the Start, one between every two later rows, and adds and joins a cut', async () => {
    stubPlanner({});
    show();
    await open();

    expect(cards()).toHaveLength(5);
    expect(cuts()).toHaveLength(3);
    expect(cards()[1].compareDocumentPosition(cuts()[0])).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    await cutBefore(3);
    expect(cuts()).toHaveLength(2);
    expect(within(dialog()).getByText(/New stint starts here ·/)).toHaveTextContent(
      'New stint starts here · ✕ join back',
    );

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Join back stint 2' }));
    expect(within(dialog()).queryByText(/New stint starts here/)).toBeNull();
    expect(cuts()).toHaveLength(3);
  });

  it('keeps the ✕ and the words "join back" in one control, so the line cannot split them', async () => {
    stubPlanner({});
    show();
    await open();

    await cutBefore(3);

    expect(
      within(dialog()).getByRole('button', { name: 'Join back stint 2' }),
      'the owner presses the words as well as the mark, and they travel together',
    ).toHaveTextContent('✕ join back');
  });

  it('bands the stints alternately once the route is cut, the cut line opening the new band (D448)', async () => {
    stubPlanner({});
    show();
    await open();
    const bands = (): HTMLElement[] => [...dialog().querySelectorAll<HTMLElement>('[data-band]')];
    expect(bands(), 'the whole route is not banded').toEqual([]);

    await cutBefore(2);
    await cutBefore(4);

    expect(bands().map((band) => band.dataset.band)).toEqual(['a', 'b', 'a']);
    expect(bands().map((band) => band.querySelectorAll('.stop-row').length)).toEqual([2, 2, 1]);
    expect(within(bands()[1]).getByText(/New stint starts here ·/)).toBeInTheDocument();
    expect(
      within(bands()[1]).getByRole('textbox', { name: 'Name of stint 2' }),
    ).toBeInTheDocument();
  });

  it("draws each stop as the itinerary's flat row: the disc, the name on one line with its title, no detail line", async () => {
    stubPlanner({});
    show();
    await open();

    expect(cards().map((card) => card.querySelector('.disc')?.textContent)).toEqual([
      'S',
      '2',
      '3',
      '4',
      'E',
    ]);
    expect(cards()[3].querySelector('.name')).toHaveAttribute('title', 'Via del Sale');
    expect(cards()[3]).not.toHaveTextContent(/Place|Road|km/);
  });

  it('shows the figure block on each card and updates the stint totals live, in a polite region', async () => {
    stubPlanner({});
    show();
    await open();

    expect(cards()[0].querySelector('.figures')).toBeNull();
    expect(cards()[3].querySelector('.figures strong')).toHaveTextContent('total 12h00');
    expect(within(dialog()).getByText('stint total 14h00')).toHaveAttribute('aria-live', 'polite');
    await cutBefore(3);
    expect(within(dialog()).getByText('stint total 4h00')).toBeInTheDocument();
    expect(within(dialog()).getByText('stint total 10h00')).toHaveAttribute('aria-live', 'polite');
    expect(cards()[3].querySelector('.total')).toHaveTextContent('total 8h00');
    expect(dialog().querySelector('table')).toBeNull();
  });

  it('names the drive and the trail apart on a trail, as the itinerary does', async () => {
    stubPlanner({});
    show({ stops: WITH_THE_TRAIL });
    await open();

    expect(cards()[3].querySelector('.parts')).toHaveTextContent('drive 1h30 · trail 6h30');
    expect(cards()[3].querySelector('.total')).toHaveTextContent('total 12h00');
    expect(cards()[1].querySelector('.parts')).toHaveTextContent('drive 3h00');
  });

  it('shows no totals for a run stored before the per-stop times, and still splits it', async () => {
    stubPlanner({});
    show({ stops: STOPS.map((row) => ({ ...row, leg_s: null, cumulative_s: null })) });
    await open();

    await cutBefore(2);
    expect(within(dialog()).queryByText(/stint total/)).toBeNull();
    expect(dialog().querySelector('.figures')).toBeNull();
    expect(within(dialog()).getByLabelText('Name of stint 2')).toBeInTheDocument();
  });

  it('names each stint "Stint n" until Marco types one', async () => {
    stubPlanner({});
    show();
    await open();
    await cutBefore(2);

    const first = within(dialog()).getByLabelText('Name of stint 1') as HTMLInputElement;
    const second = within(dialog()).getByLabelText('Name of stint 2') as HTMLInputElement;
    expect(first).toHaveAttribute('placeholder', 'Stint 1');
    expect(second).toHaveAttribute('placeholder', 'Stint 2');
    await fireEvent.input(first, { target: { value: 'Alps run' } });
    expect(first.value).toBe('Alps run');
    expect(second.value).toBe('');
  });

  it.each([
    [
      'Cancel',
      (box: HTMLElement) => fireEvent.click(within(box).getByRole('button', { name: 'Cancel' })),
    ],
    ['Escape', (box: HTMLElement) => fireEvent.keyDown(box, { key: 'Escape' })],
  ])('%s calls nothing, discards the edits and gives the focus back', async (_, leave) => {
    const fetch = stubPlanner({});
    const props = show({
      stints: {
        version: 2,
        items: [
          { starts_at: 0, name: null },
          { starts_at: 3, name: null },
        ],
      },
    });
    const opener = await open('Edit stints');
    expect(dialog()).toContainElement(document.activeElement as HTMLElement);
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Join back stint 2' }));

    await leave(dialog());
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
    expect(props.onstints).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(opener);
    await open('Edit stints');
    expect(within(dialog()).getByText(/New stint starts here/)).toBeInTheDocument();
  });

  it('saves with one PUT carrying the version it opened with, closes and hands the answer to the page', async () => {
    const saved: RunStints = {
      version: 3,
      items: [
        { starts_at: 0, name: 'Alps run' },
        { starts_at: 3, name: null },
      ],
    };
    const fetch = stubPlanner({ 'PUT /api/plan-runs/r1/stints': { status: 200, body: saved } });
    const props = show({ stints: { version: 2, items: [] } });
    await open();
    await cutBefore(3);
    await fireEvent.input(within(dialog()).getByLabelText('Name of stint 1'), {
      target: { value: '  Alps run ' },
    });

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Save stints' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(fetch).toHaveBeenCalledTimes(1);
    const [, init] = fetch.mock.calls[0] as [string, RequestInit];
    expect(init.method).toBe('PUT');
    expect(JSON.parse(String(init.body))).toEqual({
      expected_version: 2,
      items: [
        { starts_at: 0, name: 'Alps run' },
        { starts_at: 3, name: null },
      ],
    });
    expect(props.onstints).toHaveBeenCalledWith(saved);
  });

  it("shows a refusal's sentence in the dialog with role alert", async () => {
    stubPlanner({
      'PUT /api/plan-runs/r1/stints': {
        status: 422,
        body: { code: 'validation_error', message: 'A stint name can be at most 60 characters' },
      },
    });
    const props = show();
    await open();
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Save stints' }));

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent(
      'A stint name can be at most 60 characters',
    );
    expect(props.onstints).not.toHaveBeenCalled();
  });

  it('on stints_changed reads the run again and shows the stints stored', async () => {
    const code = 'stints_changed';
    const stored: RunStints = {
      version: 5,
      items: [
        { starts_at: 0, name: null },
        { starts_at: 2, name: 'Coast run' },
      ],
    };
    const fetch = stubPlanner({
      'PUT /api/plan-runs/r1/stints': {
        status: 409,
        body: { code, message: 'The stints were changed elsewhere. Open them again.' },
      },
      'GET /api/plan-runs/r1': { status: 200, body: { id: 'r1', stops: STOPS, stints: stored } },
    });
    const props = show();
    await open();
    await cutBefore(3);
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Save stints' }));

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent(
      'The stints were changed elsewhere. Open them again.',
    );
    await waitFor(() =>
      expect(within(dialog()).getByLabelText('Name of stint 2')).toHaveValue('Coast run'),
    );
    expect(within(dialog()).getAllByText(/New stint starts here/)).toHaveLength(1);
    expect(
      cards()[1].compareDocumentPosition(within(dialog()).getByText(/New stint starts here/)),
    ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    expect(props.onstints).toHaveBeenCalledWith(stored);
    expect(
      fetch.mock.calls.map(([url, init]) => `${(init as RequestInit)?.method ?? 'GET'} ${url}`),
    ).toEqual(['PUT /api/plan-runs/r1/stints', 'GET /api/plan-runs/r1']);
  });

  it('asks each stint that ends at a cut at its own end, under its last stop and above the next stint', async () => {
    stubPlanner({});
    show();
    await open();
    expect(
      screen.queryByText(TOWN_QUESTION),
      'the whole route is one stint, so there is no cut',
    ).toBeNull();

    await cutBefore(2);
    await cutBefore(4);

    const questions = within(dialog()).getAllByText(TOWN_QUESTION);
    const lines = within(dialog()).getAllByText(/New stint starts here/);
    expect(
      questions,
      'one question for each of the two cuts, and none for the last stint',
    ).toHaveLength(lines.length);
    for (const [at, question] of questions.entries()) {
      const last = cards()[[1, 3][at]];
      expect(
        last.compareDocumentPosition(question),
        'the question comes after the last stop of the stint it belongs to',
      ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
      expect(
        question.compareDocumentPosition(lines[at]),
        'and before the line that starts the stint after it, not on that line',
      ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    }
    expect(asked(1)).toBeInTheDocument();
    expect(asked(2)).toBeInTheDocument();
    expect(
      askedOrNone(3),
      'the stint that ends at the End Marco chose gets no question',
    ).toBeNull();
  });

  it('lists at most three towns with their distance when Marco answers yes, and changes nothing', async () => {
    const fetch = stubPlanner({
      'GET /api/plan-runs/r1/cuts/3/towns': {
        status: 200,
        body: [
          { name: 'Potes', lat: 43.15, lon: -4.62, distance_km: 12 },
          { name: 'Espinama', lat: 43.11, lon: -4.76, distance_km: 18.4 },
          { name: 'Fuente De', lat: 43.14, lon: -4.81, distance_km: 25 },
        ],
      },
    });
    const props = show();
    await open();
    await cutBefore(3);

    await fireEvent.click(asked(1));

    const towns = await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });
    expect(
      within(towns)
        .getAllByRole('listitem')
        .map((row) => row.textContent?.trim()),
    ).toEqual(['Potes - 12 km', 'Espinama - 18 km', 'Fuente De - 25 km']);
    expect(fetch.mock.calls.map(([url]) => url)).toEqual(['/api/plan-runs/r1/cuts/3/towns']);
    expect(cards()).toHaveLength(5);
    expect(within(dialog()).getAllByText(/New stint starts here/)).toHaveLength(1);
    expect(props.onstints).not.toHaveBeenCalled();
  });

  it('leaves the small link at the end of the stint when Marco answers no, and keeps the stints as they are', async () => {
    const fetch = stubPlanner({});
    const props = show();
    await open();
    await cutBefore(3);

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'No town for stint 1' }));

    expect(fetch).not.toHaveBeenCalled();
    expect(within(dialog()).queryByText(TOWN_QUESTION), 'the question is gone').toBeNull();
    expect(asked(1), 'and the way back to it stays at the end of that stint').toHaveTextContent(
      'Add a nearby town',
    );
    expect(
      cards()[2].compareDocumentPosition(asked(1)),
      'the link sits under the last stop of the stint it belongs to',
    ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    expect(within(dialog()).queryByRole('list', { name: TOWNS_OF_STINT_ONE })).toBeNull();
    expect(within(dialog()).getAllByText(/New stint starts here/)).toHaveLength(1);
    expect(cards()).toHaveLength(5);
    expect(props.onstints).not.toHaveBeenCalled();
  });

  it('asks the planner for the towns of that stint when Marco presses the link after a no', async () => {
    stubPlanner({
      'GET /api/plan-runs/r1/cuts/3/towns': {
        status: 200,
        body: [{ name: 'Potes', lat: 43.15, lon: -4.62, distance_km: 12 }],
      },
    });
    show();
    await open();
    await cutBefore(3);
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'No town for stint 1' }));

    await fireEvent.click(asked(1));

    const towns = await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });
    expect(
      within(towns)
        .getAllByRole('listitem')
        .map((row) => row.textContent?.trim()),
    ).toEqual(['Potes - 12 km']);
  });

  it('closes the list of towns again and leaves the stints exactly as they were cut', async () => {
    stubPlanner({
      'GET /api/plan-runs/r1/cuts/3/towns': {
        status: 200,
        body: [{ name: 'Potes', lat: 43.15, lon: -4.62, distance_km: 12 }],
      },
    });
    show();
    await open();
    await cutBefore(3);
    await fireEvent.click(asked(1));
    await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });

    await fireEvent.click(
      within(dialog()).getByRole('button', { name: 'Close the towns of stint 1' }),
    );

    expect(within(dialog()).queryByRole('list', { name: TOWNS_OF_STINT_ONE })).toBeNull();
    expect(within(dialog()).getAllByText(/New stint starts here/)).toHaveLength(1);
    expect(cards()).toHaveLength(5);
  });

  it.each([
    [
      'no town lies near the stop',
      { status: 200, body: [] },
      'No town of your road map is near the end of this stint.',
    ],
    [
      'the towns cannot be looked up now',
      {
        status: 503,
        body: { code: 'towns_unavailable', message: 'The planner cannot look towns up now.' },
      },
      'The planner cannot look towns up now.',
    ],
  ])('says in plain words that %s, and adds no stop', async (_, reply, sentence) => {
    stubPlanner({ 'GET /api/plan-runs/r1/cuts/3/towns': reply as Reply });
    const props = show();
    await open();
    await cutBefore(3);

    await fireEvent.click(asked(1));

    expect(await within(dialog()).findByText(sentence)).toBeInTheDocument();
    expect(within(dialog()).queryByRole('list', { name: TOWNS_OF_STINT_ONE })).toBeNull();
    expect(cards()).toHaveLength(5);
    expect(within(dialog()).getAllByText(/New stint starts here/)).toHaveLength(1);
    expect(props.onstints).not.toHaveBeenCalled();
  });

  // Picking a town: the dialog sends the pick with the stints it holds and the version it opened with, and takes the
  // route the planner answers, so the town is the last row of its stint and the stint figures hold the road to it at
  // once. A refusal stays in the dialog and leaves the stops and the cuts exactly as Marco made them.
  const PICK = 'POST /api/plan-runs/r1/cuts/3/town';
  const OFFER = 'GET /api/plan-runs/r1/cuts/3/towns';
  const POTES = { name: 'Potes', lat: 43.15, lon: -4.62, distance_km: 12 };
  /** The owner's example with Potes as the last stop of the first stint: 20 km of road to it, 2h00 on from it. */
  const WITH_POTES: PlanStop[] = [
    STOPS[0],
    STOPS[1],
    STOPS[2],
    { ...stop('Potes', 20 * 60, 4 * H + 20 * 60), added_by_planner: true } as PlanStop,
    { ...STOPS[3], leg_s: 2 * H, cumulative_s: 6 * H + 20 * 60 },
    { ...STOPS[4], cumulative_s: 8 * H + 20 * 60 },
  ];
  const PICKED: RunStints = {
    version: 1,
    items: [
      { starts_at: 0, name: null },
      { starts_at: 4, name: null },
    ],
  };

  it('sends the pick with the stints it holds and shows the stint ending in the town at once', async () => {
    const fetch = stubPlanner({
      [OFFER]: { status: 200, body: [POTES] },
      [PICK]: { status: 200, body: { stints: PICKED, run: { stops: WITH_POTES, stints: PICKED } } },
    });
    const props = show();
    await open();
    await cutBefore(3);
    await fireEvent.click(asked(1));
    await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add Potes to stint 1' }));

    await waitFor(() => expect(cards()).toHaveLength(6));
    const names = cards().map((row) => row.querySelector('.name')?.textContent);
    expect(names, 'the town ends the stint it was picked for').toEqual([
      'Casa Marco, Torino',
      'Briancon',
      'Lago del Moncenisio',
      'Potes',
      'Via del Sale',
      'Casa Marco, Torino',
    ]);
    const [body] = fetch.mock.calls.filter(([url]) => url === '/api/plan-runs/r1/cuts/3/town');
    expect(JSON.parse(String((body[1] as RequestInit).body))).toEqual({
      expected_version: 0,
      items: [
        { starts_at: 0, name: null },
        { starts_at: 3, name: null },
      ],
      town: { name: 'Potes', lat: 43.15, lon: -4.62 },
    });
    expect(props.onstints).toHaveBeenCalledWith(PICKED);
  });

  // The examination of 2026-12-23 read the offer list as an empty tick beside words that do nothing: X10 failed because
  // the name sat outside the button. Each line is one button now, the words inside it.
  it('makes the words of each town offered the button itself, so pressing the name adds that town', async () => {
    const fetch = stubPlanner({
      [OFFER]: { status: 200, body: [POTES] },
      [PICK]: { status: 200, body: { stints: PICKED, run: { stops: WITH_POTES, stints: PICKED } } },
    });
    show();
    await open();
    await cutBefore(3);
    await fireEvent.click(asked(1));
    const towns = await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });

    await fireEvent.click(within(towns).getByText('Potes - 12 km'));

    expect(
      within(towns).getByRole('button', { name: 'Add Potes to stint 1' }),
      'the name and the distance are the text of the button that adds the town',
    ).toHaveTextContent('Potes - 12 km');
    expect(
      within(towns)
        .getAllByRole('listitem')
        .map((line) => within(line).getAllByRole('button').length),
      'and the line holds that one button, nothing beside it',
    ).toEqual([1]);
    await waitFor(() => expect(cards()).toHaveLength(6));
    expect(
      fetch.mock.calls.map(([url]) => url),
      'pressing the words sent the pick',
    ).toContain('/api/plan-runs/r1/cuts/3/town');
  });

  it('holds the road into the town in the figures of the stint it ends, and the next stint starts there', async () => {
    stubPlanner({
      [OFFER]: { status: 200, body: [POTES] },
      [PICK]: { status: 200, body: { stints: PICKED, run: { stops: WITH_POTES, stints: PICKED } } },
    });
    show();
    await open();
    await cutBefore(3);
    await fireEvent.click(asked(1));
    await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add Potes to stint 1' }));

    await waitFor(() => expect(cards()).toHaveLength(6));
    // The dialog writes a `.total` for every stop as well as for every stint heading (the figure block each card
    // keeps); the stint figures are the ones that read "stint total".
    const totals = [...dialog().querySelectorAll<HTMLElement>('.total')]
      .map((one) => one.textContent?.trim() ?? '')
      .filter((text) => text.startsWith('stint total'));
    expect(
      totals,
      "the night in the town is in the first stint's total, the road on in the second's",
    ).toEqual(['stint total 4h20', 'stint total 4h00']);
  });

  it('offers no new stint above the row of a town the planner added', async () => {
    stubPlanner({});
    show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');

    const town = cards()[3];
    const justAbove = cuts().filter((cut) => cut.closest('li') === town.closest('li'));
    expect(
      justAbove,
      'no stint may start between the lake and the town the planner added for that night',
    ).toEqual([]);
    expect(
      cuts().length,
      'a new stint can still start above every stop Marco entered himself',
    ).toBe(2);
  });

  // A stint that already ends in a town the planner added asks nothing more: the owner reads the town, and the two
  // buttons of its row are what he changes it with (owner's feedback 2026-12-23).
  const ESPINAMA = { name: 'Espinama', lat: 43.11, lon: -4.76, distance_km: 18.4 };
  /** The same stint ending in Espinama instead of Potes, the planner's answer to a pick at the same cut. */
  const WITH_ESPINAMA: PlanStop[] = WITH_POTES.map((row, at) =>
    at === 3 ? ({ ...row, name: 'Espinama' } as PlanStop) : row,
  );
  /** The stints of that run once the town is gone: the cut stays, one row lower, where Marco made it. */
  const WITHOUT_THE_TOWN: RunStints = {
    version: 1,
    items: [
      { starts_at: 0, name: null },
      { starts_at: 3, name: null },
    ],
  };
  const THE_PLACE = {
    status: 200,
    body: [
      { id: 't1', name: 'Potes', type: 'poi', added_by_planner: true },
      { id: 'p9', name: 'Briancon', type: 'poi' },
    ],
  };
  const PLACES = 'GET /api/projects/p1/items';
  const BIN = 'DELETE /api/plan-runs/r1/towns/t1';
  const SWAP = 'GET /api/plan-runs/r1/cuts/4/towns';
  const PICK_AGAIN = 'POST /api/plan-runs/r1/cuts/4/town';

  it('asks nothing for a stint that already ends in a town the planner added', async () => {
    stubPlanner({});
    show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');

    expect(within(dialog()).queryByText(TOWN_QUESTION), 'no question for stint 1').toBeNull();
    expect(askedOrNone(1), 'and no link to ask again for it either').toBeNull();
    expect(
      within(dialog()).getByRole('button', { name: 'Remove Potes from stint 1' }),
      'the town itself carries the way out',
    ).toBeInTheDocument();
  });

  it('asks nothing more for the stint once Marco picked a town for it in the same box', async () => {
    stubPlanner({
      [OFFER]: { status: 200, body: [POTES] },
      [PICK]: { status: 200, body: { stints: PICKED, run: { stops: WITH_POTES, stints: PICKED } } },
    });
    show();
    await open();
    await cutBefore(3);
    await fireEvent.click(asked(1));
    await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add Potes to stint 1' }));

    await waitFor(() => expect(cards()).toHaveLength(6));
    expect(within(dialog()).queryByText(TOWN_QUESTION)).toBeNull();
    expect(askedOrNone(1)).toBeNull();
  });

  it('takes the town out again, keeps the cut Marco made and asks that stint once more', async () => {
    const fetch = stubPlanner({
      [PLACES]: THE_PLACE,
      [BIN]: townReply(STOPS, WITHOUT_THE_TOWN),
    });
    const props = show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');

    await fireEvent.click(
      within(dialog()).getByRole('button', { name: 'Remove Potes from stint 1' }),
    );

    await waitFor(() => expect(cards()).toHaveLength(5));
    expect(
      cards().map((row) => row.querySelector('.name')?.textContent),
      'the night the planner added leaves the itinerary, his own stops staying',
    ).toEqual([
      'Casa Marco, Torino',
      'Briancon',
      'Lago del Moncenisio',
      'Via del Sale',
      'Casa Marco, Torino',
    ]);
    expect(
      within(dialog()).getAllByText(/New stint starts here/),
      'the cut stays the cut he made, so the stint ends at his own stop',
    ).toHaveLength(1);
    expect(within(dialog()).getByText(TOWN_QUESTION)).toBeInTheDocument();
    expect(
      fetch.mock.calls.map(([url, init]) => `${(init as RequestInit)?.method ?? 'GET'} ${url}`),
      'the place of the town is read from the trip, and the planner deletes that place with its town',
    ).toEqual([PLACES, BIN]);
    expect(props.onstints).toHaveBeenCalledWith(WITHOUT_THE_TOWN);
  });

  it.each([
    [
      'the place of the town is gone from his trip',
      { status: 200, body: [{ id: 'p9', name: 'Briancon', type: 'poi' }] },
      'Potes is no longer a place of your trip, so the planner cannot take it out. Close this box and open it again.',
    ],
    [
      'his trip holds two places of that name',
      {
        status: 200,
        body: [
          { id: 't1', name: 'Potes', type: 'poi', added_by_planner: true },
          { id: 't2', name: 'Potes', type: 'poi', added_by_planner: true },
        ],
      },
      'Your trip holds 2 places named Potes, so the planner cannot tell which night to take out. Remove the one you mean in the list of your trip.',
    ],
  ])('says in plain words that %s, and takes no night out', async (_, places, sentence) => {
    const fetch = stubPlanner({ [PLACES]: places as Reply });
    const props = show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');

    await fireEvent.click(
      within(dialog()).getByRole('button', { name: 'Remove Potes from stint 1' }),
    );

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent(sentence);
    expect(cards(), 'the town is still the last stop of his first stint').toHaveLength(6);
    expect(
      fetch.mock.calls.map(([url, init]) => `${(init as RequestInit)?.method ?? 'GET'} ${url}`),
      'nothing is deleted while the planner cannot tell which place the row is',
    ).toEqual([PLACES]);
    expect(props.onstints).not.toHaveBeenCalled();
  });

  it('offers the other towns of that cut when Marco picks another one, and puts the new town in place of the old', async () => {
    const fetch = stubPlanner({
      [SWAP]: { status: 200, body: [{ ...POTES, distance_km: 0 }, ESPINAMA] },
      [PICK_AGAIN]: townReply(WITH_ESPINAMA, PICKED),
    });
    show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');

    await fireEvent.click(
      within(dialog()).getByRole('button', { name: 'Pick another town for stint 1' }),
    );

    const towns = await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });
    expect(
      within(towns)
        .getAllByRole('listitem')
        .map((row) => row.textContent?.trim()),
      'the town the stint already ends in is not offered again',
    ).toEqual(['Espinama - 18 km']);

    await fireEvent.click(
      within(dialog()).getByRole('button', { name: 'Add Espinama to stint 1' }),
    );

    await waitFor(() =>
      expect(cards().map((row) => row.querySelector('.name')?.textContent)).toEqual([
        'Casa Marco, Torino',
        'Briancon',
        'Lago del Moncenisio',
        'Espinama',
        'Via del Sale',
        'Casa Marco, Torino',
      ]),
    );
    const [sent] = fetch.mock.calls.filter(([url]) => url === '/api/plan-runs/r1/cuts/4/town');
    expect(JSON.parse(String((sent[1] as RequestInit).body))).toEqual({
      expected_version: 1,
      items: [
        { starts_at: 0, name: null },
        { starts_at: 4, name: null },
      ],
      town: { name: 'Espinama', lat: 43.11, lon: -4.76 },
    });
  });

  it('leaves the town where it is when Marco closes the towns again', async () => {
    stubPlanner({ [SWAP]: { status: 200, body: [{ ...POTES, distance_km: 0 }, ESPINAMA] } });
    const props = show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');
    await fireEvent.click(
      within(dialog()).getByRole('button', { name: 'Pick another town for stint 1' }),
    );
    await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });

    await fireEvent.click(
      within(dialog()).getByRole('button', { name: 'Close the towns of stint 1' }),
    );

    expect(within(dialog()).queryByRole('list', { name: TOWNS_OF_STINT_ONE })).toBeNull();
    expect(cards().map((row) => row.querySelector('.name')?.textContent)).toContain('Potes');
    expect(cards()).toHaveLength(6);
    expect(props.onstints).not.toHaveBeenCalled();
  });

  it('says in plain words when no other town of the road map is near the end of that stint', async () => {
    stubPlanner({ [SWAP]: { status: 200, body: [{ ...POTES, distance_km: 0 }] } });
    show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');

    await fireEvent.click(
      within(dialog()).getByRole('button', { name: 'Pick another town for stint 1' }),
    );

    expect(
      await within(dialog()).findByText(
        'No other town of your road map is near the end of this stint.',
      ),
    ).toBeInTheDocument();
    expect(cards()).toHaveLength(6);
  });

  it('says in plain words that the road to the town cannot be worked out, and adds no stop', async () => {
    const sentence = 'The road to the town cannot be worked out now.';
    const fetch = stubPlanner({
      [OFFER]: { status: 200, body: [POTES] },
      [PICK]: { status: 503, body: { code: 'road_unavailable', message: sentence } },
    });
    const props = show();
    await open();
    await cutBefore(3);
    await fireEvent.click(asked(1));
    await within(dialog()).findByRole('list', { name: TOWNS_OF_STINT_ONE });

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add Potes to stint 1' }));

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent(sentence);
    expect(cards()).toHaveLength(5);
    expect(within(dialog()).getAllByText(/New stint starts here/)).toHaveLength(1);
    expect(props.onstints).not.toHaveBeenCalled();
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it('on stints_not_latest asks the page for its newest route and does not read the old run again', async () => {
    const sentence = 'A newer route exists. Stints can be changed on the latest route only.';
    const fetch = stubPlanner({
      'PUT /api/plan-runs/r1/stints': {
        status: 409,
        body: { code: 'stints_not_latest', message: sentence },
      },
    });
    const props = show();
    await open();
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Save stints' }));

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent(sentence);
    expect(props.onnewer).toHaveBeenCalledTimes(1);
    expect(props.onstints).not.toHaveBeenCalled();
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  // Joining a stint back: the night the planner added for that cut goes with the cut. The line says which town
  // leaves before Marco presses it, and the row leaves the list at once, so what he saves is what he reads.
  it('names on the cut line the town that goes back with the cut', async () => {
    stubPlanner({});
    show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');

    expect(
      within(dialog()).getByText(/New stint starts here \u00b7/),
      'the owner reads which night he loses before he joins the two stints back together',
    ).toHaveTextContent('Potes');
  });

  it('drops the row of the town with the cut it belonged to, and saves the split without that cut', async () => {
    const fetch = stubPlanner({
      'PUT /api/plan-runs/r1/stints': { status: 200, body: { version: 2, items: [] } },
    });
    const props = show({ stops: WITH_POTES, stints: PICKED });
    await open('Edit stints');

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Join back stint 2' }));

    expect(
      cards().map((row) => row.querySelector('.name')?.textContent),
      'the night of a cut that is joined back leaves the itinerary at once, with the cut',
    ).toEqual([
      'Casa Marco, Torino',
      'Briancon',
      'Lago del Moncenisio',
      'Via del Sale',
      'Casa Marco, Torino',
    ]);

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Save stints' }));

    const [sent] = fetch.mock.calls.filter(([url]) => url === '/api/plan-runs/r1/stints');
    expect(JSON.parse(String((sent[1] as RequestInit).body))).toEqual({
      expected_version: 1,
      items: [{ starts_at: 0, name: null }],
    });
    await waitFor(() => expect(props.onstints).toHaveBeenCalledWith({ version: 2, items: [] }));
  });
});

// The cut while the owner has the town lookup switched off (slice closest town, the owner's answer of 2026-12-21):
// the dialog says nothing about towns at all, no question and no message, because he switched the lookup off himself
// and a question he cannot answer has no place at a cut.
describe('StintsDialog with the town lookup switched off', () => {
  it('asks nothing about towns at a cut and asks the planner nothing about that stop', async () => {
    const fetch = stubPlanner({});
    show({ townLookup: false });
    await open();

    await cutBefore(3);

    expect(within(dialog()).queryByText(TOWN_QUESTION)).toBeNull();
    expect(
      within(dialog()).queryByRole('button', { name: /nearby town/ }),
      'no question at the cut while the lookup is off',
    ).toBeNull();
    expect(dialog().textContent ?? '').not.toMatch(/town/i);
    expect(
      fetch.mock.calls.map(([url]) => url),
      'nothing about the stop he cut after leaves the house while the lookup is off',
    ).toEqual([]);
  });

  it('still lets Marco take a town he had added out, and offers him no other one', async () => {
    stubPlanner({});
    show({
      townLookup: false,
      stops: [
        stop('Casa Marco, Torino', null, 0),
        stop('Briancon', 3 * H, 3 * H),
        stop('Lago del Moncenisio', 1 * H, 4 * H),
        { ...stop('Potes', 20 * 60, 4 * H + 20 * 60), added_by_planner: true } as PlanStop,
        stop('Via del Sale', 2 * H, 6 * H + 20 * 60),
        stop('Casa Marco, Torino', 2 * H, 8 * H + 20 * 60),
      ],
      stints: {
        version: 1,
        items: [
          { starts_at: 0, name: null },
          { starts_at: 4, name: null },
        ],
      },
    });
    await open('Edit stints');

    expect(within(dialog()).queryByText(TOWN_QUESTION)).toBeNull();
    expect(askedOrNone(1), 'no link while the lookup is off').toBeNull();
    expect(
      toolOrNone('Pick another town for stint 1'),
      'and no other town to pick, because the planner may not look any up',
    ).toBeNull();
    expect(
      within(dialog()).getByRole('button', { name: 'Remove Potes from stint 1' }),
      'the night he already has is still his to give up',
    ).toBeInTheDocument();
  });
});
