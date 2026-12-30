// The km of a surface figure, as the approved screens write them (owner 2026-12-30): a small piece is never rounded
// away, and a long one reads as the other km of the page do.
import { describe, expect, it } from 'vitest';
import { surfaceKmText } from './surfaceKm';

describe('the km of a surface figure', () => {
  const CASES: [number, string][] = [
    [0, '0.0 km'],
    [0.14, '0.14 km'],
    [0.04, '0.04 km'],
    [0.006, '0.01 km'],
    [0.6, '0.6 km'],
    [2.1, '2.1 km'],
    [11.6, '11.6 km'],
    [11.64, '11.64 km'],
    [0.2, '0.2 km'],
    [9.2, '9.2 km'],
  ];

  it.each(CASES)('%s km reads "%s"', (km, text) => {
    expect(surfaceKmText(km)).toBe(text);
  });
});
