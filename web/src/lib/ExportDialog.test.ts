// Export GPX (slice 11, D524, D528, D537): `downloadGpx` fetches a file and saves it under the planner's name, a refusal
// being a PlannerError in the planner's words; the Export GPX dialog lists the whole trip and each stint as on Your
// route ("<name> · N stops · km · time", "N to check", the stint bands), the file name under each row, one Download per
// row, one download at a time, and a refusal as a red line under its own row. The planner is stubbed at fetch for
// `downloadGpx`, and at the api module (the port of the dialog) for the dialog.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); the figures are property-tested in stintLayout.test.ts.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import ExportDialog from './ExportDialog.svelte';
import { PlannerError, type ExportFiles, type PlanRunDetail, type PlanStop } from './api';

const api = vi.hoisted(() => ({
  downloadGpx: vi.fn<(href: string, fallbackName?: string) => Promise<void>>(),
  listExportFiles: vi.fn<(id: string) => Promise<ExportFiles>>(),
}));
vi.mock('./api', async (actual) => ({ ...(await actual<typeof import('./api')>()), ...api }));

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

const H = 3600;
const CHECK = { tag: 'Unpaved', sentence: 'Check the road on the ground.' };

function stop(name: string, cumulative_s: number, cumulative_km: number, check = false): PlanStop {
  return {
    name,
    type: 'poi',
    cumulative_s,
    cumulative_km,
    check: check ? CHECK : null,
  } as PlanStop;
}

// The route of D538: 14h01m20s and 300.04 km, cut at Via del Sale after 4h00m40s and 120.06 km.
const STOPS = [
  stop('Casa Marco, Torino', 0, 0),
  stop('Briancon', 3 * H + 20, 80.03, true),
  stop('Lago del Moncenisio', 4 * H + 40, 120.06),
  stop('Via del Sale', 12 * H + 40, 250.02, true),
  stop('Casa Marco, Torino', 14 * H + 80, 300.04, true),
];
const RUN = { id: 'r7', stops: STOPS } as unknown as PlanRunDetail;
const STINTS = [
  { starts_at: 0, name: 'Alps run' },
  { starts_at: 3, name: null },
];
const FILES: ExportFiles = {
  files: [
    { stint: null, file_name: 'Alpi 2026-12-09 10.00.gpx', href: '/api/plan-runs/r7/export.gpx' },
    {
      stint: 1,
      name: 'Alps run',
      file_name: 'Alpi 2026-12-09 10.00 stint 1.gpx',
      href: '/api/plan-runs/r7/stints/1/export.gpx',
    },
    {
      stint: 2,
      name: 'Stint 2',
      file_name: 'Alpi 2026-12-09 10.00 stint 2.gpx',
      href: '/api/plan-runs/r7/stints/2/export.gpx',
    },
  ],
};

function open() {
  const onclose = vi.fn();
  render(ExportDialog, {
    props: { run: RUN, stints: STINTS, wholeTrip: '/api/plan-runs/r7/export.gpx', onclose },
  });
  return { dialog: screen.getByRole('dialog', { name: 'Export GPX' }), onclose };
}

const rows = (dialog: HTMLElement): HTMLElement[] => within(dialog).getAllByRole('listitem');
const download = (row: HTMLElement): HTMLElement =>
  within(row).getByRole('button', { name: 'Download' });

