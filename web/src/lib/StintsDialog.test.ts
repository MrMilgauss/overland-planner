// The "Split into stints" dialog (D428, sketch v5 D423, D444): the stops as the itinerary's own flat rows with their figures, a
// "+ Start new stint here" between two rows but none right after the Start (D427), "New stint starts here · ✕ join back"
// on a cut, a name per stint ("Stint n" until typed) and its live "stint total". Cancel and Escape call nothing; Save
// stints sends one PUT with the version the dialog opened with; a refusal stays in the dialog (role="alert"), and on
// stints_changed the run is read again and the dialog shows the stints stored; on stints_not_latest the page is asked
// to read its runs again (PlanPanel.test.ts shows the newest route then). The fetch stub is the planner's API.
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
});
