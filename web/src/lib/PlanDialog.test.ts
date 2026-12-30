// The dialog that asks what to plan for (card t-1224, most corners D6, K13; avoid-unpaved D585): it offers the three
// goals, it asks for every goal whether unpaved roads are allowed or avoided, with the answer the trip holds already
// chosen, and with Most corners it also asks how much longer than the fastest route the whole trip may take, as whole
// percent, with the answer the trip holds already in the box. The press hands the goal, that limit and that answer to
// the page; a limit that is not a whole number from 0 to 200 is refused here, before any plan is asked for. The page's
// `onstart` is the port.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); the cases are a small table.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import PlanDialog from './PlanDialog.svelte';
import type { Objective, UnpavedRoads } from './api';

afterEach(cleanup);

const LIMIT_LABEL = 'How much longer than the fastest route may the whole trip take?';
const UNPAVED_QUESTION = 'Unpaved roads';
const ALLOWED_SAYS = 'Gravel and dirt roads may be used.';
const AVOIDED_SAYS =
  'The plan fails if a drive needs more than 200 m of unpaved road. Your imported trails are always driven.';

function open(
  objective: Objective = 'distance',
  cornerExtraPct = 50,
  unpavedRoads: UnpavedRoads = 'allowed',
  canAvoidUnpaved = true,
) {
  const onstart = vi
    .fn<(goal: Objective, pct: number, unpaved: UnpavedRoads) => Promise<void>>()
    .mockResolvedValue();
  const onclose = vi.fn();
  render(PlanDialog, {
    props: { objective, cornerExtraPct, unpavedRoads, canAvoidUnpaved, onstart, onclose },
  });
  return { dialog: screen.getByRole('dialog', { name: 'Plan the route' }), onstart, onclose };
}

describe('the plan dialog', () => {
  it('offers the three goals with the trip’s own already chosen', () => {
    const { dialog } = open('corners');

    const goals = within(dialog).getAllByRole('radio', { name: /Shortest|Most corners/ });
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

    expect(onstart).toHaveBeenCalledWith('corners', 80, 'allowed');
  });

  it('hands no limit question and the trip’s own limit for another goal', async () => {
    const { dialog, onstart } = open('distance', 25);

    await fireEvent.click(within(dialog).getByRole('button', { name: 'Start planning' }));

    expect(onstart).toHaveBeenCalledWith('distance', 25, 'allowed');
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

  it.each([
    ['distance', 'Shortest distance'],
    ['time', 'Shortest time'],
    ['corners', 'Most corners'],
  ] as ReadonlyArray<[Objective, string]>)(
    'asks about unpaved roads for %s as well, with the trip’s own answer already chosen',
    async (goal) => {
      const { dialog } = open(goal, 25, 'avoided');

      expect(dialog).toHaveTextContent(UNPAVED_QUESTION);
      expect(within(dialog).getByRole('radio', { name: 'Avoided' })).toBeChecked();
      expect(within(dialog).getByRole('radio', { name: 'Allowed' })).not.toBeChecked();
    },
  );

  it('says what each answer about unpaved roads does, and asks the old question no more', () => {
    const { dialog } = open('corners');

    expect(within(dialog).getByRole('radio', { name: 'Allowed' })).toBeChecked();
    expect(dialog).toHaveTextContent(ALLOWED_SAYS);
    expect(dialog).toHaveTextContent(AVOIDED_SAYS);
    expect(within(dialog).queryByRole('radio', { name: 'Paved only' })).not.toBeInTheDocument();
    expect(
      within(dialog).queryByRole('radio', { name: 'Unpaved allowed' }),
    ).not.toBeInTheDocument();
  });

  it('lets no one avoid unpaved roads where the map cannot, and says what to do', () => {
    const { dialog } = open('distance', 50, 'allowed', false);

    expect(within(dialog).getByRole('radio', { name: 'Avoided' })).toBeDisabled();
    expect(within(dialog).getByRole('radio', { name: 'Allowed' })).toBeEnabled();
    expect(dialog).toHaveTextContent(
      'This planner cannot avoid unpaved roads yet: the map loaded on it does not say which roads it leaves ' +
        'unread. Update the map on the Road map screen.',
    );
  });

  it('hands the answer about unpaved roads the rider chose to the page', async () => {
    const { dialog, onstart } = open('time', 25);

    await fireEvent.click(within(dialog).getByRole('radio', { name: 'Avoided' }));
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Start planning' }));

    expect(onstart).toHaveBeenCalledWith('time', 25, 'avoided');
  });
});
