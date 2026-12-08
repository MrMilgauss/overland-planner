import { roundHalfEven } from './rounding';

/** A road leg as `N.N km`, the text of Python's `{leg_km:.1f}`: toFixed rounds by the exact binary value too, except
 * that it rounds an exact tie up where Python goes to the even digit. Only .25 and .75 can be an exact tie, and x * 4
 * is exact where x * 10 is itself rounded (1.15 * 10 gives 11.5, yet 1.15 lies below the tie). */
export function legKmText(km: number): string {
  return `${roundedLeg(km)} km`;
}

function roundedLeg(km: number): string {
  const quarters = km * 4;
  const isExactTie = Number.isInteger(quarters) && quarters % 2 !== 0;
  if (!isExactTie) return km.toFixed(1);
  return (roundHalfEven(km * 10) / 10).toFixed(1); // an exact odd quarter times 10 is an exact half: no rounding
}

/** The whole tenths of a km that legKmText shows for `km` (D538): 300.04 is 3000. */
export function kmTenths(km: number): number {
  return Math.round(Number(roundedLeg(km)) * 10);
}

/** Whole tenths of a km as `N.N km`: a stint's distance, a difference of tenths rounded at its boundaries (D538). */
export function tenthsText(tenths: number): string {
  return `${Math.floor(tenths / 10)}.${tenths % 10} km`;
}
