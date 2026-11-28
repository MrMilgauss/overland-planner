// The report of a plan run (US-07b, US-08, D331, D332): what the run considered, grouped, each row with its state, the
// stops numbered as the itinerary's discs, the count line without zero parts, the run's label and Unconfirmed roads,
// "Find an item", and the line of a run stored before the planner listed what it considered.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); the report's completeness (A-3) is property-tested on
// the server (domain/planning/consideration.py); one example per rule of the component here.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import ConsideredList from './ConsideredList.svelte';
import type { ConsideredItem, PlanRunDetail } from './api';

afterEach(cleanup);

const HOME = 'Casa Marco, Torino';

function row(
  name: string,
  status: ConsideredItem['status'],
  positions: number[] = [],
  type: ConsideredItem['type'] = 'poi',
): ConsideredItem {
  return {
    item_id: `id-${name}`,
    name,
    type,
    status,
    positions,
    reason: status === 'failed' ? 'unreachable' : null,
  };
}

function stop(name: string) {
  return { name, type: 'poi', leg_km: 1, leg_s: 60, entry: null, exit: null };
}

// A round trip of 4 rows: HOME (1 and 4), Briançon at 2, Assietta at 3; Via del Sale Excluded.
const READY_ROWS = [
  row(HOME, 'included', [1, 4]),
  row('Via del Sale', 'excluded', [], 'track'),
  row('Assietta', 'included', [3], 'track'),
  row('Briançon', 'included', [2]),
];

function run(fields: Record<string, unknown> = {}, rows: ConsideredItem[] | null = READY_ROWS) {
  return {
    id: 'r4',
    project_id: 'p1',
    number: 4,
    status: 'ready',
    failure_reason: null,
    stops: [stop(HOME), stop('Briançon'), stop('Assietta'), stop(HOME)],
    totals: null,
    report: { reason: null, items: [], considered: rows, unconfirmed_legs: 0 },
    estimate: true,
    messages: ['Planned 3 items in 0.4 s'],
    ...fields,
  } as unknown as PlanRunDetail;
}

const report = (heading: string) => screen.getByRole('region', { name: heading });
const group = (name: string) =>
  within(screen.getByRole('region', { name })).getAllByRole('listitem');
const texts = (rows: HTMLElement[]) => rows.map((r) => r.textContent?.replace(/\s+/g, ' ').trim());

describe('ConsideredList', () => {
  it('lists a ready run in the plan by itinerary order, numbered as the discs, then the Excluded', () => {
    render(ConsideredList, { props: { run: run() } });

    expect(report('What this plan included')).toHaveTextContent(
      '4 items: 3 in the plan, 1 excluded',
    );
    expect(texts(group('In the plan'))).toEqual([
      `${HOME} Start and End`,
      'Briançon Stop 2',
      'Assietta Stop 3',
    ]);
    expect(texts(group('Excluded'))).toEqual(['Via del Sale Excluded']);
    expect(screen.queryByRole('region', { name: 'Not reached' })).not.toBeInTheDocument();
  });

  it('reads a one-way trip as Start and End on two rows', () => {
    const rows = [row('Torino', 'included', [1]), row('Aosta', 'included', [2])];
    render(ConsideredList, {
      props: { run: run({ stops: [stop('Torino'), stop('Aosta')] }, rows) },
    });

    expect(texts(group('In the plan'))).toEqual(['Torino Start', 'Aosta End']);
    expect(report('What this plan included')).toHaveTextContent('2 items: 2 in the plan');
    expect(report('What this plan included')).not.toHaveTextContent('excluded');
  });

  it('groups a failed run as Not reached, Not planned and Excluded, counting only parts that are not zero', () => {
    const rows = [
      row(HOME, 'included'),
      row('Isola del Giglio', 'failed'),
      row('Via del Sale', 'excluded', [], 'track'),
      row('Aosta', 'included'),
    ];
    render(ConsideredList, {
      props: {
        run: run({ status: 'failed', number: 6, stops: [], failure_reason: 'unreachable' }, rows),
      },
    });

    const failed = report('What plan #6 considered');
    expect(failed).toHaveTextContent('4 items: 1 not reached, 2 not planned, 1 excluded');
    expect(texts(group('Not reached'))).toEqual(['Isola del Giglio No road reaches it']);
    expect(texts(group('Not planned (the plan failed)'))).toEqual([
      `${HOME} In, not planned`,
      'Aosta In, not planned',
    ]);
    expect(texts(group('Excluded'))).toEqual(['Via del Sale Excluded']);
    const headings = within(failed)
      .getAllByRole('heading', { level: 4 })
      .map((h) => h.textContent);
    expect(headings).toEqual(['Not reached', 'Not planned (the plan failed)', 'Excluded']);
    expect(screen.queryByRole('region', { name: 'In the plan' })).not.toBeInTheDocument();
  });

  it("shows the planner's label of a run not fully optimised and its Unconfirmed roads", () => {
    render(ConsideredList, {
      props: {
        run: run({
          not_fully_optimised: 'stopped',
          messages: ['Planned 3 items in 0.4 s', 'not fully optimised (stopped)'],
          report: { reason: null, considered: READY_ROWS, unconfirmed_legs: 2 },
        }),
      },
    });

    const shown = report('What this plan included');
    expect(shown).toHaveTextContent('not fully optimised (stopped)');
    expect(shown).toHaveTextContent('Unconfirmed roads: 2');
    expect(shown).not.toHaveTextContent('Planned 3 items');
  });

  it('says nothing of optimisation on a fully optimised run', () => {
    render(ConsideredList, { props: { run: run() } });

    expect(report('What this plan included')).not.toHaveTextContent('not fully optimised');
  });

  it.each([
    ['briancon', ['Briançon Stop 2']],
    ['VIA DEL', ['Via del Sale Excluded']],
    ['zz', []],
  ])(
    'narrows the rows to the names matching %s, whatever the case and accents',
    async (typed, left) => {
      render(ConsideredList, { props: { run: run() } });

      await fireEvent.input(screen.getByRole('searchbox', { name: 'Find an item' }), {
        target: { value: typed },
      });

      expect(texts(within(report('What this plan included')).queryAllByRole('listitem'))).toEqual(
        left,
      );
    },
  );

  it.each([
    ['report null', { report: null }],
    ['considered null', { report: { reason: null, considered: null, unconfirmed_legs: null } }],
  ])('says the plan was made before the planner listed what it considered (%s)', (_, fields) => {
    render(ConsideredList, { props: { run: run(fields) } });

    const shown = report('What this plan included');
    expect(shown).toHaveTextContent(
      'This plan was made before the planner listed what it considered.',
    );
    expect(within(shown).queryAllByRole('listitem')).toHaveLength(0);
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
  });
});
