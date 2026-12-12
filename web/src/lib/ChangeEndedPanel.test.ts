// Done and Not applied (slice 12d, D559, D563, D564): Done says "Road map updated" with the regions, the size, the new
// map date and how long the last change took, and "See road map"; Not applied says "Changes not applied", the
// planner's reason word for word, "Your current map is untouched", the kept change, and "Try again", "Edit changes",
// "Discard changes". Closing is the planner's: the panel only calls back; a refusal is said in the planner's words.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import { PlannerError } from './api';
import ChangeEndedPanel from './ChangeEndedPanel.svelte';

const GB = 1_000_000_000;
const region = (key: string, name: string, bytes: number) => ({
  key,
  name,
  parent_name: 'Europe',
  bytes,
});
const NINE = {
  known: true,
  map_date: '2026-11-28T01:00:00Z',
  regions: [region('italy', 'Italy', 6.4 * GB), region('portugal', 'Portugal', 0.4 * GB)],
  total_bytes: 6.8 * GB,
};
const PORTUGAL = [{ key: 'portugal', name: 'Portugal' }];
const DONE = {
  state: 'done',
  start_at: null,
  added: PORTUGAL,
  removed: [],
  result: { code: null, message: 'Road map rebuilt.', finished_at: '2026-11-28T01:04:00Z' },
};
const DISK =
  'The rebuild didn\'t finish: the Pi has 18 GB of free disk and needs 25 GB. The previous road map is back; nothing is lost. Your change is kept: free some space and press "Try again".';
const FAILED = {
  state: 'failed',
  start_at: null,
  added: PORTUGAL,
  removed: [{ key: 'austria', name: 'Austria' }],
  result: { code: 'disk', message: DISK, finished_at: '2026-11-28T01:04:00Z' },
};
const LAST = {
  kind: 'regions' as const,
  added: PORTUGAL,
  removed: [],
  started_at: '2026-11-28T00:00:00Z',
  finished_at: '2026-11-28T01:04:00Z',
};

function show(
  change: typeof DONE | typeof FAILED,
  lastChange: (Omit<typeof LAST, 'started_at'> & { started_at: string | null }) | null = LAST,
) {
  const calls = {
    seeMap: vi.fn(async () => {}),
    tryAgain: vi.fn(async () => {}),
    edit: vi.fn(),
    discard: vi.fn(async () => {}),
  };
  render(ChangeEndedPanel, { change, served: NINE, lastChange, ...calls });
  return { panel: screen.getByRole('region', { name: 'Rebuild result' }), calls };
}

describe('Done and Not applied', () => {
  it('says the road map is updated with the regions, the size, the new map date and how long it took', () => {
    const { panel } = show(DONE);

    expect(within(panel).getByRole('heading', { name: 'Road map updated' })).toBeVisible();
    expect(panel).toHaveTextContent('2 regions · 6.8 GB');
    expect(
      within(panel)
        .getAllByRole('listitem')
        .map((li) => li.textContent),
    ).toEqual(['Italy, Europe, 6.4 GB', 'Portugal, Europe, 0.4 GB']);
    expect(panel).toHaveTextContent('Map data: 28 November 2026');
    expect(panel).toHaveTextContent('took 64 min');
    expect(
      within(panel)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim()),
    ).toEqual(['See road map']);
  });

  it('does not say how long it took when the last change has no start time', () => {
    const { panel } = show(DONE, { ...LAST, started_at: null });

    expect(panel).not.toHaveTextContent('took');
  });

  it('says the change was not applied, why in the planner’s words, that the map is untouched, and the change kept', () => {
    const { panel } = show(FAILED);

    expect(within(panel).getByRole('heading', { name: 'Changes not applied' })).toBeVisible();
    expect(within(panel).getByRole('alert')).toHaveTextContent(DISK);
    expect(panel).toHaveTextContent('Your current map is untouched');
    expect(within(panel).getByText('+ Portugal')).toBeVisible();
    expect(within(panel).getByText('− Austria')).toBeVisible();
    expect(
      within(panel)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim()),
    ).toEqual(['Try again', 'Edit changes', 'Discard changes']);
    expect(within(panel).getByRole('button', { name: 'Try again' })).toHaveClass('primary');
  });

  it('keeps a refresh that was not applied as fresh map data, with nothing to edit', () => {
    const { panel } = show({ ...FAILED, added: [], removed: [] });

    expect(panel).toHaveTextContent('Fresh map data for the same regions');
    expect(within(panel).queryByRole('button', { name: 'Edit changes' })).not.toBeInTheDocument();
  });

  it.each([
    ['DONE', 'See road map', 'seeMap'],
    ['FAILED', 'Try again', 'tryAgain'],
    ['FAILED', 'Edit changes', 'edit'],
    ['FAILED', 'Discard changes', 'discard'],
  ] as const)('on %s, "%s" calls %s', async (state, button, call) => {
    const { panel, calls } = show(state === 'DONE' ? DONE : FAILED);

    await fireEvent.click(within(panel).getByRole('button', { name: button }));

    expect(calls[call]).toHaveBeenCalledOnce();
    for (const other of Object.keys(calls) as (keyof typeof calls)[])
      if (other !== call) expect(calls[other]).not.toHaveBeenCalled();
  });

  it('says a refusal of the planner in its words and keeps the buttons', async () => {
    const { panel, calls } = show(FAILED);
    calls.discard.mockRejectedValueOnce(new PlannerError('The road map is busy.'));

    await fireEvent.click(within(panel).getByRole('button', { name: 'Discard changes' }));

    expect(await within(panel).findByText('The road map is busy.')).toBeVisible();
    expect(within(panel).getByRole('button', { name: 'Discard changes' })).toBeVisible();
  });
});
