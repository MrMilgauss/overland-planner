// The climb of a trail as the details and the GPX result step say it: a sign only on a figure above zero, found at the
// slices 07-08 Pi gate, where a trail recorded uphill read "+1,770 / -0 m".
import { describe, expect, it } from 'vitest';
import { climbText } from './itemText';

describe('climbText', () => {
  it.each([
    [441, 558, '+441 / -558 m'],
    [1770, 0, '+1,770 / 0 m'],
    [0, 1770, '0 / -1,770 m'],
    [0.4, 0.2, '0 / 0 m'],
    [0, 0, '0 / 0 m'],
  ])('gain %s and loss %s read %s', (gain, loss, text) => {
    expect(climbText({ elevation_gain_m: gain, elevation_loss_m: loss })).toBe(text);
  });

  it('reads n/a without heights', () => {
    expect(climbText({ elevation_gain_m: null, elevation_loss_m: 12 })).toBe('n/a');
  });
});
