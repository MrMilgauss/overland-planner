// The words of a trail's stats and direction (D399, D401, D402), shared by the GPX result step, the details dialogs
// and the reverse dialog, so the details state the direction in the reverse dialog's own words. Numbers use en-GB
// thousands separators.
import { durationText } from './duration';
import type { Item, Orientation, Point } from './api';

const whole = (value: number): string =>
  Math.round(value).toLocaleString('en-GB', { maximumFractionDigits: 0 });

/** "34.2 km" (one decimal, "1,204.5 km"). */
export function kmText(lengthM: number): string {
  const km = (lengthM / 1000).toLocaleString('en-GB', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  return `${km} km`;
}

/** "+441 / -558 m" (a sign only on a whole metre above zero: "+1,770 / 0 m"), or "n/a" when the file has no heights. */
export function climbText(item: Pick<Item, 'elevation_gain_m' | 'elevation_loss_m'>): string {
  const { elevation_gain_m: gain, elevation_loss_m: loss } = item;
  if (gain == null || loss == null) return 'n/a';
  const signed = (sign: string, value: number): string =>
    Math.round(value) > 0 ? `${sign}${whole(value)}` : '0';
  return `${signed('+', gain)} / ${signed('-', loss)} m`;
}

/** "2h17"; with Marco's own duration "3h00, set by you; estimate 2h17"; "n/a" with neither. */
export function durationLine(item: Pick<Item, 'estimated_min' | 'duration_override_min'>): string {
  const estimate = item.estimated_min == null ? null : durationText(item.estimated_min * 60);
  if (item.duration_override_min == null) return estimate ?? 'n/a';
  const own = `${durationText(item.duration_override_min * 60)}, set by you`;
  return estimate === null ? own : `${own}; estimate ${estimate}`;
}

/** "the west end (2,800 m)", or "the west end" when the end has no height. */
export function endText(side: string, heightM: number | null): string {
  return heightM == null ? `the ${side} end` : `the ${side} end (${whole(heightM)} m)`;
}

const pointText = (point: Point | null): string =>
  point === null ? 'an unknown point' : `${point.lat.toFixed(5)}, ${point.lon.toFixed(5)}`;

/** How the trail is driven today: "FROM the east end (1,030 m) TO the west end (2,800 m)", a loop "clockwise, starting
 * and ending at the north end"; with no orientation (its file unreadable) the coordinates of its ends. */
export function directionText(
  orientation: Orientation | null,
  ends: Pick<Item, 'entry' | 'exit'>,
): string {
  if (orientation === null) return `FROM ${pointText(ends.entry)} TO ${pointText(ends.exit)}`;
  if (orientation.turning !== null)
    return `${orientation.turning}, starting and ending at the ${orientation.entry_side} end`;
  return `FROM ${endText(orientation.entry_side, orientation.entry_height_m)} TO ${endText(
    orientation.exit_side,
    orientation.exit_height_m,
  )}`;
}

/** The same trail driven the other way: the ends swapped, a loop's turning flipped. */
export function reversedOrientation(orientation: Orientation): Orientation {
  return {
    entry_side: orientation.exit_side,
    exit_side: orientation.entry_side,
    entry_height_m: orientation.exit_height_m,
    exit_height_m: orientation.entry_height_m,
    turning:
      orientation.turning === null
        ? null
        : orientation.turning === 'clockwise'
          ? 'anticlockwise'
          : 'clockwise',
  };
}

/** How the trail will be driven once reversed, in `directionText`'s words (its ends swapped when unreadable). */
export function afterReversingText(
  ends: Pick<Item, 'entry' | 'exit'>,
  orientation: Orientation | null,
): string {
  return orientation === null
    ? directionText(null, { entry: ends.exit, exit: ends.entry })
    : directionText(reversedOrientation(orientation), ends);
}

/** The reverse dialog's sentence: "{name} will be driven FROM ... TO .... Your route will be out of date." */
export function willBeDrivenText(
  item: Pick<Item, 'name' | 'entry' | 'exit'>,
  orientation: Orientation | null,
): string {
  return `${item.name} will be driven ${afterReversingText(item, orientation)}. Your route will be out of date.`;
}
