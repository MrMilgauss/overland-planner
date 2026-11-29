// The plan state picked from the panel's facts (D266): exactly one of six, in the order Loading, Planning, Failed,
// Stale, Plan run #N, No plan yet. Table-driven; the pure function has no DOM.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); the order is pinned over every combination of facts.
import { describe, expect, it } from 'vitest';
import {
  estimateMarker,
  lookingUpLine,
  planState,
  roadsLine,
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

describe('roadsLine (D353)', () => {
  it('says how the roads of a run were found, en-GB thousands', () => {
    expect(roadsLine({ legs_new: 22, legs_cached: 4_210 })).toBe(
      '22 looked up, 4,210 already known',
    );
  });

  it('says nothing without the counts of the job', () => {
    expect(roadsLine(undefined)).toBeUndefined();
    expect(roadsLine({ legs_new: null, legs_cached: 3 })).toBeUndefined();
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
