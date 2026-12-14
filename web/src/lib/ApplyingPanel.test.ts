// Applying (slice 12d, D559, D562, D565, D570, D573): when the rebuild started and should be ready, what is applied, the
// four steps with the time each ended, the current step's progress (the download's bytes with a bar, the build's minutes
// left), the screen locked, and Cancel, which keeps the current map: 202 says the rebuild is being stopped; during the
// switch, or after a 409 too_late_to_stop, no Cancel and the too-late words. Every figure is the planner's answer.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one test per behaviour.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import { PlannerError, type RoadMapChange } from './api';
import ApplyingPanel from './ApplyingPanel.svelte';

const NOW = Date.parse('2026-12-12T20:17:00Z');
// The clock time of an instant in the browser's zone, as the panel says every time.
const hhmm = (iso: string): string =>
  new Date(iso).toLocaleTimeString('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  });

const PORTUGAL = { added: [{ key: 'portugal', name: 'Portugal' }], removed: [] };
const running = (step: string, ended: (string | null)[], extra: Partial<RoadMapChange> = {}) => ({
  state: 'running',
  step,
  steps_done: ['checking', 'downloading', 'building', 'switching'].indexOf(step),
  started_at: '2026-12-12T20:00:00Z',
  ready_about: '2026-12-12T20:58:00Z',
  steps: ['checking', 'downloading', 'building', 'switching'].map((name, index) => ({
    step: name,
    ended_at: ended[index] ?? null,
  })),
  download: null,
  start_at: null,
  ...PORTUGAL,
  ...extra,
});
const DOWNLOADING = running('downloading', ['2026-12-12T20:01:00Z'], {
  download: { done_bytes: 2_100_000_000, total_bytes: 5_100_000_000 },
});

function show(change: RoadMapChange, more: Record<string, unknown> = {}) {
  const cancel = vi.fn(async (): Promise<'stopping' | 'ended'> => 'stopping');
  render(ApplyingPanel, {
    props: {
      change,
      downloadBytes: null,
      backAt: null,
      now: NOW,
      piOffset: 60,
      cancel,
      ...more,
    },
  });
  return { panel: screen.getByRole('region', { name: 'Applying' }), cancel };
}
const steps = () =>
  within(screen.getByRole('list', { name: 'Rebuild steps' })).getAllByRole('listitem');

describe('Applying', () => {
  it('says when it started, what is applied, the four steps with their end times and the download as it arrives', () => {
    const { panel } = show(DOWNLOADING);

    expect(panel).toHaveTextContent(
      `Started ${hhmm('2026-12-12T20:00:00Z')} · ready about ${hhmm('2026-12-12T20:58:00Z')}`,
    );
    expect(within(panel).getByText('+ Portugal')).toBeVisible();
    expect(panel).toHaveTextContent('You can close this page; the Pi carries on');
    const [check, download, build, swap] = steps();
    expect(check).toHaveTextContent(`Check room on the Pi done ${hhmm('2026-12-12T20:01:00Z')}`);
    expect(download).toHaveAttribute('aria-current', 'step');
    expect(download).toHaveTextContent('Download 5.1 GB');
    expect(download).toHaveTextContent('2.1 of 5.1 GB · 41 %');
    expect(within(download).getByRole('progressbar')).toHaveAttribute('aria-valuenow', '41');
    expect(build).toHaveTextContent('Build the new map, planning paused');
    expect(swap).toHaveTextContent('Switch to the new map');
    expect(panel).toHaveTextContent('Region changes are locked until this finishes.');
    expect(panel).toHaveTextContent('Cancelling keeps your current map');
    expect(
      within(panel)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim()),
    ).toEqual(['Cancel']);
  });

  it('says the minutes left on the build step, counted to when planning is back', () => {
    show(running('building', ['2026-12-12T20:01:00Z', '2026-12-12T20:10:00Z']), {
      backAt: '2026-12-12T20:48:00Z',
    });

    const [, download, build] = steps();
    expect(download).toHaveTextContent(`done ${hhmm('2026-12-12T20:10:00Z')}`);
    expect(build).toHaveAttribute('aria-current', 'step');
    expect(build).toHaveTextContent('about 31 minutes left');
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument();
  });

  it('says the download the planner gives for the change, even when this page did not show Review (D578)', () => {
    show({
      state: 'planned',
      start_at: '2030-12-02T01:00:00Z',
      ...PORTUGAL,
      download_bytes: 400_000_000,
    });

    expect(steps()[1]).toHaveTextContent('Download 0.4 GB');
  });

  it('shows a planned change with its start time, the size Review gave and no step begun, and Cancel', () => {
    const { panel } = show(
      { state: 'planned', start_at: '2030-12-02T01:00:00Z', added: [], removed: [] },
      { downloadBytes: 6_400_000_000 },
    );

    expect(panel).toHaveTextContent('Rebuild planned for');
    expect(panel).not.toHaveTextContent('Started');
    expect(panel).toHaveTextContent('Fresh map data for the same regions');
    expect(steps()[1]).toHaveTextContent('Download 6.4 GB');
    expect(within(panel).queryByRole('listitem', { current: 'step' })).not.toBeInTheDocument();
    expect(
      within(panel)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim()),
    ).toEqual(['Cancel']);
  });

  it('says the rebuild is being stopped, without promising the stop, when Cancel is answered 202', async () => {
    const { panel, cancel } = show(DOWNLOADING);

    await fireEvent.click(within(panel).getByRole('button', { name: 'Cancel' }));

    expect(cancel).toHaveBeenCalledOnce();
    expect(
      await within(panel).findByText(
        'Stopping the rebuild... If the new map is already being switched in, it will finish.',
      ),
    ).toBeVisible();
    expect(within(panel).queryByRole('button', { name: 'Cancel' })).not.toBeInTheDocument();
  });

  it('offers no Cancel while the new map is switched in, and says it is too late', () => {
    const { panel } = show(running('switching', ['2026-12-12T20:01:00Z', '2026-12-12T20:10:00Z']));

    expect(panel).toHaveTextContent('Too late to cancel: the new map is ready in a moment.');
    expect(within(panel).queryByRole('button', { name: 'Cancel' })).not.toBeInTheDocument();
  });

  it('says the same too-late words when the planner refuses a Cancel pressed just before the switch', async () => {
    const { panel } = show(DOWNLOADING, {
      cancel: vi.fn(async () => {
        throw new PlannerError(
          'Too late to stop: the new map is being switched in',
          409,
          'too_late_to_stop',
        );
      }),
    });

    await fireEvent.click(within(panel).getByRole('button', { name: 'Cancel' }));

    expect(
      await within(panel).findByText('Too late to cancel: the new map is ready in a moment.'),
    ).toBeVisible();
    expect(within(panel).queryByRole('button', { name: 'Cancel' })).not.toBeInTheDocument();
  });

  it('keeps Cancel and says the planner’s words when it refuses for another reason', async () => {
    const { panel } = show(DOWNLOADING, {
      cancel: vi.fn(async () => {
        throw new PlannerError('The changes folder cannot be written', 503, 'changes_unavailable');
      }),
    });

    await fireEvent.click(within(panel).getByRole('button', { name: 'Cancel' }));

    expect(await within(panel).findByRole('alert')).toHaveTextContent(
      'The changes folder cannot be written',
    );
    expect(within(panel).getByRole('button', { name: 'Cancel' })).toBeVisible();
  });
});
