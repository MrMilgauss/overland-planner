// The change box (D495, D502, D513 3): what changed since the last ready route, on Your route between the summary and
// the itinerary. "Since your route of {when}"; the signed total and the road / off-road line (a part reading 0.0 km or
// 0h00 has no sign); one row per changed stop with StopRow's disc (a removed one grey, at its old place, its name
// struck through) and "added", "removed" or "was N"; the roads to check only when both counts are known and differ;
// past three stop rows "Show N more". `unchanged` reads one line.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); parametrized examples per rule.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import ChangeBox from './ChangeBox.svelte';
import type { ChangedStop, RunChanges } from './api';

afterEach(cleanup);

// Local times, so planWhen reads them the same in any zone.
const NOW = new Date(2026, 11, 7, 15, 0);
const YESTERDAY_1810 = new Date(2026, 11, 6, 18, 10).toISOString();

function changes(fields: Partial<RunChanges> = {}): RunChanges {
  return {
    since: YESTERDAY_1810,
    previous_run_id: 'r6',
    unchanged: false,
    stops: [],
    stop_count: 5,
    previous_stop_count: 5,
    total_km: 0,
    total_s: 0,
    road_km: 0,
    road_s: 0,
    offroad_km: 0,
    offroad_s: 0,
    to_check_before: null,
    to_check_after: null,
    ...fields,
  };
}

function stop(name: string, fields: Partial<ChangedStop>): ChangedStop {
  return {
    item_id: name,
    name,
    type: 'poi',
    change: 'added',
    row: 1,
    was_row: null,
    ...fields,
  };
}

const box = () => screen.getByRole('group', { name: 'What changed' });
const rows = () => within(box()).queryAllByRole('listitem');

