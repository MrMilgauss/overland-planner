// The Add dialog of Build the trip (D283, D375): Add opens a small dialog with three ways ("Search for a place", "Enter
// coordinates", "Add a GPX file"); the one step chosen adds through the page's `onplace` or `onupload`, and the dialog
// closes once the planner took the item, leaving nothing on the page. Cancel, the close button and Escape leave at any
// step and add nothing; Back returns to the three ways. A refusal stays in the dialog in the planner's own words.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import AddDialog from './AddDialog.svelte';
import { PlannerError } from './api';

const VERDON = {
  name: 'Gorges du Verdon',
  region: "Provence-Alpes-Côte d'Azur",
  country: 'France',
  lat: 43.7686,
  lon: 6.3322,
};

function open(overrides: Record<string, unknown> = {}) {
  const props = {
    onupload: vi.fn(async () => {}),
    onplace: vi.fn(async () => {}),
    placeSearch: true,
    ...overrides,
  };
  render(AddDialog, { props });
  return props;
}

const addButton = (): HTMLElement => screen.getByRole('button', { name: 'Add' });
const dialog = (): HTMLElement => screen.getByRole('dialog');

async function choose(way: string): Promise<void> {
  await fireEvent.click(addButton());
  await fireEvent.click(within(dialog()).getByRole('button', { name: new RegExp(`^${way}`) }));
}

afterEach(() => vi.unstubAllGlobals());

