// The stint figures (D424, D428), computed by the web from the stored per-stop seconds; the planner only checks the
// stints' structure. A row keeps the parts of its time apart instead of adding them up (owner decision 2026-12-14,
// option "split line": one number could not say whether a trail's time held the road to it). drive_s is leg_s (null
// read as 0); trail_s is offroad_s (null read as 0) on a trail or a trail driven back and none on a place; visit_s is
// the visit when there is one and none when there is not. The parts add up to the time the row adds to the route, so
// the split loses nothing. Its "total" is its cumulative_s minus the cumulative_s of the last row before its stint
// (0 for the first stint), so with no stints it is the stored cumulative_s and the End's total is the route total.
// Totals are rounded at the boundaries (D538): minutes(row) = roundHalfEven(cumulative_s / 60) and tenths(row) as
// legKmText shows cumulative_km, both 0 before the Start, and a total is a difference of them, so the stints add up
// exactly to the route total shown. The parts stay seconds: durationText rounds each of them.
import type { PlanRunDetail, PlanStop, RunStints, Stint } from './api';
import { minutesText } from './duration';
import { kmTenths } from './legKm';
import { roundHalfEven } from './rounding';

export type { RunStints, Stint } from './api';

/** No stints: the whole route is one stint, starting at the Start. */
export const WHOLE_ROUTE: readonly Stint[] = [{ starts_at: 0, name: null }];

/** The run's stints; none at version 0 when an older answer has none. */
export function stintsOf(run: PlanRunDetail): RunStints {
  return run.stints ?? { version: 0, items: [] };
}

/** The background of the stint at `index` (0-based) of `count` (D448): 'a' and 'b' alternating, none for one stint. */
export function bandOf(index: number, count: number): 'a' | 'b' | undefined {
  if (count < 2) return undefined;
  return index % 2 === 0 ? 'a' : 'b';
}

export interface StintGroup {
  /** 1-based. */
  number: number;
  name: string;
  /** The 0-based rows of its first and last stop. */
  first: number;
  last: number;
  /** Every row counts: the Start, the End and 'Back the same way' included (D427). */
  stops: number;
  /** Its time in whole minutes; null for a run stored before the per-stop times. */
  total_min: number | null;
  /** Its distance in whole tenths of a km; null for a run stored before the cumulative km. */
  total_tenths: number | null;
  /** Its stops with a road to check on the ground (D460). */
  to_check: number;
}

export interface StopFigures {
  /** Seconds of the road into the stop; 0 when the route stores none. */
  drive_s: number;
  /** Seconds on the trail itself; null on a place, which has no trail part. */
  trail_s: number | null;
  /** Seconds of the visit; null when there is no visit to show. */
  visit_s: number | null;
  /** Whole minutes from the start of its stint. */
  total_min: number;
}

export class StintLayout {
  readonly groups: StintGroup[];
  readonly #stops: PlanStop[];
  readonly #timed: boolean;
  readonly #measured: boolean;

  constructor(stops: PlanStop[], stints: Stint[]) {
    this.#stops = stops;
    this.#timed = stops.length > 1 && stops.slice(1).every((stop) => stop.cumulative_s != null);
    this.#measured = stops.length > 1 && stops.slice(1).every((stop) => stop.cumulative_km != null);
    const starts = stints.length > 0 ? stints : WHOLE_ROUTE;
    this.groups = starts.map((stint, index) => {
      const first = stint.starts_at;
      const last = index + 1 < starts.length ? starts[index + 1].starts_at - 1 : stops.length - 1;
      const name = stint.name?.trim() ? stint.name.trim() : `Stint ${index + 1}`;
      return {
        number: index + 1,
        name,
        first,
        last,
        stops: last - first + 1,
        total_min: this.#timed ? this.#minutes(last) - this.#minutes(first - 1) : null,
        total_tenths: this.#measured ? this.#tenths(last) - this.#tenths(first - 1) : null,
        to_check: stops.slice(first, last + 1).filter((stop) => stop.check).length,
      };
    });
  }

  /** The figures of the stop at `row` (0-based); none on the Start and none without per-stop times. */
  figures(row: number): StopFigures | undefined {
    if (!this.#timed || row === 0) return undefined;
    const stop = this.#stops[row];
    const group = this.groups.find((candidate) => candidate.last >= row);
    if (stop === undefined || group === undefined) return undefined;
    return {
      drive_s: stop.leg_s ?? 0,
      trail_s: stop.type === 'poi' ? null : (stop.offroad_s ?? 0),
      visit_s: (stop.visit_s ?? 0) > 0 ? (stop.visit_s ?? 0) : null,
      total_min: this.#minutes(row) - this.#minutes(group.first - 1),
    };
  }

  /** The group whose first row is `row`, for its heading. */
  startingAt(row: number): StintGroup | undefined {
    return this.groups.find((group) => group.first === row);
  }

  #minutes(row: number): number {
    return row < 0 ? 0 : roundHalfEven((this.#stops[row]?.cumulative_s ?? 0) / 60);
  }

  #tenths(row: number): number {
    return row < 0 ? 0 : kmTenths(this.#stops[row]?.cumulative_km ?? 0);
  }
}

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
