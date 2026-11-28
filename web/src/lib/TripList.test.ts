// The trip's list (D283, D107 items): one list of places and trails with Start and End tags, a row menu on places only
// ("Set as start", "Set as end") and the pending-until-both rule for the anchors call, read-only while planning; slice 04
// adds the filter, the count line, the "In plan" switch and Select mode.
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

function row(name: string): HTMLElement {
  const item = screen.getByText(name).closest('li');
  expect(item).not.toBeNull();
  return item as HTMLElement;
}

async function choose(place: string, choice: 'Set as start' | 'Set as end'): Promise<void> {
  await fireEvent.click(within(row(place)).getByRole('button', { name: `Actions for ${place}` }));
  await fireEvent.click(screen.getByRole('button', { name: choice }));
}

function tags(place: string): string[] {
  return ['Start', 'End', 'not saved yet'].filter((tag) =>
    within(row(place)).queryByText(tag, { exact: true }),
  );
}

describe('Trip list', () => {
  it("opens a place's actions as a disclosure and Escape closes it, back on its button", async () => {
    render(TripList, { props: { items: [poi('Briancon')], onanchors: async () => true } });
    const toggle = screen.getByRole('button', { name: 'Actions for Briancon' });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');

    await fireEvent.click(toggle);

    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    const options = document.getElementById(toggle.getAttribute('aria-controls') ?? '')!;
    expect(
      within(options)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim()),
    ).toEqual(['Set as start', 'Set as end', 'Remove']);
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    within(options).getByRole('button', { name: 'Set as end' }).focus();

    await fireEvent.keyDown(window, { key: 'Escape' });

    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(toggle).toHaveFocus();
  });

  it('lists every place and trail of the trip with its type', () => {
    render(TripList, { props: { items: [poi('Briancon'), assietta] } });

    const list = screen.getByRole('list', { name: 'Your trip' });
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect(within(row('Briancon')).getByText('Place')).toBeInTheDocument();
    expect(within(row("Strada dell'Assietta")).getByText('Trail')).toBeInTheDocument();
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
  ] as const)('tags a place saved as %s with %j', (anchor, expected) => {
    render(TripList, { props: { items: [poi('Torino', { anchor })] } });

    expect(tags('Torino')).toEqual(expected);
  });

  it('offers a trail only Remove, and a place Set as start, Set as end and Remove', async () => {
    render(TripList, {
      props: { items: [poi('Torino'), assietta], onanchors: vi.fn(), onremove: vi.fn() },
    });

    const menuOf = async (name: string): Promise<string[]> => {
      await fireEvent.click(within(row(name)).getByRole('button', { name: `Actions for ${name}` }));
      const toggle = within(row(name)).getByRole('button', { name: `Actions for ${name}` });
      return within(document.getElementById(toggle.getAttribute('aria-controls') ?? '')!)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim() ?? '');
    };

    expect(await menuOf("Strada dell'Assietta")).toEqual(['Remove']);
    await fireEvent.keyDown(window, { key: 'Escape' });
    expect(await menuOf('Torino')).toEqual(['Set as start', 'Set as end', 'Remove']);
  });

  it('offers no menu at all while the trip is planned (read-only)', () => {
    render(TripList, { props: { items: [poi('Torino'), assietta], readonly: true } });

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  describe('Remove', () => {
    async function openRemove(name: string): Promise<void> {
      await fireEvent.click(within(row(name)).getByRole('button', { name: `Actions for ${name}` }));
      await fireEvent.click(within(row(name)).getByRole('button', { name: 'Remove' }));
    }

    it('asks first, inside the menu, and calls the planner once on confirm', async () => {
      const onremove = vi.fn(async () => {});
      render(TripList, { props: { items: [assietta, poi('Torino')], onremove } });

      await openRemove("Strada dell'Assietta");

      expect(
        within(row("Strada dell'Assietta")).getByText(
          "Remove 'Strada dell'Assietta' from the trip?",
        ),
      ).toBeInTheDocument();
      expect(onremove).not.toHaveBeenCalled();
      await fireEvent.click(
        within(row("Strada dell'Assietta")).getByRole('button', { name: 'Remove' }),
      );

      await waitFor(() => expect(onremove).toHaveBeenCalledExactlyOnceWith(assietta));
    });

    it('does nothing on Cancel and goes back to the menu button', async () => {
      const onremove = vi.fn(async () => {});
      render(TripList, { props: { items: [poi('Torino')], onremove } });

      await openRemove('Torino');
      await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));

      expect(onremove).not.toHaveBeenCalled();
      expect(screen.queryByText(/from the trip\?/)).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Actions for Torino' })).toHaveFocus();
    });

    it("shows the planner's refusal next to the row and keeps the item", async () => {
      const onremove = vi.fn(async () => {
        throw new PlannerError('The trip is being planned.', 409);
      });
      render(TripList, { props: { items: [poi('Torino')], onremove } });

      await openRemove('Torino');
      await fireEvent.click(within(row('Torino')).getByRole('button', { name: 'Remove' }));

      expect(await within(row('Torino')).findByRole('alert')).toHaveTextContent(
        'The trip is being planned.',
      );
      expect(row('Torino')).toBeInTheDocument();
    });
  });

  describe('the anchors call waits until both are chosen', () => {
    const A = 'Susa';
    const B = 'Briancon';
    const C = 'Aosta';
    type Choice = [string, 'Set as start' | 'Set as end'];
    // [saved, choices in order, the one anchors call expected (start, end) or none, tags of the first choice's place]
    const CASES: [string, Item[], Choice[], [string, string] | null, string[]][] = [
      [
        'start first, nothing saved',
        [poi(A), poi(B)],
        [[A, 'Set as start']],
        null,
        ['Start', 'not saved yet'],
      ],
      [
        'end first, nothing saved',
        [poi(A), poi(B)],
        [[B, 'Set as end']],
        null,
        ['End', 'not saved yet'],
      ],
      [
        'start then end',
        [poi(A), poi(B)],
        [
          [A, 'Set as start'],
          [B, 'Set as end'],
        ],
        [A, B],
        [],
      ],
      [
        'end then start',
        [poi(A), poi(B)],
        [
          [B, 'Set as end'],
          [A, 'Set as start'],
        ],
        [A, B],
        [],
      ],
      [
        'same place as start and end',
        [poi(A)],
        [
          [A, 'Set as start'],
          [A, 'Set as end'],
        ],
        [A, A],
        [],
      ],
      [
        'end with a start saved',
        [poi(A, { anchor: 'start' }), poi(B)],
        [[B, 'Set as end']],
        [A, B],
        [],
      ],
      [
        'a new start with both saved',
        [poi(A, { anchor: 'start' }), poi(B, { anchor: 'end' }), poi(C)],
        [[C, 'Set as start']],
        [C, B],
        [],
      ],
      [
        'a new end with start_end saved',
        [poi(A, { anchor: 'start_end' }), poi(B)],
        [[B, 'Set as end']],
        [A, B],
        [],
      ],
    ];

    it.each(CASES)('%s', async (_name, items, choices, call, firstTags) => {
      const onanchors = vi.fn(async () => true);
      render(TripList, { props: { items, onanchors } });

      for (const [place, choice] of choices) await choose(place, choice);

      if (call) await waitFor(() => expect(onanchors).toHaveBeenCalledExactlyOnceWith(...call));
      else {
        expect(onanchors).not.toHaveBeenCalled();
        expect(tags(choices[0][0])).toEqual(firstTags);
      }
    });

    it('keeps the choice, still not saved, when the planner refuses it', async () => {
      const onanchors = vi.fn(async () => false);
      render(TripList, { props: { items: [poi(A), poi(B)], onanchors } });

      await choose(A, 'Set as start');
      await choose(B, 'Set as end');

      await waitFor(() => expect(onanchors).toHaveBeenCalledTimes(1));
      expect(tags(A)).toEqual(['Start', 'not saved yet']);
      expect(tags(B)).toEqual(['End', 'not saved yet']);
    });
  });

  it('says "Excluded" (no longer "Left out") on an item out of the plan, also read-only, and on no included row', () => {
    const items = [assietta, poi('Casa Marco, Torino'), poi('Rifugio', { included: false })];
    const { unmount } = render(TripList, { props: { items } });

    expect(within(row("Strada dell'Assietta")).getByText('Excluded')).toBeInTheDocument();
    expect(within(row('Rifugio')).getByText('Excluded')).toBeInTheDocument();
    expect(within(row('Casa Marco, Torino')).queryByText('Excluded')).not.toBeInTheDocument();
    expect(screen.queryByText('Left out')).not.toBeInTheDocument();
    unmount();

    render(TripList, { props: { items, readonly: true } });
    expect(within(row('Rifugio')).getByText('Excluded')).toBeInTheDocument();
  });
});

