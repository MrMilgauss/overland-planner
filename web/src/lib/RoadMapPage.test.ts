// The Road map screen (slice 12c, US-27; slice 12d phases, D559): Your map says what is loaded, how old it is and the
// last change, read-only, or "Map coverage unknown"; "Change regions" opens Choose changes, where a region found by name is
// added, and a loaded one removed, with nothing asked of the planner until "Review changes"; the preview of the changes
// says when a region is not linked by land. The fetch stub stands in for
// the planner (GET /api/road-map, GET /api/road-map/catalogue, POST /api/road-map/change/preview).
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RoadMapPage from './RoadMapPage.svelte';

const region = (key: string, name: string, bytes: number) => ({
  key,
  name,
  parent_name: 'Europe',
  bytes,
});
const SERVED = {
  known: true,
  map_date: '2026-11-27T12:00:00Z',
  regions: [region('italy', 'Italy', 2_200_000_000), region('austria', 'Austria', 700_000_000)],
  total_bytes: 2_900_000_000,
};
const UTAH = {
  key: 'us/utah',
  name: 'Utah',
  parent_name: 'United States of America',
  bytes: 1_100_000_000,
  in_map: false,
  inside: null,
  replaces: [],
  can_add: true,
};
const LIMITS = {
  changes_available: true,
  rebuilds_set_up: true,
  helper_seen_at: '2026-11-27T12:00:00Z',
};
const NO_CHANGE = { state: 'none', start_at: null, added: [], removed: [] };
const PLANNED = {
  state: 'planned',
  start_at: null,
  added: [{ key: 'us/utah', name: 'Utah' }],
  removed: [],
};
type Answer = { status: number; body?: unknown };
interface World {
  change?: unknown;
  limits?: unknown;
  posted?: Answer;
  cancelled?: Answer;
  back?: string | null;
  readFails?: boolean;
  previewFails?: boolean;
  knownRoads?: unknown;
  lastChange?: unknown;
  /** The next read of the road map answers this many ms late, with the change as it was when it was asked. */
  slowNext?: number;
  catalogue?: Answer;
}
const RUNNING_AT = (step: string | null, stepsDone: number, back: string | null) => ({
  state: 'running',
  step,
  steps_done: stepsDone,
  start_at: null,
  added: [{ key: 'us/utah', name: 'Utah' }],
  removed: [],
  back,
});
const SUMMARY = {
  added: [{ key: 'us/utah', name: 'Utah' }],
  removed: [],
  total_bytes: 4_000_000_000,
  download_bytes: 1_100_000_000,
  estimate: { total_minutes: 35, pause_minutes: 24 },
  land_groups: [],
};
const NOTE = 'Utah is not linked by land to your other regions. Trips inside Utah are fine.';

function plan(
  served: unknown,
  preview: { status: number; body: unknown } = {
    status: 200,
    body: { ...SUMMARY, not_linked_note: null },
  },
  world: World = {},
) {
  const calls: { url: string; method?: string; body?: string }[] = [];
  world.change ??= NO_CHANGE;
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method, body: init?.body as string | undefined });
      if (url === '/api/known-roads' && world.knownRoads)
        return new Response(JSON.stringify(world.knownRoads));
      if (url === '/api/road-map' && world.readFails) return new Response('{}', { status: 503 });
      if (url === '/api/road-map') {
        const change = world.change;
        const late = world.slowNext;
        world.slowNext = undefined;
        if (late) await new Promise((resolve) => setTimeout(resolve, late));
        return new Response(
          JSON.stringify({
            served,
            change,
            last_change: world.lastChange ?? null,
            limits: world.limits ?? LIMITS,
            server_utc_offset_minutes: 60,
            planning_paused: world.back !== undefined && world.back !== null,
            planning_back_at: world.back ?? null,
          }),
        );
      }
      if (url.startsWith('/api/road-map/catalogue'))
        return world.catalogue
          ? new Response(JSON.stringify(world.catalogue.body), { status: world.catalogue.status })
          : new Response(JSON.stringify({ results: [UTAH] }));
      if (url === '/api/road-map/change' && init?.method === 'DELETE') {
        const answer = world.cancelled ?? { status: 204 };
        if (answer.status === 204) world.change = NO_CHANGE;
        return new Response(answer.status === 204 ? null : JSON.stringify(answer.body), {
          status: answer.status,
        });
      }
      if (url === '/api/road-map/change') {
        const answer = world.posted ?? { status: 201, body: { ...SUMMARY, not_linked_note: null } };
        if (answer.status === 201) world.change = PLANNED;
        return new Response(JSON.stringify(answer.body), { status: answer.status });
      }
      if (world.previewFails) return new Response('{}', { status: 503 });
      return new Response(JSON.stringify(preview.body), { status: preview.status });
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

