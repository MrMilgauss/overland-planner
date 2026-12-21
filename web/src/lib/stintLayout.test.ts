// The stint figures (D424, D428): per stop its parts, kept apart - the drive into it, a trail's own time and any visit
// (owner decision 2026-12-14) - and its "total" (from the first stop of its stint), and per stint its name, rows, stop
// count and total. The web computes them from the stored per-stop seconds; the planner never does.
// The row's parts line is StopRow's, read in StopRow.test.ts; here the parts are seconds.
// The property test draws its cases from a seeded generator: no Hypothesis or fast-check in the web stack.
import { describe, expect, it } from 'vitest';
import type { PlanStop } from './api';
import { minutesText } from './duration';
import { kmTenths } from './legKm';
import { roundHalfEven } from './rounding';
import { StintLayout, type Stint } from './stintLayout';
import { clearedLine, headingText } from './stintText';

const H = 3600;

function stop(
  name: string,
  type: PlanStop['type'],
  seconds: { leg?: number | null; offroad?: number | null; visit?: number | null },
): PlanStop {
  return {
    name,
    type,
    leg_km: null,
    leg_s: seconds.leg ?? null,
    cumulative_km: null,
    cumulative_s: null,
    track_km: null,
    offroad_s: seconds.offroad ?? null,
    entry: null,
    exit: null,
    visit_s: seconds.visit,
  };
}

/** The stored cumulative_s of every row: the running sum of the rows' own seconds, as the planner stores it. */
function withCumulative(stops: PlanStop[]): PlanStop[] {
  let sum = 0;
  return stops.map((row) => {
    sum += (row.leg_s ?? 0) + (row.offroad_s ?? 0) + (row.visit_s ?? 0);
    return { ...row, cumulative_s: sum };
  });
}

/** The owner's example (D423): 3h00 to Briancon (plus `visit`), 1h00 to the lake, Via del Sale 1h30 + 6h30, home 2h00. */
function owners(visit = 0): PlanStop[] {
  return withCumulative([
    stop('Casa Marco, Torino', 'poi', { visit: 0 }),
    stop('Briancon', 'poi', { leg: 3 * H, visit }),
    stop('Lago del Moncenisio', 'poi', { leg: 1 * H, visit: 0 }),
    stop('Via del Sale', 'track', { leg: 1.5 * H, offroad: 6.5 * H }),
    stop('Casa Marco, Torino', 'poi', { leg: 2 * H, visit: 0 }),
  ]);
}

/** What the row shows: the seconds of its parts (drive, trail, visit; none absent) and its total. */
function shown(
  layout: StintLayout,
  row: number,
): [[number, number | null, number | null], string] | undefined {
  const figures = layout.figures(row);
  return (
    figures && [[figures.drive_s, figures.trail_s, figures.visit_s], minutesText(figures.total_min)]
  );
}

/** The rows LAW1 and LAW2 are drawn over: one stop of a drawn kind, with its road, off-road and visit seconds; a place
 * never stores off-road seconds and a trail never stores a visit, as the planner writes them. */
function drawnStopRows(draws: number): PlanStop[] {
  let seed = 20261214;
  const random = (): number => {
    seed = (seed * 1103515245 + 12345) % 2 ** 31;
    return seed / 2 ** 31;
  };
  const types: PlanStop['type'][] = ['poi', 'track', 'retrace'];
  return Array.from({ length: draws }, () => {
    const type = types[Math.floor(random() * 3)];
    return stop(`r1`, type, {
      leg: random() < 0.2 ? null : Math.floor(random() * 9 * H),
      offroad: type === 'poi' || random() < 0.2 ? null : Math.floor(random() * 7 * H),
      visit: type === 'poi' && random() < 0.5 ? Math.floor(random() * 3 * H) : null,
    });
  });
}

const CUT_AT_VIA: Stint[] = [
  { starts_at: 0, name: null },
  { starts_at: 3, name: null },
];

