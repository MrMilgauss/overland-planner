// One row of the trip grid (D357): type tag (or the Select tick box), the cut name, one status icon, the in/out circle
// (or the anchor's lock), the S and E discs and the bin with its in-place "Remove?". Accessible names and tooltips
// exactly as D357; read-only draws no button but keeps the cells. The icons are TripIcons' inline SVG.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); each rule is a closed table of states.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import TripRow from './TripRow.svelte';
import TripIcons, { ICON_NAMES } from './TripIcons.svelte';
import type { Item } from './api';

const ANCHOR_LINE =
  'Start and End are always in the plan. Set another Start or End to exclude this one.';

const cuneo: Item = {
  id: 'p1',
  type: 'poi',
  name: 'Cuneo',
  included: true,
  anchor: null,
  location: { lat: 44.3845, lon: 7.5427 },
  entry: null,
  exit: null,
  length_m: null,
};
const sale: Item = {
  ...cuneo,
  id: 't1',
  type: 'track',
  name: 'Via del Sale',
  location: null,
  entry: { lat: 44.1, lon: 7.7 },
  exit: { lat: 44.0, lon: 7.6 },
  length_m: 40_000,
};

type Props = Partial<{
  item: Item;
  onopen: () => void;
  anchor: boolean;
  start: 'saved' | 'pending' | null;
  end: 'saved' | 'pending' | null;
  status: 'unreached' | 'outside' | null;
  readonly: boolean;
  selecting: boolean;
  ticked: boolean;
}>;

function draw(props: Props = {}) {
  const calls = {
    ontoggle: vi.fn(),
    onrole: vi.fn(),
    onremove: vi.fn(async () => true),
    ontick: vi.fn(),
  };
  render(TripRow, { props: { item: cuneo, ...calls, ...props } });
  return calls;
}

const button = (name: string): HTMLElement => screen.getByRole('button', { name });

describe('Trip row: the in/out circle and the lock', () => {
  it.each([
    [true, 'true', 'Exclude from the plan', false],
    [false, 'false', 'Include in the plan', true],
  ])(
    'included=%s: aria-pressed %s, tooltip "%s", name grey=%s; pressing asks for the change',
    async (included, pressed, tip, grey) => {
      const { ontoggle } = draw({ item: { ...cuneo, included } });
      const circle = button('In plan: Cuneo');

      expect(circle).toHaveAttribute('aria-pressed', pressed);
      expect(circle).toHaveAccessibleDescription(tip);
      expect(
        screen.getByText('Cuneo', { selector: '.cut-name' }).classList.contains('excluded'),
      ).toBe(grey);
      await fireEvent.click(circle);
      expect(ontoggle).toHaveBeenCalledOnce();
    },
  );

  it('an anchor has a focusable aria-disabled lock with the anchor line, and pressing it does nothing', async () => {
    const { ontoggle } = draw({ anchor: true, start: 'saved', end: 'saved' });
    const lock = button('Cuneo: always in the plan');

    expect(screen.queryByRole('button', { name: 'In plan: Cuneo' })).toBeNull();
    expect(lock).toHaveAttribute('aria-disabled', 'true');
    expect(lock).not.toBeDisabled();
    expect(lock).toHaveAccessibleDescription(ANCHOR_LINE);
    await fireEvent.click(lock);
    expect(ontoggle).not.toHaveBeenCalled();
  });
});

describe('Trip row: the S and E discs', () => {
  it.each([
    ['start', null, 'Start: Cuneo', 'false', 'Make this the start'],
    ['start', 'saved', 'Start: Cuneo', 'true', 'This is the start'],
    ['start', 'pending', 'Start: Cuneo', 'true', 'Start, not saved yet: choose an End too'],
    ['end', null, 'End: Cuneo', 'false', 'Make this the end'],
    ['end', 'saved', 'End: Cuneo', 'true', 'This is the end'],
    ['end', 'pending', 'End: Cuneo', 'true', 'End, not saved yet: choose a Start too'],
  ] as const)(
    'a place, %s %s: "%s" aria-pressed %s, tooltip "%s"',
    (role, state, name, pressed, tip) => {
      draw({ [role]: state });
      const disc = button(name);

      expect(disc).toHaveAttribute('aria-pressed', pressed);
      expect(disc).toHaveAccessibleDescription(tip);
      expect(disc.dataset.pending === 'true').toBe(state === 'pending');
    },
  );

  it("pressing a place's disc asks for that role", async () => {
    const { onrole } = draw();

    await fireEvent.click(button('End: Cuneo'));
    await fireEvent.click(button('Start: Cuneo'));

    expect(onrole.mock.calls).toEqual([['end'], ['start']]);
  });

  it('a trail has both discs aria-disabled with their reason, and pressing them does nothing', async () => {
    const { onrole } = draw({ item: sale });

    for (const [name, tip] of [
      ['Start: Via del Sale', 'Only a place can be the start'],
      ['End: Via del Sale', 'Only a place can be the end'],
    ]) {
      expect(button(name)).toHaveAttribute('aria-disabled', 'true');
      expect(button(name)).toHaveAccessibleDescription(tip);
      await fireEvent.click(button(name));
    }
    expect(onrole).not.toHaveBeenCalled();
  });
});

