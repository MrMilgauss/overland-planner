// Road leg text of an itinerary row: one decimal, the same text Python's {leg_km:.1f} gives (the acceptance step reads
// it that way). An exact tie rounds to even, where toFixed alone would round it up.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 04-10); the table holds every class of value.
import { describe, expect, it } from 'vitest';
import { kmTenths, legKmText, tenthsText } from './legKm';

describe('Road leg text', () => {
  it.each([
    // exact ties: only .25 and .75 are exact in binary, and they go to the even digit
    [12.25, '12.2 km'],
    [12.75, '12.8 km'],
    [0.25, '0.2 km'],
    [0.75, '0.8 km'],
    // not ties: 1.15 and 12.35 lie below the tie in binary, 1.45 too; 8.05 lies above it
    [1.15, '1.1 km'],
    [12.35, '12.3 km'],
    [1.45, '1.4 km'],
    [8.05, '8.1 km'],
    // ordinary values
    [52.04, '52.0 km'],
    [52.06, '52.1 km'],
    [12, '12.0 km'],
    [0, '0.0 km'],
  ])('shows %d as %s', (km, text) => {
    expect(legKmText(km)).toBe(text);
  });
});

// D538: a stint's km is whole tenths, a difference of the tenths legKmText shows at its boundaries.
describe('Tenths of a km', () => {
  it.each([
    [0, '0.0 km'],
    [1201, '120.1 km'],
    [1799, '179.9 km'],
    [3000, '300.0 km'],
    [7, '0.7 km'],
  ])('shows %i tenths as %s', (tenths, text) => {
    expect(tenthsText(tenths)).toBe(text);
  });

  it('counts the tenths legKmText shows, ties and ordinary values alike (random km)', () => {
    let seed = 20261209;
    const random = (): number => {
      seed = (seed * 1103515245 + 12345) % 2 ** 31;
      return seed / 2 ** 31;
    };
    const values = [12.25, 12.75, 0.25, 1.15, 8.05, 300.04, 120.06];
    for (let draw = 0; draw < 500; draw += 1)
      values.push(random() * 2000, Math.round(random() * 8000) / 4);
    for (const km of values) expect(tenthsText(kmTenths(km))).toBe(legKmText(km));
  });
});
