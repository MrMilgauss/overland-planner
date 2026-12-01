// A trail's details (D399, owner sketch D402): one dialog, three tabs. Trail: Length (and Loop), Climb ("+441 / -558
// m" or "n/a"), Driven (in the reverse dialog's words), Estimate ("2h17" or "3h00, set by you; estimate 2h17"), File;
// then Name, Difficulty (the five D390 words), My duration, Notes; "Reverse direction…", Cancel, Save. Save sends one
// PATCH with only the changed fields; Cancel calls nothing. Warnings: each with Dismiss. History: newest first. A 409
// `direction_changed` of a reverse reads the details again.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import TrackDetailsDialog from './TrackDetailsDialog.svelte';
import { PlannerError, type ItemDetails } from './api';

const ASSIETTA: ItemDetails = {
  id: 't1',
  type: 'track',
  name: "Strada dell'Assietta",
  included: true,
  anchor: null,
  location: null,
  entry: { lat: 45.1, lon: 7.0 },
  exit: { lat: 45.0, lon: 6.9 },
  length_m: 34_200,
  notes: null,
  warnings: [],
  difficulty: null,
  duration_override_min: null,
  estimated_min: 137,
  elevation_gain_m: 441,
  elevation_loss_m: 558,
  loop: false,
  direction_version: 1,
  source_file_name: 'assietta.gpx',
  segment_label: 'track 1, segment 1',
  history: [],
  orientation: {
    entry_side: 'north-east',
    exit_side: 'south-west',
    entry_height_m: 1650,
    exit_height_m: 1530,
    turning: null,
  },
};

function draw(item: Partial<ItemDetails> = {}, reloaded?: Partial<ItemDetails>) {
  const first = { ...ASSIETTA, ...item };
  const calls = {
    load: vi.fn(async () => first),
    save: vi.fn(async () => {}),
    reverse: vi.fn(async () => {}),
    dismiss: vi.fn(async () => {}),
    onchanged: vi.fn(),
    onclose: vi.fn(),
  };
  if (reloaded)
    calls.load.mockResolvedValueOnce(first).mockResolvedValue({ ...first, ...reloaded });
  render(TrackDetailsDialog, { props: calls });
  return calls;
}

const details = (): HTMLElement => screen.getByRole('dialog', { name: "Strada dell'Assietta" });
const fact = (label: string): string | null | undefined =>
  within(details()).getByText(label, { selector: 'dt' }).nextElementSibling?.textContent;
const opened = (): Promise<HTMLElement> =>
  screen.findByRole('dialog', { name: "Strada dell'Assietta" });
const press = (name: string | RegExp) =>
  fireEvent.click(within(details()).getByRole('button', { name }));
const tab = (name: string) => fireEvent.click(within(details()).getByRole('tab', { name }));

describe('Trail details: the Trail tab', () => {
  it('states length, climb, the direction in the reverse dialog words, the estimate and the file', async () => {
    draw();

    await waitFor(() => expect(fact('Length')).toBe('34.2 km'));
    expect(fact('Climb')).toBe('+441 / -558 m');
    expect(fact('Driven')).toBe(
      'FROM the north-east end (1,650 m) TO the south-west end (1,530 m)',
    );
    expect(fact('Estimate')).toBe('2h17');
    expect(fact('File')).toBe('assietta.gpx, track 1, segment 1');
    expect(screen.getByRole('tab', { name: 'Trail' })).toHaveAttribute('aria-selected', 'true');
  });

  it.each([
    [{ elevation_gain_m: 1210, elevation_loss_m: 850 }, 'Climb', '+1,210 / -850 m'],
    [{ elevation_gain_m: null, elevation_loss_m: null }, 'Climb', 'n/a'],
    [{ duration_override_min: 180 }, 'Estimate', '3h00, set by you; estimate 2h17'],
    [{ length_m: 1_204_500, loop: true }, 'Length', '1,204.5 km · Loop'],
  ])('%j reads %s "%s"', async (item, label, text) => {
    draw(item);

    await waitFor(() => expect(fact(label)).toBe(text));
  });

  it('offers the five difficulty words and says an empty duration uses the estimate', async () => {
    draw({ difficulty: 4 });

    const difficulty = await within(await opened()).findByLabelText('Difficulty');
    expect([...difficulty.querySelectorAll('option')].map((o) => o.textContent)).toEqual([
      'Not set',
      '1 Easy',
      '2 Moderate',
      '3 Hard',
      '4 Very hard',
      '5 Extreme',
    ]);
    expect(difficulty).toHaveValue('4');
    expect(within(details()).getByLabelText('My duration')).toHaveAccessibleDescription(
      'Empty: the estimate is used',
    );
  });
});

