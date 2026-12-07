// A plan is named by the day and time it was made (D491, D501, D507): in the browser's zone, fixed English names,
// 24-hour; the outline "A plan is named by the day and time it was made" of slice-10-run-diff-history.feature.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 05-11); the examples are the owner's words and
// the rule's edges (a DST-change day, a clock ahead of `now`, another zone).
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { planWhen } from './planWhen';

const savedZone = process.env.TZ;

function inZone(zone: string): void {
  process.env.TZ = zone;
}

beforeAll(() => inZone('Europe/Rome'));
afterAll(() => {
  if (savedZone === undefined) delete process.env.TZ;
  else process.env.TZ = savedZone;
});

describe('planWhen', () => {
  const now = new Date('2026-12-07T14:00:00Z'); // Monday 7 December 2026, 15:00 in Rome

  it.each([
    ['today at 14:32', '2026-12-07T13:32:00+00:00', 'Today, 14:32'],
    ['yesterday at 18:10', '2026-12-06T17:10:00+00:00', 'Yesterday, 18:10'],
    ['on Thursday 3 December at 09:15', '2026-12-03T08:15:00+00:00', 'Thu 3 Dec, 09:15'],
    ['on 12 November 2025 at 09:15', '2025-11-12T08:15:00+00:00', '12 Nov 2025, 09:15'],
  ])('a plan made %s reads its name', (_made, iso, name) => {
    expect(planWhen(iso, now)).toBe(name);
  });

  it.each([
    ['"Z" reads as UTC', '2026-12-07T13:32:00Z', 'Today, 14:32'],
    ['just after midnight is today', '2026-12-06T23:00:00+00:00', 'Today, 00:00'],
    ['just before midnight is yesterday', '2026-12-06T22:59:00+00:00', 'Yesterday, 23:59'],
    ['two days ago reads its date', '2026-12-05T08:00:00+00:00', 'Sat 5 Dec, 09:00'],
    ['a clock ahead of now, same day, is today', '2026-12-07T15:00:00+00:00', 'Today, 16:00'],
    [
      'a clock ahead of now, next day, reads its date',
      '2026-12-08T08:00:00+00:00',
      'Tue 8 Dec, 09:00',
    ],
  ])('%s', (_rule, iso, name) => {
    expect(planWhen(iso, now)).toBe(name);
  });

  it.each([
    // 29 Mar 2026: Rome jumps from 02:00 to 03:00
    [
      'before the spring change',
      '2026-03-29T00:30:00Z',
      new Date('2026-03-29T10:00:00Z'),
      'Today, 01:30',
    ],
    [
      'after the spring change',
      '2026-03-29T01:30:00Z',
      new Date('2026-03-29T10:00:00Z'),
      'Today, 03:30',
    ],
    [
      'the day before, across the change',
      '2026-03-28T23:30:00Z',
      new Date('2026-03-29T22:30:00Z'),
      'Yesterday, 00:30',
    ],
    // 25 Oct 2026: Rome goes back from 03:00 to 02:00; both instants read 02:30
    [
      'the first 02:30 of the autumn change',
      '2026-10-25T00:30:00Z',
      new Date('2026-10-25T10:00:00Z'),
      'Today, 02:30',
    ],
    [
      'the second 02:30 of the autumn change',
      '2026-10-25T01:30:00Z',
      new Date('2026-10-25T10:00:00Z'),
      'Today, 02:30',
    ],
  ])('a DST-change day in Rome: %s', (_rule, iso, dstNow, name) => {
    expect(planWhen(iso, dstNow)).toBe(name);
  });

  it('reads the same instant in the browser zone it runs in', () => {
    inZone('America/New_York');
    try {
      expect(planWhen('2026-12-07T13:32:00+00:00', now)).toBe('Today, 08:32');
    } finally {
      inZone('Europe/Rome');
    }
  });
});
