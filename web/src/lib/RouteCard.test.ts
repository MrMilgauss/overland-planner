// The first route card (D286, D441): status, its one row of buttons (Plan the route, Export GPX, stints, Edit trip, Check); the older route under
// Couldn't plan is headed 'Previous route' and keeps its export (D208).
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); one example per card variant.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RouteCard from './RouteCard.svelte';
import { planState } from './planState';
import { ROAD_COLOUR, TRACK_COLOUR } from './runMap';
import type { PlanRunDetail } from './api';

afterEach(cleanup);

/** jsdom reports a colour as rgb(r, g, b). */
function hexToRgb(hex: string): string {
  const [r, g, b] = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
  return `rgb(${r}, ${g}, ${b})`;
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
  it('shows the status, the export of its run and Edit trip, and no badge of the roads', async () => {
    const edit = vi.fn();
    render(RouteCard, {
      props: {
        run: run(false),
        look: ready,
        exportUrl: '/api/plan-runs/r7/export.gpx',
        onedit: edit,
      },
    });

    expect(screen.getByText('Route ready')).toBeInTheDocument();
    expect(screen.queryByText('Real roads')).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Export GPX' })).toHaveAttribute(
      'href',
      '/api/plan-runs/r7/export.gpx',
    );
    await fireEvent.click(screen.getByRole('button', { name: 'Edit trip' }));
    expect(edit).toHaveBeenCalledOnce();
  });

  it('puts no Estimate nor Not fully optimised badge on the card: they are boxes of the Check dialog (D441)', () => {
    render(RouteCard, {
      props: {
        run: run(true, { not_fully_optimised: 'time_limit' }),
        look: ready,
        exportUrl: '/x',
        onedit: () => {},
      },
    });

    expect(screen.queryByRole('note')).not.toBeInTheDocument();
    expect(screen.queryByText('Estimate')).not.toBeInTheDocument();
    expect(screen.queryByText('Not fully optimised')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Check 2' })).toBeInTheDocument();
  });

  it('lines up Plan the route, Export GPX, the stints button, Edit trip and Check, in that order (D441)', async () => {
    const reoptimise = vi.fn();
    render(RouteCard, {
      props: {
        run: run(false, { not_fully_optimised: 'stopped' }),
        look: outOfDate,
        exportUrl: '/x',
        onedit: () => {},
        onplan: () => {},
        onreoptimise: reoptimise,
        stintsControl: createRawSnippet(() => ({
          render: () => '<button type="button">Split into stints</button>',
        })),
      },
    });

    const row = screen.getByRole('button', { name: 'Edit trip' }).parentElement as HTMLElement;
    const controls = [...row.querySelectorAll('a, button')].map((c) =>
      c.textContent?.replace(/^⚠\s*/, '').trim(),
    );
    expect(controls).toEqual([
      'Plan the route',
      'Export GPX',
      'Split into stints',
      'Edit trip',
      'Check 1',
    ]);
    await fireEvent.click(screen.getByRole('button', { name: 'Check 1' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Search again' }));
    expect(reoptimise).toHaveBeenCalledOnce();
  });

  it('offers no export without an address, as while a job runs', () => {
    render(RouteCard, {
      props: { run: run(false), look: ready, exportUrl: undefined, onedit: () => {} },
    });

    expect(screen.queryByRole('link', { name: 'Export GPX' })).not.toBeInTheDocument();
  });

  it("is headed Previous route, with its export, under Couldn't plan", () => {
    render(RouteCard, {
      props: { run: run(false), look: ready, previous: true, exportUrl: '/old', onedit: () => {} },
    });

    expect(screen.getByText('Previous route')).toBeInTheDocument();
    expect(screen.queryByText('Route ready')).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Export GPX' })).toHaveAttribute('href', '/old');
  });

  it('makes Plan the route the main action of an out-of-date route, Export GPX staying a secondary one', async () => {
    const plan = vi.fn();
    render(RouteCard, {
      props: {
        run: run(true),
        look: outOfDate,
        exportUrl: '/api/plan-runs/r7/export.gpx',
        onedit: () => {},
        onplan: plan,
      },
    });

    const main = screen.getByRole('button', { name: 'Plan the route' });
    expect(main).toHaveClass('primary');
    const link = screen.getByRole('link', { name: 'Export GPX' });
    expect(link).toHaveAttribute('href', '/api/plan-runs/r7/export.gpx');
    expect(link).not.toHaveClass('primary');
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
        onedit: () => {},
        onplan: plan,
      },
    });

    expect(screen.getByText('Previous route')).toBeInTheDocument();
    const main = screen.getByRole('button', { name: 'Plan the route' });
    expect(main).toHaveClass('primary');
    const link = screen.getByRole('link', { name: 'Export GPX' });
    expect(link).toHaveAttribute('href', '/old');
    expect(link).not.toHaveClass('primary');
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
        props: { run: run(false), look, exportUrl: '/x', onedit: () => {}, onplan },
      });

      expect(screen.queryByRole('button', { name: 'Plan the route' })).not.toBeInTheDocument();
      expect(screen.getByRole('link', { name: 'Export GPX' })).toHaveClass('primary');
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

  it('shows the total km and time large, and the road and off-road km and time side by side', () => {
    render(RouteCard, {
      props: {
        run: run(false, { totals: TOTALS }),
        look: ready,
        exportUrl: '/x',
        onedit: () => {},
      },
    });

    const totals = screen.getByLabelText('Totals');
    expect(within(totals).getByText('511.0 km')).toHaveClass('total');
    expect(within(totals).getByText('17h50')).toHaveClass('total');
    expect(within(totals).getByText('Road').parentElement).toHaveTextContent(/412\.2 km\s*9h40/);
    expect(within(totals).getByText('Off-road').parentElement).toHaveTextContent(/98\.8 km\s*8h10/);
  });

  it("marks the road and off-road figures with the colours of the map's road and track lines", () => {
    render(RouteCard, {
      props: {
        run: run(false, { totals: TOTALS }),
        look: ready,
        exportUrl: '/x',
        onedit: () => {},
      },
    });

    const totals = screen.getByLabelText('Totals');
    const edge = (label: string) =>
      (within(totals).getByText(label).parentElement as HTMLElement).style.borderLeftColor;
    expect(edge('Road')).toBe(hexToRgb(ROAD_COLOUR));
    expect(edge('Off-road')).toBe(hexToRgb(TRACK_COLOUR));
  });

  it('shows the card without numbers for a run stored before the totals', () => {
    render(RouteCard, {
      props: { run: run(false, { totals: null }), look: ready, exportUrl: '/x', onedit: () => {} },
    });

    expect(screen.queryByLabelText('Totals')).not.toBeInTheDocument();
    expect(screen.queryByText(/\d km/)).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Export GPX' })).toBeInTheDocument();
  });

  it('says the plan stopped before a new route, with Plan the route first, when it stopped over an out-of-date route (D359)', () => {
    render(RouteCard, {
      props: {
        run: run(false),
        look: outOfDate,
        stoppedWithoutRun: true,
        exportUrl: '/x',
        onedit: () => {},
        onplan: () => {},
      },
    });

    expect(
      screen.getByText(
        'The plan stopped before a new route was found. Your route below is from before the last changes.',
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Plan the route' })).toHaveClass('primary');
    expect(screen.getByRole('link', { name: 'Export GPX' })).not.toHaveClass('primary');
  });

  it('says nothing of a stopped plan over an up-to-date route', () => {
    render(RouteCard, {
      props: {
        run: run(false),
        look: ready,
        stoppedWithoutRun: true,
        exportUrl: '/x',
        onedit: () => {},
      },
    });

    expect(screen.queryByText(/The plan stopped/)).not.toBeInTheDocument();
  });
  it.each([
    [7_200, 'The total includes stops 2h00'],
    [4_500, 'The total includes stops 1h15'],
  ])('says the total includes the stops when they take %i s', (stopS, line) => {
    render(RouteCard, {
      props: {
        run: run(false, { totals: { ...TOTALS, stop_s: stopS } }),
        look: ready,
        exportUrl: '/x',
        onedit: () => {},
      },
    });

    expect(screen.getByText(line)).toBeInTheDocument();
  });

  it.each([[0], [undefined]])('says nothing of stops when they take %s s', (stopS) => {
    render(RouteCard, {
      props: {
        run: run(false, { totals: { ...TOTALS, stop_s: stopS } }),
        look: ready,
        exportUrl: '/x',
        onedit: () => {},
      },
    });

    expect(screen.queryByText(/includes stops/)).toBeNull();
  });

  it.each([
    [1, '· 1 stint', 'Your 1 stint will be cleared.'],
    [2, '· 2 stints', 'Your 2 stints will be cleared.'],
  ])(
    'with %i stints says so after the total time, and beside Plan the route that they will be cleared',
    (n, word, line) => {
      const stints = Array.from({ length: n }, (_, i) => ({ starts_at: i * 2, name: null }));
      render(RouteCard, {
        props: {
          run: run(false, { totals: TOTALS_FOR_STINTS }),
          look: outOfDate,
          exportUrl: undefined,
          onedit: vi.fn(),
          onplan: vi.fn(),
          stints,
        },
      });

      expect(screen.getByLabelText('Totals')).toHaveTextContent(word);
      const plan = screen.getByRole('button', { name: 'Plan the route' });
      expect(plan.parentElement).toHaveTextContent(line);
    },
  );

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
        onedit: vi.fn(),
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
        onedit: vi.fn(),
        onplan: vi.fn(),
      },
    });
    expect(screen.getByLabelText('Totals')).not.toHaveTextContent('stint');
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
