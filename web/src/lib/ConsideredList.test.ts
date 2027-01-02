// The report of a Failed plan run (US-08, D331, D332): what the run considered, grouped, each row with its state, the
// count line without zero parts, "Find an item", and the line of a run stored before the planner listed what it
// considered. A ready run shows no report since D442. A place a plan that avoids unpaved roads could not reach or
// could not leave reads "No paved road" (D594); a place no road reaches at all keeps "No road reaches it".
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
  type: ConsideredItem['type'] = 'poi',
): ConsideredItem {
  return {
    item_id: `id-${name}`,
    name,
    type,
    status,
    positions: [],
    reason: status === 'failed' ? 'unreachable' : null,
  };
}

const FAILED_ROWS = [
  row(HOME, 'included'),
  row('Isola del Giglio', 'failed'),
  row('Via del Sale', 'excluded', 'track'),
  row('Briançon', 'included'),
];

function run(fields: Record<string, unknown> = {}, rows: ConsideredItem[] | null = FAILED_ROWS) {
  return {
    id: 'r6',
    project_id: 'p1',
    number: 6,
    status: 'failed',
    failure_reason: 'unreachable',
    stops: [],
    totals: null,
    report: { reason: 'unreachable', considered: rows, unconfirmed_legs: null },
    estimate: false,
    ...fields,
  } as unknown as PlanRunDetail;
}

const report = () => screen.getByRole('region', { name: 'What this plan considered' });
const group = (name: string) =>
  within(screen.getByRole('region', { name })).getAllByRole('listitem');
const texts = (rows: HTMLElement[]) => rows.map((r) => r.textContent?.replace(/\s+/g, ' ').trim());

describe('ConsideredList', () => {
  it('groups a failed run as Not reached, Not planned and Excluded', () => {
    render(ConsideredList, { props: { run: run() } });

    expect(report()).toHaveTextContent('4 items: 1 not reached, 2 not planned, 1 excluded');
    expect(texts(group('Not reached'))).toEqual(['Isola del Giglio No road reaches it']);
    expect(texts(group('Not planned (the plan failed)'))).toEqual([
      `${HOME} In, not planned`,
      'Briançon In, not planned',
    ]);
    expect(texts(group('Excluded'))).toEqual(['Via del Sale Excluded']);
    const headings = within(report())
      .getAllByRole('heading', { level: 4 })
      .map((h) => h.textContent);
    expect(headings).toEqual(['Not reached', 'Not planned (the plan failed)', 'Excluded']);
  });

  // A place a plan that avoids unpaved roads could not reach or could not leave (D594): the row says the same of
  // both, because the row does not say which road it was (the failure card does).
  it.each<['to_it' | 'away_from_its_end']>([['to_it'], ['away_from_its_end']])(
    'says "No paved road" of a stop whose road %s is unpaved',
    (direction) => {
      const failed = {
        ...row('Colle delle Finestre', 'failed'),
        reason: 'no_paved_road',
        surface: { direction, unpaved_m: 9200 },
      } as unknown as ConsideredItem;

      render(ConsideredList, { props: { run: run({}, [row(HOME, 'included'), failed]) } });

      expect(texts(group('Not reached'))).toEqual(['Colle delle Finestre No paved road']);
    },
  );

  it('counts only the parts that are not zero', () => {
    render(ConsideredList, {
      props: { run: run({}, [row('Isola del Giglio', 'failed'), row('Aosta', 'included')]) },
    });

    expect(report()).toHaveTextContent('2 items: 1 not reached, 1 not planned');
    expect(report()).not.toHaveTextContent('excluded');
  });

  it.each([
    ['briancon', ['Briançon In, not planned']],
    ['VIA DEL', ['Via del Sale Excluded']],
    ['zz', []],
  ])(
    'narrows the rows to the names matching %s, whatever the case and accents',
    async (typed, left) => {
      render(ConsideredList, { props: { run: run() } });

      await fireEvent.input(screen.getByRole('searchbox', { name: 'Find an item' }), {
        target: { value: typed },
      });

      expect(texts(within(report()).queryAllByRole('listitem'))).toEqual(left);
    },
  );

  it.each([
    ['report null', { report: null }],
    ['considered null', { report: { reason: null, considered: null, unconfirmed_legs: null } }],
  ])('says the plan was made before the planner listed what it considered (%s)', (_, fields) => {
    render(ConsideredList, { props: { run: run(fields) } });

    const shown = report();
    expect(shown).toHaveTextContent(
      'This plan was made before the planner listed what it considered.',
    );
    expect(within(shown).queryAllByRole('listitem')).toHaveLength(0);
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
  });
});
