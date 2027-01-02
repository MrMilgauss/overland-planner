// One stop as both screens draw it (D444): the Itinerary and the stints dialog share this row, so a stop looks the
// same everywhere. On the right, "total" in bold over the parts line, which names what the stop's time is made of
// instead of adding it up: "drive" the road into the stop, "trail" the off-road part of a trail or of a trail driven
// back, "visit" a visit, joined by " · " (owner decision 2026-12-14: one number held the drive and the trail together,
// so nobody could tell a trail's own 6h50 from the road that reaches it).
// Since 2026-12-30 a stop also carries the unpaved km of the road into it and the km nobody could check, and the row
// has two layouts: which one a stop gets follows from the stop itself, never from the width its text is drawn at. The
// cases here read the figures and the layout a stop gets; the pixels of both layouts are in
// tests/e2e/stop-figures-layout.spec.ts, which no jsdom can measure.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, as Itinerary.test.ts); the kinds of row are a closed
// list, walked case by case here, and the arithmetic is property-tested in stintLayout.test.ts.
import '@testing-library/jest-dom/vitest';
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { cleanup, render } from '@testing-library/svelte';
import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import StopRow from './StopRow.svelte';
import type { PlanStop } from './api';
import { StintLayout } from './stintLayout';

afterEach(cleanup);

// The first render of the file sets the component up (about 18 ms); it is done once here so that each test's own time
// on the run's receipt is the time of its own row, well inside the 10 ms of a unit test.
beforeAll(() => {
  render(StopRow, { props: { stop: START, disc: 'S' } });
  cleanup();
});

const START: PlanStop = {
  name: 'Casa Marco, Torino',
  type: 'poi',
  leg_km: null,
  leg_s: null,
  cumulative_km: null,
  cumulative_s: 0,
  track_km: null,
  offroad_s: null,
  entry: null,
  exit: null,
};

/** The stop the planner stored: a visit is absent when Marco set none. */
function stored(
  type: PlanStop['type'],
  leg: number | null,
  offroad: number | null,
  visit: number | 'none',
): PlanStop {
  const row: PlanStop = {
    ...START,
    name: 'Via del Sale',
    type,
    leg_s: leg,
    offroad_s: offroad,
    cumulative_s: (leg ?? 0) + (offroad ?? 0) + (visit === 'none' ? 0 : visit),
  };
  return visit === 'none' ? row : { ...row, visit_s: visit };
}

const SOURCE = path.resolve(__dirname, '..');

/** Every file of the web source, by its path from the source folder; the folder of this test included. */
function sourceFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    return entry.isDirectory() ? sourceFiles(full) : [path.relative(SOURCE, full)];
  });
}

/** The row as the screens draw it: the stop and the figures the itinerary gives it. */
function draw(stop: PlanStop): HTMLElement {
  const layout = new StintLayout([START, stop], []);
  render(StopRow, { props: { stop, disc: '2', figures: layout.figures(1) } });
  return document.querySelector('.figures') as HTMLElement;
}

/** The second figure line of the row. */
function partsLine(stop: PlanStop): string | undefined {
  return draw(stop).querySelector('.parts')?.textContent ?? undefined;
}

