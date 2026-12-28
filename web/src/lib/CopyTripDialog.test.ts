// Copy a trip (FR-1.1): the name is prefilled and selected, the dialog says what is copied and what is not, one POST
// makes the copy and hands it over; a refusal is told in the planner's words and the dialog stays open.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import CopyTripDialog from './CopyTripDialog.svelte';

const TRIP = { id: 'p 1', name: 'Sardinia loop' };

function open(status: number, body: unknown) {
  const fetchStub = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(
    async () => new Response(JSON.stringify(body), { status }),
  );
  vi.stubGlobal('fetch', fetchStub);
  const onclose = vi.fn();
  const oncopied = vi.fn();
  render(CopyTripDialog, { props: { project: TRIP, onclose, oncopied } });
  const field = screen.getByLabelText<HTMLInputElement>('Name of the copy');
  return { fetchStub, onclose, oncopied, field };
}

afterEach(() => vi.unstubAllGlobals());

describe('the copy dialog', () => {
  it('offers a name, selected and focused, and says that plans are not copied', () => {
    const { field } = open(201, {});

    expect(screen.getByRole('dialog', { name: 'Copy "Sardinia loop"' })).toBeInTheDocument();
    expect(field).toHaveValue('Sardinia loop (copy)');
    expect(field).toHaveFocus();
    expect([field.selectionStart, field.selectionEnd]).toEqual([0, field.value.length]);
    expect(screen.getByText(/Plans and stints are not copied/)).toBeInTheDocument();
  });

  it('copies the trip under the name typed and hands the copy over', async () => {
    const copy = { id: 'p2', name: 'Sardinia short' };
    const { fetchStub, oncopied, field } = open(201, copy);

    await fireEvent.input(field, { target: { value: 'Sardinia short' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Copy trip' }));

    await waitFor(() => expect(oncopied).toHaveBeenCalledWith(copy));
    expect(fetchStub).toHaveBeenCalledTimes(1);
    const [url, init] = fetchStub.mock.calls[0];
    expect([url, init?.method]).toEqual(['/api/projects/p%201/copies', 'POST']);
    expect(JSON.parse(String(init?.body))).toEqual({ name: 'Sardinia short' });
  });

  it('tells a refusal in the words of the planner and stays open', async () => {
    const { oncopied } = open(422, {
      code: 'validation_error',
      message: 'Give the project a name',
    });

    await fireEvent.click(screen.getByRole('button', { name: 'Copy trip' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Give the project a name');
    expect(oncopied).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: 'Copy trip' })).toBeEnabled();
  });

  it('copies nothing on Cancel', async () => {
    const { fetchStub, onclose } = open(201, {});

    await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));

    expect(onclose).toHaveBeenCalledOnce();
    expect(fetchStub).not.toHaveBeenCalled();
  });
});
