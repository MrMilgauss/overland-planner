// Your route (D286, D441, D444, sketch v7): the title row "Your route" with '⚠ N' (Check) and the stints button on the
// right, as Your trip's; the summary line "{km} · {time}" with the status, a muted line of the parts; the itinerary
// below; the full-width main action at the bottom (Export GPX, or Plan the route when out of date with Export GPX as a
// secondary under it). The older route under Couldn't plan says 'Previous route' and keeps its export (D208).
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); one example per card variant.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import RouteCard from './RouteCard.svelte';
import { planState } from './planState';
import { planWhen } from './planWhen';
import { PlannerError, type PlanRunDetail } from './api';

// Export GPX is a button (D524, D537): it calls downloadGpx with the run's address, the api module being the port.
const api = vi.hoisted(() => ({
  downloadGpx: vi.fn<(href: string, fallbackName?: string) => Promise<void>>(),
  listExportFiles: vi.fn(),
}));
vi.mock('./api', async (actual) => ({ ...(await actual<typeof import('./api')>()), ...api }));

afterEach(cleanup);
beforeEach(() => {
  api.downloadGpx.mockReset().mockResolvedValue(undefined);
  api.listExportFiles.mockReset().mockResolvedValue({ files: [] });
});

/** Presses Export GPX and checks it downloads the file at `href` (D544 4: was the link's href). */
async function expectDownloadOf(button: HTMLElement, href: string): Promise<void> {
  api.downloadGpx.mockClear();
  await fireEvent.click(button);
  expect(api.downloadGpx).toHaveBeenCalledOnce();
  expect(api.downloadGpx.mock.calls[0][0]).toBe(href);
}

const outOfDate = planState({
  loading: false,
  planning: false,
  failed: false,
  stale: true,
  readyRunNumber: 7,
  unreadable: false,
  stoppedWithoutRun: false,
});

const ready = planState({
  loading: false,
  planning: false,
  failed: false,
  stale: false,
  readyRunNumber: 7,
  unreadable: false,
  stoppedWithoutRun: false,
});

function run(estimate: boolean, fields: Record<string, unknown> = {}): PlanRunDetail {
  return {
    id: 'r7',
    project_id: 'p',
    number: 7,
    status: 'ready',
    failure_reason: null,
    stops: [],
    totals: null,
    report: null,
    estimate,
    ...fields,
  } as unknown as PlanRunDetail;
}