describe('Trail details: Save and Cancel', () => {
  it('Save sends one change with only the fields changed, then tells the page and closes', async () => {
    const { save, onchanged, onclose } = draw({ duration_override_min: 90, notes: 'old' });
    const name = await within(await opened()).findByLabelText('Name');

    await fireEvent.input(name, { target: { value: 'Assietta alta' } });
    await fireEvent.change(within(details()).getByLabelText('Difficulty'), {
      target: { value: '4' },
    });
    await fireEvent.input(within(details()).getByLabelText('My duration'), {
      target: { value: '3:00' },
    });
    await fireEvent.input(within(details()).getByLabelText('Notes'), {
      target: { value: 'old' },
    });
    await press('Save');

    await waitFor(() => expect(onclose).toHaveBeenCalledOnce());
    expect(save).toHaveBeenCalledExactlyOnceWith({
      name: 'Assietta alta',
      difficulty: 4,
      duration_override_min: 180,
    });
    expect(onchanged).toHaveBeenCalledOnce();
  });

  it('an emptied duration and notes are sent as cleared', async () => {
    const { save } = draw({ duration_override_min: 90, notes: 'ford at km 12' });
    await within(await opened()).findByLabelText('Name');

    await fireEvent.input(within(details()).getByLabelText('My duration'), {
      target: { value: '' },
    });
    await fireEvent.input(within(details()).getByLabelText('Notes'), { target: { value: '' } });
    await press('Save');

    await waitFor(() =>
      expect(save).toHaveBeenCalledExactlyOnceWith({ duration_override_min: null, notes: null }),
    );
  });

  it('Save with nothing changed and Cancel call nothing', async () => {
    const { save, onchanged, onclose } = draw();
    await within(await opened()).findByLabelText('Name');

    await press('Save');
    await press('Cancel');

    expect(save).not.toHaveBeenCalled();
    expect(onchanged).not.toHaveBeenCalled();
    expect(onclose).toHaveBeenCalledTimes(2);
  });

  it('a duration that is not hours:minutes is told and nothing is sent', async () => {
    const { save, onclose } = draw();
    await within(await opened()).findByLabelText('Name');

    await fireEvent.input(within(details()).getByLabelText('My duration'), {
      target: { value: 'two hours' },
    });
    await press('Save');

    expect(within(details()).getByRole('alert')).toHaveTextContent(
      'Write the duration as hours:minutes, for example 2:30',
    );
    expect(save).not.toHaveBeenCalled();
    expect(onclose).not.toHaveBeenCalled();
  });

  it("a refusal stays in the dialog in the planner's words", async () => {
    const { save, onclose } = draw();
    save.mockRejectedValue(new PlannerError('Give the item a name', 422));
    await fireEvent.input(await within(await opened()).findByLabelText('Name'), {
      target: { value: ' ' },
    });

    await press('Save');

    expect(await within(await opened()).findByRole('alert')).toHaveTextContent(
      'Give the item a name',
    );
    expect(onclose).not.toHaveBeenCalled();
  });
});

describe('Trail details: Warnings and History', () => {
  it('lists the warnings, each with Dismiss, which dismisses it and reads the details again', async () => {
    const warning = { id: 7, kind: 'jump', text: 'jump of 14.8 km between points 214 and 215' };
    const { dismiss, load, onchanged } = draw({ warnings: [warning] }, { warnings: [] });
    await within(await opened()).findByLabelText('Name');

    await tab('Warnings');
    const panel = within(details()).getByRole('tabpanel');
    expect(panel).toHaveTextContent(warning.text);
    await fireEvent.click(within(panel).getByRole('button', { name: 'Dismiss' }));

    expect(dismiss).toHaveBeenCalledExactlyOnceWith(7);
    await waitFor(() => expect(panel).toHaveTextContent('No warnings.'));
    expect(load).toHaveBeenCalledTimes(2);
    expect(onchanged).toHaveBeenCalledOnce();
  });

  it('lists the history newest first, with its time', async () => {
    draw({
      history: [
        {
          kind: 'merged',
          text: 'Made from 2 parts of via-del-sale.gpx',
          at: '2026-11-30T17:42:00Z',
        },
        { kind: 'reversed', text: 'Reversed on 30 Nov 2026, 18:05', at: '2026-11-30T18:05:00Z' },
      ],
    });
    await within(await opened()).findByLabelText('Name');

    await tab('History');

    const entries = within(within(details()).getByRole('tabpanel')).getAllByRole('listitem');
    expect(entries.map((e) => e.querySelector('.text')?.textContent)).toEqual([
      'Reversed on 30 Nov 2026, 18:05',
      'Made from 2 parts of via-del-sale.gpx',
    ]);
    expect(entries[0].querySelector('time')).toHaveAttribute('datetime', '2026-11-30T18:05:00Z');
  });
});

