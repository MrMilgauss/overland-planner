// The sentences the stint figures read as (D424, D428, D538). They turn the figures StintLayout works out into the
// words a screen shows, and nothing else: the route card, the itinerary, the export dialog, the plan panel and the
// check dialog each read one of them. Keeping them apart from StintLayout keeps one answer per file: the figures of a
// stint are worked out in stintLayout.ts, the words they read in here.
import type { StintGroup } from './stintLayout';
import { minutesText } from './duration';

/** "{name} · N stops · stint total Xh"; without per-stop times no total. */
export function headingText(group: StintGroup): string {
  const stops = stopsText(group.stops);
  const total = group.total_min === null ? '' : ` · stint total ${minutesText(group.total_min)}`;
  return `${group.name} · ${stops}${total}`;
}

/** "1 stop", "N stops". */
export function stopsText(count: number): string {
  return `${count} ${count === 1 ? 'stop' : 'stops'}`;
}

/** "1 stint", "N stints". */
export function stintsText(count: number): string {
  return `${count} ${count === 1 ? 'stint' : 'stints'}`;
}

/** What planning again does to the stints (D420, D428): no confirmation, only this line; empty without stints. */
export function clearedLine(count: number): string {
  return count > 0 ? `Your ${stintsText(count)} will be cleared.` : '';
}