describe('ChangeBox', () => {
  // D495, D502: at 390 px every line stays on one line (CI run 47896188143: the road / off-road line wrapped to two
  // lines in WebKit); a line too long is cut with "…" and kept whole in its title.
  it.each<[string, RunChanges]>([
    [
      'a route that changed',
      changes({
        total_km: -29.8,
        total_s: -5340,
        road_km: -12.3,
        road_s: -1500,
        offroad_km: -17.5,
        offroad_s: -3840,
        to_check_before: 0,
        to_check_after: 2,
      }),
    ],
    ['a route that did not change', changes({ unchanged: true })],
  ])('keeps every line of %s on one line, whole in its title', (_case, shown) => {
    render(ChangeBox, { props: { changes: shown, now: NOW } });

    const lines = [...box().querySelectorAll('p')];
    expect(lines.length).toBeGreaterThan(0);
    for (const line of lines) {
      expect(line).toHaveClass('one-line');
      expect(line).toHaveAttribute('title', line.textContent?.trim());
    }
  });

  it('reads only "No changes since your route of {when}." when nothing changed', () => {
    render(ChangeBox, { props: { changes: changes({ unchanged: true }), now: NOW } });

    expect(box()).toHaveTextContent(/^No changes since your route of Yesterday, 18:10\.$/);
  });

  it.each([
    // total_km, total_s, road_km, road_s, offroad_km, offroad_s, total line, parts line
    [
      -29.8,
      -5340,
      -29.8,
      -5340,
      0,
      0,
      '−29.8 km · −1h29',
      'Road −29.8 km −1h29 · Off-road 0.0 km 0h00',
    ],
    [
      12.4,
      1500,
      10,
      900,
      2.4,
      600,
      '+12.4 km · +0h25',
      'Road +10.0 km +0h15 · Off-road +2.4 km +0h10',
    ],
    [0.04, -10, 0.04, -10, 0, 0, '0.0 km · 0h00', 'Road 0.0 km 0h00 · Off-road 0.0 km 0h00'],
  ])(
    'heads the box with the earlier route and signs each part that did not read zero (%s km, %s s)',
    (total_km, total_s, road_km, road_s, offroad_km, offroad_s, total, parts) => {
      render(ChangeBox, {
        props: {
          changes: changes({ total_km, total_s, road_km, road_s, offroad_km, offroad_s }),
          now: NOW,
        },
      });

      expect(within(box()).getByText('Since your route of Yesterday, 18:10')).toBeInTheDocument();
      expect(within(box()).getByText(total)).toBeInTheDocument();
      expect(within(box()).getByText(parts)).toBeInTheDocument();
    },
  );

  it('gives each changed stop its disc and its word: S, a number, E, a removed one grey at its old place', async () => {
    render(ChangeBox, {
      props: {
        changes: changes({
          stop_count: 5,
          previous_stop_count: 6,
          stops: [
            stop('Via del Sale', { type: 'track', change: 'removed', row: null, was_row: 3 }),
            stop('Lago Nero', { change: 'added', row: 3 }),
            stop('Briancon', { change: 'moved', row: 0, was_row: 2 }),
            stop('Casa Marco', { change: 'moved', row: 4, was_row: 1 }),
          ],
        }),
        now: NOW,
      },
    });

    await fireEvent.click(within(box()).getByRole('button', { name: 'Show 1 more' }));
    const read = rows().map((row) => [
      row.querySelector('.disc')?.textContent,
      row.querySelector('.disc')?.getAttribute('data-kind'),
      row.querySelector('.name')?.textContent,
      row.querySelector('.what')?.textContent,
    ]);
    expect(read).toEqual([
      ['4', 'gone', 'Via del Sale', 'removed'],
      ['4', 'place', 'Lago Nero', 'added'],
      ['S', 'place', 'Briancon', 'was 3'],
      ['E', 'place', 'Casa Marco', 'was 2'],
    ]);
    expect(within(rows()[0]).getByText('Via del Sale').closest('s')).not.toBeNull();
    expect(within(rows()[1]).getByText('Lago Nero').closest('s')).toBeNull();
    expect(within(rows()[0]).getByText('Via del Sale')).toHaveAttribute('title', 'Via del Sale');
  });

  it('colours an added trail as the trip tile, green', () => {
    render(ChangeBox, {
      props: {
        changes: changes({ stops: [stop('Assietta', { type: 'track', change: 'added', row: 2 })] }),
        now: NOW,
      },
    });

    expect(rows()[0].querySelector('.disc')).toHaveAttribute('data-kind', 'trail');
  });

  it.each([
    [2, 3, 'Roads to check on the ground: 2 → 3'],
    [0, 2, 'Roads to check on the ground: 0 → 2'],
    [2, 2, null],
    [null, 3, null],
    [2, null, null],
  ])(
    'shows the roads to check only when both counts are known and differ (%s → %s)',
    (before, after, line) => {
      render(ChangeBox, {
        props: {
          changes: changes({ total_km: 1, to_check_before: before, to_check_after: after }),
          now: NOW,
        },
      });

      if (line === null)
        expect(within(box()).queryByText(/Roads to check/)).not.toBeInTheDocument();
      else expect(within(box()).getByText(line)).toBeInTheDocument();
    },
  );

  it('folds more than three changed stops behind "Show N more", and shows them all when pressed', async () => {
    const five = ['A', 'B', 'C', 'D', 'E'].map((name, at) =>
      stop(name, { change: 'added', row: at + 1 }),
    );
    render(ChangeBox, {
      props: { changes: changes({ stop_count: 7, stops: five }), now: NOW },
    });

    expect(rows().map((row) => row.querySelector('.name')?.textContent)).toEqual(['A', 'B', 'C']);
    await fireEvent.click(within(box()).getByRole('button', { name: 'Show 2 more' }));
    expect(rows()).toHaveLength(5);
    expect(within(box()).queryByRole('button', { name: /more/ })).not.toBeInTheDocument();
  });

  it('offers no "Show more" for three changed stops', () => {
    const three = ['A', 'B', 'C'].map((name, at) => stop(name, { change: 'added', row: at + 1 }));
    render(ChangeBox, { props: { changes: changes({ stops: three }), now: NOW } });

    expect(rows()).toHaveLength(3);
    expect(within(box()).queryByRole('button')).not.toBeInTheDocument();
  });
});
