// The stint figures (D424, D428), computed by the web from the stored per-stop seconds; the planner only checks the
// stints' structure. A row's "this stop" is leg_s + offroad_s + visit_s (null read as 0); its "total" is its
// cumulative_s minus the cumulative_s of the last row before its stint (0 for the first stint), so with no stints it is
// the stored cumulative_s and the End's total is the route total. Seconds stay unrounded: durationText rounds them.
import type { PlanRunDetail, PlanStop, RunStints, Stint } from './api';
import { durationText } from './duration';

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
  /** The total of its last row; null for a run stored before the per-stop times. */
  total_s: number | null;
}

export interface StopFigures {
  this_stop_s: number;
  total_s: number;
}

export class StintLayout {
  readonly groups: StintGroup[];
  readonly #stops: PlanStop[];
  readonly #timed: boolean;

  constructor(stops: PlanStop[], stints: Stint[]) {
    this.#stops = stops;
    this.#timed = stops.length > 1 && stops.slice(1).every((stop) => stop.cumulative_s != null);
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
        total_s: this.#timed ? this.#cumulative(last) - this.#cumulative(first - 1) : null,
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
      this_stop_s: (stop.leg_s ?? 0) + (stop.offroad_s ?? 0) + (stop.visit_s ?? 0),
      total_s: this.#cumulative(row) - this.#cumulative(group.first - 1),
    };
  }

  /** The group whose first row is `row`, for its heading. */
  startingAt(row: number): StintGroup | undefined {
    return this.groups.find((group) => group.first === row);
  }

  #cumulative(row: number): number {
    return row < 0 ? 0 : (this.#stops[row]?.cumulative_s ?? 0);
  }
}

/** "{name} · N stops · stint total Xh"; without per-stop times no total. */
export function headingText(group: StintGroup): string {
  const stops = stopsText(group.stops);
  const total = group.total_s === null ? '' : ` · stint total ${durationText(group.total_s)}`;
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
