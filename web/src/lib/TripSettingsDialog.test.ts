// The trip settings dialog (D389, D409, owner sketch D402): off-road speed, loop distance and gap warning, each with
// its one-line explanation; Save sends only what changed (the loop distance and the gap warning do not put the route
// out of date); a refusal is told under its own field and the dialog stays open; Cancel sends nothing.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); one example per dialog behaviour.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import TripSettingsDialog from './TripSettingsDialog.svelte';
import { PlannerError, type Project } from './api';

afterEach(cleanup);

const TRIP: Project = {
  id: 'p1',
  name: 'Alpi Occidentali giugno 2027',
  offroad_speed_kmh: 15,
  loop_distance_m: 200,
  jump_threshold_km: 5,
};

function open(save = vi.fn(async () => {}), loops = 3) {
  const onclose = vi.fn();
  render(TripSettingsDialog, { project: TRIP, loops, save, onclose });
  return { save, onclose };
}
const field = (label: RegExp): HTMLInputElement => screen.getByLabelText(label);
const SPEED = /^Off-road speed/;
const LOOP = /^A trail is a loop when its ends are within/;
const GAP = /^Warn about a gap between points longer than/;

describe('TripSettingsDialog', () => {
  it.each([
    [3, 'Default 200 m. 3 trails are loops now.'],
    [1, 'Default 200 m. 1 trail is a loop now.'],
  ])('shows the three settings with their explanations (%i loops)', (loops, loopHint) => {
    open(undefined, loops);
    expect(screen.getByRole('dialog')).toHaveAccessibleName('Trip settings');
    expect(field(SPEED)).toHaveValue('15');
    expect(field(SPEED)).toHaveAccessibleDescription(
      'Default 15 km/h. Sets the estimate of every trail.',
    );
    expect(field(LOOP)).toHaveValue('200');
    expect(field(LOOP)).toHaveAccessibleDescription(loopHint);
    expect(field(GAP)).toHaveValue('5');
    expect(field(GAP)).toHaveAccessibleDescription('Default 5 km. Checked when a file is added.');
  });

  it('saves only the settings changed, then closes', async () => {
    const { save, onclose } = open();
    await fireEvent.input(field(LOOP), { target: { value: '100' } });
    await fireEvent.input(field(GAP), { target: { value: '2' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(save).toHaveBeenCalledWith({ loop_distance_m: 100, jump_threshold_km: 2 });
    await waitFor(() => expect(onclose).toHaveBeenCalledTimes(1));
  });

  it.each([
    ['Loop distance must be 10 to 2,000 m', LOOP],
    ['Gap warning must be 0.5 to 100 km', GAP],
    ['Off-road speed must be more than 0 km/h', SPEED],
  ])('tells the refusal "%s" under its field and stays open', async (message, label) => {
    const refuse = vi.fn(async () => {
      throw new PlannerError(message, 422);
    });
    const { onclose } = open(refuse);
    await fireEvent.input(field(label), { target: { value: '0' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(field(label)).toHaveAccessibleErrorMessage(message));
    expect(onclose).not.toHaveBeenCalled();
  });

  it('Cancel sends nothing', async () => {
    const { save, onclose } = open();
    await fireEvent.input(field(LOOP), { target: { value: '100' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(save).not.toHaveBeenCalled();
    expect(onclose).toHaveBeenCalledTimes(1);
  });
});
