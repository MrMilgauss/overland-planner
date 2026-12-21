// "⚠ N" (accessible name "Check before you go, N", D444) on Your route's title row and its dialog "Check before you go" (D441, sketch Your route v6 rev 2): one box per
// thing to check before driving, each only when it applies, in the order Not fully optimised, roads to check on the
// ground (each stop with a `check`, retraces included, in route order: disc, name, sentence; D460), Import warnings,
// Straight-line estimate; N counts the boxes and the button is absent at 0. "Search again" in Not
// fully optimised plans again ignoring the earlier answer (what Re-optimise did), says the stints will be cleared, and
// closes the dialog.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); one example per box rule.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import CheckDialog from './CheckDialog.svelte';
import type { PlanRunDetail } from './api';

afterEach(cleanup);

function run(fields: Record<string, unknown> = {}, report: Record<string, unknown> = {}) {
  return {
    id: 'r7',
    project_id: 'p',
    number: 7,
    status: 'ready',
    failure_reason: null,
    stops: [],
    totals: null,
    report: { reason: null, considered: [], unconfirmed_legs: 0, warnings: [], ...report },
    estimate: false,
    not_fully_optimised: null,
    ...fields,
  } as unknown as PlanRunDetail;
}

const checkButton = () => screen.queryByRole('button', { name: /^Check before you go, \d+$/ });

async function openDialog(): Promise<HTMLElement> {
  await fireEvent.click(checkButton() as HTMLElement);
  return screen.getByRole('dialog', { name: 'Check before you go' });
}

/** Each box as "title | text", in the order shown. */
const boxes = (dialog: HTMLElement): string[] =>
  within(dialog)
    .getAllByRole('group')
    .map((box) =>
      [...box.children]
        .filter((part) => part.tagName !== 'DIV')
        .flatMap((part) => (part.tagName === 'UL' ? [...part.children] : [part]))
        .map((part) => part.textContent?.replace(/\s+/g, ' ').trim())
        .join(' | '),
    );

const ESTIMATE = 'Road legs are straight-line guesses, not real roads.';
const MAYBE = 'The planner found no open road for these. They may be fine, or not drivable at all.';
const CLOSED = 'Uses a road closed to traffic (no access, closed or restricted).';
const BACK = 'Drives the trail back the way it came. Check it can be driven in reverse.';
const FAR = 'Lago Nero is 1.2 km from the nearest road. The last part is a straight line.';

/** The route's stops by name and type, each with its `check` (none when absent). */
function route(...rows: [string, string, [string, string]?][]) {
  return rows.map(([name, type, check]) => ({
    name,
    type,
    check: check ? { tag: check[0], sentence: check[1] } : null,
  }));
}

