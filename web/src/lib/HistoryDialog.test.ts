// "Plan history" (D493, D495, D499, D503; sketch v1 section 3): every plan of the trip, newest first, one fixed-height
// row each: its name (planWhen); km and time, "Route ready" for a route stored before its totals, or the stored failure
// sentences cut with "…" and whole in the title; the marks "Couldn't plan", "N to check", "not fully optimised" and
// "on show". A press opens that plan; the row on show only closes the dialog.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); one example per row variant.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import HistoryDialog from './HistoryDialog.svelte';
import { planWhen } from './planWhen';
import type { PlanRun } from './api';

afterEach(cleanup);

const MADE = [
  '2026-12-03T08:15:00+00:00',
  '2026-12-04T09:00:00+00:00',
  '2026-12-05T17:52:00+00:00',
];
const TIMEOUT = 'No valid route found within the time limit.';

const RUNS: PlanRun[] = [
  {
    id: 'r1',
    number: 1,
    status: 'ready',
    created_at: MADE[0],
    total_km: 388.04,
    total_s: 34_800,
    to_check: 0,
    failure: null,
    not_fully_optimised: 'stopped',
  } as PlanRun,
  {
    id: 'r3',
    number: 3,
    status: 'ready',
    created_at: MADE[2],
    total_km: 236.0,
    total_s: 20_880,
    to_check: 2,
    failure: null,
  },
  {
    id: 'r2',
    number: 2,
    status: 'failed',
    created_at: MADE[1],
    total_km: null,
    total_s: null,
    to_check: null,
    failure: {
      reason: 'timeout',
      messages: [TIMEOUT],
      report_reason: null,
      failed: [],
      bridge_m: null,
      search_m: null,
    },
  },
];

function show(runs = RUNS, shownId: string | undefined = 'r3') {
  const onopen = vi.fn();
  const onclose = vi.fn();
  render(HistoryDialog, { props: { runs, shownId, onopen, onclose } });
  const dialog = screen.getByRole('dialog', { name: 'Plan history' });
  const rows = within(dialog).getAllByRole('listitem');
  return { dialog, rows, onopen, onclose };
}

describe('HistoryDialog', () => {
  it('lists every plan newest first, each named by its day and time', () => {
    const { rows } = show();

    expect(rows.map((row) => row.querySelector('.when')?.textContent)).toEqual(
      [MADE[2], MADE[1], MADE[0]].map((made) => planWhen(made)),
    );
  });

  it('shows the figures or the failure and only the marks that apply', () => {
    const { rows } = show();
    const marks = rows.map((row) =>
      [...row.querySelectorAll('.mark')].map((mark) => mark.textContent),
    );

    expect(rows.map((row) => row.querySelector('.sub')?.textContent)).toEqual([
      '236.0 km · 5h48',
      TIMEOUT,
      '388.0 km · 9h40',
    ]);
    expect(marks).toEqual([['2 to check', 'on show'], ["Couldn't plan"], ['not fully optimised']]);
    expect(rows[1].querySelector('.mark')).toHaveClass('fail');
  });

  it('reads Route ready without figures for a route stored before its totals', () => {
    const { rows } = show(
      [{ id: 'r1', number: 1, status: 'ready', created_at: MADE[0] }],
      undefined,
    );

    expect(rows[0].querySelector('.sub')).toHaveTextContent(/^Route ready$/);
    expect(rows[0]).not.toHaveTextContent(/km|h\d\d/);
  });

  it('cuts the failure sentences on one line and keeps them whole in the title', () => {
    const lines = [
      'Lago Nero is 2.1 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.',
    ];
    const far: PlanRun = {
      id: 'r4',
      number: 4,
      status: 'failed',
      created_at: MADE[2],
      failure: {
        reason: 'unreachable',
        messages: ["'Lago Nero' cannot be connected to any other stop."],
        report_reason: null,
        failed: [{ item_id: 'i1', name: 'Lago Nero', off_road_m: 2100 }],
        bridge_m: 1500,
        search_m: 10_000,
      },
    };
    const { rows } = show([far], undefined);
    const why = rows[0].querySelector('.sub') as HTMLElement;

    expect(why).toHaveTextContent(lines[0]);
    expect(why).toHaveAttribute('title', lines[0]);
    expect(why).toHaveClass('cut');
  });

  it('opens the plan pressed, and only closes for the plan on show', async () => {
    const { rows, onopen, onclose } = show();

    await fireEvent.click(within(rows[2]).getByRole('button'));
    expect(onopen).toHaveBeenCalledWith('r1');
    await fireEvent.click(within(rows[0]).getByRole('button'));
    expect(onopen).toHaveBeenCalledTimes(1);
    expect(onclose).toHaveBeenCalledOnce();
  });
});