/** The owner's example with a town the planner added ending the first stint: 20 min of road to it, 2h00 on from it. */
function owner_with_a_town(): PlanStop[] {
  return withCumulative([
    stop('Casa Marco, Torino', 'poi', { visit: 0 }),
    stop('Briancon', 'poi', { leg: 3 * H, visit: 0 }),
    stop('Lago del Moncenisio', 'poi', { leg: 1 * H, visit: 0 }),
    stop('Potes', 'poi', { leg: 20 * 60, visit: 0 }),
    stop('Via del Sale', 'track', { leg: 2 * H, offroad: 6.5 * H }),
    stop('Casa Marco, Torino', 'poi', { leg: 2 * H, visit: 0 }),
  ]);
}

describe('StintLayout', () => {
  it('holds the road into the town in the total of the stint it ends, and starts the next stint there', () => {
    const stops = owner_with_a_town();
    const layout = new StintLayout(stops, [
      { starts_at: 0, name: null },
      { starts_at: 4, name: null },
    ]);

    expect(layout.groups.map((group) => group.total_min)).toEqual([4 * 60 + 20, 10 * 60 + 30]);
    expect(
      // A stint with no total of its own reads as NaN here, so it fails this sum rather than counting as nothing.
      layout.groups.map((group) => group.total_min ?? Number.NaN).reduce((a, b) => a + b, 0),
      'the stints of the route add up to the route total',
    ).toBe(roundHalfEven((stops[stops.length - 1].cumulative_s ?? 0) / 60));
    expect(shown(layout, 3), 'the road into the town is the drive of its own row').toEqual([
      [20 * 60, null, null],
      '4h20',
    ]);
    expect(shown(layout, 4), 'the next stint is measured from the town').toEqual([
      [2 * H, 6.5 * H, null],
      '8h30',
    ]);
  });

  it("keeps each stop's parts apart and gives it the total on the owner's example, and the Start none", () => {
    const layout = new StintLayout(owners(), []);

    expect([0, 1, 2, 3, 4].map((row) => shown(layout, row))).toEqual([
      undefined,
      [[3 * H, null, null], '3h00'],
      [[1 * H, null, null], '4h00'],
      [[1.5 * H, 6.5 * H, null], '12h00'], // the road to the trail and the trail itself, no longer one 8h00
      [[2 * H, null, null], '14h00'],
    ]);
  });

  it('names a visit beside the drive and counts it in every later total', () => {
    const layout = new StintLayout(owners(1 * H), []);

    expect(shown(layout, 1)).toEqual([[3 * H, null, 1 * H], '4h00']);
    expect(shown(layout, 2)).toEqual([[1 * H, null, null], '5h00']);
  });

  it('starts the totals again in each stint and names an unnamed stint by its number', () => {
    const layout = new StintLayout(owners(1 * H), [
      { starts_at: 0, name: 'Alps run' },
      { starts_at: 3, name: null },
    ]);

    expect(shown(layout, 3)).toEqual([[1.5 * H, 6.5 * H, null], '8h00']);
    expect(shown(layout, 4)).toEqual([[2 * H, null, null], '10h00']);
    expect(layout.groups.map(headingText)).toEqual([
      'Alps run · 3 stops · stint total 5h00',
      'Stint 2 · 2 stops · stint total 10h00',
    ]);
  });

  it("gives a stint of a single stop that stop's time as its total", () => {
    const layout = new StintLayout(owners(), [...CUT_AT_VIA, { starts_at: 4, name: '  ' }]);

    expect(layout.groups.map(headingText)).toEqual([
      'Stint 1 · 3 stops · stint total 4h00',
      'Stint 2 · 1 stop · stint total 8h00',
      'Stint 3 · 1 stop · stint total 2h00',
    ]);
  });

  it('is one stint of every row without stints', () => {
    const layout = new StintLayout(owners(), []);

    expect(layout.groups).toEqual([
      {
        number: 1,
        name: 'Stint 1',
        first: 0,
        last: 4,
        stops: 5,
        total_min: 840,
        total_tenths: null,
        to_check: 0,
      },
    ]);
  });

  it('gives no figures and no stint total for a run stored before the per-stop times', () => {
    const old = owners().map((row) => ({ ...row, leg_s: null, cumulative_s: null }));
    const layout = new StintLayout(old, CUT_AT_VIA);

    expect([0, 1, 2, 3, 4].map((row) => layout.figures(row))).toEqual(Array(5).fill(undefined));
    expect(layout.groups.map(headingText)).toEqual(['Stint 1 · 3 stops', 'Stint 2 · 2 stops']);
  });

  it('splits a row into parts that add up to the time it adds to the route, a trail part only on a trail (random rows)', () => {
    for (const row of drawnStopRows(300)) {
      const stops = withCumulative([stop('S', 'poi', { visit: 0 }), row]);
      const figures = new StintLayout(stops, []).figures(1);

      expect(figures, 'a timed row after the Start has figures').toBeDefined();
      const parts = figures!.drive_s + (figures!.trail_s ?? 0) + (figures!.visit_s ?? 0);
      expect(parts, `the parts of a ${row.type} must add up to its own time`).toBe(
        stops[1].cumulative_s,
      );
      expect(figures!.trail_s === null, 'only a trail has a trail part').toBe(row.type === 'poi');
      expect(figures!.visit_s === null, 'a visit shows only when there is one').toBe(
        (row.visit_s ?? 0) === 0,
      );
    }
  });

  it('keeps every row in exactly one stint, in order, and the stint totals add up to the route total (random cuts)', () => {
    let seed = 20261202;
    const random = (): number => {
      seed = (seed * 1103515245 + 12345) % 2 ** 31;
      return seed / 2 ** 31;
    };
    for (let draw = 0; draw < 300; draw += 1) {
      const count = 3 + Math.floor(random() * 12);
      const types: PlanStop['type'][] = ['poi', 'track', 'retrace'];
      const stops = withCumulative(
        Array.from({ length: count }, (_, row) =>
          row === 0
            ? stop('S', 'poi', { visit: 0 })
            : stop(`r${row}`, types[Math.floor(random() * 3)], {
                leg: random() < 0.2 ? null : random() * 9 * H,
                offroad: random() < 0.5 ? null : random() * 7 * H,
                visit: random() < 0.5 ? null : random() * 3 * H,
              }),
        ),
      );
      const starts = [0, ...Array.from({ length: count - 2 }, (_, i) => i + 2)].filter(
        (row) => row === 0 || random() < 0.3,
      );
      const layout = new StintLayout(
        stops,
        starts.map((row) => ({ starts_at: row, name: null })),
      );

      const rows = layout.groups.flatMap((group) =>
        Array.from({ length: group.last - group.first + 1 }, (_, i) => group.first + i),
      );
      expect(rows).toEqual(stops.map((_, row) => row));
      expect(layout.groups.map((group) => group.stops)).toEqual(
        layout.groups.map((group) => group.last - group.first + 1),
      );
      const sum = layout.groups.reduce((total, group) => total + (group.total_min ?? NaN), 0);
      expect(sum).toBe(roundHalfEven(stops[count - 1].cumulative_s! / 60));
    }
  });
});