const loaded = () => screen.findByRole('list', { name: 'Loaded regions' });
// Your map is read-only: the editing of the regions opens from "Change regions" (slice 12d).
const changeRegions = async () =>
  fireEvent.click(await screen.findByRole('button', { name: 'Change regions' }));
// Choose changes (slice 12d, D559): the regions after the change, and "Review changes" in the change bar.
const draftList = () => screen.findByRole('list', { name: 'Regions after the change' });
const removeInChanges = async (name: string) =>
  fireEvent.click(within(await draftList()).getByRole('button', { name: `Remove ${name}` }));
const reviewChanges = () =>
  fireEvent.click(
    within(screen.getByRole('region', { name: 'Change bar' })).getByRole('button', {
      name: 'Review changes',
    }),
  );
const addUtah = async () => {
  await fireEvent.input(await screen.findByLabelText('Region name'), { target: { value: 'Utah' } });
  await fireEvent.click(screen.getByRole('button', { name: 'Search' }));
  await fireEvent.click(await screen.findByRole('button', { name: 'Add Utah' }));
};
const currentStep = () =>
  within(screen.getByRole('navigation', { name: 'Road map steps' })).getByRole('listitem', {
    current: 'step',
  });
const asked = <T extends { url: string }>(calls: T[]): T[] =>
  calls.filter((c) => c.url.startsWith('/api/road-map/change'));