describe('RouteCard', () => {
  it('is headed "Your route", shows the status and the export of its run, and offers no Edit trip (D444)', async () => {
    render(RouteCard, {
      props: { run: run(false), look: ready, exportUrl: '/api/plan-runs/r7/export.gpx' },
    });

    expect(screen.getByRole('heading', { name: 'Your route' })).toBeInTheDocument();
    expect(screen.getByText('Route ready')).toBeInTheDocument();
    expect(screen.queryByText('Real roads')).not.toBeInTheDocument();
    await expectDownloadOf(
      screen.getByRole('button', { name: 'Export GPX' }),
      '/api/plan-runs/r7/export.gpx',
    );
    expect(screen.queryByRole('button', { name: 'Edit trip' })).not.toBeInTheDocument();
  });

  it('puts no Estimate nor Not fully optimised badge on the card: they are boxes of the Check dialog (D441)', () => {
    render(RouteCard, {
      props: {
        run: run(true, { not_fully_optimised: 'time_limit' }),
        look: ready,
        exportUrl: '/x',
      },
    });

    expect(screen.queryByRole('note')).not.toBeInTheDocument();
    expect(screen.queryByText('Estimate')).not.toBeInTheDocument();
    expect(screen.queryByText('Not fully optimised')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Check before you go, 2' })).toHaveTextContent(
      /^⚠\s*2$/,
    );
  });

  it('puts ⚠ N and the stints button right of the heading, and the main action under the itinerary (D444)', async () => {
    const reoptimise = vi.fn();
    render(RouteCard, {
      props: {
        run: run(false, { not_fully_optimised: 'stopped' }),
        look: outOfDate,
        exportUrl: '/x',
        onplan: () => {},
        onreoptimise: reoptimise,
        stintsControl: createRawSnippet(() => ({
          render: () => '<button type="button">Split into stints</button>',
        })),
        children: createRawSnippet(() => ({ render: () => '<ol aria-label="Itinerary"></ol>' })),
      },
    });

    const heading = screen.getByRole('heading', { name: 'Your route' });
    const titleRow = heading.parentElement as HTMLElement;
    expect(
      [...titleRow.querySelectorAll('a, button')].map(
        (control) => control.getAttribute('aria-label') ?? control.textContent?.trim(),
      ),
    ).toEqual(['Check before you go, 1', 'Split into stints']);
    const itinerary = screen.getByRole('list', { name: 'Itinerary' });
    const main = screen.getByRole('button', { name: 'Plan the route' });
    expect(itinerary.compareDocumentPosition(main)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    expect(
      [...(main.parentElement as HTMLElement).querySelectorAll('a, button')].map((c) =>
        c.textContent?.trim(),
      ),
    ).toEqual(['Plan the route', 'Export GPX']);
    await fireEvent.click(screen.getByRole('button', { name: 'Check before you go, 1' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Search again' }));
    expect(reoptimise).toHaveBeenCalledOnce();
  });

  it('offers no export without an address, as while a job runs', () => {
    render(RouteCard, {
      props: { run: run(false), look: ready, exportUrl: undefined },
    });

    expect(screen.queryByRole('button', { name: 'Export GPX' })).not.toBeInTheDocument();
  });

  it("is headed Previous route, with its export, under Couldn't plan", async () => {
    render(RouteCard, {
      props: { run: run(false), look: ready, previous: true, exportUrl: '/old' },
    });

    expect(screen.getByText('Previous route')).toBeInTheDocument();
    expect(screen.queryByText('Route ready')).not.toBeInTheDocument();
    await expectDownloadOf(screen.getByRole('button', { name: 'Export GPX' }), '/old');
  });

  it('makes Plan the route the main action of an out-of-date route, Export GPX staying a secondary one', async () => {
    const plan = vi.fn();
    render(RouteCard, {
      props: {
        run: run(true),
        look: outOfDate,
        exportUrl: '/api/plan-runs/r7/export.gpx',
        onplan: plan,
      },
    });

    const main = screen.getByRole('button', { name: 'Plan the route' });
    expect(main).toHaveClass('primary');
    const link = screen.getByRole('button', { name: 'Export GPX' });
    expect(link).not.toHaveClass('primary');
    await expectDownloadOf(link, '/api/plan-runs/r7/export.gpx');
    await fireEvent.click(main);
    expect(plan).toHaveBeenCalledOnce();
  });

  it('makes Plan the route the main action of a Previous route once the trip changed, keeping its badge and export (D337)', async () => {
    const plan = vi.fn();
    render(RouteCard, {
      props: {
        run: run(false),
        look: outOfDate,
        previous: true,
        exportUrl: '/old',
        onplan: plan,
      },
    });

    expect(screen.getByText('Previous route')).toBeInTheDocument();
    const main = screen.getByRole('button', { name: 'Plan the route' });
    expect(main).toHaveClass('primary');
    const link = screen.getByRole('button', { name: 'Export GPX' });
    expect(link).not.toHaveClass('primary');
    await expectDownloadOf(link, '/old');
    await fireEvent.click(main);
    expect(plan).toHaveBeenCalledOnce();
  });

  it.each([
    { case: 'a route that is up to date', look: ready, onplan: () => {} },
    { case: 'an out-of-date route with no way to plan', look: outOfDate, onplan: undefined },
  ])(
    'keeps Export GPX the main action, and offers no Plan the route, on $case',
    ({ look, onplan }) => {
      render(RouteCard, {
        props: { run: run(false), look, exportUrl: '/x', onplan },
      });

      expect(screen.queryByRole('button', { name: 'Plan the route' })).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Export GPX' })).toHaveClass('primary');
    },
  );

  const TOTALS = {
    road_km: 412.25,
    road_s: 34_800,
    offroad_km: 98.75,
    offroad_s: 29_400,
    total_km: 511.0,
    total_s: 64_200,
  };

  it('sums the route up in one bold line, "{km} · {time}" before the status, and its parts in one muted line', () => {
    render(RouteCard, {
      props: { run: run(false, { totals: TOTALS }), look: ready, exportUrl: '/x' },
    });

    const totals = screen.getByLabelText('Totals');
    const line = within(totals).getByText('511.0 km · 17h50');
    expect(line.tagName).toBe('STRONG');
    expect(line.nextElementSibling).toHaveTextContent('Route ready');
    expect(within(totals).getByText(/^Road/)).toHaveTextContent(
      /^Road 412\.2 km 9h40 · Off-road 98\.8 km 8h10$/,
    );
  });

  // The surface of the whole plan, under the parts (D586, D587, owner 2026-12-30).
  it('names the unpaved km of the plan and the km nobody could check, 0 as 0', () => {
    const totals = { ...TOTALS, unpaved_km: 0, unknown_km: 0 };

    render(RouteCard, { props: { run: run(false, { totals }), look: ready, exportUrl: '/x' } });

    expect(screen.getByText(/^On the roads/)).toHaveTextContent(
      /^On the roads: 0\.0 km unpaved · 0\.0 km surface unknown$/,
    );
  });

  it('names what the plan read of its roads where it read some', () => {
    const totals = { ...TOTALS, unpaved_km: 0.14, unknown_km: 11.6 };

    render(RouteCard, { props: { run: run(false, { totals }), look: ready, exportUrl: '/x' } });

    expect(screen.getByText(/^On the roads/)).toHaveTextContent(
      /^On the roads: 0\.14 km unpaved · 11\.6 km surface unknown$/,
    );
  });

  it('says that an earlier plan recorded no unpaved km, so it still reads', () => {
    render(RouteCard, {
      props: { run: run(false, { totals: TOTALS }), look: ready, exportUrl: '/x' },
    });

    expect(
      screen.getByText(
        'On the roads: this plan did not record unpaved km. Plan again to see them.',
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/km unpaved/)).not.toBeInTheDocument();
  });

  // A map whose tileset carries no list of unknown surfaces reads no surface at all, so a plan made on it records no
  // figures however often it is planned again (the examination, X12): the line names the road map instead of asking
  // for another plan. An older plan on a map that has the list keeps its own sentence.
  it('asks for a map update where the serving map does not say which surfaces are unknown', () => {
    render(RouteCard, {
      props: {
        run: run(false, { totals: TOTALS }),
        look: ready,
        exportUrl: '/x',
        mapListsSurfaces: false,
      },
    });

    expect(screen.getByText(/^On the roads/)).toHaveTextContent(
      'On the roads: unpaved km not known. Update the road map first: this map does not say which surfaces are unknown.',
    );
    expect(screen.queryByText(/Plan again to see them/)).not.toBeInTheDocument();
  });

  it.each<[string, boolean | undefined]>([
    ['the map has the list', true],
    ['the map was not read yet', undefined],
  ])('keeps the sentence of an older plan where %s', (_case, mapListsSurfaces) => {
    render(RouteCard, {
      props: {
        run: run(false, { totals: TOTALS }),
        look: ready,
        exportUrl: '/x',
        mapListsSurfaces,
      },
    });

    expect(screen.getByText(/^On the roads/)).toHaveTextContent(
      'On the roads: this plan did not record unpaved km. Plan again to see them.',
    );
  });

  it('names the figures of a plan that recorded them, whatever the serving map says now', () => {
    const totals = { ...TOTALS, unpaved_km: 0.14, unknown_km: 11.6 };

    render(RouteCard, {
      props: { run: run(false, { totals }), look: ready, exportUrl: '/x', mapListsSurfaces: false },
    });

    expect(screen.getByText(/^On the roads/)).toHaveTextContent(
      /^On the roads: 0\.14 km unpaved · 11\.6 km surface unknown$/,
    );
  });

  it('shows the card without numbers for a run stored before the totals', () => {
    render(RouteCard, {
      props: { run: run(false, { totals: null }), look: ready, exportUrl: '/x' },
    });

    expect(screen.queryByLabelText('Totals')).not.toBeInTheDocument();
    expect(screen.queryByText(/\d km/)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Export GPX' })).toBeInTheDocument();
  });

  it('says the plan stopped before a new route, with Plan the route first, when it stopped over an out-of-date route (D359)', () => {
    render(RouteCard, {
      props: {
        run: run(false),
        look: outOfDate,
        stoppedWithoutRun: true,
        exportUrl: '/x',
        onplan: () => {},
      },
    });

    expect(
      screen.getByText(
        'The plan stopped before a new route was found. Your route below is from before the last changes.',
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toHaveClass('primary');
    expect(screen.getByRole('button', { name: 'Export GPX' })).not.toHaveClass('primary');
  });

  it('says nothing of a stopped plan over an up-to-date route', () => {
    render(RouteCard, {
      props: {
        run: run(false),
        look: ready,
        stoppedWithoutRun: true,
        exportUrl: '/x',
      },
    });

    expect(screen.queryByText(/The plan stopped/)).not.toBeInTheDocument();
  });
  it.each([
    [7_200, '· stops 2h00'],
    [4_500, '· stops 1h15'],
  ])('adds the stops to the parts line when they take %i s', (stopS, line) => {
    render(RouteCard, {
      props: {
        run: run(false, { totals: { ...TOTALS, stop_s: stopS } }),
        look: ready,
        exportUrl: '/x',
      },
    });

    expect(screen.getByText(/^Road/)).toHaveTextContent(new RegExp(`Off-road .* ${line}$`));
  });

  it.each([[0], [undefined]])('says nothing of stops when they take %s s', (stopS) => {
    render(RouteCard, {
      props: {
        run: run(false, { totals: { ...TOTALS, stop_s: stopS } }),
        look: ready,
        exportUrl: '/x',
      },
    });

    expect(screen.getByText(/^Road/)).not.toHaveTextContent('stops');
  });

  it.each([
    [1, '· 1 stint', 'Your 1 stint will be cleared.'],
    [2, '· 2 stints', 'Your 2 stints will be cleared.'],
  ])(
    'with %i stints says so at the end of the parts line, and under Plan the route that they will be cleared',
    (n, word, line) => {
      const stints = Array.from({ length: n }, (_, i) => ({ starts_at: i * 2, name: null }));
      render(RouteCard, {
        props: {
          run: run(false, { totals: TOTALS_FOR_STINTS }),
          look: outOfDate,
          exportUrl: undefined,
          onplan: vi.fn(),
          stints,
        },
      });

      expect(screen.getByText(/^Road/)).toHaveTextContent(new RegExp(`${word}$`));
      const plan = screen.getByRole('button', { name: 'Plan the route' });
      expect(plan.parentElement).toHaveTextContent(line);
    },
  );

  it('says under Plan the route that the towns the planner added will be cleared with the stints', () => {
    const stints = [
      { starts_at: 0, name: null },
      { starts_at: 2, name: null },
      { starts_at: 4, name: null },
    ];
    render(RouteCard, {
      props: {
        run: run(false, {
          totals: TOTALS_FOR_STINTS,
          stops: [
            { name: 'Casa Marco, Torino' },
            { name: 'Bardonecchia', added_by_planner: true },
            { name: 'Lago del Moncenisio' },
            { name: 'Susa', added_by_planner: true },
            { name: 'Casa Marco, Torino' },
          ],
        }),
        look: outOfDate,
        exportUrl: undefined,
        onplan: vi.fn(),
        stints,
      },
    });

    const plan = screen.getByRole('button', { name: 'Plan the route' });
    expect(plan.parentElement).toHaveTextContent('3 stints');
    expect(plan.parentElement).toHaveTextContent('2 towns the planner added');
  });

  it('says nothing of stints without any, nor of clearing them on an up-to-date route', () => {
    const stints = [
      { starts_at: 0, name: null },
      { starts_at: 2, name: null },
    ];
    render(RouteCard, {
      props: {
        run: run(false, { totals: TOTALS_FOR_STINTS }),
        look: ready,
        exportUrl: undefined,
        stints,
      },
    });
    expect(screen.queryByText(/will be cleared/)).not.toBeInTheDocument();
    cleanup();

    render(RouteCard, {
      props: {
        run: run(false, { totals: TOTALS_FOR_STINTS }),
        look: outOfDate,
        exportUrl: undefined,
        onplan: vi.fn(),
      },
    });
    expect(screen.getByText(/^Road/)).not.toHaveTextContent('stint');
    expect(screen.queryByText(/will be cleared/)).not.toBeInTheDocument();
  });
});

const TOTALS_FOR_STINTS = {
  road_km: 400,
  road_s: 27_000,
  offroad_km: 40,
  offroad_s: 23_400,
  total_km: 440,
  total_s: 50_400,
};

// The change box (D502, D513 7): on Your route between the summary and the itinerary, fresh or out of date; absent
// when the run has no comparison (the first route) and on the previous route under Couldn't plan.
describe('RouteCard change box', () => {
  const CHANGES = {
    since: '2026-12-06T17:10:00+00:00',
    previous_run_id: 'r6',
    unchanged: false,
    stops: [
      {
        item_id: 'v',
        name: 'Via del Sale',
        type: 'track',
        change: 'removed',
        row: null,
        was_row: 2,
      },
    ],
    stop_count: 4,
    previous_stop_count: 5,
    total_km: -29.8,
    total_s: -5340,
    road_km: -29.8,
    road_s: -5340,
    offroad_km: 0,
    offroad_s: 0,
    to_check_before: null,
    to_check_after: null,
  };
  const itinerary = createRawSnippet(() => ({ render: () => '<ol aria-label="Itinerary"></ol>' }));
  const totals = { ...TOTALS_FOR_STINTS, stop_s: 0 };

  it.each([
    ['a fresh route', ready],
    ['a route out of date', outOfDate],
  ])('sits between the summary and the itinerary on %s', (_, look) => {
    render(RouteCard, {
      props: {
        run: run(false, { totals, changes: CHANGES }),
        look,
        exportUrl: '/x',
        onplan: () => {},
        children: itinerary,
      },
    });

    const box = screen.getByRole('group', { name: 'What changed' });
    expect(within(box).getByText(/^Since your route of /)).toBeInTheDocument();
    expect(within(box).getByText('Via del Sale')).toBeInTheDocument();
    const summary = screen.getByRole('group', { name: 'Totals' });
    expect(summary.compareDocumentPosition(box)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    expect(box.compareDocumentPosition(screen.getByRole('list', { name: 'Itinerary' }))).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
  });

  it.each([
    ['the first route (no comparison)', { changes: null }, false],
    ['a run read before slice 10 (no key)', {}, false],
    ["the previous route under Couldn't plan", { changes: CHANGES }, true],
  ])('has no change box on %s', (_, fields, previous) => {
    render(RouteCard, {
      props: { run: run(false, { totals, ...fields }), look: ready, previous, exportUrl: '/x' },
    });

    expect(screen.queryByRole('group', { name: 'What changed' })).not.toBeInTheDocument();
    expect(screen.queryByText(/since your route/i)).not.toBeInTheDocument();
  });
});

describe('RouteCard of an earlier plan (D503, D504)', () => {
  const MADE = '2026-12-05T17:52:00+00:00';
  const totals = { ...TOTALS_FOR_STINTS, stop_s: 0 };
  const changes = {
    since: '2026-12-04T09:00:00+00:00',
    previous_run_id: 'r6',
    unchanged: true,
    stops: [],
    stop_count: 2,
    previous_stop_count: 2,
    total_km: 0,
    total_s: 0,
    road_km: 0,
    road_s: 0,
    offroad_km: 0,
    offroad_s: 0,
    to_check_before: null,
    to_check_after: null,
  };

  it('is the plan of its day and time, read-only, with no status nor change box, Back first and Export GPX second', async () => {
    const onback = vi.fn();
    render(RouteCard, {
      props: {
        run: run(false, { totals, changes, created_at: MADE, not_fully_optimised: 'stopped' }),
        look: ready,
        exportUrl: '/api/plan-runs/r7/export.gpx',
        old: { back: 'Back to your route', onback },
      },
    });

    expect(screen.getByRole('heading', { name: `Plan of ${planWhen(MADE)}` })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Your route' })).not.toBeInTheDocument();
    expect(
      screen.getByText("An earlier plan, read-only. Its trip may differ from today's."),
    ).toBeInTheDocument();
    expect(screen.queryByText('Route ready')).not.toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'What changed' })).not.toBeInTheDocument();
    const back = screen.getByRole('button', { name: 'Back to your route' });
    expect(back).toHaveClass('primary');
    const gpx = screen.getByRole('button', { name: 'Export GPX' });
    expect(gpx).not.toHaveClass('primary');
    expect(back.compareDocumentPosition(gpx)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    await expectDownloadOf(gpx, '/api/plan-runs/r7/export.gpx');
    await fireEvent.click(back);
    expect(onback).toHaveBeenCalledOnce();
    await fireEvent.click(screen.getByRole('button', { name: /^Check before you go/ }));
    expect(screen.queryByRole('button', { name: 'Search again' })).not.toBeInTheDocument();
  });

  it('downloads the whole trip at once without stints, reading "Preparing the file…" while it waits', async () => {
    let finish = (): void => {};
    api.downloadGpx.mockReturnValue(new Promise<void>((resolve) => (finish = resolve)));
    render(RouteCard, {
      props: { run: run(false), look: ready, exportUrl: '/api/plan-runs/r7/export.gpx' },
    });

    await fireEvent.click(screen.getByRole('button', { name: 'Export GPX' }));

    const waiting = screen.getByRole('button', { name: 'Preparing the file…' });
    expect(waiting).toBeDisabled();
    expect(api.downloadGpx.mock.calls[0][0]).toBe('/api/plan-runs/r7/export.gpx');
    expect(screen.queryByRole('dialog', { name: 'Export GPX' })).not.toBeInTheDocument();
    finish();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Export GPX' })).toBeEnabled());
  });

  it('shows a refused export as a red line under Export GPX', async () => {
    api.downloadGpx.mockRejectedValue(new PlannerError('Road shapes could not be fetched.', 503));
    render(RouteCard, { props: { run: run(false), look: ready, exportUrl: '/x' } });

    await fireEvent.click(screen.getByRole('button', { name: 'Export GPX' }));

    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent('Road shapes could not be fetched.'),
    );
  });

  it.each([
    { case: 'Your route', old: undefined },
    { case: 'an earlier plan', old: { back: 'Back to your route', onback: () => {} } },
  ])('opens the export list on $case with stints, downloading nothing at once', async ({ old }) => {
    const stints = [
      { starts_at: 0, name: null },
      { starts_at: 1, name: null },
    ];
    render(RouteCard, {
      props: {
        run: run(false, { stops: [{ name: 'A' }, { name: 'B' }] }),
        look: ready,
        exportUrl: '/x',
        stints,
        old,
      },
    });

    await fireEvent.click(screen.getByRole('button', { name: 'Export GPX' }));

    expect(screen.getByRole('dialog', { name: 'Export GPX' })).toBeInTheDocument();
    expect(api.downloadGpx).not.toHaveBeenCalled();
    expect(api.listExportFiles).toHaveBeenCalledWith('r7');
  });
});

describe('RouteCard: a Most corners route (D33)', () => {
  const corners = {
    limit_pct: 25,
    baseline_s: 14_400,
    extra_pct: 13,
    bends: 46,
    fastest_bends: 12,
  };
  const line = 'Most corners · 13% more driving time · 46 corners instead of 12';

  it('says under the totals what the extra driving time bought', () => {
    const totals = {
      total_km: 420,
      total_s: 16_980,
      road_km: 400,
      road_s: 16_980,
      offroad_km: 20,
      offroad_s: 0,
    };
    render(RouteCard, {
      props: { run: run(false, { corners, totals }), look: ready, exportUrl: '/x' },
    });

    expect(screen.getByRole('group', { name: 'Totals' })).toHaveTextContent(line);
  });

  it('says it of a run stored without its totals too, and nothing at all for another goal', () => {
    render(RouteCard, { props: { run: run(false, { corners }), look: ready, exportUrl: '/x' } });
    expect(screen.getByText(line)).toBeInTheDocument();

    cleanup();
    render(RouteCard, { props: { run: run(false), look: ready, exportUrl: '/x' } });
    expect(screen.queryByText(/Most corners/)).not.toBeInTheDocument();
  });

  // Each note of the corner figures on its own line under that figures line (D68): the rider never reads the
  // messages of a ready run on this page, so these sentences are the only ones that reach him.
  const NO_CURVIER = 'No curvier route fits the extra driving time you allowed';
  const MUCH_CURVIER = 'A much curvier route needs 29% more driving time than the fastest route.';
  const NOT_COMPARED =
    'Some roads could not be compared, so the plan may drive fewer corners than it could';

  it.each([[NO_CURVIER], [MUCH_CURVIER], [NOT_COMPARED]])('shows the note %s', (note) => {
    render(RouteCard, {
      props: {
        run: run(false, { corners: { ...corners, notes: [note] } }),
        look: ready,
        exportUrl: '/x',
      },
    });

    expect(screen.getByText(note)).toBeInTheDocument();
    expect(screen.getByText(line)).toBeInTheDocument();
  });

  it("shows every note in the planner's order, each on its own line under the figures", () => {
    render(RouteCard, {
      props: {
        run: run(false, {
          corners: { ...corners, notes: [NO_CURVIER, MUCH_CURVIER, NOT_COMPARED] },
        }),
        look: ready,
        exportUrl: '/x',
      },
    });

    const shown = screen
      .getAllByText(/route fits|much curvier|could not be compared/)
      .map((line) => line.textContent);
    expect(shown).toEqual([NO_CURVIER, MUCH_CURVIER, NOT_COMPARED]);
  });

  it('shows no note for an empty list, for an answer without one, and for another goal', () => {
    render(RouteCard, {
      props: {
        run: run(false, { corners: { ...corners, notes: [] } }),
        look: ready,
        exportUrl: '/x',
      },
    });
    expect(screen.queryByText(/much curvier|route fits|could not be compared/)).toBeNull();

    cleanup();
    render(RouteCard, { props: { run: run(false, { corners }), look: ready, exportUrl: '/x' } });
    expect(screen.queryByText(/much curvier|route fits|could not be compared/)).toBeNull();

    cleanup();
    render(RouteCard, { props: { run: run(false), look: ready, exportUrl: '/x' } });
    expect(screen.queryByText(/much curvier|route fits|could not be compared/)).toBeNull();
  });
});
