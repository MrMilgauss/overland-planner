// Choose changes of the Road map screen (slice 12d, D559, D561): the regions after the change, each with its mark and its
// Remove or Undo, "Add a region" beside them (the planner answers each result beside the changes), the one line saying
// why regions are replaced, and the change bar. Nothing here asks the planner for a preview or a plan: the page does, on
// Review changes. The fetch stub stands in for GET /api/road-map/catalogue.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); the draft's rules are roadMapDraft.test.ts.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RegionDraftList from './RegionDraftList.svelte';
import { RegionDraft } from './roadMapDraft';

const ITALY = { key: 'italy', name: 'Italy', bytes: 2_200_000_000 };
const AUSTRIA = { key: 'austria', name: 'Austria', bytes: 700_000_000 };
const RHONE = { key: 'rhone-alpes', name: 'Rhone-Alpes', bytes: 500_000_000 };
const FRANCE = {
  key: 'france',
  name: 'France',
  parent_name: 'Europe',
  bytes: 3_500_000_000,
  in_map: false,
  inside: null,
  replaces: [{ key: 'rhone-alpes', name: 'Rhone-Alpes' }],
  can_add: true,
};

function stub(results: unknown[]): string[] {
  const urls: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      urls.push(url);
      return new Response(JSON.stringify({ results }));
    }),
  );
  return urls;
}

function open(loaded = [ITALY, AUSTRIA]) {
  const discard = vi.fn();
  const review = vi.fn();
  render(RegionDraftList, { draft: new RegionDraft(loaded), discard, review });
  return { discard, review };
}

const list = () => screen.getByRole('list', { name: 'Regions after the change' });
const row = (name: string) => within(list()).getByText(name, { exact: true }).closest('li')!;
const bar = () => screen.getByRole('region', { name: 'Change bar' });
const reviewButton = () => within(bar()).getByRole('button', { name: 'Review changes' });

afterEach(() => vi.unstubAllGlobals());

describe('Choose changes', () => {
  it('lists every loaded region Kept with Remove, Add a region beside, and no change to review', () => {
    open();

    expect(within(list()).getAllByRole('listitem')).toHaveLength(2);
    for (const name of ['Italy', 'Austria']) {
      expect(row(name)).toHaveTextContent('Kept');
      expect(within(row(name)).getByRole('button', { name: `Remove ${name}` })).toBeVisible();
    }
    expect(
      within(screen.getByRole('region', { name: 'Add a region' })).getByRole('form', {
        name: 'Search for a region',
      }),
    ).toBeVisible();
    expect(bar()).toHaveTextContent('No changes · 2.9 GB');
    expect(reviewButton()).toBeDisabled();
  });

  it('marks a removed region Removing with Undo, counts it, never offers the last region, and Undo keeps it', async () => {
    open();

    await fireEvent.click(screen.getByRole('button', { name: 'Remove Austria' }));

    expect(row('Austria')).toHaveTextContent('Removing');
    expect(within(row('Italy')).queryByRole('button')).not.toBeInTheDocument();
    expect(bar()).toHaveTextContent('1 change · 2.9 GB → 2.2 GB');
    expect(reviewButton()).toBeEnabled();

    await fireEvent.click(within(row('Austria')).getByRole('button', { name: 'Undo Austria' }));
    expect(row('Austria')).toHaveTextContent('Kept');
    expect(bar()).toHaveTextContent('No changes · 2.9 GB');
  });

  it('adds a found region in place of the regions it contains, says why in one line, and Undo brings them back', async () => {
    const urls = stub([FRANCE]);
    open([ITALY, RHONE]);
    await fireEvent.input(screen.getByLabelText('Region name'), { target: { value: 'France' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Search' }));

    await fireEvent.click(await screen.findByRole('button', { name: 'Add France' }));

    expect(urls[0]).toBe('/api/road-map/catalogue?q=France&draft=italy,rhone-alpes');
    expect(row('France')).toHaveTextContent('Adding');
    expect(row('Rhone-Alpes')).toHaveTextContent('Replaced by France');
    expect(within(row('Rhone-Alpes')).queryByRole('button')).not.toBeInTheDocument();
    expect(screen.getByText('France contains Rhone-Alpes, so it is replaced.')).toBeVisible();
    expect(bar()).toHaveTextContent('2 changes · 2.7 GB → 5.7 GB');

    await fireEvent.click(within(row('France')).getByRole('button', { name: 'Undo France' }));
    expect(row('Rhone-Alpes')).toHaveTextContent('Kept');
    expect(within(list()).queryByText('France', { exact: true })).not.toBeInTheDocument();
    expect(screen.queryByText(/so it is replaced/)).not.toBeInTheDocument();
    expect(bar()).toHaveTextContent('No changes · 2.7 GB');
  });

  it('hands Discard and Review changes to the page', async () => {
    const { discard, review } = open();
    await fireEvent.click(screen.getByRole('button', { name: 'Remove Austria' }));

    await fireEvent.click(within(bar()).getByRole('button', { name: 'Discard' }));
    await fireEvent.click(reviewButton());

    expect(discard).toHaveBeenCalledOnce();
    expect(review).toHaveBeenCalledOnce();
  });
});
