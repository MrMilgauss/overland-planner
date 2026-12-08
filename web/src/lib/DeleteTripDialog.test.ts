// Delete a trip (slice 11, D526, D528, D540, D543): the dialog 'Delete "<trip>"?' says what goes (its places and
// trails and its plans with counts, their History and stints without one) and what stays, Cancel has the focus and
// "Delete trip" is the danger button. The counts are read when it opens ("Counting…" meanwhile, no numbers when a read
// fails); a refusal is the planner's sentence in red inside the dialog, which stays open; a delete closes it. The
// planner is stubbed at the api module (the port of the dialog).
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); the counts are a small table.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import DeleteTripDialog from './DeleteTripDialog.svelte';
import { PlannerError, type Item, type PlanRun } from './api';

const api = vi.hoisted(() => ({
  deleteProject: vi.fn<(id: string) => Promise<void>>(),
  listItems: vi.fn<(id: string) => Promise<Item[]>>(),
  listPlanRuns: vi.fn<(id: string) => Promise<PlanRun[]>>(),
}));
vi.mock('./api', async (actual) => ({ ...(await actual<typeof import('./api')>()), ...api }));

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

const TRIP = { id: 'p1', name: 'Alpi giugno' };
const PLANNING =
  'Alpi giugno is planning a route right now. Wait until the plan ends, then delete it.';
const items = (places: number, trails: number): Item[] =>
  [
    ...Array.from({ length: places }, () => 'poi'),
    ...Array.from({ length: trails }, () => 'track'),
  ].map((type, i) => ({ id: `i${i}`, type, name: `item ${i}` }) as Item);
const runs = (n: number): PlanRun[] =>
  Array.from({ length: n }, (_, i) => ({ id: `r${i}` }) as unknown as PlanRun);

function open(onclose = vi.fn(), ondeleted = vi.fn()) {
  render(DeleteTripDialog, { props: { project: TRIP, onclose, ondeleted } });
  return {
    dialog: screen.getByRole('dialog', { name: 'Delete "Alpi giugno"?' }),
    onclose,
    ondeleted,
  };
}

describe('the delete dialog', () => {
  it('says what stays and that it cannot be undone, with Cancel focused and Delete trip as the danger button', async () => {
    api.listItems.mockResolvedValue(items(1, 0));
    api.listPlanRuns.mockResolvedValue([]);
    const { dialog, onclose } = open();

    expect(dialog).toHaveTextContent(
      'Roads the planner already knows stay: other trips use them too.',
    );
    expect(within(dialog).getByText('This cannot be undone.').tagName).toBe('STRONG');
    const cancel = within(dialog).getByRole('button', { name: 'Cancel' });
    expect(cancel).toHaveFocus();
    const del = within(dialog).getByRole('button', { name: 'Delete trip' });
    expect(del).toHaveClass('danger');
    expect(cancel.compareDocumentPosition(del) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await fireEvent.click(cancel);
    expect(onclose).toHaveBeenCalledOnce();
    expect(api.deleteProject).not.toHaveBeenCalled();
  });

  it.each([
    [4, 0, 1, 'its 4 places and 0 trails, its 1 plan with their History and stints.'],
    [1, 1, 2, 'its 1 place and 1 trail, its 2 plans with their History and stints.'],
    [0, 3, 0, 'its 0 places and 3 trails, its 0 plans with their History and stints.'],
  ])(
    'counts %i places, %i trails and %i plans of the trip',
    async (places, trails, plans, line) => {
      api.listItems.mockResolvedValue(items(places, trails));
      api.listPlanRuns.mockResolvedValue(runs(plans));
      const { dialog } = open();

      expect(
        await within(dialog).findByText(`This deletes the trip for good: ${line}`),
      ).toBeVisible();
      expect(api.listItems).toHaveBeenCalledWith('p1');
      expect(api.listPlanRuns).toHaveBeenCalledWith('p1');
    },
  );

  it('reads "Counting…" while the counts are read', () => {
    api.listItems.mockReturnValue(new Promise(() => {}));
    api.listPlanRuns.mockReturnValue(new Promise(() => {}));
    const { dialog } = open();

    expect(dialog).toHaveTextContent('Counting…');
    expect(within(dialog).getByRole('button', { name: 'Delete trip' })).toBeEnabled();
  });

  it.each([
    [
      'the places',
      true,
      false,
      'its places and trails, its 2 plans with their History and stints.',
    ],
    [
      'the plans',
      false,
      true,
      'its 1 place and 0 trails, its plans with their History and stints.',
    ],
    ['both', true, true, 'its places and trails, its plans with their History and stints.'],
  ])(
    'names what goes without a number when reading %s fails',
    async (_case, itemsFail, runsFail, line) => {
      const refused = new PlannerError('Could not load.');
      if (itemsFail) api.listItems.mockRejectedValue(refused);
      else api.listItems.mockResolvedValue(items(1, 0));
      if (runsFail) api.listPlanRuns.mockRejectedValue(refused);
      else api.listPlanRuns.mockResolvedValue(runs(2));
      const { dialog } = open();

      expect(
        await within(dialog).findByText(`This deletes the trip for good: ${line}`),
      ).toBeVisible();
      expect(within(dialog).queryByRole('alert')).not.toBeInTheDocument();
    },
  );

  it("shows the planner's refusal in red inside the dialog, which stays open", async () => {
    api.listItems.mockResolvedValue(items(1, 0));
    api.listPlanRuns.mockResolvedValue([]);
    api.deleteProject.mockRejectedValue(new PlannerError(PLANNING, 409, 'plan_job_active'));
    const { dialog, onclose, ondeleted } = open();

    await fireEvent.click(within(dialog).getByRole('button', { name: 'Delete trip' }));

    expect(await within(dialog).findByRole('alert')).toHaveTextContent(PLANNING);
    expect(api.deleteProject).toHaveBeenCalledWith('p1');
    expect(screen.getByRole('dialog', { name: 'Delete "Alpi giugno"?' })).toBeInTheDocument();
    expect(onclose).not.toHaveBeenCalled();
    expect(ondeleted).not.toHaveBeenCalled();
  });

  it('tells the page the trip is gone once the planner deleted it', async () => {
    api.listItems.mockResolvedValue(items(1, 0));
    api.listPlanRuns.mockResolvedValue([]);
    api.deleteProject.mockResolvedValue();
    const { dialog, ondeleted } = open();

    await fireEvent.click(within(dialog).getByRole('button', { name: 'Delete trip' }));

    await vi.waitFor(() => expect(ondeleted).toHaveBeenCalledOnce());
    expect(within(dialog).queryByRole('alert')).not.toBeInTheDocument();
  });
});
