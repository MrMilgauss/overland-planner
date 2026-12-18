// The trip's list as the grid of one-line rows (D357, D343 sketch; was D283, D107, slice 04): TripList keeps the data,
// the filter, the Select state, the pending anchors and the calls; TripRow draws each row. The S and E discs with the
// pending-until-both rule for the anchors call, the in/out circle, the bin with its in-place question and its focus
// rules, one status icon by id, the toolbar of one line (or the bulk bar in its place), refusals on one alert line under
// the toolbar, read-only while planning.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); the rule is a closed table of the cases of
// "which anchors are saved" x "which choices are made", so it is table-driven.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import TripList from './TripList.svelte';
import { PlannerError, type Item } from './api';

function poi(name: string, overrides: Partial<Item> = {}): Item {
  return {
    id: name,
    type: 'poi',
    name,
    included: true,
    anchor: null,
    location: { lat: 45.0703, lon: 7.6869 },
    entry: null,
    exit: null,
    length_m: null,
    ...overrides,
  };
}

const assietta: Item = {
  id: 't1',
  type: 'track',
  name: "Strada dell'Assietta",
  included: false,
  anchor: null,
  location: null,
  entry: { lat: 45.056, lon: 7.041 },
  exit: { lat: 44.958, lon: 6.879 },
  length_m: 34_200,
};
function trail(name: string, overrides: Partial<Item> = {}): Item {
  return { ...assietta, id: name, name, included: true, ...overrides };
}
const HOME = poi('Casa Marco, Torino', { anchor: 'start_end' });
const ALPI: Item[] = [
  HOME,
  trail('Via del Sale', { included: false }),
  trail('Colle del Sommeiller'),
  trail('Jafferau loop'),
  poi('Briancon'),
  poi('Cuneo', { included: false }),
];

function row(name: string): HTMLElement {
  const item = screen.getByText(name, { selector: '.cut-name' }).closest('li');
  expect(item).not.toBeNull();
  return item as HTMLElement;
}
const button = (name: string): HTMLElement => screen.getByRole('button', { name });
const toolbar = (): HTMLElement => screen.getByRole('group', { name: 'Trip list tools' });
const names = (): string[] =>
  screen.getAllByRole('listitem').map((li) => li.querySelector('.cut-name')?.textContent ?? '');

/** Each place's S and E discs: pressed, and half filled (pending). */
function discs(place: string): string[] {
  return (['Start', 'End'] as const).flatMap((role) => {
    const disc = button(`${role}: ${place}`);
    if (disc.getAttribute('aria-pressed') !== 'true') return [];
    return disc.dataset.pending === 'true' ? [role, 'not saved yet'] : [role];
  });
}

