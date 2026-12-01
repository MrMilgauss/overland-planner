// The merge dialog (D399, owner sketch D402): the ticked parts of one GPX file in the order of the file with their
// lengths, one sentence on how they are joined, Cancel and Merge; parts of different files are refused up front, and a
// refusal of the planner is told inside the dialog, which stays open.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); one example per dialog state.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import MergeDialog from './MergeDialog.svelte';
import { PlannerError, type Item } from './api';

afterEach(cleanup);

function part(name: string, file: string, segment: number, metres: number): Item {
  return {
    id: name,
    type: 'track',
    name,
    included: true,
    anchor: null,
    location: null,
    entry: { lat: 44.2, lon: 7.5 },
    exit: { lat: 44.1, lon: 7.7 },
    length_m: metres,
    source_file_name: file,
    segment_label: `track 1, segment ${segment}`,
  };
}
const ONE = part('Via del Sale · part 1', 'via-del-sale.gpx', 1, 12_400);
const TWO = part('Via del Sale · part 2', 'via-del-sale.gpx', 2, 9_700);
const OTHER = part("Strada dell'Assietta", 'assietta.gpx', 1, 34_200);

function open(parts: Item[], onmerge = vi.fn(async () => {})) {
  const onclose = vi.fn();
  render(MergeDialog, { parts, onmerge, onclose });
  return { onmerge, onclose, dialog: screen.getByRole('dialog') };
}

describe('MergeDialog', () => {
  it('lists the parts in the order of the file, whatever the order ticked, with their lengths', () => {
    const { dialog } = open([TWO, ONE]);
    expect(dialog).toHaveAccessibleName('Merge 2 parts into one trail');
    expect(
      within(dialog)
        .getAllByRole('listitem')
        .map((li) => li.textContent?.trim()),
    ).toEqual(['Via del Sale · part 1 12.4 km', 'Via del Sale · part 2 9.7 km']);
    expect(dialog).toHaveTextContent(
      'One trail, joined in the order of the file via-del-sale.gpx. A gap between the parts counts in its length.',
    );
  });

  it('lists the parts in one order whatever the order ticked: parts without a known place last, by name', () => {
    const unknown = (name: string): Item => ({
      ...part(name, 'via-del-sale.gpx', 0, 1_000),
      segment_label: null,
    });
    const [zeta, alfa] = [unknown('Zeta'), unknown('Alfa')];
    const ticked = [
      [zeta, TWO, alfa, ONE],
      [ONE, zeta, alfa, TWO],
      [alfa, zeta, TWO, ONE],
      [TWO, ONE, zeta, alfa],
    ];
    const shown = ticked.map((parts) => {
      const { dialog } = open(parts);
      const names = within(dialog)
        .getAllByRole('listitem')
        .map((li) => li.querySelector('.name')?.textContent);
      cleanup();
      return names;
    });
    expect(shown).toEqual(
      Array(4).fill(['Via del Sale · part 1', 'Via del Sale · part 2', 'Alfa', 'Zeta']),
    );
  });

  it('merges the parts in the order of the file and closes', async () => {
    const { onmerge, onclose, dialog } = open([TWO, ONE]);
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Merge' }));
    expect(onmerge).toHaveBeenCalledWith([ONE.id, TWO.id]);
    await waitFor(() => expect(onclose).toHaveBeenCalledTimes(1));
  });

  it("tells the planner's refusal inside the dialog and stays open", async () => {
    const refuse = vi.fn(async () => {
      throw new PlannerError('These include the same part of the file twice', 422);
    });
    const { onclose, dialog } = open([ONE, TWO], refuse);
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Merge' }));
    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      'These include the same part of the file twice',
    );
    expect(onclose).not.toHaveBeenCalled();
  });

  it('refuses parts of different files up front: OK closes and nothing is merged', async () => {
    const { onmerge, onclose, dialog } = open([ONE, OTHER]);
    expect(dialog).toHaveAccessibleName("Can't merge these");
    expect(dialog).toHaveTextContent(
      "Only segments of the same file can be merged. Via del Sale · part 1 and Strada dell'Assietta come from different files.",
    );
    expect(within(dialog).queryByRole('button', { name: 'Merge' })).toBeNull();
    await fireEvent.click(within(dialog).getByRole('button', { name: 'OK' }));
    expect(onclose).toHaveBeenCalledTimes(1);
    expect(onmerge).not.toHaveBeenCalled();
  });
});