const JUMP =
  'jump of 14.8 km between points 214 and 215 - length includes this jump; fix the file and re-import';
const warned: Item = {
  ...sale,
  warnings: [
    { id: 1, kind: 'jump', text: JUMP },
    { id: 2, kind: 'single_point', text: 'second' },
  ],
};

const unwarned: Item = { ...sale, warnings: [] };

describe('Trip row: the status icon', () => {
  it.each([
    ['unreached', cuneo, ['Not reached']],
    ['outside', cuneo, ['Outside the road map']],
    [null, cuneo, []],
    ['unreached', warned, ['Not reached']],
    ['outside', warned, ['Outside the road map']],
    [null, warned, [`Check this: ${JUMP}`]],
    [null, unwarned, []],
  ] as const)('status %s of %o shows %j and no Exclude it button', (status, item, icons) => {
    draw({ status, item });

    expect(
      screen
        .queryAllByRole('img')
        .map((img) => img.getAttribute('aria-label'))
        .filter((label) => label !== 'Place' && label !== 'Trail'),
    ).toEqual(icons);
    expect(screen.queryByRole('button', { name: 'Exclude it' })).toBeNull();
  });

  it('the warning icon tells its first warning on hover, in the status cell of the one-line row', async () => {
    draw({ item: warned });

    const icon = screen.getByRole('img', { name: `Check this: ${JUMP}` });
    expect(icon.closest('[data-cell]')).toHaveAttribute('data-cell', 'status');
    await fireEvent.pointerEnter(icon, { pointerType: 'mouse' });
    expect(screen.getByText(`Check this: ${JUMP}`, { selector: '[role="tooltip"]' })).toBeVisible();
    expect(
      [...document.querySelectorAll('[data-cell]')].map((c) => c.getAttribute('data-cell')),
    ).toEqual(['type', 'name', 'status', 'inout', 'start', 'end', 'bin']);
  });
});

describe('Trip row: the name', () => {
  it('is a button that opens the details, on a click as on a tap', async () => {
    const onopen = vi.fn();
    render(TripRow, { props: { item: sale, onopen } });

    const name = screen.getByRole('button', { name: 'Via del Sale' });
    await fireEvent.click(name);
    await fireEvent.pointerDown(name, { pointerType: 'touch' });
    await fireEvent.click(name);

    expect(onopen).toHaveBeenCalledTimes(2);
    expect(document.querySelector('[role="tooltip"].tooltip')).toBeNull(); // a tap opens, it shows no tooltip
  });

  it('is plain text without a way to open the details (read-only)', () => {
    draw({ item: sale, readonly: true });

    expect(screen.queryByRole('button', { name: 'Via del Sale' })).toBeNull();
    expect(screen.getByText('Via del Sale', { selector: '.cut-name' })).toBeInTheDocument();
  });
});

describe('Trip row: the status tooltip', () => {
  const icon = (): HTMLElement => screen.getByRole('img', { name: 'Not reached' });
  const tip = (): HTMLElement | null =>
    screen.queryByText('Not reached', { selector: '[role="tooltip"]' });

  it.each([
    [
      'hover',
      (el: HTMLElement) => fireEvent.pointerEnter(el, { pointerType: 'mouse' }),
      (el: HTMLElement) => fireEvent.pointerLeave(el, { pointerType: 'mouse' }),
    ],
    ['focus', (el: HTMLElement) => fireEvent.focus(el), (el: HTMLElement) => fireEvent.blur(el)],
    ['tap', (el: HTMLElement) => fireEvent.click(el), (el: HTMLElement) => fireEvent.click(el)],
    [
      'tap, then a tap elsewhere',
      (el: HTMLElement) => fireEvent.click(el),
      () => fireEvent.pointerDown(document.body),
    ],
    [
      'focus, then Escape',
      (el: HTMLElement) => fireEvent.focus(el),
      () => fireEvent.keyDown(window, { key: 'Escape' }),
    ],
  ])('the icon is focusable and tells its meaning on %s, then hides it', async (_, open, close) => {
    draw({ status: 'unreached' });
    expect(icon()).toHaveAttribute('tabindex', '0');
    expect(tip()).toBeNull();

    await open(icon());
    expect(tip()).toBeInTheDocument();
    await close(icon());
    expect(tip()).toBeNull();
  });
});