describe('Trip list', () => {
  it('lists every place and trail of the trip with its type tag, one row each', () => {
    render(TripList, { props: { items: [poi('Briancon'), assietta] } });

    const list = screen.getByRole('list', { name: 'Your trip' });
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect(within(row('Briancon')).getByRole('img', { name: 'Place' })).toBeInTheDocument();
    expect(
      within(row("Strada dell'Assietta")).getByRole('img', { name: 'Trail' }),
    ).toBeInTheDocument();
  });

  it('says so when the trip has nothing yet', () => {
    render(TripList, { props: { items: [] } });

    expect(screen.getByText(/no trails or places yet/i)).toBeInTheDocument();
    expect(screen.queryByRole('listitem')).not.toBeInTheDocument();
  });

  it.each([
    ['start_end', ['Start', 'End']],
    ['start', ['Start']],
    ['end', ['End']],
    [null, []],
  ] as const)('fills the discs of a place saved as %s: %j', (anchor, expected) => {
    render(TripList, { props: { items: [poi('Torino', { anchor })] } });

    expect(discs('Torino')).toEqual(expected);
  });

  it('there is no ⋯ menu and no Exclude it any more', () => {
    render(TripList, { props: { items: ALPI, unreachedIds: ['Briancon'] } });

    expect(screen.queryByRole('button', { name: /^Actions for/ })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Exclude it' })).toBeNull();
    expect(screen.queryByRole('switch')).toBeNull();
  });

  it('draws no row button and offers no Select while the trip is planned (read-only)', () => {
    render(TripList, { props: { items: ALPI, readonly: true } });

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
    expect(screen.getAllByRole('listitem')).toHaveLength(ALPI.length);
  });

  describe('the bin', () => {
    async function confirm(name: string): Promise<void> {
      await fireEvent.click(button(`Remove ${name}`));
      await fireEvent.click(button(`Remove ${name}: yes`));
    }

    it('asks first, in place, and calls the planner once on yes', async () => {
      const onremove = vi.fn(async () => {});
      render(TripList, { props: { items: [assietta, poi('Torino')], onremove } });

      await fireEvent.click(button("Remove Strada dell'Assietta"));
      expect(within(row("Strada dell'Assietta")).getByText('Remove?')).toBeInTheDocument();
      expect(onremove).not.toHaveBeenCalled();
      await fireEvent.click(button("Remove Strada dell'Assietta: yes"));

      await waitFor(() => expect(onremove).toHaveBeenCalledExactlyOnceWith(assietta));
    });

    it.each([
      ['the next row', ['A', 'B', 'C'], 'B', 'Remove C'],
      ['the previous row, at the end', ['A', 'B', 'C'], 'C', 'Remove B'],
      ['the heading, when none is left', ['A'], 'A', null],
    ])('after a removal the focus goes to the bin of %s', async (_, all, removed, expected) => {
      let items = all.map((name) => poi(name));
      const { rerender } = render(TripList, {
        props: {
          items,
          onremove: async (item: Item) => {
            items = items.filter((i) => i.id !== item.id);
            await rerender({ items });
          },
        },
      });

      await confirm(removed);

      const target = expected
        ? button(expected)
        : screen.getByRole('heading', { name: 'Your trip' });
      await waitFor(() => expect(target).toHaveFocus());
    });

    it("tells the planner's refusal on the alert line under the toolbar and keeps the item", async () => {
      const onremove = vi.fn(async () => {
        throw new PlannerError('The trip is being planned.', 409);
      });
      render(TripList, { props: { items: [poi('Torino')], onremove } });

      await confirm('Torino');

      const alert = await screen.findByRole('alert');
      expect(alert).toHaveTextContent('Torino: The trip is being planned.');
      expect(alert.closest('li')).toBeNull();
      expect(toolbar().nextElementSibling).toBe(alert);
      expect(row('Torino')).toBeInTheDocument();
    });
  });

  describe('the anchors call waits until both are chosen', () => {
    const A = 'Susa';
    const B = 'Briancon';
    const C = 'Aosta';
    type Choice = [string, 'Start' | 'End'];
    // [saved, choices in order, the one anchors call expected (start, end) or none, discs of the first choice's place]
    const CASES: [string, Item[], Choice[], [string, string] | null, string[]][] = [
      [
        'start first, nothing saved',
        [poi(A), poi(B)],
        [[A, 'Start']],
        null,
        ['Start', 'not saved yet'],
      ],
      ['end first, nothing saved', [poi(A), poi(B)], [[B, 'End']], null, ['End', 'not saved yet']],
      [
        'start then end',
        [poi(A), poi(B)],
        [
          [A, 'Start'],
          [B, 'End'],
        ],
        [A, B],
        [],
      ],
      [
        'end then start',
        [poi(A), poi(B)],
        [
          [B, 'End'],
          [A, 'Start'],
        ],
        [A, B],
        [],
      ],
      [
        'same place as start and end',
        [poi(A)],
        [
          [A, 'Start'],
          [A, 'End'],
        ],
        [A, A],
        [],
      ],
      ['end with a start saved', [poi(A, { anchor: 'start' }), poi(B)], [[B, 'End']], [A, B], []],
      [
        'a new start with both saved',
        [poi(A, { anchor: 'start' }), poi(B, { anchor: 'end' }), poi(C)],
        [[C, 'Start']],
        [C, B],
        [],
      ],
      [
        'a new end with start_end saved',
        [poi(A, { anchor: 'start_end' }), poi(B)],
        [[B, 'End']],
        [A, B],
        [],
      ],
    ];

    it.each(CASES)('%s', async (_name, items, choices, call, firstDiscs) => {
      const onanchors = vi.fn(async () => true);
      render(TripList, { props: { items, onanchors } });

      for (const [place, role] of choices) await fireEvent.click(button(`${role}: ${place}`));

      if (call) await waitFor(() => expect(onanchors).toHaveBeenCalledExactlyOnceWith(...call));
      else {
        expect(onanchors).not.toHaveBeenCalled();
        expect(discs(choices[0][0])).toEqual(firstDiscs);
      }
    });

    it('keeps the choice, still not saved, when the planner refuses it', async () => {
      const onanchors = vi.fn(async () => false);
      render(TripList, { props: { items: [poi(A), poi(B)], onanchors } });

      await fireEvent.click(button(`Start: ${A}`));
      await fireEvent.click(button(`End: ${B}`));

      await waitFor(() => expect(onanchors).toHaveBeenCalledTimes(1));
      expect(discs(A)).toEqual(['Start', 'not saved yet']);
      expect(discs(B)).toEqual(['End', 'not saved yet']);
    });

    it('a place chosen as Start and not saved yet has the lock already, the focus kept on its disc', async () => {
      render(TripList, {
        props: { items: [poi(A, { included: false }), poi(B)], onanchors: vi.fn(async () => true) },
      });

      await fireEvent.click(button(`Start: ${A}`));

      expect(button(`${A}: always in the plan`)).toHaveAttribute('aria-disabled', 'true');
      expect(screen.queryByRole('button', { name: `In plan: ${A}` })).toBeNull();
      expect(button(`In plan: ${B}`)).toBeInTheDocument();
      await waitFor(() => expect(button(`Start: ${A}`)).toHaveFocus());
    });
  });
});

describe('Trip list: what counts (slice 04, the grid)', () => {
  it.each([
    ['All 6', ALPI.map((i) => i.name), '4 of 6 in plan'],
    [
      'Trails 3',
      ['Via del Sale', 'Colle del Sommeiller', 'Jafferau loop'],
      '2 of 3 trails in plan',
    ],
    ['Places 3', ['Casa Marco, Torino', 'Briancon', 'Cuneo'], '2 of 3 places in plan'],
  ])(
    'the filter "%s" shows only its rows, with its count in the toolbar',
    async (choice, shown, count) => {
      render(TripList, { props: { items: ALPI } });
      expect(within(toolbar()).getByRole('radio', { name: 'All 6' })).toBeChecked();

      await fireEvent.click(screen.getByRole('radio', { name: choice }));

      expect(names()).toEqual(shown);
      expect(within(toolbar()).getByText(count)).toBeInTheDocument();
    },
  );

  it('gives every row but the Start/End an in/out circle with its state; the anchor has the lock', () => {
    render(TripList, { props: { items: ALPI, onswitch: vi.fn() } });

    expect(screen.queryByRole('button', { name: `In plan: ${HOME.name}` })).toBeNull();
    expect(button(`${HOME.name}: always in the plan`)).toBeInTheDocument();
    expect(
      ALPI.slice(1).map((item) => [
        item.name,
        button(`In plan: ${item.name}`).getAttribute('aria-pressed'),
      ]),
    ).toEqual([
      ['Via del Sale', 'false'],
      ['Colle del Sommeiller', 'true'],
      ['Jafferau loop', 'true'],
      ['Briancon', 'true'],
      ['Cuneo', 'false'],
    ]);
  });

  it.each([
    ['Colle del Sommeiller', false],
    ['Via del Sale', true],
  ])('pressing the circle of %s asks the planner for included=%s', async (name, included) => {
    const onswitch = vi.fn(async () => {});
    render(TripList, { props: { items: ALPI, onswitch } });

    await fireEvent.click(button(`In plan: ${name}`));

    await waitFor(() =>
      expect(onswitch).toHaveBeenCalledExactlyOnceWith(
        ALPI.find((i) => i.name === name),
        included,
      ),
    );
  });

  it("tells the planner's refusal of a change on one alert line naming the item, under the toolbar", async () => {
    const onswitch = vi.fn(async () => {
      throw new PlannerError('That item is no longer in the trip.', 404);
    });
    render(TripList, { props: { items: ALPI, onswitch } });

    await fireEvent.click(button('In plan: Briancon'));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Briancon: That item is no longer in the trip.');
    expect(toolbar().nextElementSibling).toBe(alert);
    expect(screen.getAllByRole('alert')).toHaveLength(1);
  });

  describe('Select', () => {
    const tick = (name: string): Promise<boolean> =>
      fireEvent.click(screen.getByRole('checkbox', { name: `Select ${name}` }));

    it('ticks only rows that are not the Start/End, of the filter chosen before; the bulk bar takes the toolbar', async () => {
      render(TripList, { props: { items: ALPI, onmany: vi.fn() } });
      await fireEvent.click(button('Select'));

      expect(within(row(HOME.name)).queryByRole('checkbox')).not.toBeInTheDocument();
      expect(within(row(HOME.name)).getByRole('img', { name: 'Place' })).toBeInTheDocument();
      expect(within(toolbar()).queryByRole('radiogroup')).toBeNull();
      await tick('Briancon');
      await tick('Jafferau loop');

      expect(screen.getByRole('checkbox', { name: 'Select Briancon' })).toBeChecked();
      expect(within(toolbar()).getByText('2 selected')).toBeInTheDocument();
      await fireEvent.click(button('Done'));
      await fireEvent.click(screen.getByRole('radio', { name: 'Trails 3' }));
      await fireEvent.click(button('Select'));
      expect(screen.getAllByRole('checkbox').map((box) => box.getAttribute('aria-label'))).toEqual([
        'Select Via del Sale',
        'Select Colle del Sommeiller',
        'Select Jafferau loop',
      ]);
    });

    it.each([
      ['Exclude', false, '2 excluded'],
      ['Include', true, '2 included'],
    ] as const)(
      '"%s" sends the ticked items at once, and the bulk bar in the toolbar says so until Done',
      async (action, included, outcome) => {
        const onmany = vi.fn(async () => {});
        render(TripList, { props: { items: ALPI, onmany } });
        await fireEvent.click(button('Select'));
        expect(within(toolbar()).queryByRole('radio')).toBeNull();
        await tick('Colle del Sommeiller');
        await tick('Via del Sale');

        await fireEvent.click(button(action));

        await waitFor(() =>
          expect(onmany).toHaveBeenCalledExactlyOnceWith(
            ['Via del Sale', 'Colle del Sommeiller'],
            included,
          ),
        );
        expect(await within(toolbar()).findByText(outcome)).toBeInTheDocument();
        expect(screen.queryByRole('checkbox', { checked: true })).not.toBeInTheDocument();
        await fireEvent.click(button('Done'));
        expect(screen.queryByText(outcome)).not.toBeInTheDocument();
        expect(screen.queryByRole('checkbox')).not.toBeInTheDocument();
        expect(within(toolbar()).getByRole('button', { name: 'Select' })).toBeInTheDocument();
      },
    );

    it("tells the planner's refusal on the alert line and keeps the ticks", async () => {
      const onmany = vi.fn(async () => {
        throw new PlannerError('The trip is being planned.', 409);
      });
      render(TripList, { props: { items: ALPI, onmany } });
      await fireEvent.click(button('Select'));
      await tick('Briancon');

      await fireEvent.click(button('Exclude'));

      expect(await screen.findByRole('alert')).toHaveTextContent('The trip is being planned.');
      expect(screen.getByRole('checkbox', { name: 'Select Briancon' })).toBeChecked();
    });

    it('counts and sends only ticked items still in the trip and not Start or End, and forgets the others', async () => {
      const onmany = vi.fn(async () => {});
      const { rerender } = render(TripList, { props: { items: ALPI, onmany } });
      await fireEvent.click(button('Select'));
      await tick('Colle del Sommeiller');
      await tick('Jafferau loop');
      await tick('Briancon');

      // Meanwhile Colle del Sommeiller is removed and Briancon becomes the End.
      const changed = ALPI.filter((i) => i.name !== 'Colle del Sommeiller').map((i) =>
        i.name === 'Briancon' ? { ...i, anchor: 'end' as const } : i,
      );
      await rerender({ items: changed });
      expect(screen.getByText('1 selected')).toBeInTheDocument();
      await fireEvent.click(button('Exclude'));
      await waitFor(() => expect(onmany).toHaveBeenCalledExactlyOnceWith(['Jafferau loop'], false));

      // Back as before: neither comes back ticked.
      await rerender({ items: ALPI });
      expect(
        screen.getByRole('checkbox', { name: 'Select Colle del Sommeiller' }),
      ).not.toBeChecked();
      expect(screen.getByRole('checkbox', { name: 'Select Briancon' })).not.toBeChecked();
    });

    it('keeps the focus on a control that stays: the first tick box, Done, Select', async () => {
      render(TripList, { props: { items: ALPI, onmany: vi.fn(async () => {}) } });

      await fireEvent.click(button('Select'));
      await waitFor(() =>
        expect(screen.getByRole('checkbox', { name: 'Select Via del Sale' })).toHaveFocus(),
      );

      await tick('Via del Sale');
      await fireEvent.click(button('Exclude'));
      await screen.findByText('1 excluded');
      await waitFor(() => expect(button('Done')).toHaveFocus());

      await fireEvent.click(button('Done'));
      await waitFor(() => expect(button('Select')).toHaveFocus());
    });
  });
});

describe('Trip list: Merge in the bulk bar (D399)', () => {
  const sale1 = trail('Via del Sale · part 1', {
    source_file_name: 'via-del-sale.gpx',
    segment_label: 'track 1, segment 1',
  });
  const sale2 = trail('Via del Sale · part 2', {
    source_file_name: 'via-del-sale.gpx',
    segment_label: 'track 1, segment 2',
  });
  const PARTS: Item[] = [HOME, sale1, sale2, poi('Briancon')];
  const tick = (name: string): Promise<boolean> =>
    fireEvent.click(screen.getByRole('checkbox', { name: `Select ${name}` }));

  it.each([
    [[], true],
    [['Via del Sale · part 1'], true],
    [['Via del Sale · part 1', 'Briancon'], true],
    [['Via del Sale · part 2', 'Via del Sale · part 1'], false],
  ])('with %j ticked Merge is disabled: %s (places are not counted)', async (names, disabled) => {
    render(TripList, { props: { items: PARTS, onmany: vi.fn(), onmerge: vi.fn() } });
    await fireEvent.click(button('Select'));
    for (const name of names) await tick(name);

    const merge = within(toolbar()).getByRole('button', { name: 'Merge' });
    if (disabled) expect(merge).toBeDisabled();
    else expect(merge).toBeEnabled();
    expect(
      within(toolbar())
        .getAllByRole('button')
        .map((b) => b.textContent),
    ).toEqual(['Merge', 'Exclude', 'Include', 'Done']);
  });

  it('opens the merge dialog with the ticked trails only, and merges them in the order of the file', async () => {
    const onmerge = vi.fn(async () => {});
    render(TripList, { props: { items: PARTS, onmany: vi.fn(), onmerge } });
    await fireEvent.click(button('Select'));
    await tick('Via del Sale · part 2');
    await tick('Briancon');
    await tick('Via del Sale · part 1');
    await fireEvent.click(within(toolbar()).getByRole('button', { name: 'Merge' }));

    const dialog = screen.getByRole('dialog', { name: 'Merge 2 parts into one trail' });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Merge' }));
    expect(onmerge).toHaveBeenCalledWith([sale1.id, sale2.id]);
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  });
});

describe('Trip list: one status icon', () => {
  // Two places share a name: only the one whose id the run names is marked.
  const island = poi('Isola del Giglio', { id: 'giglio-1' });
  const namesake = poi('Isola del Giglio', { id: 'giglio-2' });
  const statuses = (): string[][] =>
    screen.getAllByRole('listitem').map((li) =>
      within(li)
        .queryAllByRole('img')
        .map((img) => img.getAttribute('aria-label') ?? '')
        .filter((label) => label !== 'Place' && label !== 'Trail'),
    );

  it.each([
    {
      case: 'a place outside',
      outsideIds: ['Chefchaouen'],
      expected: [['Outside the road map'], [], []],
    },
    { case: 'a trail outside', outsideIds: ['t1'], expected: [[], [], ['Outside the road map']] },
    { case: 'nothing outside (or the map unknown)', outsideIds: [], expected: [[], [], []] },
  ])('$case: only those rows carry the icon, and every row stays', ({ outsideIds, expected }) => {
    render(TripList, {
      props: { items: [poi('Chefchaouen'), poi('Cadaques'), assietta], outsideIds },
    });

    expect(statuses()).toEqual(expected);
  });

  it('marks Not reached by id, over Outside the road map, only while in the plan', () => {
    const { unmount } = render(TripList, {
      props: {
        items: [poi('Aosta'), island, namesake],
        unreachedIds: ['giglio-1'],
        outsideIds: ['giglio-1', 'giglio-2'],
      },
    });
    expect(statuses()).toEqual([[], ['Not reached'], ['Outside the road map']]);
    unmount();

    render(TripList, {
      props: { items: [{ ...island, included: false }], unreachedIds: ['giglio-1'] },
    });
    expect(statuses()).toEqual([[]]);
  });
});

// A town the planner added (slice closest town): the list is read-only while the trip is planned, and this is its one
// exception. The bin of a planner row is drawn then, every other row still draws none, and the removal is handed up
// with the item exactly as it already is, so the page can choose the call from the mark.
describe('Trip list: a town the planner added', () => {
  const potes = { ...poi('Potes'), added_by_planner: true } as Item;

  it('draws the bin of the planner row alone while the trip is planned', () => {
    render(TripList, { props: { items: [HOME, poi('Briancon'), potes], readonly: true } });

    expect(screen.getAllByRole('button').map((one) => one.getAttribute('aria-label'))).toEqual([
      'Remove Potes',
    ]);
    expect(names()).toEqual(['Casa Marco, Torino', 'Briancon', 'Potes']);
  });

  it('hands the removal of the planner row up with that item', async () => {
    const onremove = vi.fn(async () => {});
    render(TripList, { props: { items: [poi('Briancon'), potes], readonly: true, onremove } });

    await fireEvent.click(button('Remove Potes'));
    await fireEvent.click(button('Remove Potes: yes'));

    await waitFor(() => expect(onremove).toHaveBeenCalledExactlyOnceWith(potes));
  });
});
