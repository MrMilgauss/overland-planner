// The plan state picked from the panel's facts (D266): exactly one of six, in the order Loading, Planning, Failed,
// Stale, Plan run #N, No plan yet. Table-driven; the pure function has no DOM.
// The same file holds the sentences of a failed run, which every screen reads from this one composer (D504, D594): a
// live card, a history row and a plan stored before those sentences, each place by the reason of its own row, and a
// failure with no unpaved place reading line for line as it read before the feature "avoid unpaved roads".
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); the order is pinned over every combination of facts.
import { describe, expect, it } from 'vitest';
import type { RunFailure } from './api';
import {
  cornerNotes,
  cornersText,
  estimateMarker,
  failureLines,
  checkingSurfacesLine,
  lookingUpLine,
  planState,
  failureSentences,
  storedFailureSentences,
  unreachableLine,
  type PlanFacts,
  type PlanStateName,
} from './planState';

const NONE: PlanFacts = {
  loading: false,
  planning: false,
  failed: false,
  stale: false,
  readyRunNumber: undefined,
  unreadable: false,
  stoppedWithoutRun: false,
};

const SIX: [string, Partial<PlanFacts>, PlanStateName, string][] = [
  ['runs being read', { loading: true }, 'loading', 'Loading'],
  ['a job running', { planning: true }, 'planning', 'Planning…'],
  ['the latest run Failed', { failed: true }, 'failed', "Couldn't plan"],
  [
    'the shown ready run Stale',
    { stale: true, readyRunNumber: 4 },
    'stale',
    'Out of date, plan again',
  ],
  ['a ready run', { readyRunNumber: 6 }, 'success', 'Route ready'],
  ['none', {}, 'empty', 'No plan yet'],
];

describe('planState', () => {
  it.each(SIX)('picks the state for %s', (_facts, facts, state, label) => {
    const picked = planState({ ...NONE, ...facts });
    expect(picked.state).toBe(state);
    expect(picked.label).toBe(label);
  });

  it('claims no state when the runs are unreadable and nothing else is known', () => {
    expect(planState({ ...NONE, unreadable: true }).state).toBe('unknown');
    expect(planState({ ...NONE, unreadable: true, readyRunNumber: 2 }).state).toBe('success');
  });

  it('lets the earlier state win in every overlapping pair', () => {
    const all: PlanFacts = {
      loading: true,
      planning: true,
      failed: true,
      stale: true,
      readyRunNumber: 4,
      unreadable: false,
      stoppedWithoutRun: false,
    };
    const dropping: (keyof PlanFacts)[] = ['loading', 'planning', 'failed', 'stale'];
    const order: PlanStateName[] = ['loading', 'planning', 'failed', 'stale', 'success'];
    let facts = all;
    for (const [index, state] of order.entries()) {
      expect(planState(facts).state).toBe(state);
      if (index < dropping.length) facts = { ...facts, [dropping[index]]: false };
      else facts = { ...facts, readyRunNumber: undefined };
    }
    expect(planState(facts).state).toBe('empty');
  });

  it('gives no two states the same role, fill and glyph together', () => {
    const looks = SIX.map(([, facts]) => planState({ ...NONE, ...facts })).map(
      ({ role, fill, glyph }) => JSON.stringify({ role, fill, glyph }),
    );
    expect(new Set(looks).size).toBe(6);
  });

  it('gives each state its role, fill and glyph of the D266 table', () => {
    const table = Object.fromEntries(
      SIX.map(([, facts, state]) => {
        const { role, fill, glyph } = planState({ ...NONE, ...facts });
        return [state, `${role} ${fill} ${glyph ?? '-'}`];
      }),
    );
    expect(table).toEqual({
      loading: 'info outline -',
      planning: 'info filled -',
      failed: 'danger filled ✕',
      stale: 'warning filled !',
      success: 'success filled ✓',
      empty: 'neutral dashed -',
    });
  });
});