describe('ExportDialog', () => {
  beforeEach(() => {
    api.downloadGpx.mockReset().mockResolvedValue(undefined);
    api.listExportFiles.mockReset().mockResolvedValue(FILES);
  });

  it('lists the whole trip, then each stint with its figures, its roads to check and its band', async () => {
    const { dialog } = open();

    const [whole, first, second] = rows(dialog);
    expect(rows(dialog)).toHaveLength(3);
    expect(whole).toHaveTextContent('Whole trip · 5 stops · 300.0 km · 14h01');
    expect(first).toHaveTextContent('Alps run · 3 stops · 120.1 km · 4h01');
    expect(first).toHaveTextContent('1 to check');
    expect(second).toHaveTextContent('Stint 2 · 2 stops · 179.9 km · 10h00');
    expect(second).toHaveTextContent('2 to check');
    expect(whole.querySelector('.band')).toBeNull();
    expect(first.querySelector('.band')).toHaveAttribute('data-band', 'a');
    expect(second.querySelector('.band')).toHaveAttribute('data-band', 'b');
    await waitFor(() => expect(whole).toHaveTextContent('Alpi 2026-12-09 10.00.gpx'));
    expect(second).toHaveTextContent('Alpi 2026-12-09 10.00 stint 2.gpx');
    expect(api.listExportFiles).toHaveBeenCalledWith('r7');
  });

  it("downloads each row's own file under its listed name, and stays open", async () => {
    const { dialog } = open();
    await waitFor(() => expect(rows(dialog)[2]).toHaveTextContent('stint 2.gpx'));

    await fireEvent.click(download(rows(dialog)[2]));
    await fireEvent.click(download(rows(dialog)[0]));

    await waitFor(() =>
      expect(api.downloadGpx.mock.calls).toEqual([
        ['/api/plan-runs/r7/stints/2/export.gpx', 'Alpi 2026-12-09 10.00 stint 2.gpx'],
        ['/api/plan-runs/r7/export.gpx', 'Alpi 2026-12-09 10.00.gpx'],
      ]),
    );
    expect(screen.getByRole('dialog', { name: 'Export GPX' })).toBeInTheDocument();
  });

  it('downloads one file at a time', async () => {
    let finish = (): void => {};
    api.downloadGpx.mockReturnValue(new Promise<void>((resolve) => (finish = resolve)));
    const { dialog } = open();

    await fireEvent.click(download(rows(dialog)[1]));

    for (const row of rows(dialog)) expect(download(row)).toBeDisabled();
    finish();
    await waitFor(() => expect(download(rows(dialog)[2])).toBeEnabled());
  });

  it('shows a refusal as a red line under its own row only', async () => {
    api.downloadGpx.mockRejectedValue(
      new PlannerError('The road map changed since this plan.', 409),
    );
    const { dialog } = open();

    await fireEvent.click(download(rows(dialog)[2]));

    await waitFor(() =>
      expect(within(rows(dialog)[2]).getByRole('alert')).toHaveTextContent(
        'The road map changed since this plan.',
      ),
    );
    expect(within(rows(dialog)[1]).queryByRole('alert')).not.toBeInTheDocument();
    expect(download(rows(dialog)[1])).toBeEnabled();
  });
});

describe('downloadGpx', () => {
  async function real(): Promise<(typeof import('./api'))['downloadGpx']> {
    return (await vi.importActual<typeof import('./api')>('./api')).downloadGpx;
  }

  function saving(): { names: string[]; revoked: string[] } {
    const saved = { names: [] as string[], revoked: [] as string[] };
    URL.createObjectURL = vi.fn(() => 'blob:gpx-1');
    URL.revokeObjectURL = vi.fn((url: string) => void saved.revoked.push(url));
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      if (this.href === 'blob:gpx-1') saved.names.push(this.download);
    });
    return saved;
  }

  const gpx = (headers: Record<string, string> = {}): Response =>
    new Response('<gpx/>', {
      status: 200,
      headers: { 'Content-Type': 'application/gpx+xml', ...headers },
    });

  it.each([
    [
      'the name the planner gives it',
      { 'Content-Disposition': 'attachment; filename="Alpi stint 2.gpx"' },
      'Alpi stint 2.gpx',
    ],
    ['the listed name when the planner gives none', {}, 'listed.gpx'],
  ])('saves the file under %s', async (_, headers, name) => {
    const fetching = vi.fn(async () => gpx(headers));
    vi.stubGlobal('fetch', fetching);
    const saved = saving();

    await (
      await real()
    )('/api/plan-runs/r7/stints/2/export.gpx', 'listed.gpx');

    expect(fetching).toHaveBeenCalledWith('/api/plan-runs/r7/stints/2/export.gpx');
    expect(saved.names).toEqual([name]);
    vi.unstubAllGlobals();
  });

  it('revokes the address of the file a minute after the save, not before', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => gpx()),
    );
    const saved = saving();
    vi.useFakeTimers({ toFake: ['setTimeout'] });

    await (
      await real()
    )('/api/plan-runs/r7/export.gpx', 'x.gpx');
    await vi.advanceTimersByTimeAsync(59_000);
    expect(saved.revoked).toEqual([]);
    await vi.advanceTimersByTimeAsync(1_000);

    expect(saved.revoked).toEqual(['blob:gpx-1']);
    vi.unstubAllGlobals();
  });

  it.each([
    [
      'the planner refuses: its own words, and no file',
      async () =>
        new Response(
          JSON.stringify({
            code: 'road_shapes_unavailable',
            message: 'Road shapes could not be fetched.',
          }),
          {
            status: 503,
          },
        ),
      'Road shapes could not be fetched.',
    ],
    [
      'the planner cannot be reached: the generic sentence, and no file',
      async () => {
        throw new TypeError('network down');
      },
      'The file could not be made. Please try again.',
    ],
  ])('when %s', async (_, answer, message) => {
    vi.stubGlobal('fetch', vi.fn(answer));
    const saved = saving();

    const refused = (await real())('/api/plan-runs/r7/export.gpx', 'x.gpx');

    await expect(refused).rejects.toBeInstanceOf(PlannerError);
    await expect(refused).rejects.toThrow(message);
    expect(saved.names).toEqual([]);
    vi.unstubAllGlobals();
  });
});
