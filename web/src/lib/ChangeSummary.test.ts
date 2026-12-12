// Review (slice 12d, D559, D574): the changes as "+" and "−" lines, the map after them, the planner's download size,
// time and planning pause for exactly the changes, the sentence that the current map keeps working, the When choice
// ("Now" or "Tonight" at a time) and the main button's words, "Back to changes"; no refusal for size (D574), only the
// one-a-day and not-set-up refusals, with "Apply now" not offered. The component says what the planner answered; the
// plan is sent by the page.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { ChangePreview, RoadMapLimits } from './api';
import ChangeSummary from './ChangeSummary.svelte';

const PORTUGAL: ChangePreview = {
  added: [{ key: 'portugal', name: 'Portugal' }],
  removed: [],
  total_bytes: 6_800_000_000,
  estimate: { total_minutes: 58, pause_minutes: 41 },
  not_linked_note: null,
};
// France in place of the four French regions: 8.3 GB, above the former 8 GB limit (D574: no limit any more).
const FRANCE: ChangePreview = {
  added: [{ key: 'france', name: 'France' }],
  removed: [
    { key: 'rhone-alpes', name: 'Rhone-Alpes' },
    { key: 'midi-pyrenees', name: 'Midi-Pyrenees' },
  ],
  total_bytes: 8_300_000_000,
  estimate: { total_minutes: 71, pause_minutes: 50 },
  not_linked_note: null,
};
const LIMITS: RoadMapLimits = {
  next_rebuild_from: null,
  changes_available: true,
  rebuilds_set_up: true,
  helper_seen_at: null,
};

interface Shown {
  summary?: ChangePreview;
  regionCount?: number | null;
  refresh?: boolean;
  insideOf?: Record<string, string>;
  limits?: RoadMapLimits;
}

function show({
  summary = PORTUGAL,
  regionCount = 9,
  refresh = false,
  insideOf = {},
  limits = LIMITS,
}: Shown = {}) {
  const apply = vi.fn();
  const back = vi.fn();
  render(ChangeSummary, {
    summary,
    regionCount,
    refresh,
    insideOf,
    limits,
    serverOffsetMinutes: 60,
    apply,
    back,
  });
  return { apply, back, review: screen.getByRole('region', { name: 'Review' }) };
}

const zone = process.env.TZ;
afterEach(() => {
  vi.useRealTimers();
  if (zone === undefined) delete process.env.TZ;
  else process.env.TZ = zone;
});

describe('Review', () => {
  it('lists each change, the map after it, the size, time and pause, and that the current map keeps working', () => {
    const { review } = show();

    expect(within(review).getByRole('list', { name: 'Changes' })).toHaveTextContent('+ Portugal');
    expect(within(review).getByText('9 regions, 6.8 GB')).toBeVisible();
    expect(within(review).getByText('Download 6.8 GB')).toBeVisible();
    expect(within(review).getByText('Takes about 58 minutes')).toBeVisible();
    expect(
      within(review).getByText('Planning is paused about 41 minutes, near the end only'),
    ).toBeVisible();
    expect(
      within(review).getByText(/Your current map keeps working until the switch/),
    ).toBeVisible();
  });

  it('says a replaced region is inside the region that replaces it, and offers a big change without refusal (D574)', () => {
    const { review } = show({
      summary: FRANCE,
      regionCount: 5,
      insideOf: { 'rhone-alpes': 'France', 'midi-pyrenees': 'France' },
    });

    const lines = within(within(review).getByRole('list', { name: 'Changes' })).getAllByRole(
      'listitem',
    );
    expect(lines.map((line) => line.textContent?.trim())).toEqual([
      '+ France',
      '− Rhone-Alpes (inside France)',
      '− Midi-Pyrenees (inside France)',
    ]);
    expect(within(review).getByText('Download 8.3 GB')).toBeVisible();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(within(review).getByRole('button', { name: 'Apply now' })).toBeEnabled();
  });

  it('keeps the note of a region not linked by land as information, with "Apply now" offered', () => {
    const note = 'Utah is not linked by land to your other regions.';
    const { review } = show({ summary: { ...PORTUGAL, not_linked_note: note } });

    expect(within(review).getByRole('status')).toHaveTextContent(note);
    expect(within(review).getByRole('button', { name: 'Apply now' })).toBeVisible();
  });

  it.each([
    [
      'a day that already has a map',
      { ...LIMITS, next_rebuild_from: '2026-11-28T00:00:00Z' },
      'The next rebuild can start from 01:00 on 28 November.',
    ],
    [
      'no helper on the Pi',
      { ...LIMITS, rebuilds_set_up: false },
      "Rebuilds aren't set up on the Pi yet",
    ],
  ])('refuses on %s and offers no "Apply now", only "Back to changes"', (_why, limits, words) => {
    process.env.TZ = 'Europe/Rome';
    const { review } = show({ limits });

    expect(within(review).getByRole('alert')).toHaveTextContent(words);
    expect(within(review).queryByRole('button', { name: 'Apply now' })).not.toBeInTheDocument();
    expect(within(review).queryByRole('radio')).not.toBeInTheDocument();
    expect(within(review).getByRole('button', { name: 'Back to changes' })).toBeVisible();
  });

  it('applies now by default, or schedules for tonight at a time, the main button saying which', async () => {
    process.env.TZ = 'Europe/Rome';
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2030-12-01T20:00:00Z'));
    const { apply, review } = show();
    expect(within(review).getByRole('radio', { name: 'Now' })).toBeChecked();
    await fireEvent.click(within(review).getByRole('button', { name: 'Apply now' }));
    expect(apply).toHaveBeenLastCalledWith(null);

    await fireEvent.click(within(review).getByRole('radio', { name: 'Tonight' }));
    await fireEvent.input(within(review).getByLabelText('Start time'), {
      target: { value: '02:30' },
    });
    expect(within(review).queryByRole('button', { name: 'Apply now' })).not.toBeInTheDocument();
    const schedule = within(review).getByRole('button', { name: 'Schedule for 02:30' });
    expect(schedule).toHaveClass('primary');
    await fireEvent.click(schedule);

    expect(apply).toHaveBeenLastCalledWith('2030-12-02T01:30:00.000Z');
  });

  it('goes back to the changes, or, for a refresh, says the same regions and cancels', async () => {
    const changes = show();
    await fireEvent.click(within(changes.review).getByRole('button', { name: 'Back to changes' }));
    expect(changes.back).toHaveBeenCalledTimes(1);
    cleanup();

    const refresh = show({ summary: { ...PORTUGAL, added: [] }, regionCount: 8, refresh: true });
    expect(within(refresh.review).getByText('Same 8 regions, fresh map data')).toBeVisible();
    expect(within(refresh.review).queryByRole('list', { name: 'Changes' })).not.toBeInTheDocument();
    await fireEvent.click(within(refresh.review).getByRole('button', { name: 'Cancel' }));
    expect(refresh.back).toHaveBeenCalledTimes(1);
    cleanup();

    const unknown = show({ summary: { ...PORTUGAL, added: [] }, regionCount: null, refresh: true });
    expect(within(unknown.review).getByText('Same regions, fresh map data')).toBeVisible();
  });
});