describe('planState after a plan that stopped without a run (D359)', () => {
  it('is Out of date over an out-of-date route, so that Plan the route is offered again', () => {
    const picked = planState({
      ...NONE,
      failed: true,
      stoppedWithoutRun: true,
      stale: true,
      readyRunNumber: 4,
    });
    expect(picked.state).toBe('stale');
  });

  it("stays Couldn't plan over an up-to-date route or a failed run", () => {
    expect(
      planState({ ...NONE, failed: true, stoppedWithoutRun: true, readyRunNumber: 4 }).state,
    ).toBe('failed');
    expect(planState({ ...NONE, failed: true, stale: true, readyRunNumber: 4 }).state).toBe(
      'failed',
    );
  });
});

describe('lookingUpLine (D353)', () => {
  const counts = (total: number | null, found: number | null, known: number | null) => ({
    legs_total: total,
    legs_new: found,
    legs_cached: known,
  });

  it.each([
    [counts(132, 5, 110), 'Looking up roads: 5 of 22 new, 110 already known'],
    [counts(132, 22, 110), 'Looking up roads: 22 new, 110 already known'],
    [counts(90, 0, 90), 'Looking up roads: 0 new, 90 already known'],
    [counts(5_420, 1_000, 1_210), 'Looking up roads: 1,000 of 4,210 new, 1,210 already known'],
    [counts(null, null, null), 'Looking up roads'],
  ])('reads %j as %s', (job, line) => {
    expect(lookingUpLine(job)).toBe(line);
  });
});

describe('checkingSurfacesLine (D593)', () => {
  it.each([
    [
      { drives_total: 3540, drives_checked: 120 },
      'Checking the surface of the roads: 120 of 3,540 drives',
    ],
    [
      { drives_total: 12, drives_checked: 12 },
      'Checking the surface of the roads: 12 of 12 drives',
    ],
    [
      { drives_total: 12, drives_checked: null },
      'Checking the surface of the roads: 0 of 12 drives',
    ],
    [{}, 'Checking the surface of the roads'],
  ])('reads %j as %s', (job, line) => {
    expect(checkingSurfacesLine(job)).toBe(line);
  });
});

describe('unreachableLine (D360)', () => {
  const RIFUGIO = { id: 'i1', name: 'Rifugio III Alpini' };
  const GIGLIO = { id: 'i2', name: 'Isola del Giglio' };
  const CAPRAIA = { id: 'i3', name: 'Isola di Capraia' };
  const FIRST = 'No road reaches these from your other stops.';

  it.each<[string, { id: string; name: string }[], string[], boolean, string[], string]>([
    [
      'all inside',
      [RIFUGIO],
      [],
      true,
      ['Rhône-Alpes'],
      `No road reaches these from your other stops, though they are inside the road map. Exclude them, or check where they start and end.`,
    ],
    [
      'one outside',
      [GIGLIO, RIFUGIO],
      ['i2'],
      true,
      ['Rhône-Alpes'],
      `${FIRST} Isola del Giglio is outside the road map (Rhône-Alpes): add its region on the Road map screen, or exclude it.`,
    ],
    [
      'two outside',
      [GIGLIO, CAPRAIA],
      ['i2', 'i3'],
      true,
      ['Rhône-Alpes', 'Italy'],
      `${FIRST} Isola del Giglio and Isola di Capraia are outside the road map (Rhône-Alpes and Italy): add their region on the Road map screen, or exclude them.`,
    ],
    ['coverage unknown', [GIGLIO], ['i2'], false, ['Rhône-Alpes'], FIRST],
    ['no item named', [], [], true, ['Rhône-Alpes'], FIRST],
  ])('reads %s', (_case, failed, outside, known, regions, line) => {
    expect(unreachableLine(failed, outside, known, regions)).toBe(line);
  });
});

describe('estimateMarker', () => {
  it('is a warning pill with the approx glyph and the road-legs note for an estimate only', () => {
    expect(estimateMarker(true)).toEqual({
      label: 'Estimate',
      note: 'estimate: road legs are straight-line guesses, not real roads',
      role: 'warning',
      fill: 'dashed',
      glyph: '\u2248',
    });
    expect(estimateMarker(false)).toBeUndefined();
    expect(estimateMarker(undefined)).toBeUndefined();
  });
});

