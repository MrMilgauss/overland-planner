/** The km of a surface figure, as the approved screens write them (owner 2026-12-30): at most two decimals, so a
 * piece of 140 m reads "0.14 km" and is never rounded away, and no trailing zero beyond the first decimal, so 11.6 km
 * reads "11.6 km" and 0 reads "0.0 km". Rounding is half away from zero on the exact binary value, as toFixed is. */
export function surfaceKmText(km: number): string {
  return `${surfaceKm(km)} km`;
}

function surfaceKm(km: number): string {
  const twoDecimals = km.toFixed(2);
  return twoDecimals.endsWith('0') ? twoDecimals.slice(0, -1) : twoDecimals;
}
