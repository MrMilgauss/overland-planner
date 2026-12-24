// The dialog that asks what to plan for (card t-1224), on its own: while a plan is starting, the dialog waits. The
// page answers "Start planning" with a promise, so the plan it starts is pending here until the test settles it; what
// the dialog does with a goal, a refusal and the keyboard is tested with the page it belongs to (WorkspacePage.test.ts).
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import PlanDialog from './PlanDialog.svelte';
import type { Objective } from './api';

afterEach(cleanup);

/** The dialog of a trip saved with `objective`, whose plan is started by a promise this test settles. */
function open(objective: Objective = 'distance') {
  let refuse: (error: unknown) => void = () => {};
  const onstart = vi.fn(
    () =>
      new Promise<void>((_resolve, reject) => {
        refuse = reject;
      }),
  );
  const onclose = vi.fn();
  render(PlanDialog, { props: { objective, onstart, onclose } });
  return { onstart, onclose, refuse: (error: unknown) => refuse(error) };
}

describe('The dialog that asks what to plan for', () => {
  it('waits for the planner before it is left, so a refusal is never lost', async () => {
    const { onstart, onclose, refuse } = open();
    const dialog = screen.getByRole('dialog');

    await fireEvent.click(within(dialog).getByRole('button', { name: 'Start planning' }));
    await fireEvent.keyDown(dialog, { key: 'Escape' });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Close' }));

    expect(onstart).toHaveBeenCalledTimes(1);
    expect(
      onclose,
      'the dialog that holds the refusal is not left while the plan is starting',
    ).not.toHaveBeenCalled();
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    refuse(new Error('the planner never answered')); // failureText turns an answer of no words into the words below

    expect(await within(screen.getByRole('dialog')).findByRole('alert')).toHaveTextContent(
      'The planner could not do this. Please try again.',
    );
    await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onclose, 'the refusal read, the dialog is left again').toHaveBeenCalledTimes(1);
  });
});