describe('failureLines (D459, D464, D483)', () => {
  const LAGO = { id: 'i1', name: 'Lago Nero' };
  const BARBARA = { id: 'i2', name: 'Rifugio Barbara' };
  const GIGLIO = { id: 'i3', name: 'Isola del Giglio' };
  const COVERAGE = { outsideIds: ['i3'], known: true, regions: ['Piemonte'] };
  const LIMITS = { bridge_m: 1500, search_m: 10_000 };
  const ONE_LIMIT = 'The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.';
  const INSIDE =
    'No road reaches these from your other stops, though they are inside the road map. Exclude them, or check where they start and end.';

  // The distance is rounded up to the next 100 m, so a place just beyond the limit never reads as the limit.
  it.each([
    [2100, '2.1'],
    [1501, '1.6'],
    [1500, '1.5'],
    [1401, '1.5'],
    [2000, '2.0'],
  ])('reads one place %i m from the nearest road as %s km, with the limit', (metres, km) => {
    expect(failureLines([{ ...LAGO, off_road_m: metres }], COVERAGE, LIMITS)).toEqual([
      `Lago Nero is ${km} km from the nearest road. ${ONE_LIMIT}`,
    ]);
  });

  it('gives several places too far one line each, then the limit once', () => {
    const failed = [
      { ...BARBARA, off_road_m: 1800 },
      { ...LAGO, off_road_m: 2100 },
    ];
    expect(failureLines(failed, COVERAGE, LIMITS)).toEqual([
      'Rifugio Barbara is 1.8 km from the nearest road.',
      'Lago Nero is 2.1 km from the nearest road.',
      'The planner can bridge up to 1.5 km. Move them closer to a road, or exclude them.',
    ]);
  });

  it('tells a place beyond the search (0 m) as more than the search bound', () => {
    expect(failureLines([{ ...LAGO, off_road_m: 0 }], COVERAGE, LIMITS)).toEqual([
      `Lago Nero is more than 10 km from the nearest road. ${ONE_LIMIT}`,
    ]);
  });

  it('keeps the outside-the-road-map line before any distance, and the inside line for a place with none', () => {
    const failed = [
      { ...GIGLIO, off_road_m: 3000 },
      { ...LAGO, off_road_m: 2100 },
    ];
    expect(failureLines(failed, COVERAGE, LIMITS)).toEqual([
      'No road reaches these from your other stops. Isola del Giglio is outside the road map (Piemonte): add its region on the Road map screen, or exclude it.',
      `Lago Nero is 2.1 km from the nearest road. ${ONE_LIMIT}`,
    ]);
    expect(failureLines([{ ...BARBARA, off_road_m: null }], COVERAGE, LIMITS)).toEqual([INSIDE]);
  });

  it.each([
    ['no distance and no limit', [{ ...LAGO }], {}],
    ['a distance but no limit', [{ ...LAGO, off_road_m: 2100 }], { bridge_m: null }],
    ['beyond the search with no bound', [{ ...LAGO, off_road_m: 0 }], { bridge_m: 1500 }],
  ])('reads a run stored before (%s) as before', (_case, failed, limits) => {
    expect(failureLines(failed, COVERAGE, limits)).toEqual([INSIDE]);
  });
});