// Slice 04 (US-07a, D329, D332): the filter, the count line, the "In plan" switch, the anchor line and Select mode.
const HOME = poi('Casa Marco, Torino', { anchor: 'start_end' });
function trail(name: string, overrides: Partial<Item> = {}): Item {
  return { ...assietta, id: name, name, included: true, ...overrides };
}
const ALPI: Item[] = [
  HOME,
  trail('Via del Sale', { included: false }),
  trail('Colle del Sommeiller'),
  trail('Jafferau loop'),
  poi('Briancon'),
  poi('Cuneo', { included: false }),
];
const ANCHOR_LINE =
  'Start and End are always in the plan. Set another Start or End to exclude this one.';

const names = (): string[] =>
  screen.getAllByRole('listitem').map((li) => li.querySelector('.name')?.textContent ?? '');

describe('Trip list: what counts (slice 04)', () => {
  it.each([
    ['All 6', ALPI.map((i) => i.name), '4 of 6 in the plan'],
    [
      'Trails 3',
      ['Via del Sale', 'Colle del Sommeiller', 'Jafferau loop'],
      '2 of 3 trails in the plan',
    ],
    ['Places 3', ['Casa Marco, Torino', 'Briancon', 'Cuneo'], '2 of 3 places in the plan'],
  ])('the filter "%s" shows only its rows, with its count line', async (choice, shown, count) => {
    render(TripList, { props: { items: ALPI } });
    expect(screen.getByRole('radio', { name: 'All 6' })).toBeChecked();

    await fireEvent.click(screen.getByRole('radio', { name: choice }));

    expect(names()).toEqual(shown);
    expect(screen.getByText(count)).toBeInTheDocument();
  });

  it('gives every row but the Start/End an "In plan" switch with its state; the anchor row has the anchor line', () => {
    render(TripList, { props: { items: ALPI, onswitch: vi.fn() } });

    expect(within(row(HOME.name)).queryByRole('switch')).not.toBeInTheDocument();
    expect(within(row(HOME.name)).getByText(ANCHOR_LINE)).toBeInTheDocument();
    const states = ALPI.slice(1).map((item) => {
      const toggle = within(row(item.name)).getByRole('switch', { name: 'In plan' });
      const text = within(row(item.name)).queryByText('Excluded') ? 'Excluded' : 'In plan';
      return [item.name, toggle.getAttribute('aria-checked'), text];
    });
    expect(states).toEqual([
      ['Via del Sale', 'false', 'Excluded'],
      ['Colle del Sommeiller', 'true', 'In plan'],
      ['Jafferau loop', 'true', 'In plan'],
      ['Briancon', 'true', 'In plan'],
      ['Cuneo', 'false', 'Excluded'],
    ]);
  });

  it.each([
    ['Colle del Sommeiller', false],
    ['Via del Sale', true],
  ])('turning the switch of %s asks the planner for included=%s', async (name, included) => {
    const onswitch = vi.fn(async () => {});
    render(TripList, { props: { items: ALPI, onswitch } });

    await fireEvent.click(within(row(name)).getByRole('switch', { name: 'In plan' }));

    await waitFor(() =>
      expect(onswitch).toHaveBeenCalledExactlyOnceWith(
        ALPI.find((i) => i.name === name),
        included,
      ),
    );
  });

  it("shows the planner's refusal of a switch next to its row", async () => {
    const onswitch = vi.fn(async () => {
      throw new PlannerError(ANCHOR_LINE, 422);
    });
    render(TripList, { props: { items: ALPI, onswitch } });

    await fireEvent.click(within(row('Briancon')).getByRole('switch', { name: 'In plan' }));

    expect(await within(row('Briancon')).findByRole('alert')).toHaveTextContent(ANCHOR_LINE);
  });

  it('offers no switch and no Select while the trip is planned', () => {
    render(TripList, { props: { items: ALPI, readonly: true } });

    expect(screen.queryByRole('switch')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Select' })).not.toBeInTheDocument();
  });

  describe('Select', () => {
    const tick = (name: string): Promise<boolean> =>
      fireEvent.click(within(row(name)).getByRole('checkbox'));

    it('ticks only rows that are not the Start/End, and the ticks survive a filter change', async () => {
      render(TripList, { props: { items: ALPI, onmany: vi.fn() } });
      await fireEvent.click(screen.getByRole('button', { name: 'Select' }));

      expect(within(row(HOME.name)).queryByRole('checkbox')).not.toBeInTheDocument();
      await tick('Briancon');
      await fireEvent.click(screen.getByRole('radio', { name: 'Trails 3' }));
      await tick('Jafferau loop');
      await fireEvent.click(screen.getByRole('radio', { name: 'All 6' }));

      expect(within(row('Briancon')).getByRole('checkbox')).toBeChecked();
      expect(within(row('Jafferau loop')).getByRole('checkbox')).toBeChecked();
      expect(screen.getByText('2 selected')).toBeInTheDocument();
    });

    it.each([
      ['Exclude', false, '2 excluded'],
      ['Include', true, '2 included'],
    ] as const)(
      '"%s" sends the ticked items at once, and the bar says so until Done',
      async (action, included, outcome) => {
        const onmany = vi.fn(async () => {});
        render(TripList, { props: { items: ALPI, onmany } });
        await fireEvent.click(screen.getByRole('button', { name: 'Select' }));
        await tick('Colle del Sommeiller');
        await tick('Via del Sale');

        await fireEvent.click(screen.getByRole('button', { name: action }));

        await waitFor(() =>
          expect(onmany).toHaveBeenCalledExactlyOnceWith(
            ['Via del Sale', 'Colle del Sommeiller'],
            included,
          ),
        );
        expect(await screen.findByText(outcome)).toBeInTheDocument();
        expect(screen.queryByRole('checkbox', { checked: true })).not.toBeInTheDocument();
        await fireEvent.click(screen.getByRole('button', { name: 'Done' }));
        expect(screen.queryByText(outcome)).not.toBeInTheDocument();
        expect(screen.queryByRole('checkbox')).not.toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Select' })).toBeInTheDocument();
      },
    );

    it("shows the planner's refusal in the bar and keeps the ticks", async () => {
      const onmany = vi.fn(async () => {
        throw new PlannerError(ANCHOR_LINE, 422);
      });
      render(TripList, { props: { items: ALPI, onmany } });
      await fireEvent.click(screen.getByRole('button', { name: 'Select' }));
      await tick('Briancon');

      await fireEvent.click(screen.getByRole('button', { name: 'Exclude' }));

      expect(await screen.findByRole('alert')).toHaveTextContent(ANCHOR_LINE);
      expect(within(row('Briancon')).getByRole('checkbox')).toBeChecked();
    });

    it('counts and sends only ticked items still in the trip and not Start or End, and forgets the others', async () => {
      const onmany = vi.fn(async () => {});
      const { rerender } = render(TripList, { props: { items: ALPI, onmany } });
      await fireEvent.click(screen.getByRole('button', { name: 'Select' }));
      await tick('Colle del Sommeiller');
      await tick('Jafferau loop');
      await tick('Briancon');

      // Meanwhile Colle del Sommeiller is removed and Briancon becomes the End.
      const changed = ALPI.filter((i) => i.name !== 'Colle del Sommeiller').map((i) =>
        i.name === 'Briancon' ? { ...i, anchor: 'end' as const } : i,
      );
      await rerender({ items: changed });
      expect(screen.getByText('1 selected')).toBeInTheDocument();
      await fireEvent.click(screen.getByRole('button', { name: 'Exclude' }));
      await waitFor(() => expect(onmany).toHaveBeenCalledExactlyOnceWith(['Jafferau loop'], false));

      // Back as before: neither comes back ticked.
      await rerender({ items: ALPI });
      expect(within(row('Colle del Sommeiller')).getByRole('checkbox')).not.toBeChecked();
      expect(within(row('Briancon')).getByRole('checkbox')).not.toBeChecked();
    });

    it('keeps the focus on a control that stays: Select, the bar, Done', async () => {
      render(TripList, { props: { items: ALPI, onmany: vi.fn(async () => {}) } });

      await fireEvent.click(screen.getByRole('button', { name: 'Select' }));
      await waitFor(() =>
        expect(document.activeElement).toBe(within(row('Via del Sale')).getByRole('checkbox')),
      );

      await tick('Via del Sale');
      await fireEvent.click(screen.getByRole('button', { name: 'Exclude' }));
      await screen.findByText('1 excluded');
      await waitFor(() =>
        expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Done' })),
      );

      await fireEvent.click(screen.getByRole('button', { name: 'Done' }));
      await waitFor(() =>
        expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Select' })),
      );
    });
  });

  it.each(['Set as start', 'Set as end'] as const)(
    "after %s the focus goes back to that row's actions button",
    async (choice) => {
      render(TripList, {
        props: { items: [poi('Susa'), poi('Briancon')], onanchors: vi.fn(async () => true) },
      });

      await choose('Susa', choice);

      await waitFor(() =>
        expect(document.activeElement).toBe(
          within(row('Susa')).getByRole('button', { name: 'Actions for Susa' }),
        ),
      );
    },
  );

  it('shows a place chosen as Start but not saved yet with the anchor line, not the switch', async () => {
    render(TripList, {
      props: {
        items: [poi('Susa', { included: false }), poi('Briancon')],
        onanchors: vi.fn(async () => true),
        onswitch: vi.fn(),
      },
    });

    await choose('Susa', 'Set as start');

    expect(tags('Susa')).toEqual(['Start', 'not saved yet']);
    expect(within(row('Susa')).queryByRole('switch')).not.toBeInTheDocument();
    expect(within(row('Susa')).queryByText('Excluded')).not.toBeInTheDocument();
    expect(within(row('Susa')).getByText(ANCHOR_LINE)).toBeInTheDocument();
    expect(within(row('Briancon')).getByRole('switch', { name: 'In plan' })).toBeInTheDocument();
  });
});

describe('Trip list: outside the road map', () => {
  it.each([
    { case: 'a place outside', outsideIds: ['Chefchaouen'], tagged: ['Chefchaouen'] },
    { case: 'a trail outside', outsideIds: ['t1'], tagged: [assietta.name] },
    { case: 'nothing outside (inside, or the map unknown)', outsideIds: [], tagged: [] },
  ])('$case: only those rows carry the tag, and every row stays', ({ outsideIds, tagged }) => {
    render(TripList, {
      props: { items: [poi('Chefchaouen'), poi('Cadaques'), assietta], outsideIds },
    });

    const rows = screen.getAllByRole('listitem');
    expect(rows).toHaveLength(3);
    const withTag = rows
      .filter((li) => within(li).queryByText('Outside road map') !== null)
      .map((li) => li.querySelector('.name')?.textContent);
    expect(withTag).toEqual(tagged);
  });
});

// Slice 04 US-08 (D336): the items the latest failed run could not reach, by id from its `considered` rows.
describe('Trip list: what the last plan could not reach', () => {
  // Two places share a name: only the one whose id the run names is tagged.
  const island = poi('Isola del Giglio', { id: 'giglio-1' });
  const namesake = poi('Isola del Giglio', { id: 'giglio-2' });

  it('tags the item named by id with Not reached, and Exclude it takes it out of the plan', async () => {
    const onswitch = vi.fn(async () => {});
    render(TripList, {
      props: { items: [poi('Aosta'), island, namesake], unreachedIds: ['giglio-1'], onswitch },
    });

    const rows = screen.getAllByRole('listitem');
    expect(rows.map((li) => within(li).queryByText('Not reached') !== null)).toEqual([
      false,
      true,
      false,
    ]);
    await fireEvent.click(within(rows[1]).getByRole('button', { name: 'Exclude it' }));
    expect(onswitch).toHaveBeenCalledExactlyOnceWith(island, false);
    expect(within(rows[2]).queryByRole('button', { name: 'Exclude it' })).toBeNull();
  });

  it('after Exclude it, the focus goes to that row’s In plan switch', async () => {
    const { rerender } = render(TripList, {
      props: {
        items: [island],
        unreachedIds: ['giglio-1'],
        onswitch: async () => {
          await rerender({ items: [{ ...island, included: false }] });
        },
      },
    });

    await fireEvent.click(screen.getByRole('button', { name: 'Exclude it' }));

    await waitFor(() =>
      expect(document.activeElement).toBe(screen.getByRole('switch', { name: 'In plan' })),
    );
    expect(screen.queryByRole('button', { name: 'Exclude it' })).toBeNull();
  });

  it.each([
    ['once Excluded', { items: [{ ...island, included: false }] }],
    ['while planned (no button)', { items: [island], readonly: true }],
  ])('offers no Exclude it %s', (_, props) => {
    render(TripList, { props: { unreachedIds: ['giglio-1'], ...props } });

    expect(screen.queryByRole('button', { name: 'Exclude it' })).toBeNull();
  });
});