describe('Road map page', () => {
  it('keeps the roads the planner remembers in a closed panel below the regions, with their number (D559)', async () => {
    plan(SERVED, undefined, {
      knownRoads: {
        roads: 1234,
        trips: [{ project_id: 'p2', name: 'Valle di Susa weekend', roads: 1234 }],
      },
    });
    render(RoadMapPage);

    const list = await loaded();
    const box = await screen.findByRole('region', { name: 'Roads the planner remembers' });
    const panel = box.querySelector('details')!;
    expect(await within(panel).findByText('Roads the planner remembers · 1,234')).toBeVisible();
    expect(panel.open).toBe(false);
    expect(within(box).getByText('1,234 roads')).not.toBeVisible();
    expect(list.compareDocumentPosition(panel) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('shows Your map: the count and size, the map date with its age, the last change and the regions read-only', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-12T10:00:00Z'));
    plan(SERVED, undefined, {
      lastChange: {
        kind: 'regions',
        added: [{ key: 'austria', name: 'Austria' }],
        removed: [],
        started_at: '2026-11-27T00:00:00Z',
        finished_at: '2026-11-27T01:28:00Z',
      },
    });
    render(RoadMapPage);

    const list = await loaded();
    vi.useRealTimers();
    expect(
      within(screen.getByRole('navigation', { name: 'Road map steps' })).getByRole('listitem', {
        current: 'step',
      }),
    ).toHaveTextContent('Your map');
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect(within(list).getByText('Italy, Europe, 2.2 GB')).toBeVisible();
    expect(screen.getByText('2 regions · 2.9 GB')).toBeVisible();
    expect(screen.getByText('Map data: 27 November 2026').closest('p')).toHaveTextContent(
      /^Map data: 27 November 2026 · 15 days old$/,
    );
    expect(screen.getByText(/^Last change: regions changed on 27 Nov, took 88 min$/)).toBeVisible();
    expect(screen.queryByRole('button', { name: /^Remove / })).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Region name')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Change regions' })).toHaveClass('primary');
    expect(screen.getByRole('button', { name: 'Refresh map data' })).toBeVisible();
  });

  it('says the regions are unknown, keeps the date, lists nothing and offers the refresh', async () => {
    plan({ known: false, map_date: '2026-11-26T12:00:00Z', regions: [], total_bytes: 0 });
    render(RoadMapPage);

    expect(await screen.findByText('Map coverage unknown')).toBeVisible();

    expect(screen.getByText('Map data: 26 November 2026')).toBeVisible();
    expect(screen.queryByRole('list', { name: 'Loaded regions' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Refresh map data' })).toBeVisible();
  });

  it('chooses changes without asking the planner, and Discard returns to Your map as it was (D559)', async () => {
    const calls = plan(SERVED);
    render(RoadMapPage);
    await changeRegions();

    await removeInChanges('Austria');

    expect(currentStep()).toHaveTextContent('Choose changes');
    expect(within(await draftList()).getByText('Removing')).toBeVisible();
    expect(screen.queryByRole('list', { name: 'Loaded regions' })).not.toBeInTheDocument();
    expect(asked(calls)).toEqual([]);

    await fireEvent.click(screen.getByRole('button', { name: 'Discard' }));
    expect(within(await loaded()).getAllByRole('listitem')).toHaveLength(2);
    expect(currentStep()).toHaveTextContent('Your map');
    await changeRegions();
    expect(within(await draftList()).queryByText('Removing')).not.toBeInTheDocument();
  });

  it('adds a found region to the changes, and on Review asks the planner and says it is not linked by land', async () => {
    const calls = plan(SERVED, { status: 200, body: { ...SUMMARY, not_linked_note: NOTE } });
    render(RoadMapPage);
    await changeRegions();

    await addUtah();

    expect(within(await draftList()).getByText('Adding')).toBeVisible();
    expect(asked(calls)).toEqual([]);
    await reviewChanges();
    expect(currentStep()).toHaveTextContent('Review');
    const review = await screen.findByRole('region', { name: 'Review' });
    expect(within(review).getByText('+ Utah')).toBeVisible();
    expect(within(review).getByText('3 regions, 4.0 GB')).toBeVisible();
    expect(within(review).getByRole('status')).toHaveTextContent(NOTE);
    expect(JSON.parse(asked(calls).at(-1)!.body!)).toEqual({
      region_keys: ['italy', 'austria', 'us/utah'],
    });
  });

  it('shows the planner’s refusal of a pending choice', async () => {
    plan(SERVED, {
      status: 422,
      body: { message: "Utah is already in the road map as part of 'United States'" },
    });
    render(RoadMapPage);
    await changeRegions();
    await removeInChanges('Austria');
    await reviewChanges();

    expect(await screen.findByRole('alert')).toHaveTextContent('Utah is already in the road map');
  });

  it('says the road map could not be read', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('{}', { status: 500 })),
    );
    render(RoadMapPage);

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not read the road map.');
  });

  it('goes back from Review to the changes as they were, asking the planner nothing more (D559)', async () => {
    const calls = plan(SERVED);
    render(RoadMapPage);
    await changeRegions();
    await removeInChanges('Austria');
    await reviewChanges();
    await screen.findByRole('region', { name: 'Review' });
    const before = asked(calls).length;

    await fireEvent.click(screen.getByRole('button', { name: 'Back to changes' }));

    expect(currentStep()).toHaveTextContent('Choose changes');
    expect(within(await draftList()).getByText('Removing')).toBeVisible();
    expect(screen.getByRole('region', { name: 'Change bar' })).toHaveTextContent(
      '1 change · 2.9 GB → 2.2 GB',
    );
    expect(asked(calls)).toHaveLength(before);
  });

  it.each([
    ['none', { ...NO_CHANGE }, []],
    ['cancelled', { ...NO_CHANGE, state: 'cancelled' }, []],
    ['planned now', { ...PLANNED }, ['Waiting to start within a minute', 'Cancel']],
    [
      'planned later',
      { ...PLANNED, start_at: '2030-12-02T01:00:00Z' },
      ['Rebuild planned for', 'Cancel'],
    ],
    ['running', { ...PLANNED, state: 'running' }, ['The rebuild has started', '+ Utah', 'Cancel']],
  ])('tells a %s change', async (_state, change, words) => {
    plan(SERVED, undefined, { change });
    render(RoadMapPage);
    await screen.findByRole('navigation', { name: 'Road map steps' });

    const section = screen.queryByRole('region', { name: 'Applying' });

    if (words.length === 0) expect(section).not.toBeInTheDocument();
    for (const word of words) expect(section).toHaveTextContent(word);
    expect(!!screen.queryByRole('button', { name: 'Cancel' })).toBe(words.includes('Cancel'));
  });

  it('refuses on Review, not on Your map, while rebuilds are not set up on the Pi', async () => {
    plan(SERVED, undefined, { limits: { ...LIMITS, rebuilds_set_up: false } });
    render(RoadMapPage);
    await loaded();
    expect(screen.queryByText("Rebuilds aren't set up on the Pi yet")).not.toBeInTheDocument();

    await fireEvent.click(screen.getByRole('button', { name: 'Refresh map data' }));

    const review = await screen.findByRole('region', { name: 'Review' });
    expect(within(review).getByRole('alert')).toHaveTextContent(
      "Rebuilds aren't set up on the Pi yet",
    );
    expect(within(review).queryByRole('button', { name: 'Apply now' })).not.toBeInTheDocument();
  });

  it.each([
    [{ ...LIMITS, changes_available: false }, "Changing the road map isn't available right now"],
  ])('says changes are not possible and offers none (%#)', async (limits, words) => {
    plan(SERVED, undefined, { limits });
    render(RoadMapPage);
    const list = await loaded();

    expect(screen.getByText(words)).toBeVisible();
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect(
      screen.queryByRole('button', { name: /Remove|Refresh map data/ }),
    ).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Region name')).not.toBeInTheDocument();
  });

  it('cancels a planned change and shows the served map as before', async () => {
    const calls = plan(SERVED, undefined, { change: PLANNED });
    render(RoadMapPage);
    await screen.findByRole('region', { name: 'Applying' });

    await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));

    await vi.waitFor(() =>
      expect(screen.queryByRole('region', { name: 'Applying' })).not.toBeInTheDocument(),
    );
    expect(calls.some((c) => c.method === 'DELETE')).toBe(true);
    expect(screen.getByText('2 regions · 2.9 GB')).toBeVisible();
  });

  it.each([
    [
      { status: 202 },
      'Stopping the rebuild... If the new map is already being switched in, it will finish.',
    ],
    [
      {
        status: 409,
        body: {
          code: 'too_late_to_stop',
          message: 'Too late to stop: the new map is being switched in',
        },
      },
      'Too late to cancel: the new map is ready in a moment.',
    ],
  ])(
    'asks the planner to stop a running rebuild and says its answer (%#)',
    async (cancelled, words) => {
      const calls = plan(SERVED, undefined, {
        change: RUNNING_AT('downloading', 1, null),
        cancelled,
      });
      render(RoadMapPage);
      const panel = await screen.findByRole('region', { name: 'Applying' });

      await fireEvent.click(within(panel).getByRole('button', { name: 'Cancel' }));

      expect(await within(panel).findByText(words)).toBeVisible();
      expect(calls.some((c) => c.method === 'DELETE')).toBe(true);
      expect(within(panel).queryByRole('button', { name: 'Cancel' })).not.toBeInTheDocument();
    },
  );

  it('schedules the changes for tonight, sending the start time as UTC, then shows the planned change in Applying', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2030-12-01T20:00:00Z'));
    const calls = plan(SERVED);
    render(RoadMapPage);
    await changeRegions();
    await removeInChanges('Austria');
    await reviewChanges();
    await fireEvent.click(await screen.findByRole('radio', { name: 'Tonight' }));
    await fireEvent.input(screen.getByLabelText('Start time'), { target: { value: '02:00' } });

    await fireEvent.click(screen.getByRole('button', { name: 'Schedule for 02:00' }));
    vi.useRealTimers();

    const sent = await vi.waitFor(() => {
      const post = calls.find((c) => c.url === '/api/road-map/change' && c.method === 'POST');
      expect(post).toBeDefined();
      return JSON.parse(post!.body!);
    });
    expect(sent).toEqual({
      region_keys: ['italy'],
      start_at: new Date('2030-12-02T02:00').toISOString(),
    });
    expect(await screen.findByRole('region', { name: 'Applying' })).toBeVisible();
    expect(currentStep()).toHaveTextContent('Applying');
  });

  it('never lets the changes leave no region: the last one has no Remove', async () => {
    plan(SERVED);
    render(RoadMapPage);
    await changeRegions();

    await removeInChanges('Austria');

    expect(within(await draftList()).queryByRole('button', { name: 'Remove Italy' })).toBeNull();
  });

  it('does not offer to apply changes whose preview failed, even after an earlier preview succeeded', async () => {
    const world: World = {};
    plan(SERVED, undefined, world);
    render(RoadMapPage);
    await changeRegions();
    await removeInChanges('Austria');
    await reviewChanges();
    expect(await screen.findByRole('button', { name: 'Apply now' })).toBeEnabled();
    await fireEvent.click(screen.getByRole('button', { name: 'Back to changes' }));

    world.previewFails = true;
    await addUtah();
    await reviewChanges();

    expect(await screen.findByRole('alert')).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Apply now' })).not.toBeInTheDocument();
  });

  it('goes straight to Review to refresh the map data: same regions said, no region list sent', async () => {
    const calls = plan(SERVED, {
      status: 200,
      body: { ...SUMMARY, added: [], total_bytes: 2_900_000_000, download_bytes: 2_900_000_000 },
    });
    render(RoadMapPage);
    await loaded();

    await fireEvent.click(screen.getByRole('button', { name: 'Refresh map data' }));

    expect(currentStep()).toHaveTextContent('Review');
    expect(await screen.findByText('Same 2 regions, fresh map data')).toBeVisible();
    expect(screen.getByText('Download 2.9 GB')).toBeVisible();
    await fireEvent.click(screen.getByRole('button', { name: 'Apply now' }));
    await vi.waitFor(() =>
      expect(
        calls.find((c) => c.url === '/api/road-map/change' && c.method === 'POST'),
      ).toBeDefined(),
    );
    expect(
      JSON.parse(calls.find((c) => c.url === '/api/road-map/change' && c.method === 'POST')!.body!),
    ).toEqual({});
    // Applying says the download Review gave
    const steps = await screen.findByRole('list', { name: 'Rebuild steps' });
    expect(within(steps).getByText('Download 2.9 GB')).toBeVisible();
  });

  it.each([
    ['planned', { ...PLANNED, start_at: '2030-12-02T01:00:00Z' }, null],
    ['running', RUNNING_AT('building', 2, null), new Date(Date.now() + 31 * 60_000).toISOString()],
  ])('offers no way to change the regions while a change is %s', async (_state, change, back) => {
    plan(SERVED, undefined, { change, back });
    render(RoadMapPage);
    const panel = await screen.findByRole('region', { name: 'Applying' });

    expect(currentStep()).toHaveTextContent('Applying');
    expect(
      screen.queryByRole('button', { name: /Change regions|Refresh map data|^Remove / }),
    ).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Region name')).not.toBeInTheDocument();
    expect(within(panel).getByRole('button', { name: 'Cancel' })).toBeVisible();
  });

  it('shows the step a running rebuild is in, with the time left from the building step', async () => {
    plan(SERVED, undefined, {
      change: RUNNING_AT('building', 2, null),
      back: new Date(Date.now() + 31 * 60_000).toISOString(),
    });
    render(RoadMapPage);

    const steps = await screen.findByRole('list', { name: 'Rebuild steps' });
    const current = within(steps).getByRole('listitem', { current: 'step' });
    expect(current).toHaveTextContent('Build the new map');
    expect(current).toHaveTextContent(/about 3[01] minutes left/);
  });

  describe('asking the planner again', () => {
    const readsOf = (calls: { url: string; method?: string }[]) =>
      calls.filter((call) => call.url === '/api/road-map' && call.method === undefined).length;

    afterEach(() => vi.useRealTimers());

    it('every 10 seconds while a change is running, and moves the step on', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      const world: World = { change: RUNNING_AT('downloading', 1, null) };
      const calls = plan(SERVED, undefined, world);
      render(RoadMapPage);
      await vi.advanceTimersByTimeAsync(0);
      expect(readsOf(calls)).toBe(1);

      await vi.advanceTimersByTimeAsync(9_999);
      expect(readsOf(calls)).toBe(1);
      world.change = RUNNING_AT('building', 2, null);
      await vi.advanceTimersByTimeAsync(1);
      expect(readsOf(calls)).toBe(2);
      await vi.advanceTimersByTimeAsync(0);
      expect(
        within(screen.getByRole('list', { name: 'Rebuild steps' })).getByRole('listitem', {
          current: 'step',
        }),
      ).toHaveTextContent('Build the new map');
      await vi.advanceTimersByTimeAsync(10_000);
      expect(readsOf(calls)).toBe(3);
    });

    it('every 10 seconds while a change is planned', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      const calls = plan(SERVED, undefined, { change: PLANNED });
      render(RoadMapPage);
      await vi.advanceTimersByTimeAsync(10_000);
      expect(readsOf(calls)).toBe(2);
    });

    it('once on open, and no more, when no change is waiting or running', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      const calls = plan(SERVED);
      render(RoadMapPage);
      await vi.advanceTimersByTimeAsync(60_000);
      expect(readsOf(calls)).toBe(1);
    });

    it('stops when the change ends', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      const world: World = { change: RUNNING_AT('switching', 3, null) };
      const calls = plan(SERVED, undefined, world);
      render(RoadMapPage);
      await vi.advanceTimersByTimeAsync(0);
      world.change = NO_CHANGE;
      await vi.advanceTimersByTimeAsync(10_000);
      await vi.advanceTimersByTimeAsync(30_000);
      expect(readsOf(calls)).toBe(2);
    });

    it('goes on every 10 seconds after a failed read while a change runs, and clears the alert when one succeeds', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      const world: World = { change: RUNNING_AT('downloading', 1, null) };
      const calls = plan(SERVED, undefined, world);
      render(RoadMapPage);
      await vi.advanceTimersByTimeAsync(0);

      world.readFails = true;
      await vi.advanceTimersByTimeAsync(10_000);
      expect(screen.getByRole('alert')).toBeVisible();
      world.readFails = false;
      await vi.advanceTimersByTimeAsync(10_000);

      expect(readsOf(calls)).toBe(3);
      expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    });

    it('never lets a late answer undo a newer one, and keeps one poll going, not two', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      const world: World = {
        change: RUNNING_AT('downloading', 1, null),
        cancelled: { status: 202 },
      };
      const calls = plan(SERVED, undefined, world);
      render(RoadMapPage);
      await vi.advanceTimersByTimeAsync(0);

      world.slowNext = 5_000; // the 10-second read is asked while running and answers late
      await vi.advanceTimersByTimeAsync(10_000);
      world.change = NO_CHANGE; // meanwhile the rebuild ended
      await fireEvent.click(
        within(screen.getByRole('region', { name: 'Applying' })).getByRole('button', {
          name: 'Cancel',
        }),
      );
      await vi.advanceTimersByTimeAsync(0);
      expect(await loaded()).toBeVisible();

      await vi.advanceTimersByTimeAsync(5_000); // the late answer, still saying running, arrives
      expect(screen.queryByRole('region', { name: 'Applying' })).not.toBeInTheDocument();
      await vi.advanceTimersByTimeAsync(30_000);
      expect(readsOf(calls)).toBe(3); // on open, the late one, the one after Cancel: no poll is left going
    });

    it('stops when the page is left', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      const calls = plan(SERVED, undefined, { change: RUNNING_AT('building', 2, null) });
      const { unmount } = render(RoadMapPage);
      await vi.advanceTimersByTimeAsync(0);
      unmount();
      await vi.advanceTimersByTimeAsync(30_000);
      expect(readsOf(calls)).toBe(1);
    });
  });

  it('reads an answer without a change as no change', async () => {
    plan(SERVED, undefined, { change: undefined });
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ served: SERVED, limits: LIMITS }))),
    );
    render(RoadMapPage);
    await loaded();

    expect(screen.queryByRole('region', { name: 'Applying' })).not.toBeInTheDocument();
  });

  describe('the result of a rebuild: Done and Not applied (slice 12d, D559, D564)', () => {
    const DISK =
      'The rebuild didn\'t finish: the Pi has 18 GB of free disk and needs 25 GB. The previous road map is back (map data 27 November 2026); nothing is lost. Your change is kept: free some space and press "Try again".';
    const result = (code: string | null, message: string) => ({
      code,
      message,
      finished_at: '2026-11-28T01:56:00Z',
    });
    const result_of = () => screen.findByRole('region', { name: 'Rebuild result' });
    const FAILED = {
      state: 'failed',
      start_at: null,
      added: [{ key: 'us/utah', name: 'Utah' }],
      removed: [{ key: 'austria', name: 'Austria' }],
      result: result('disk', DISK),
    };
    const press = async (name: string) =>
      fireEvent.click(within(await result_of()).getByRole('button', { name }));

    it('stays on Done with the regions and date now served until "See road map" closes it on the planner', async () => {
      const world: World = {
        change: {
          state: 'done',
          start_at: null,
          added: [{ key: 'us/utah', name: 'Utah' }],
          removed: [],
          result: result(null, 'Road map rebuilt.'),
        },
        lastChange: {
          kind: 'regions',
          added: [{ key: 'us/utah', name: 'Utah' }],
          removed: [],
          started_at: '2026-11-28T00:52:00Z',
          finished_at: '2026-11-28T01:56:00Z',
        },
      };
      const calls = plan(
        {
          ...SERVED,
          map_date: '2026-11-28T01:00:00Z',
          regions: [...SERVED.regions, region('us/utah', 'Utah', 1_100_000_000)],
          total_bytes: 4_000_000_000,
        },
        undefined,
        world,
      );
      render(RoadMapPage);

      const done = await result_of();
      expect(currentStep()).toHaveTextContent('Done');
      expect(done).toHaveTextContent('Road map updated');
      expect(done).toHaveTextContent('3 regions · 4.0 GB');
      expect(done).toHaveTextContent('Map data: 28 November 2026');
      expect(done).toHaveTextContent('took 64 min');
      expect(screen.queryByRole('button', { name: 'Change regions' })).not.toBeInTheDocument();

      await press('See road map');

      expect(await screen.findByRole('button', { name: 'Change regions' })).toBeVisible();
      expect(within(await loaded()).getAllByRole('listitem')).toHaveLength(3);
      expect(currentStep()).toHaveTextContent('Your map');
      expect(asked(calls).map((c) => c.method)).toEqual(['DELETE']);
    });

    it('says the change was not applied and why, keeps the map and the change, and asks the planner nothing', async () => {
      const calls = plan(SERVED, undefined, { change: FAILED });
      render(RoadMapPage);

      const failed = await result_of();
      expect(currentStep()).toHaveTextContent('Not applied');
      expect(within(failed).getByRole('alert')).toHaveTextContent(DISK);
      expect(failed).toHaveTextContent('Your current map is untouched');
      expect(within(failed).getByText('+ Utah')).toBeVisible();
      expect(screen.queryByRole('list', { name: 'Loaded regions' })).not.toBeInTheDocument();
      expect(screen.queryByRole('region', { name: 'Review' })).not.toBeInTheDocument();
      expect(asked(calls)).toEqual([]);
    });

    it('Try again plans the kept change’s regions once more and shows Applying', async () => {
      const calls = plan(SERVED, undefined, { change: FAILED });
      render(RoadMapPage);

      await press('Try again');

      expect(await screen.findByRole('region', { name: 'Applying' })).toBeVisible();
      const sent = asked(calls);
      expect(sent.map((c) => c.method)).toEqual(['POST']);
      expect(JSON.parse(sent[0].body ?? '{}')).toEqual({ region_keys: ['italy', 'us/utah'] });
    });

    it('Try again of a refresh that was not applied plans the refresh again', async () => {
      const calls = plan(SERVED, undefined, { change: { ...FAILED, added: [], removed: [] } });
      render(RoadMapPage);

      await press('Try again');

      await screen.findByRole('region', { name: 'Applying' });
      expect(JSON.parse(asked(calls)[0].body ?? '')).toEqual({});
    });

    it('Edit changes opens the kept change as the draft, sized from the list of regions', async () => {
      const calls = plan(SERVED, undefined, { change: FAILED });
      render(RoadMapPage);

      await press('Edit changes');

      const rows = within(await draftList()).getAllByRole('listitem');
      expect(currentStep()).toHaveTextContent('Choose changes');
      expect(rows.find((row) => row.textContent?.includes('Utah'))).toHaveTextContent(/Adding/);
      expect(rows.find((row) => row.textContent?.includes('Utah'))).toHaveTextContent('1.1 GB');
      expect(rows.find((row) => row.textContent?.includes('Austria'))).toHaveTextContent(
        /Removing/,
      );
      expect(asked(calls)).toEqual([]);
    });

    it('Discard changes closes the change on the planner and goes back to Your map as before', async () => {
      const lastChange = {
        kind: 'refresh',
        added: [],
        removed: [],
        started_at: '2026-11-27T00:00:00Z',
        finished_at: '2026-11-27T01:28:00Z',
      };
      const calls = plan(SERVED, undefined, { change: FAILED, lastChange });
      render(RoadMapPage);

      await press('Discard changes');

      expect(within(await loaded()).getAllByRole('listitem')).toHaveLength(2);
      expect(currentStep()).toHaveTextContent('Your map');
      expect(screen.getByText('Last change: refreshed on 27 Nov, took 88 min')).toBeVisible();
      expect(screen.queryByRole('region', { name: 'Rebuild result' })).not.toBeInTheDocument();
      expect(asked(calls).map((c) => c.method)).toEqual(['DELETE']);
    });

    it('reads the road map again when another device closed the change first', async () => {
      const world: World = { change: FAILED };
      plan(SERVED, undefined, world);
      render(RoadMapPage);
      await result_of();
      world.change = NO_CHANGE; // closed on the phone a moment ago
      world.cancelled = {
        status: 409,
        body: { code: 'change_not_pending', message: 'There is no change to end' },
      };

      await press('Discard changes');

      expect(await loaded()).toBeVisible();
      expect(screen.queryByRole('region', { name: 'Rebuild result' })).not.toBeInTheDocument();
    });

    it('reads the road map again when Try again is refused because another device planned a change', async () => {
      const world: World = { change: FAILED };
      plan(SERVED, undefined, world);
      render(RoadMapPage);
      await result_of();
      world.change = PLANNED; // planned on the phone a moment ago
      world.posted = {
        status: 409,
        body: { code: 'change_pending', message: 'A change is already planned' },
      };

      await press('Try again');

      expect(await screen.findByRole('region', { name: 'Applying' })).toBeVisible();
    });

    it.each([
      [
        {
          status: 503,
          body: { code: 'region_catalogue_unavailable', message: 'The list is down' },
        },
        'The list is down',
      ],
      [
        { status: 200, body: { results: [{ ...UTAH, can_add: false }] } },
        'Utah cannot be added to these changes',
      ],
    ])(
      'never opens the kept change with a region it could not size or add, and says why (%#)',
      async (catalogue, words) => {
        const calls = plan(SERVED, undefined, { change: FAILED, catalogue });
        render(RoadMapPage);

        await press('Edit changes');

        expect(await within(await result_of()).findByText(words)).toBeVisible();
        expect(
          screen.queryByRole('list', { name: 'Regions after the change' }),
        ).not.toBeInTheDocument();
        await press('Try again');
        expect(await within(await result_of()).findAllByText(words)).not.toHaveLength(0);
        expect(asked(calls)).toEqual([]); // nothing planned with a region of 0 bytes
      },
    );

    it('shows nothing of a cancelled change', async () => {
      plan(SERVED, undefined, {
        change: {
          state: 'cancelled',
          start_at: null,
          added: [],
          removed: [],
          result: result(null, 'x'),
        },
      });
      render(RoadMapPage);
      await loaded();

      expect(screen.queryByRole('region', { name: 'Rebuild result' })).not.toBeInTheDocument();
    });
  });
});