describe('storedFailureSentences (D499, D504, D513 2)', () => {
  const failure = (fields: Record<string, unknown>) => ({
    reason: 'unreachable',
    messages: [],
    report_reason: null,
    failed: [],
    bridge_m: null,
    search_m: null,
    ...fields,
  });
  const LAGO = { item_id: 'i1', name: 'Lago Nero', off_road_m: 2100 };
  const GIGLIO = { item_id: 'i3', name: 'Isola del Giglio', off_road_m: null };

  it.each<[string, Record<string, unknown>, string[]]>([
    [
      'a far place with the bridge limit once',
      {
        failed: [LAGO],
        bridge_m: 1500,
        search_m: 10_000,
        messages: ["'Lago Nero' cannot be connected to any other stop."],
      },
      [
        'Lago Nero is 2.1 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.',
      ],
    ],
    [
      'a place with no distance beside a far one, stored before its lines',
      { failed: [GIGLIO, LAGO], bridge_m: 1500, search_m: 10_000 },
      [
        "'Isola del Giglio' cannot be connected to any other stop.",
        'Lago Nero is 2.1 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.',
      ],
    ],
    [
      "a place with no distance beside a far one, in the planner's own line whatever its words",
      {
        failed: [GIGLIO, LAGO],
        bridge_m: 1500,
        search_m: 10_000,
        messages: ["'Isola del Giglio' is on an island.", "'Lago Nero' is far from a road."],
      },
      [
        "'Isola del Giglio' is on an island.",
        'Lago Nero is 2.1 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.',
      ],
    ],
    [
      'an unreachable place, in the planner line',
      { failed: [GIGLIO], messages: ["'Isola del Giglio' cannot be connected to any other stop."] },
      ["'Isola del Giglio' cannot be connected to any other stop."],
    ],
    [
      'a timeout, in the planner line',
      { reason: 'timeout', messages: ['No valid route found within the time limit.'] },
      ['No valid route found within the time limit.'],
    ],
    [
      'a run stored before its messages (D211)',
      { reason: 'timeout', report_reason: 'time limit' },
      ['This plan failed (time limit).'],
    ],
  ])('tells %s from what the run stored only', (_case, fields, lines) => {
    expect(storedFailureSentences(failure(fields))).toEqual(lines);
  });

  it('tells nothing of a run with no failure', () => {
    expect(storedFailureSentences(null)).toEqual([]);
  });
});

describe('cornersText (most corners D33)', () => {
  it.each([
    [
      'what the extra time bought',
      { limit_pct: 25, baseline_s: 14_400, extra_pct: 13, bends: 46, fastest_bends: 12 },
      'Most corners · 13% more driving time · 46 corners instead of 12',
    ],
    [
      'the corners alone when the trip drives no road',
      { limit_pct: 25, baseline_s: 0, extra_pct: null, bends: 0, fastest_bends: 0 },
      'Most corners · 0 corners instead of 0',
    ],
    [
      'no extra time at the limit 0',
      { limit_pct: 0, baseline_s: 14_400, extra_pct: 0, bends: 12, fastest_bends: 12 },
      'Most corners · 0% more driving time · 12 corners instead of 12',
    ],
  ])('says %s', (_case, corners, line) => {
    expect(cornersText(corners)).toBe(line);
  });

  it('says nothing of a route planned for another goal', () => {
    expect(cornersText(null)).toBeUndefined();
    expect(cornersText(undefined)).toBeUndefined();
  });
});

describe('cornerNotes (most corners D68)', () => {
  const figures = {
    limit_pct: 25,
    baseline_s: 14_400,
    extra_pct: 13,
    bends: 46,
    fastest_bends: 12,
  };
  const notes = [
    'No curvier route fits the extra driving time you allowed',
    'A much curvier route needs 29% more driving time than the fastest route.',
  ];

  it("carries the planner's own sentences through, in its own order", () => {
    expect(cornerNotes({ ...figures, notes })).toEqual(notes);
  });

  it('reads an empty list, a missing list and another goal as no note at all', () => {
    expect(cornerNotes({ ...figures, notes: [] })).toEqual([]);
    expect(cornerNotes(figures)).toEqual([]);
    expect(cornerNotes(null)).toEqual([]);
    expect(cornerNotes(undefined)).toEqual([]);
  });
});

