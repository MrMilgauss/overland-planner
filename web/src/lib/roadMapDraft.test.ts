// Slice 12d (D559, D561-D563): the changes Marco is choosing, the change bar, the download and the idle screen's words.
// The @ui @vitest scenarios of tests/acceptance/overland_route_planner_mvp/slice-12d-road-map-workflow.feature, one
// `it` per example row; `it.skip` until DELIVER replaces the scaffold roadMapDraft.ts (DISTILL D560).
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); one table per behaviour.
import { describe, expect, it } from 'vitest';
import {
  ageText,
  downloadText,
  lastChangeText,
  RegionDraft,
  type Offer,
  type Region,
} from './roadMapDraft';

const GB = 1_000_000_000;
const region = (key: string, name: string, gb: number): Region => ({ key, name, bytes: gb * GB });
// The fixture's eight regions (slice 12c): 6.4 GB together.
const EIGHT: Region[] = [
  region('italy', 'Italy', 2.2),
  region('spain', 'Spain', 1.4),
  region('switzerland', 'Switzerland', 0.5),
  region('austria', 'Austria', 0.7),
  region('rhone-alpes', 'Rhone-Alpes', 0.5),
  region('provence-alpes-cote-d-azur', "Provence Alpes-Cote-d'Azur", 0.4),
  region('languedoc-roussillon', 'Languedoc-Roussillon', 0.3),
  region('midi-pyrenees', 'Midi-Pyrenees', 0.4),
];
const FRENCH = EIGHT.slice(4);
const FRANCE: Offer = {
  ...region('france', 'France', 3.5),
  inside: null,
  replaces: FRENCH.map(({ key, name }) => ({ key, name })),
  can_add: true,
};
const PORTUGAL: Offer = {
  ...region('portugal', 'Portugal', 0.4),
  inside: null,
  replaces: [],
  can_add: true,
};

describe('The change bar counts the changes and the size before and after', () => {
  it.skip('none: "No changes · 6.4 GB"', () => {
    expect(new RegionDraft(EIGHT).barText()).toBe('No changes · 6.4 GB');
  });
  it.skip('Austria removed: "1 change · 6.4 GB → 5.7 GB"', () => {
    const draft = new RegionDraft(EIGHT);
    draft.remove('austria');
    expect(draft.barText()).toBe('1 change · 6.4 GB → 5.7 GB');
  });
  it.skip('France added in place of the four French: "5 changes · 6.4 GB → 8.3 GB"', () => {
    const draft = new RegionDraft(EIGHT);
    draft.add(FRANCE);
    expect(draft.barText()).toBe('5 changes · 6.4 GB → 8.3 GB');
  });
  it.skip('Portugal added and Austria removed: "2 changes · 6.4 GB → 6.1 GB"', () => {
    const draft = new RegionDraft(EIGHT);
    draft.add(PORTUGAL);
    draft.remove('austria');
    expect(draft.barText()).toBe('2 changes · 6.4 GB → 6.1 GB');
  });
});

describe('Containment handled for the owner (the planner answers inside and replaces)', () => {
  it.skip('France marks the four French regions "Replaced by France" and the planner is asked about France only', () => {
    const draft = new RegionDraft(EIGHT);
    draft.add(FRANCE);
    const marks = Object.fromEntries(draft.rows().map((row) => [row.region.key, row.mark]));
    for (const { key } of FRENCH) expect(marks[key]).toEqual({ kind: 'replaced', by: 'France' });
    expect(marks.france).toEqual({ kind: 'adding' });
    expect(draft.keys()).toEqual(['italy', 'spain', 'switzerland', 'austria', 'france']);
    expect(draft.replacedLine()).toContain('France contains');
  });
  it.skip('undoing France brings the four back as Kept and leaves no change', () => {
    const draft = new RegionDraft(EIGHT);
    draft.add(FRANCE);
    draft.undo('france');
    expect(draft.rows().every((row) => row.mark.kind === 'kept')).toBe(true);
    expect(draft.hasChanges()).toBe(false);
    expect(draft.keys()).toEqual(EIGHT.map((r) => r.key));
  });
  it.skip('a region already Removing stays Removing under France and after France is undone', () => {
    const draft = new RegionDraft(EIGHT);
    draft.remove('rhone-alpes');
    draft.add({ ...FRANCE, replaces: FRANCE.replaces.filter((r) => r.key !== 'rhone-alpes') });
    draft.undo('france');
    const rhone = draft.rows().find((row) => row.region.key === 'rhone-alpes')!;
    expect(rhone.mark).toEqual({ kind: 'removing' });
  });
  it.skip('a result the planner says is inside a region of the changes is never added', () => {
    const draft = new RegionDraft(EIGHT);
    draft.add(FRANCE);
    const rhone: Offer = {
      ...region('rhone-alpes', 'Rhone-Alpes', 0.5),
      inside: { key: 'france', name: 'France' },
      replaces: [],
      can_add: false,
    };
    expect(() => draft.add(rhone)).toThrow();
    expect(draft.keys()).toEqual(['italy', 'spain', 'switzerland', 'austria', 'france']);
  });
  it.skip('the last region left cannot be removed', () => {
    const draft = new RegionDraft(EIGHT);
    for (const { key } of EIGHT.slice(1)) draft.remove(key);
    const italy = draft.rows().find((row) => row.region.key === 'italy')!;
    expect(italy.canRemove).toBe(false);
  });
});

describe('The download reads what has arrived of what is expected', () => {
  const cases: [number | null, number | null, string][] = [
    [5_100_000_000, 2_100_000_000, '2.1 of 5.1 GB · 41 %'],
    [5_100_000_000, 0, '0.0 of 5.1 GB · 0 %'],
    [5_100_000_000, 5_100_000_000, '5.1 of 5.1 GB · 100 %'],
    [400_000_000, 50_000_000, '0.1 of 0.4 GB · 13 %'],
    [null, null, 'Downloading'],
  ];
  for (const [expected, arrived, text] of cases)
    it.skip(`${arrived} of ${expected} bytes: "${text}"`, () => {
      expect(downloadText(arrived, expected)).toBe(text);
    });
});

describe('The age of the map and the last change are said in days and minutes', () => {
  const today = Date.parse('2026-12-12T10:00:00Z');
  it.skip('27 November 2026, a refresh of 88 minutes', () => {
    expect(ageText('2026-11-27T12:00:00Z', today)).toBe('15 days old');
    expect(
      lastChangeText(
        {
          kind: 'refresh',
          started_at: '2026-11-27T00:00:00Z',
          finished_at: '2026-11-27T01:28:00Z',
        },
        'Europe/Rome',
      ),
    ).toBe('Last change: refreshed on 27 Nov, took 88 min');
  });
  it.skip('11 December 2026, regions changed in 64 minutes', () => {
    expect(ageText('2026-12-11T12:00:00Z', today)).toBe('1 day old');
    expect(
      lastChangeText(
        {
          kind: 'regions',
          started_at: '2026-12-11T01:00:00Z',
          finished_at: '2026-12-11T02:04:00Z',
        },
        'Europe/Rome',
      ),
    ).toBe('Last change: regions changed on 11 Dec, took 64 min');
  });
  it.skip('12 December 2026, regions changed, time not kept', () => {
    expect(ageText('2026-12-12T02:00:00Z', today)).toBe('from today');
    expect(
      lastChangeText(
        { kind: 'regions', started_at: null, finished_at: '2026-12-12T02:04:00Z' },
        'Europe/Rome',
      ),
    ).toBe('Last change: regions changed on 12 Dec');
  });
});