describe('Trail details: Reverse direction', () => {
  const reverseDialog = (): HTMLElement =>
    screen.getByRole('dialog', { name: "Reverse Strada dell'Assietta?" });

  it('Reverse reverses at the version shown, reads the details again and tells the page', async () => {
    const turned = {
      direction_version: 2,
      orientation: {
        ...ASSIETTA.orientation!,
        entry_side: 'south-west',
        exit_side: 'north-east',
        entry_height_m: 1530,
        exit_height_m: 1650,
      },
    };
    const { reverse, onchanged } = draw({}, turned);
    await within(await opened()).findByLabelText('Name');

    await press(/^Reverse direction/);
    await fireEvent.click(within(reverseDialog()).getByRole('button', { name: 'Reverse' }));

    expect(reverse).toHaveBeenCalledExactlyOnceWith(1);
    await waitFor(() =>
      expect(fact('Driven')).toBe(
        'FROM the south-west end (1,530 m) TO the north-east end (1,650 m)',
      ),
    );
    expect(screen.queryByRole('dialog', { name: /^Reverse/ })).toBeNull();
    expect(onchanged).toHaveBeenCalledOnce();
  });

  it('a 409 direction_changed reads the details again and keeps the reverse dialog with the reason', async () => {
    const turned = {
      direction_version: 2,
      orientation: {
        ...ASSIETTA.orientation!,
        entry_side: 'south-west',
        exit_side: 'north-east',
        entry_height_m: 1530,
        exit_height_m: 1650,
      },
    };
    const { reverse, load } = draw({}, turned);
    reverse.mockRejectedValue(
      new PlannerError(
        'This trail was reversed meanwhile; check its direction',
        409,
        'direction_changed',
      ),
    );
    await within(await opened()).findByLabelText('Name');

    await press(/^Reverse direction/);
    await fireEvent.click(within(reverseDialog()).getByRole('button', { name: 'Reverse' }));

    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
    expect(await within(reverseDialog()).findByRole('alert')).toHaveTextContent(
      'This trail was reversed meanwhile; check its direction',
    );
    expect(reverseDialog()).toHaveTextContent(
      "Strada dell'Assietta will be driven FROM the north-east end (1,650 m) TO the south-west end (1,530 m).",
    );
  });

  it('a failed reading after a reverse says it was reversed, closes the reverse dialog and tells the page', async () => {
    const { reverse, load, onchanged } = draw();
    load.mockRejectedValue(new PlannerError('Planner unreachable', 503));
    await within(await opened()).findByLabelText('Name');

    await press(/^Reverse direction/);
    await fireEvent.click(within(reverseDialog()).getByRole('button', { name: 'Reverse' }));

    expect(reverse).toHaveBeenCalledOnce();
    expect(await within(details()).findByRole('alert')).toHaveTextContent(
      'Reversed. Could not refresh the details: Planner unreachable',
    );
    expect(screen.queryByRole('dialog', { name: /^Reverse/ })).toBeNull();
    expect(onchanged).toHaveBeenCalledOnce();
  });

  it('a failed reading after a 409 direction_changed keeps the reason and says the details are not refreshed', async () => {
    const { reverse, load, onchanged } = draw();
    reverse.mockRejectedValue(
      new PlannerError('This trail was reversed meanwhile', 409, 'direction_changed'),
    );
    load.mockRejectedValue(new PlannerError('Planner unreachable', 503));
    await within(await opened()).findByLabelText('Name');

    await press(/^Reverse direction/);
    await fireEvent.click(within(reverseDialog()).getByRole('button', { name: 'Reverse' }));

    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
    expect(await within(reverseDialog()).findByRole('alert')).toHaveTextContent(
      'This trail was reversed meanwhile. Could not refresh the details: Planner unreachable',
    );
    expect(onchanged).not.toHaveBeenCalled();
  });

  it('Cancel in the reverse dialog sends nothing', async () => {
    const { reverse, onchanged } = draw();
    await within(await opened()).findByLabelText('Name');

    await press(/^Reverse direction/);
    await fireEvent.click(within(reverseDialog()).getByRole('button', { name: 'Cancel' }));

    expect(reverse).not.toHaveBeenCalled();
    expect(onchanged).not.toHaveBeenCalled();
    expect(fact('Driven')).toBe(
      'FROM the north-east end (1,650 m) TO the south-west end (1,530 m)',
    );
  });
});
