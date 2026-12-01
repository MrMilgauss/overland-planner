// The reverse dialog (D395, D401, owner sketch D402): "Reverse {name}?", the sentence "{name} will be driven FROM the
// {side} end ({height} m) TO the {side} end ({height} m). Your route will be out of date." (the compass side alone
// when an end has no height; a loop its new turning), the Today and After reversing boxes, Reverse / Cancel. Cancel
// calls nothing. The texts are pinned (D401) with en-GB thousands separators.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); the texts are a closed table.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import ReverseDialog from './ReverseDialog.svelte';
import type { ItemDetails, Orientation } from './api';

const DESCENT: Orientation = {
  entry_side: 'east',
  exit_side: 'west',
  entry_height_m: 1030,
  exit_height_m: 2800,
  turning: null,
};

function trail(name: string, orientation: Orientation | null): ItemDetails {
  return {
    id: 't1',
    type: 'track',
    name,
    included: true,
    anchor: null,
    location: null,
    entry: { lat: 45.072, lon: 6.885 },
    exit: { lat: 45.088, lon: 6.748 },
    length_m: 11_400,
    direction_version: 1,
    history: [],
    orientation,
  };
}

function draw(item: ItemDetails, problem = '') {
  const calls = { onreverse: vi.fn(async () => {}), oncancel: vi.fn() };
  render(ReverseDialog, { props: { item, problem, ...calls } });
  return calls;
}

const dialog = (): HTMLElement => screen.getByRole('dialog');
const box = (label: string): HTMLElement => within(dialog()).getByRole('group', { name: label });

describe('Reverse dialog: what it says', () => {
  it.each([
    [
      'both heights',
      'Colle del Jafferau descent',
      DESCENT,
      'Colle del Jafferau descent will be driven FROM the west end (2,800 m) TO the east end (1,030 m). Your route will be out of date.',
      'FROM the east end (1,030 m) TO the west end (2,800 m)',
      'FROM the west end (2,800 m) TO the east end (1,030 m)',
    ],
    [
      'no heights: the compass side only',
      'Maira-Varaita ridge',
      {
        ...DESCENT,
        entry_side: 'west',
        exit_side: 'east',
        entry_height_m: null,
        exit_height_m: null,
      },
      'Maira-Varaita ridge will be driven FROM the east end TO the west end. Your route will be out of date.',
      'FROM the west end TO the east end',
      'FROM the east end TO the west end',
    ],
    [
      'a loop: its new turning',
      'Jafferau loop',
      { ...DESCENT, entry_side: 'north', exit_side: 'north', turning: 'clockwise' } as Orientation,
      'Jafferau loop will be driven anticlockwise, starting and ending at the north end. Your route will be out of date.',
      'clockwise, starting and ending at the north end',
      'anticlockwise, starting and ending at the north end',
    ],
  ])('%s', (_, name, orientation, sentence, today, after) => {
    draw(trail(name, orientation));

    expect(dialog()).toHaveAccessibleName(`Reverse ${name}?`);
    expect(screen.getByText(sentence)).toBeInTheDocument();
    expect(box('Today')).toHaveTextContent(`Today ${today}`);
    expect(box('After reversing')).toHaveTextContent(`After reversing ${after}`);
    expect(dialog()).toHaveTextContent('The file you added stays as it was.');
  });

  it('names the ends by their coordinates when the file could not be read', () => {
    draw(trail('Colle del Jafferau descent', null));

    expect(
      screen.getByText(
        'Colle del Jafferau descent will be driven FROM 45.08800, 6.74800 TO 45.07200, 6.88500. Your route will be out of date.',
      ),
    ).toBeInTheDocument();
  });

  it("shows the planner's refusal in the dialog", () => {
    draw(trail('Colle del Jafferau descent', DESCENT), 'This trail was changed meanwhile.');

    expect(within(dialog()).getByRole('alert')).toHaveTextContent(
      'This trail was changed meanwhile.',
    );
  });
});

describe('Reverse dialog: its two buttons', () => {
  it('Cancel calls nothing but the closing', async () => {
    const { onreverse, oncancel } = draw(trail('Colle del Jafferau descent', DESCENT));

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Cancel' }));

    expect(oncancel).toHaveBeenCalledOnce();
    expect(onreverse).not.toHaveBeenCalled();
  });

  it('Reverse asks for the reverse once', async () => {
    const { onreverse, oncancel } = draw(trail('Colle del Jafferau descent', DESCENT));

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Reverse' }));

    expect(onreverse).toHaveBeenCalledOnce();
    expect(oncancel).not.toHaveBeenCalled();
  });
});