describe('Trip row: the bin', () => {
  async function ask(): Promise<void> {
    await fireEvent.click(button('Remove Cuneo'));
  }

  it('shows "Remove?" with yes and Keep in place, the focus on Keep, and calls nothing yet', async () => {
    const { onremove } = draw();
    expect(button('Remove Cuneo')).toHaveAccessibleDescription('Remove from the trip');

    await ask();

    expect(screen.getByText('Remove?')).toBeInTheDocument();
    expect(button('Remove Cuneo: yes')).toBeInTheDocument();
    await waitFor(() => expect(button('Keep Cuneo')).toHaveFocus());
    expect(onremove).not.toHaveBeenCalled();
  });

  it.each([
    ['Keep', () => fireEvent.click(button('Keep Cuneo'))],
    ['Escape', () => fireEvent.keyDown(button('Keep Cuneo'), { key: 'Escape' })],
  ])('%s keeps the item and puts the focus back on the bin', async (_, keep) => {
    const { onremove } = draw();
    await ask();

    await keep();

    expect(screen.queryByText('Remove?')).toBeNull();
    await waitFor(() => expect(button('Remove Cuneo')).toHaveFocus());
    expect(onremove).not.toHaveBeenCalled();
  });

  it('yes calls the removal once, and a refused removal closes the question on the bin', async () => {
    const onremove = vi.fn(async () => false);
    render(TripRow, {
      props: { item: cuneo, ontoggle: vi.fn(), onrole: vi.fn(), ontick: vi.fn(), onremove },
    });
    await ask();

    await fireEvent.click(button('Remove Cuneo: yes'));

    expect(onremove).toHaveBeenCalledOnce();
    await waitFor(() => expect(button('Remove Cuneo')).toHaveFocus());
    expect(screen.queryByText('Remove?')).toBeNull();
  });
});

describe('Trip row: Select and read-only', () => {
  it.each([
    ['a row', {}, 'checkbox'],
    ['an anchor', { anchor: true, start: 'saved' as const }, 'tag'],
  ])('in Select mode %s has the %s in the type slot', async (_, props, expected) => {
    const { ontick } = draw({ selecting: true, ...props });

    expect(screen.queryByRole('img', { name: 'Place' }) !== null).toBe(expected === 'tag');
    const box = screen.queryByRole('checkbox', { name: 'Select Cuneo' });
    expect(box !== null).toBe(expected === 'checkbox');
    if (box) {
      await fireEvent.click(box);
      expect(ontick).toHaveBeenCalledOnce();
    }
  });

  it.each([{}, { anchor: true, start: 'saved' as const }])(
    'read-only draws no button and keeps every cell',
    (props) => {
      draw({ readonly: true, selecting: true, ...props });

      expect(screen.queryByRole('button')).toBeNull();
      expect(screen.queryByRole('checkbox')).toBeNull();
      expect(
        [...document.querySelectorAll('[data-cell]')].map((c) => c.getAttribute('data-cell')),
      ).toEqual(['type', 'name', 'status', 'inout', 'start', 'end', 'bin']);
    },
  );

  it('the type tag says Trail or Place', () => {
    draw({ item: sale });

    expect(screen.getByRole('img', { name: 'Trail' })).toBeInTheDocument();
  });
});

describe('Trip icons', () => {
  it.each(ICON_NAMES)('"%s" is an inline SVG hidden from assistive technology', (name) => {
    const { container } = render(TripIcons, { props: { name } });

    const svg = container.querySelector('svg');
    expect(svg).toHaveAttribute('aria-hidden', 'true');
    expect(svg?.getAttribute('data-icon')).toBe(name);
    expect(svg?.children.length).toBeGreaterThan(0);
  });
});

// A town the planner added (slice closest town): the row carries the mark, and while the trip is planned it is the
// one row with a button, the bin, because that is the only thing the owner may do with it. The in/out circle and
// the S and E discs are left out: the plan owns which towns it holds, and the Start and the End are the owner's own
// choice. Every other row of a planned trip still draws no button, which the read-only case above holds.
describe('Trip row: a town the planner added', () => {
  const potes = { ...cuneo, id: 'p9', name: 'Potes', added_by_planner: true } as Item;

  it('carries the mark and the bin alone while the trip is planned', () => {
    draw({ item: potes, readonly: true });

    expect(screen.getByText(/added by the planner/)).toBeInTheDocument();
    expect(button('Remove Potes')).toHaveAccessibleDescription('Remove from the trip');
    expect(screen.queryByRole('button', { name: 'In plan: Potes' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Start: Potes' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'End: Potes' })).toBeNull();
    expect(screen.queryByRole('switch')).toBeNull();
  });

  it('asks "Remove?" in place and hands the removal up once, on yes', async () => {
    const { onremove } = draw({ item: potes, readonly: true });

    await fireEvent.click(button('Remove Potes'));

    expect(screen.getByText('Remove?')).toBeInTheDocument();
    expect(onremove).not.toHaveBeenCalled();
    await fireEvent.click(button('Remove Potes: yes'));
    expect(onremove).toHaveBeenCalledOnce();
  });
});
