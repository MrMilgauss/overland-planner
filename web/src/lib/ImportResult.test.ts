// The GPX result step of the Add dialog (D399, owner sketch D402, section 1): what each file brought. Per trail its
// name with a Loop or "N warning(s)" badge, the stats line (length, climb or "climb n/a", duration), its warnings
// "{file}: {warning}" and, for the parts of one file, where it came from; per refused file "Not added" and its reason;
// the merge hint when two parts of one file came in; Done is its only button.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import ImportResult, { resultTitle } from './ImportResult.svelte';
import type { ImportOutcome, Item } from './api';

const trail = (over: Partial<Item>): Item => ({
  id: 't',
  type: 'track',
  name: 'Trail',
  included: true,
  anchor: null,
  location: null,
  entry: { lat: 45, lon: 7 },
  exit: { lat: 45.1, lon: 7.1 },
  length_m: 34_200,
  warnings: [],
  estimated_min: 137,
  elevation_gain_m: 441,
  elevation_loss_m: 558,
  loop: false,
  source_file_name: 'assietta.gpx',
  segment_label: 'track 1, segment 1',
  ...over,
});

const OUTCOME: ImportOutcome = {
  added: [
    trail({ id: 'a', name: "Strada dell'Assietta" }),
    trail({
      id: 'l',
      name: 'Colle della Lombarda',
      length_m: 1_029_300,
      elevation_gain_m: 1210,
      elevation_loss_m: 1200,
      source_file_name: 'lombarda-glitch.gpx',
      warnings: [{ id: 1, kind: 'jump', text: 'jump of 14.8 km between points 214 and 215' }],
    }),
    trail({ id: 'j', name: 'Jafferau loop', loop: true, source_file_name: 'jafferau-loop.gpx' }),
  ],
  refused: [{ file: 'notes.gpx', reason: 'notes.gpx is not a valid GPX file' }],
};

function draw(outcome: ImportOutcome = OUTCOME) {
  const ondone = vi.fn();
  render(ImportResult, { props: { outcome, ondone } });
  return ondone;
}

const entry = (name: string): HTMLElement =>
  screen.getAllByRole('listitem').find((li) => li.textContent?.includes(name))!;

describe('GPX result step', () => {
  it('lists each trail with its badge, stats and warnings, and each refused file with its reason', () => {
    draw();

    expect(resultTitle(OUTCOME, 4)).toBe('Added 3 trails from 4 files');
    expect(entry("Strada dell'Assietta")).toHaveTextContent(
      "Strada dell'Assietta 34.2 km · climb +441 / -558 m · 2h17",
    );
    expect(entry('Colle della Lombarda')).toHaveTextContent(
      'Colle della Lombarda1 warning 1,029.3 km · climb +1,210 / -1,200 m · 2h17 ⚠ lombarda-glitch.gpx: jump of 14.8 km between points 214 and 215',
    );
    expect(entry('Jafferau loop')).toHaveTextContent('Jafferau loopLoop 34.2 km');
    expect(entry('notes.gpx')).toHaveTextContent(
      'notes.gpxNot added notes.gpx is not a valid GPX file',
    );
  });

  it.each([
    [{ elevation_gain_m: null, elevation_loss_m: null }, 'climb n/a'],
    [{ estimated_min: null, length_m: 0 }, '0.0 km · climb +441 / -558 m'],
    [
      {
        warnings: [
          { id: 1, kind: 'a', text: 'a' },
          { id: 2, kind: 'b', text: 'b' },
        ],
      },
      'Trail2 warnings',
    ],
  ])('%j reads "%s"', (over, text) => {
    draw({ added: [trail(over)], refused: [] });

    expect(resultTitle({ added: [trail(over)], refused: [] }, 1)).toBe('Added 1 trail');
    expect(entry('Trail')).toHaveTextContent(text);
  });

  it('names the parts of one file and gives the merge hint', () => {
    draw({
      added: [
        trail({ id: '1', name: 'Via del Sale · part 1', source_file_name: 'via-del-sale.gpx' }),
        trail({
          id: '2',
          name: 'Via del Sale · part 2',
          source_file_name: 'via-del-sale.gpx',
          segment_label: 'track 1, segment 2',
        }),
      ],
      refused: [],
    });

    expect(entry('part 2')).toHaveTextContent('from via-del-sale.gpx, track 1, segment 2');
    expect(
      screen.getByText(
        'Two parts of one file can be merged: tick them in the trip list and press Merge.',
      ),
    ).toBeInTheDocument();
  });

  it('has Done as its only button, and no merge hint for trails of different files', async () => {
    const ondone = draw();

    expect(screen.getAllByRole('button').map((b) => b.textContent)).toEqual(['Done']);
    expect(screen.queryByText(/can be merged/)).toBeNull();
    expect(entry("Strada dell'Assietta")).not.toHaveTextContent('from assietta.gpx');
    await fireEvent.click(screen.getByRole('button', { name: 'Done' }));
    expect(ondone).toHaveBeenCalledOnce();
  });
});