// Every failure that holds no place with an unpaved road must read exactly as it read before this feature: the lines
// below were taken from the code of 04258c62 and confirmed by running them against it. The live card of the page
// passes the road map it serves today; a history row and an earlier plan pass none.
describe('a failure with no unpaved place reads as it read before the feature', () => {
  type Place = { item_id: string; name: string; off_road_m?: number | null };
  const failure = (
    failed: Place[],
    messages: string[],
    limits: { bridge_m?: number; search_m?: number } = {},
  ): RunFailure => ({
    reason: 'unreachable',
    messages,
    report_reason: 'no road reaches it',
    failed: failed.map((item) => ({
      item_id: item.item_id,
      name: item.name,
      off_road_m: item.off_road_m ?? null,
      type: 'poi' as const,
      reason: 'unreachable',
      surface: null,
    })),
    bridge_m: limits.bridge_m ?? null,
    search_m: limits.search_m ?? null,
  });
  const LIMITS = { bridge_m: 1500, search_m: 10_000 };
  const LAGO = { item_id: 'lago', name: 'Lago Nero', off_road_m: 1501 };
  const RIFUGIO = { item_id: 'rifugio', name: 'Rifugio Barbara', off_road_m: 0 };
  const COLLE = { item_id: 'colle', name: 'Colle' };
  const FIRENZE = { item_id: 'firenze', name: 'Firenze' };
  const UNCONNECTED = (name: string) => `'${name}' cannot be connected to any other stop.`;
  const KNOWN = { outsideIds: [], known: true, regions: ['Piemonte'] };
  const UNKNOWN = { outsideIds: [], known: false, regions: [] };
  const OUTSIDE = { outsideIds: ['firenze'], known: true, regions: ['Piemonte'] };
  const FAR_AND_NOT = failure(
    [LAGO, COLLE],
    [UNCONNECTED('Lago Nero'), UNCONNECTED('Colle')],
    LIMITS,
  );
  const OUTSIDE_ALONE = failure([FIRENZE], [UNCONNECTED('Firenze')]);
  const FAR_ALONE = failure([LAGO], [UNCONNECTED('Lago Nero')], LIMITS);
  const TWO_FAR = failure([LAGO, RIFUGIO], [], LIMITS);
  const BEFORE_ITS_LINES = failure([COLLE], []);
  const LAGO_LINE =
    'Lago Nero is 1.6 km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.';
  const INSIDE =
    'No road reaches these from your other stops, though they are inside the road map. Exclude them, or check where they start and end.';
  const NO_ROAD = 'No road reaches these from your other stops.';

  it.each<[string, string[], string[]]>([
    [
      'a far place beside one that is not, the road map known',
      failureSentences(FAR_AND_NOT, KNOWN),
      [INSIDE, LAGO_LINE],
    ],
    [
      'the same, the road map unknown',
      failureSentences(FAR_AND_NOT, UNKNOWN),
      [NO_ROAD, LAGO_LINE],
    ],
    ['the same, stored', storedFailureSentences(FAR_AND_NOT), [UNCONNECTED('Colle'), LAGO_LINE]],
    [
      'a place outside the road map alone',
      failureSentences(OUTSIDE_ALONE, OUTSIDE),
      [
        UNCONNECTED('Firenze'),
        'No road reaches these from your other stops. Firenze is outside the road map (Piemonte): add its region on the Road map screen, or exclude it.',
      ],
    ],
    ['the same, stored', storedFailureSentences(OUTSIDE_ALONE), [UNCONNECTED('Firenze')]],
    ['a far place alone', failureSentences(FAR_ALONE, KNOWN), [LAGO_LINE]],
    ['the same, stored', storedFailureSentences(FAR_ALONE), [LAGO_LINE]],
    [
      'two far places, the limit once after them',
      failureSentences(TWO_FAR, KNOWN),
      [
        'Lago Nero is 1.6 km from the nearest road.',
        'Rifugio Barbara is more than 10 km from the nearest road.',
        'The planner can bridge up to 1.5 km. Move them closer to a road, or exclude them.',
      ],
    ],
    [
      'the same, stored',
      storedFailureSentences(TWO_FAR),
      [
        'Lago Nero is 1.6 km from the nearest road.',
        'Rifugio Barbara is more than 10 km from the nearest road.',
        'The planner can bridge up to 1.5 km. Move them closer to a road, or exclude them.',
      ],
    ],
    [
      'a run stored before its lines',
      failureSentences(BEFORE_ITS_LINES, KNOWN),
      ['This plan failed (no road reaches it).', INSIDE],
    ],
    [
      'the same, stored',
      storedFailureSentences(BEFORE_ITS_LINES),
      ['This plan failed (no road reaches it).'],
    ],
  ])('reads %s', (_case, said, lines) => {
    expect(said).toEqual(lines);
  });
});
