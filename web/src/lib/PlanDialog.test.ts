// The dialog that asks what to plan for (card t-1224, most corners D6, K13): it offers the three goals, and with
// Most corners it asks how much longer than the fastest route the whole trip may take, as whole percent, with the
// answer the trip holds already in the box. The press hands the goal and that limit to the page; a limit that is not
// a whole number from 0 to 200 is refused here, before any plan is asked for. The page's `onstart` is the port.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); the cases are a small table.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import PlanDialog from './PlanDialog.svelte';
import type { Objective } from './api';

afterEach(cleanup);

const LIMIT_LABEL = 'How much longer than the fastest route may the whole trip take?';

function open(objective: Objective = 'distance', cornerExtraPct = 50) {
  const onstart = vi.fn<(goal: Objective, pct: number) => Promise<void>>().mockResolvedValue();
  const onclose = vi.fn();
  render(PlanDialog, { props: { objective, cornerExtraPct, onstart, onclose } });
  return { dialog: screen.getByRole('dialog', { name: 'Plan the route' }), onstart, onclose };
}

describe('the plan dialog', () => {
  it('offers the three goals with the trip’s own already chosen', () => {
    const { dialog } = open('corners');

    const goals = within(dialog).getAllByRole('radio');
    expect(goals.map((goal) => goal.getAttribute('aria-label'))).toEqual([
      'Shortest distance',
      'Shortest time',
      'Most corners',
    ]);
    expect(within(dialog).getByRole('radio', { name: 'Most corners' })).toBeChecked();
  });

  it('asks the extra driving time only for Most corners, with the limit the trip holds', async () => {
    const { dialog } = open('time', 25);

    expect(within(dialog).queryByLabelText(LIMIT_LABEL)).not.toBeInTheDocument();
    await fireEvent.click(within(dialog).getByRole('radio', { name: 'Most corners' }));

    const box = within(dialog).getByLabelText(LIMIT_LABEL);
    expect(box).toHaveValue(25);
    expect(dialog).toHaveTextContent('% more driving time');
  });

  it('hands the goal and its limit to the page', async () => {
    const { dialog, onstart } = open('corners', 25);

    await fireEvent.input(within(dialog).getByLabelText(LIMIT_LABEL), { target: { value: '80' } });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Start planning' }));

    expect(onstart).toHaveBeenCalledWith('corners', 80);
  });

  it('hands no limit question and the trip’s own limit for another goal', async () => {
    const { dialog, onstart } = open('distance', 25);

    await fireEvent.click(within(dialog).getByRole('button', { name: 'Start planning' }));

    expect(onstart).toHaveBeenCalledWith('distance', 25);
  });

  it.each([
    ['201', 'above 200 percent'],
    ['-1', 'below 0 percent'],
    ['12.5', 'not a whole number'],
  ])('refuses %s (%s) and asks for no plan', async (value) => {
    const { dialog, onstart } = open('corners');

    await fireEvent.input(within(dialog).getByLabelText(LIMIT_LABEL), { target: { value } });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Start planning' }));

    expect(within(dialog).getByRole('alert')).toHaveTextContent(
      'Give the extra driving time as a whole number of percent, from 0 to 200.',
    );
    expect(onstart).not.toHaveBeenCalled();
  });
});
