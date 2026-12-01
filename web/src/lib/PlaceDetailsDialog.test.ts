// A place's details (D399, owner sketch D402, section 6): its warnings first, each in an amber box with Dismiss, and
// "Remove this place"; then Name, Category (Not set and the seven of D390), Visit time ("Adds to the trip time"),
// Notes; Cancel / Save. Save sends one PATCH with only the changed fields; Cancel calls nothing.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import PlaceDetailsDialog from './PlaceDetailsDialog.svelte';
import type { ItemDetails } from './api';

const CENTRO: ItemDetails = {
  id: 'p2',
  type: 'poi',
  name: 'Briancon centro',
  included: true,
  anchor: null,
  location: { lat: 44.89927, lon: 6.643 },
  entry: null,
  exit: null,
  length_m: null,
  notes: null,
  warnings: [{ id: 3, kind: 'near_poi', text: "Possible duplicate of 'Briancon' (30 m away)" }],
  category: null,
  visit_min: 0,
  history: [],
  orientation: null,
};

function draw(item: Partial<ItemDetails> = {}) {
  const first = { ...CENTRO, ...item };
  const calls = {
    load: vi.fn(async () => first),
    save: vi.fn(async () => {}),
    dismiss: vi.fn(async () => {}),
    remove: vi.fn(async () => {}),
    onchanged: vi.fn(),
    onclose: vi.fn(),
  };
  calls.load.mockResolvedValueOnce(first).mockResolvedValue({ ...first, warnings: [] });
  render(PlaceDetailsDialog, { props: calls });
  return calls;
}

const details = (): HTMLElement => screen.getByRole('dialog', { name: 'Briancon centro' });
const opened = (): Promise<HTMLElement> => screen.findByRole('dialog', { name: 'Briancon centro' });
const press = (name: string) => fireEvent.click(within(details()).getByRole('button', { name }));

describe('Place details', () => {
  it('shows its warning with Dismiss, which dismisses it and reads the details again', async () => {
    const { dismiss, load, onchanged } = draw();
    const warning = await within(await opened()).findByText(
      "Possible duplicate of 'Briancon' (30 m away)",
    );
    expect(warning).toBeVisible();

    await press('Dismiss');

    expect(dismiss).toHaveBeenCalledExactlyOnceWith(3);
    await waitFor(() =>
      expect(within(details()).queryByText(/Possible duplicate/)).not.toBeInTheDocument(),
    );
    expect(load).toHaveBeenCalledTimes(2);
    expect(onchanged).toHaveBeenCalledOnce();
  });

  it('offers the categories and says what the visit time does', async () => {
    draw({ category: 'campsite' });

    const category = await within(await opened()).findByLabelText('Category');
    expect([...category.querySelectorAll('option')].map((o) => o.textContent)).toEqual([
      'Not set',
      'City',
      'Park',
      'Viewpoint',
      'Campsite',
      'Fuel',
      'Food and drink',
      'Other',
    ]);
    expect(category).toHaveValue('campsite');
    expect(within(details()).getByLabelText('Visit time')).toHaveAccessibleDescription(
      'Adds to the trip time',
    );
  });

  it('Save sends one change with only the fields changed', async () => {
    const { save, onchanged, onclose } = draw({ visit_min: 30 });
    await within(await opened()).findByLabelText('Name');

    await fireEvent.change(within(details()).getByLabelText('Category'), {
      target: { value: 'food' },
    });
    await fireEvent.input(within(details()).getByLabelText('Visit time'), {
      target: { value: '2:00' },
    });
    await press('Save');

    await waitFor(() => expect(onclose).toHaveBeenCalledOnce());
    expect(save).toHaveBeenCalledExactlyOnceWith({ category: 'food', visit_min: 120 });
    expect(onchanged).toHaveBeenCalledOnce();
  });

  it('Cancel calls nothing', async () => {
    const { save, dismiss, remove, onclose } = draw();
    await within(await opened()).findByLabelText('Name');

    await press('Cancel');

    expect(onclose).toHaveBeenCalledOnce();
    expect([save, dismiss, remove].map((call) => call.mock.calls.length)).toEqual([0, 0, 0]);
  });

  it('"Remove this place" takes it off the trip and closes', async () => {
    const { remove, onclose } = draw();
    await within(await opened()).findByLabelText('Name');

    await press('Remove this place');

    expect(remove).toHaveBeenCalledOnce();
    await waitFor(() => expect(onclose).toHaveBeenCalledOnce());
  });
});