describe('Add dialog', () => {
  it('offers the three ways in a modal dialog, only once Add is pressed', async () => {
    open();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    await fireEvent.click(addButton());

    expect(dialog()).toHaveAttribute('aria-modal', 'true');
    expect(dialog()).toHaveAccessibleName('Add to your trip');
    const ways = within(dialog())
      .getAllByRole('listitem')
      .map((item) => within(item).getByRole('button'));
    expect(ways.map((way) => way.querySelector('.way')?.textContent)).toEqual([
      'Search for a place',
      'Enter coordinates',
      'Add a GPX file',
    ]);
    expect(ways[0]).toHaveFocus();
  });

  it('shows "Search for a place" greyed with the reason when the map settings do not offer place search', async () => {
    open({ placeSearch: false });
    await fireEvent.click(addButton());

    const search = within(dialog()).getByRole('button', { name: /^Search for a place/ });
    expect(search).toBeDisabled();
    expect(search).toHaveTextContent('Place search is off in the map settings');
    expect(within(dialog()).getByRole('button', { name: /^Enter coordinates/ })).toHaveFocus();
  });

  it('adds the place typed with its decimal degrees, then closes and gives the focus back to Add', async () => {
    const { onplace } = open();
    await choose('Enter coordinates');
    expect(dialog()).toHaveAccessibleName('Enter coordinates');

    await fireEvent.input(screen.getByLabelText('Name'), {
      target: { value: 'Lago del Moncenisio' },
    });
    await fireEvent.input(screen.getByLabelText('Latitude'), { target: { value: '45.2280' } });
    await fireEvent.input(screen.getByLabelText('Longitude'), { target: { value: '6.9420' } });
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(onplace).toHaveBeenCalledExactlyOnceWith({
      name: 'Lago del Moncenisio',
      lat: 45.228,
      lon: 6.942,
    });
    expect(addButton()).toHaveFocus();
  });

  it("keeps the dialog open with the planner's own refusal", async () => {
    open({
      onplace: vi.fn(async () => {
        throw new PlannerError('Latitude must be between -90 and 90', 422);
      }),
    });
    await choose('Enter coordinates');

    await fireEvent.input(screen.getByLabelText('Latitude'), { target: { value: '91' } });
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add' }));

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent(
      'Latitude must be between -90 and 90',
    );
  });

  it('adds a place found by the search once, then closes: no search is left on the page', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify([VERDON]), { status: 200 })),
    );
    const { onplace } = open();
    await choose('Search for a place');
    await fireEvent.input(screen.getByLabelText('Place name'), {
      target: { value: 'Gorges du Verdon' },
    });
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Search' }));
    const row = await within(dialog()).findByRole('listitem');

    await fireEvent.click(within(row).getByRole('button', { name: 'Add' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(onplace).toHaveBeenCalledExactlyOnceWith({
      name: 'Gorges du Verdon',
      lat: 43.7686,
      lon: 6.3322,
    });
    expect(screen.queryByLabelText('Place name')).not.toBeInTheDocument();
  });

  it('adds the GPX files chosen only on Add, then closes', async () => {
    const { onupload } = open();
    await choose('Add a GPX file');
    const add = within(dialog()).getByRole('button', { name: 'Add' });
    expect(add).toBeDisabled(); // nothing chosen yet
    const files = [
      new File(['<gpx/>'], 'assietta.gpx', { type: 'application/gpx+xml' }),
      new File(['<gpx/>'], 'sommeiller.gpx', { type: 'application/gpx+xml' }),
    ];

    await fireEvent.change(screen.getByLabelText('GPX files'), { target: { files } });
    expect(onupload).not.toHaveBeenCalled();
    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add 2 files' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(onupload).toHaveBeenCalledExactlyOnceWith(files);
  });

  it("keeps the GPX step open with the planner's refusal of a file", async () => {
    open({
      onupload: vi.fn(async () => {
        throw new PlannerError('broken.gpx is not a GPX file', 422);
      }),
    });
    await choose('Add a GPX file');
    const file = new File(['nope'], 'broken.gpx');
    await fireEvent.change(screen.getByLabelText('GPX files'), { target: { files: [file] } });

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add' }));

    expect(await within(dialog()).findByRole('alert')).toHaveTextContent(
      'broken.gpx is not a GPX file',
    );
  });

  it('stays open with every file the planner refused while the others were added', async () => {
    const outcome = {
      added: [{ id: 't1', name: 'Assietta' }],
      refused: [
        { file: 'notes.gpx', reason: 'notes.gpx is not a valid GPX file' },
        { file: 'empty.gpx', reason: 'empty.gpx has no usable track' },
      ],
    };
    open({ onupload: vi.fn(async () => outcome) });
    await choose('Add a GPX file');
    const files = ['assietta.gpx', 'notes.gpx', 'empty.gpx'].map((n) => new File(['<gpx/>'], n));
    await fireEvent.change(screen.getByLabelText('GPX files'), { target: { files } });

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Add 3 files' }));

    const alert = await within(dialog()).findByRole('alert');
    expect(alert).toHaveTextContent('notes.gpx is not a valid GPX file');
    expect(alert).toHaveTextContent('empty.gpx has no usable track');
    expect(within(dialog()).getByRole('button', { name: 'Add' })).toBeDisabled(); // the added ones are not sent again
  });

  it('goes Back to the three ways', async () => {
    open();
    await choose('Enter coordinates');

    await fireEvent.click(within(dialog()).getByRole('button', { name: 'Back' }));

    expect(dialog()).toHaveAccessibleName('Add to your trip');
  });

  it.each([
    [
      'Cancel at the start',
      async () => {
        await fireEvent.click(addButton());
        await fireEvent.click(within(dialog()).getByRole('button', { name: 'Cancel' }));
      },
    ],
    [
      'Cancel in a step',
      async () => {
        await choose('Enter coordinates');
        await fireEvent.click(within(dialog()).getByRole('button', { name: 'Cancel' }));
      },
    ],
    [
      'Close in a step',
      async () => {
        await choose('Search for a place');
        await fireEvent.click(within(dialog()).getByRole('button', { name: 'Close' }));
      },
    ],
    [
      'Escape in a step',
      async () => {
        await choose('Add a GPX file');
        await fireEvent.keyDown(window, { key: 'Escape' });
      },
    ],
  ])('leaves without adding on %s, and gives the focus back to Add', async (_how, leave) => {
    const { onplace, onupload } = open();

    await leave();

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(onplace).not.toHaveBeenCalled();
    expect(onupload).not.toHaveBeenCalled();
    expect(addButton()).toHaveFocus();
  });

  it('keeps the Tab key inside the dialog', async () => {
    open();
    await fireEvent.click(addButton());
    within(dialog()).getByRole('button', { name: 'Cancel' }).focus();

    await fireEvent.keyDown(window, { key: 'Tab' });
    expect(within(dialog()).getByRole('button', { name: 'Close' })).toHaveFocus();

    await fireEvent.keyDown(window, { key: 'Tab', shiftKey: true });
    expect(within(dialog()).getByRole('button', { name: 'Cancel' })).toHaveFocus();
  });
});