describe('CheckDialog', () => {
  it.each([
    ['a clean run', run()],
    ['a run stored before its report', run({ report: null })],
    ['a run stored before warnings', run({}, { warnings: null, unconfirmed_legs: null })],
    [
      'a route whose stops have nothing to check',
      run({ stops: route(['Casa', 'poi'], ['Casa', 'poi']) }, { unconfirmed_legs: 1 }),
    ],
  ])('offers no Check button on %s', (_, clean) => {
    render(CheckDialog, { props: { run: clean, stints: 0, onsearchagain: vi.fn() } });

    expect(checkButton()).not.toBeInTheDocument();
  });

  it.each([
    [
      'time limit',
      run({ not_fully_optimised: 'time_limit' }),
      'Not fully optimised | The planner hit its time limit. A better order may exist.',
    ],
    [
      'optimizer failed',
      run({ not_fully_optimised: 'optimizer_failed' }),
      'Not fully optimised | The optimizer failed before it finished. A better order may exist.',
    ],
    [
      'stopped',
      run({ not_fully_optimised: 'stopped' }),
      'Not fully optimised | The planning was stopped early. A better order may exist.',
    ],
    [
      'one road to check on the ground',
      run({
        stops: route(
          ['Casa', 'poi'],
          ['Rifugio Barbara', 'poi', ['closed road', CLOSED]],
          ['Casa', 'poi'],
        ),
      }),
      `1 road to check on the ground | 2 Rifugio Barbara ${CLOSED} | ${MAYBE}`,
    ],
    [
      'a route whose only compromise is a trail driven back',
      run({
        stops: route(
          ['Casa', 'poi'],
          ['Colle del Sommeiller', 'track'],
          ['Colle del Sommeiller', 'retrace', ['driven back', BACK]],
          ['Casa', 'poi'],
        ),
      }),
      `1 road to check on the ground | 3 Colle del Sommeiller ${BACK} | ${MAYBE}`,
    ],
    [
      'two import warnings',
      run(
        {},
        {
          warnings: [
            { item_id: 'a', name: 'Colle della Lombarda', text: 'A jump of 12 km' },
            { item_id: 'b', name: 'Assietta', text: 'No timestamps' },
          ],
        },
      ),
      'Import warnings | Colle della Lombarda: A jump of 12 km | Assietta: No timestamps',
    ],
    ['an estimate', run({ estimate: true }), `Straight-line estimate | ${ESTIMATE}`],
  ])('shows one box, counted as Check 1, for %s', async (_, checked, box) => {
    render(CheckDialog, { props: { run: checked, stints: 0, onsearchagain: vi.fn() } });

    expect(checkButton()).toHaveAccessibleName('Check before you go, 1');
    expect(boxes(await openDialog())).toEqual([box]);
  });

  it('shows every box that applies, in order, counted on the button, with Close first in focus', async () => {
    const all = run(
      {
        not_fully_optimised: 'time_limit',
        estimate: true,
        stops: route(
          ['Casa', 'poi'],
          ['Colle del Sommeiller', 'track'],
          ['Colle del Sommeiller', 'retrace', ['driven back', BACK]],
          ['Lago Nero', 'poi', ['1.2 km off road', FAR]],
          ['Casa', 'poi'],
        ),
      },
      {
        unconfirmed_legs: 2,
        warnings: [{ item_id: 'a', name: 'Assietta', text: 'No timestamps' }],
      },
    );
    render(CheckDialog, { props: { run: all, stints: 0, onsearchagain: vi.fn() } });

    expect(checkButton()).toHaveTextContent(/^⚠\s*4$/);
    expect(checkButton()).toHaveAccessibleName('Check before you go, 4');
    const dialog = await openDialog();
    expect(boxes(dialog).map((box) => box.split(' | ')[0])).toEqual([
      'Not fully optimised',
      '2 roads to check on the ground',
      'Import warnings',
      'Straight-line estimate',
    ]);
    const listed = within(
      within(dialog).getByRole('group', { name: '2 roads to check on the ground' }),
    )
      .getAllByRole('listitem')
      .map((row) => [
        row.querySelector('.disc')?.textContent,
        row.textContent?.replace(/\s+/g, ' ').trim(),
      ]);
    expect(listed).toEqual([
      ['3', `3 Colle del Sommeiller ${BACK}`],
      ['4', `4 Lago Nero ${FAR}`],
    ]);
    expect(within(dialog).getByRole('button', { name: 'Close' })).toHaveFocus();
  });

  it.each([
    [2, 'Your 2 stints will be cleared.'],
    [0, null],
  ])(
    'Search again plans again ignoring the earlier answer and closes the dialog (%i stints)',
    async (stints, cleared) => {
      const searchAgain = vi.fn();
      render(CheckDialog, {
        props: { run: run({ not_fully_optimised: 'stopped' }), stints, onsearchagain: searchAgain },
      });

      const dialog = await openDialog();
      const search = within(dialog).getByRole('button', { name: 'Search again' });
      if (cleared) expect(search.parentElement).toHaveTextContent(cleared);
      else expect(dialog).not.toHaveTextContent('will be cleared');
      await fireEvent.click(search);

      expect(searchAgain).toHaveBeenCalledOnce();
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    },
  );

  // Planning again clears the towns the planner added at the cuts as well as the stints (D6, promise P9): the dialog
  // shows the same sentence as the plan panel and the route card, so it names the towns too.
  it('says beside Search again that the towns the planner added will be cleared with the stints', async () => {
    const stop = (name: string, byThePlanner = false) => ({
      name,
      type: 'poi',
      leg_km: 20,
      entry: null,
      exit: null,
      added_by_planner: byThePlanner,
    });
    render(CheckDialog, {
      props: {
        run: run({
          not_fully_optimised: 'stopped',
          stops: [
            stop('Casa Marco, Torino'),
            stop('Bardonecchia', true),
            stop('Lago del Moncenisio'),
            stop('Susa', true),
            stop('Casa Marco, Torino'),
          ],
        }),
        stints: 3,
        onsearchagain: vi.fn(),
      },
    });

    const dialog = await openDialog();
    const search = within(dialog).getByRole('button', { name: 'Search again' });

    expect(search.parentElement).toHaveTextContent('3 stints');
    expect(search.parentElement).toHaveTextContent('2 towns the planner added');
  });
});

describe('CheckDialog of an earlier plan (D503)', () => {
  it('offers no Search again and says nothing of clearing stints when it cannot plan again', async () => {
    render(CheckDialog, { props: { run: run({ not_fully_optimised: 'stopped' }), stints: 2 } });

    const dialog = await openDialog();
    expect(within(dialog).getByRole('group', { name: 'Not fully optimised' })).toHaveTextContent(
      'The planning was stopped early. A better order may exist.',
    );
    expect(within(dialog).queryByRole('button', { name: 'Search again' })).not.toBeInTheDocument();
    expect(dialog).not.toHaveTextContent('will be cleared');
  });
});