describe('the parts of a stop', () => {
  // leg 4800 reads "1h20", off-road 24600 reads "6h50", a visit of 3600 "1h00"; a missing one reads "0h00".
  const CASES: [PlanStop['type'], number | null, number | null, number | 'none', string][] = [
    ['poi', null, null, 'none', 'drive 0h00'],
    ['poi', null, null, 0, 'drive 0h00'],
    ['poi', null, null, 3600, 'drive 0h00 · visit 1h00'],
    ['poi', 4800, null, 'none', 'drive 1h20'],
    ['poi', 4800, null, 0, 'drive 1h20'],
    ['poi', 4800, null, 3600, 'drive 1h20 · visit 1h00'],
    ['track', null, 24600, 'none', 'drive 0h00 · trail 6h50'],
    ['track', null, 24600, 0, 'drive 0h00 · trail 6h50'],
    ['track', null, 24600, 3600, 'drive 0h00 · trail 6h50 · visit 1h00'],
    ['track', 4800, 24600, 'none', 'drive 1h20 · trail 6h50'],
    ['track', 4800, 24600, 0, 'drive 1h20 · trail 6h50'],
    ['track', 4800, 24600, 3600, 'drive 1h20 · trail 6h50 · visit 1h00'],
    ['retrace', null, 24600, 'none', 'drive 0h00 · trail 6h50'],
    ['retrace', null, 24600, 0, 'drive 0h00 · trail 6h50'],
    ['retrace', null, 24600, 3600, 'drive 0h00 · trail 6h50 · visit 1h00'],
    ['retrace', 4800, 24600, 'none', 'drive 1h20 · trail 6h50'],
    ['retrace', 4800, 24600, 0, 'drive 1h20 · trail 6h50'],
    ['retrace', 4800, 24600, 3600, 'drive 1h20 · trail 6h50 · visit 1h00'],
    ['track', 4800, null, 'none', 'drive 1h20 · trail 0h00'],
    ['poi', 300, null, 'none', 'drive 0h05'],
    ['poi', 300, null, 7200, 'drive 0h05 · visit 2h00'],
  ];

  it.each(CASES)(
    'a %s reached by %s seconds of road, %s off road, visit %s, reads "%s"',
    (type, leg, offroad, visit, line) => {
      expect(partsLine(stored(type, leg, offroad, visit))).toBe(line);
    },
  );

  // The surface of the road into the stop (D586, D587, owner 2026-12-30, acceptance 9): every stop with a drive
  // names both figures, 0 as 0, so the rider sees that the road was read; a stop with no drive of its own, and a
  // stop of a plan that read no road, name neither.
  const SURFACE_CASES: [number | null, number | null, string][] = [
    [null, null, 'drive 1h20'],
    [0, 0, 'drive 1h20 · 0.0 km unpaved · 0.0 km surface unknown'],
    [300, 0, 'drive 1h20 · 0.3 km unpaved · 0.0 km surface unknown'],
    [0, 1200, 'drive 1h20 · 0.0 km unpaved · 1.2 km surface unknown'],
    [5000, 1200, 'drive 1h20 · 5.0 km unpaved · 1.2 km surface unknown'],
    // a small piece is never rounded away (owner 2026-12-30)
    [140, 0, 'drive 1h20 · 0.14 km unpaved · 0.0 km surface unknown'],
  ];

  it.each(SURFACE_CASES)(
    'a road of %s unpaved metres and %s metres nobody checked reads "%s"',
    (unpaved, unknown, line) => {
      const stop = {
        ...stored('poi', 4800, null, 'none'),
        leg_unpaved_m: unpaved,
        leg_unknown_m: unknown,
      };

      expect(partsLine(stop)).toBe(line);
    },
  );

  // Which layout the row gets follows from the stop alone, never from how wide its text happens to be drawn: a stop
  // that carries the surface of its road gets the row whose figures may take a line of their own, every other stop
  // keeps the row of every plan before those figures. The widths themselves are measured in a real browser
  // (tests/e2e/stop-figures-layout.spec.ts).
  it.each<[string, number | null, number | null, boolean]>([
    ['a plan that read no road', null, null, false],
    ['a road read as paved from end to end', 0, 0, true],
    ['an unpaved road', 5000, 1200, true],
    ['an unpaved road and no unknown metres', 300, null, true],
  ])('%s: the row carries the surface layout %s', (_case, unpaved, unknown, surfaced) => {
    const stop = {
      ...stored('poi', 4800, null, 'none'),
      leg_unpaved_m: unpaved,
      leg_unknown_m: unknown,
    };

    draw(stop);

    expect(document.querySelector('.stop-row')?.classList.contains('with-surface')).toBe(surfaced);
  });

  it('reads a trail of 8h10 as its drive and its trail, under the total in bold', () => {
    const figures = draw(stored('track', 4800, 24600, 'none'));

    expect(figures).toHaveTextContent(/^total 8h10\s*drive 1h20 · trail 6h50$/);
    expect(figures.querySelector('strong')).toHaveTextContent('total 8h10');
  });

  it('reads a place reached in 0h05 with a stay of 2h00 as its drive and its visit', () => {
    const figures = draw(stored('poi', 300, null, 7200));

    expect(figures).toHaveTextContent(/^total 2h05\s*drive 0h05 · visit 2h00$/);
  });

  // The words of the retired figure are joined at run time, so that this check never counts itself; it reads the web
  // source as tokens.test.ts reads app.css (D265 style).
  it('leaves the retired wording of the second figure line in no file of the web source', () => {
    const retired = ['this', 'stop'].join(' ');

    const offenders = sourceFiles(SOURCE).filter((file) =>
      readFileSync(path.join(SOURCE, file), 'utf8').includes(retired),
    );

    expect(offenders).toEqual([]);
  });

  it('shows no figures on a stop the itinerary gives none, the Start', () => {
    const layout = new StintLayout([START, stored('poi', 4800, null, 'none')], []);
    render(StopRow, { props: { stop: START, disc: 'S', figures: layout.figures(0) } });

    expect(document.querySelector('.figures')).toBeNull();
    expect(document.querySelector('.name')).toHaveTextContent('Casa Marco, Torino');
  });
});
