// "Enter coordinates" of the Add dialog (D375): Add hands the name and the decimal degrees on, a refusal stays with the
// planner's own message, a second submit while the first is in flight adds nothing, Cancel adds nothing. The planner is
// a stub of the `add` the dialog gives the form; closing the dialog is the dialog's (AddDialog.test.ts).
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, steps 04-10 and 05-11).
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import { PlannerError, type NewPlace } from './api';
import CoordinatesForm from './CoordinatesForm.svelte';

function open(add = vi.fn(async (place: NewPlace) => void place)) {
  const close = vi.fn();
  render(CoordinatesForm, { add, close });
  return { add, close };
}

async function fill(name: string, latitude: string, longitude: string): Promise<void> {
  await fireEvent.input(screen.getByLabelText('Name'), { target: { value: name } });
  await fireEvent.input(screen.getByLabelText('Latitude'), { target: { value: latitude } });
  await fireEvent.input(screen.getByLabelText('Longitude'), { target: { value: longitude } });
}

describe('CoordinatesForm', () => {
  it('hands on the name and the decimal degrees typed', async () => {
    const { add, close } = open();
    await fill('Lago del Moncenisio', '45.2280', '6.9420');

    await fireEvent.click(screen.getByRole('button', { name: 'Add' }));

    expect(add).toHaveBeenCalledExactlyOnceWith({
      name: 'Lago del Moncenisio',
      lat: 45.228,
      lon: 6.942,
    });
    expect(close).not.toHaveBeenCalled();
  });

  it('hands on an empty box as not a number, for the planner to name what is missing', async () => {
    const { add } = open();
    await fill('Susa', '', ' ');

    await fireEvent.click(screen.getByRole('button', { name: 'Add' }));

    expect(add).toHaveBeenCalledExactlyOnceWith({ name: 'Susa', lat: Number.NaN, lon: Number.NaN });
  });

  it("stays with the planner's message when it refuses the place", async () => {
    const refusing = vi.fn(async () => {
      throw new PlannerError('Latitude must be between -90 and 90', 422);
    });
    const { close } = open(refusing);
    await fill('Nowhere', '91', '6');

    await fireEvent.click(screen.getByRole('button', { name: 'Add' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Latitude must be between -90 and 90',
    );
    expect(close).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: 'Add' })).toBeEnabled();
  });

  it('adds one place when submitted twice while the first is in flight, and cannot be cancelled meanwhile', async () => {
    let finish: () => void = () => {};
    const slow = vi.fn(
      () => new Promise<undefined>((resolve) => (finish = () => resolve(undefined))),
    );
    open(slow);
    const form = screen.getByRole('form', { name: 'Enter coordinates' });

    await fireEvent.submit(form);
    await fireEvent.submit(form);

    expect(slow).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeDisabled();
    finish();
  });

  it('adds nothing on Cancel', async () => {
    const { add, close } = open();

    await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));

    expect(close).toHaveBeenCalledTimes(1);
    expect(add).not.toHaveBeenCalled();
  });
});