// The switch over the planner's town lookup (slice closest town): the owner keeps what the planner may fetch from
// outside on this screen, so the on and off switch of the town lookup is one more box here, never a new screen and
// never a setting on the home server. The planner answers the choice it kept, so the screen shows what is really
// stored (GET and PUT /api/config/town-lookup).
describe('Road map page: the switch over the town lookup', () => {
  const LOOKUP = '/api/config/town-lookup';
  const SWITCH = 'Offer a nearby town at the end of each stint';

  /** The planner with its town lookup switch: it answers the choice it kept, and keeps what the owner sets. */
  function plannerWithTheSwitch(stored: 'on' | 'off') {
    const calls: { url: string; method?: string; body?: string }[] = [];
    let kept = stored;
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        calls.push({ url, method: init?.method, body: init?.body as string | undefined });
        if (url === LOOKUP && init?.method === 'PUT') {
          kept = JSON.parse(String(init?.body)).town_lookup as 'on' | 'off';
          return new Response(JSON.stringify({ town_lookup: kept }));
        }
        if (url === LOOKUP) return new Response(JSON.stringify({ town_lookup: kept }));
        if (url === '/api/known-roads')
          return new Response(JSON.stringify({ roads: 0, trips: [] }));
        if (url === '/api/road-map')
          return new Response(
            JSON.stringify({
              served: SERVED,
              change: NO_CHANGE,
              last_change: null,
              limits: LIMITS,
              server_utc_offset_minutes: 60,
              planning_paused: false,
              planning_back_at: null,
            }),
          );
        return new Response('{}', { status: 404 });
      }),
    );
    return calls;
  }

  const lookupSwitch = async (): Promise<HTMLElement> =>
    within(
      await screen.findByRole('region', { name: 'Towns the planner may look up' }),
    ).getByLabelText(SWITCH);

  /** Whether the control reads as on, however the screen draws the switch. */
  const readsAsOn = (control: HTMLElement): boolean =>
    control.getAttribute('aria-checked') === 'true' ||
    (control as HTMLInputElement).checked === true;

  it.each([
    ['off', false],
    ['on', true],
  ])('shows the town lookup as the planner kept it (%s)', async (kept, shown) => {
    plannerWithTheSwitch(kept as 'on' | 'off');
    render(RoadMapPage);

    const lookup = await lookupSwitch();

    expect(
      readsAsOn(lookup),
      'the screen shows the choice the planner kept, never a guess of its own',
    ).toBe(shown);
  });

  it('keeps the choice the owner makes on the screen and then shows what the planner kept', async () => {
    const calls = plannerWithTheSwitch('on');
    render(RoadMapPage);
    const lookup = await lookupSwitch();

    await fireEvent.click(lookup);

    await vi.waitFor(() => expect(lookup).not.toBeChecked());
    expect(
      calls.filter((call) => call.url === LOOKUP && call.method === 'PUT').map((call) => call.body),
      'the choice goes to the planner once, as the closed choice, so it survives the next start',
    ).toEqual([JSON.stringify({ town_lookup: 'off' })]);
  });
});