describe('clearedLine', () => {
  it.each([
    [0, ''],
    [1, 'Your 1 stint will be cleared.'],
    [2, 'Your 2 stints will be cleared.'],
  ])('with %i stints reads "%s"', (count, line) => {
    expect(clearedLine(count)).toBe(line);
  });
});

// Planning again clears the towns the planner added at the cuts as well as the stints (D6, promise P9): the line
// Marco reads before he presses Plan the route names both, so that he knows the nights it added go with them.
describe('clearedLine with the towns the planner added', () => {
  it.each([
    [3, 2, '3 stints', '2 towns the planner added'],
    [2, 1, '2 stints', '1 town the planner added'],
  ])(
    'with %i stints and %i towns the planner added names both of them',
    (stints, towns, saysStints, saysTowns) => {
      // The sentence is read through the shape DESIGN gives it (the stints, then the towns the planner added), so
      // that the type gate stays clean while the sentence itself is still the one of today.
      const sentence = clearedLine as (stints: number, towns?: number) => string;
      const line = sentence(stints, towns);

      expect(line).toContain(saysStints);
      expect(line).toContain(saysTowns);
      expect(line).toMatch(/will be cleared\.$/);
    },
  );

  it('reads as it does today when the planner added no town', () => {
    const sentence = clearedLine as (stints: number, towns?: number) => string;

    expect(sentence(2, 0)).toBe('Your 2 stints will be cleared.');
    expect(sentence(0, 0)).toBe('');
  });
});

