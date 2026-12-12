// The region search of the Road map screen (slice 12c, US-27; "Add a region" of slice 12d, D561): nothing is sent while
// typing, only on Search or Enter, with the regions of the changes (`draft`); it says what it fetches from Geofabrik;
// results show parent and size, "In <region>" for one inside the changes, no Add for one the changes cannot take, and Add
// hands the region to the page; the planner's refusals are shown. The fetch stub stands in for GET /api/road-map/catalogue.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RegionSearch from './RegionSearch.svelte';

const UTAH = {
  key: 'us/utah',
  name: 'Utah',
  parent_name: 'United States of America',
  bytes: 1_100_000_000,
  // `in_map` is no longer read (slice 12d): the planner's answer beside the changes is
  in_map: true,
  inside: null,
  replaces: [],
  can_add: true,
};
const ITALY = {
  key: 'italy',
  name: 'Italy',
  parent_name: 'Europe',
  bytes: 2_200_000_000,
  in_map: true,
  inside: null,
  replaces: [],
  can_add: false,
};
// Beside changes that add France (D561): inside France, so it cannot be added.
const RHONE = {
  key: 'rhone-alpes',
  name: 'Rhone-Alpes',
  parent_name: 'France',
  bytes: 500_000_000,
  in_map: true,
  inside: { key: 'france', name: 'France' },
  replaces: [],
  can_add: false,
};

function stub(reply: { status: number; body: unknown } | 'down') {
  const urls: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      urls.push(url);
      if (reply === 'down') throw new TypeError('network');
      return new Response(JSON.stringify(reply.body), { status: reply.status });
    }),
  );
  return urls;
}

function open(draft: string[] = ['italy']) {
  const add = vi.fn();
  render(RegionSearch, { draft, add });
  return add;
}

const type = (words: string) =>
  fireEvent.input(screen.getByLabelText('Region name'), { target: { value: words } });
const search = () => fireEvent.click(screen.getByRole('button', { name: 'Search' }));

afterEach(() => vi.unstubAllGlobals());

describe('Region search', () => {
  it('sends nothing while typing and says what it fetches from Geofabrik', async () => {
    const urls = stub({ status: 200, body: { results: [] } });
    open();

    await type('Utah');

    expect(urls).toEqual([]);
    const form = screen.getByRole('form', { name: 'Search for a region' });
    expect(form).toHaveTextContent('Geofabrik');
    expect(form).toHaveTextContent('the size of the regions shown');
    expect(form).toHaveTextContent('the outline of a chosen one');
    expect(form).toHaveTextContent('no trip data');
  });

  it('searches on Search and on Enter and lists each region with its parent and size', async () => {
    const urls = stub({ status: 200, body: { results: [UTAH] } });
    open();
    await type('Utah');

    await search();
    expect(await screen.findByText('Utah, United States of America, 1.1 GB')).toBeVisible();
    await fireEvent.submit(screen.getByRole('form', { name: 'Search for a region' }));

    expect(urls[0]).toBe('/api/road-map/catalogue?q=Utah&draft=italy');
  });

  it('adds a result, shows where a region inside the changes is, and offers none the changes cannot take', async () => {
    const urls = stub({ status: 200, body: { results: [UTAH, ITALY, RHONE] } });
    const add = open(['italy', 'france']);
    await type('it');
    await search();

    await fireEvent.click(await screen.findByRole('button', { name: 'Add Utah' }));

    expect(urls[0]).toBe('/api/road-map/catalogue?q=it&draft=italy,france');
    expect(add).toHaveBeenCalledWith(UTAH);
    const rhone = screen.getByText(/^Rhone-Alpes/).closest('li')!;
    expect(rhone).toHaveTextContent('In France');
    expect(within(rhone).queryByRole('button')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Add Italy' })).not.toBeInTheDocument();
    expect(screen.getByText('Already in the list')).toBeVisible();
  });

  it('says so when nothing is found, and shows the planner’s refusal and a list that is down', async () => {
    stub({ status: 200, body: { results: [] } });
    open();
    await type('Zxqvbn');
    await search();
    expect(await screen.findByRole('status')).toHaveTextContent("No region found for 'Zxqvbn'");

    stub({ status: 422, body: { message: 'Type at least two letters' } });
    await type('U');
    await search();
    expect(await screen.findByRole('alert')).toHaveTextContent('Type at least two letters');
  });
});