// Slice 11 DISTILL (D538, D554): "The stint totals add up to the route total" (@ui, US-33), the owner's words as a RED
// placeholder; DELIVER 20-04 removes `.skip`. A route of 14h01m20s and 300.04 km cut into two stints, the first ending
// at 4h00m40s and 120.06 km: rounded at the boundaries the stints read 4h01 and 10h00 (route 14h01) and 120.1 km and
// 179.9 km (route 300.0 km). `total_min` is DESIGN's name (D544 7); `total_tenths` is a DISTILL pin DELIVER may rename.
describe('StintLayout totals rounded at the stint boundaries (D538)', () => {
  it('makes the stint totals add up to the route total shown, in time and in km', () => {
    const rows: [string, PlanStop['type'], number, number][] = [
      ['Casa Marco, Torino', 'poi', 0, 0],
      ['Briancon', 'poi', 3 * H + 20, 80.03],
      ['Lago del Moncenisio', 'poi', 4 * H + 40, 120.06],
      ['Via del Sale', 'track', 12 * H + 40, 250.02],
      ['Casa Marco, Torino', 'poi', 14 * H + 80, 300.04],
    ];
    const stops = rows.map(([name, type, cumulative_s, cumulative_km]) => ({
      ...stop(name, type, {}),
      cumulative_s,
      cumulative_km,
    }));
    const layout = new StintLayout(stops, CUT_AT_VIA);
    const groups = layout.groups as unknown as { total_min: number; total_tenths: number }[];

    expect(groups.map((group) => group.total_min)).toEqual([241, 600]);
    expect(groups.map((group) => group.total_tenths)).toEqual([1201, 1799]);
    expect(groups[0].total_min + groups[1].total_min).toBe(841);
    expect(groups[0].total_tenths + groups[1].total_tenths).toBe(3000);
  });
});

describe('StintLayout totals over random cumulative values (D538, D544 6)', () => {
  it('sums the stints exactly to the route total in minutes and tenths, stint 1 counting from zero', () => {
    let seed = 20261209;
    const random = (): number => {
      seed = (seed * 1103515245 + 12345) % 2 ** 31;
      return seed / 2 ** 31;
    };
    for (let draw = 0; draw < 300; draw += 1) {
      const count = 2 + Math.floor(random() * 12);
      let seconds = 0;
      let km = 0;
      const stops = Array.from({ length: count }, (_, row) => {
        if (row > 0) {
          seconds += random() < 0.1 ? 30 : random() * 5 * H; // an exact half minute now and then
          km += random() < 0.1 ? 0.25 : random() * 150; // an exact tie of tenths now and then
        }
        return { ...stop(`r${row}`, 'poi', {}), cumulative_s: seconds, cumulative_km: km };
      });
      const starts = [0, ...Array.from({ length: count - 1 }, (_, i) => i + 1)].filter(
        (row) => row === 0 || random() < 0.4,
      );
      const layout = new StintLayout(
        stops,
        starts.map((row) => ({ starts_at: row, name: null })),
      );

      const minutes = layout.groups.map((group) => group.total_min!);
      const tenths = layout.groups.map((group) => group.total_tenths!);
      expect(minutes.reduce((a, b) => a + b, 0)).toBe(roundHalfEven(seconds / 60));
      expect(tenths.reduce((a, b) => a + b, 0)).toBe(kmTenths(km));
      const first = layout.groups[0];
      expect(first.total_min).toBe(roundHalfEven(stops[first.last].cumulative_s / 60));
      expect(first.total_tenths).toBe(kmTenths(stops[first.last].cumulative_km));
      for (const group of layout.groups)
        if (group.last > 0) expect(layout.figures(group.last)?.total_min).toBe(group.total_min);
    }
  });
});

describe('StintLayout roads to check (D528)', () => {
  it('counts the stops of each stint with a road to check', () => {
    const checked = (row: PlanStop): PlanStop => ({
      ...row,
      check: { tag: 'Check', sentence: 'Check it.' },
    });
    const [s, b, l, v, e] = owners();
    const layout = new StintLayout([s, checked(b), checked(l), checked(v), e], CUT_AT_VIA);

    expect(layout.groups.map((group) => group.to_check)).toEqual([2, 1]);
  });
});
