// The one status of the trip's plan (D266, D284 words), chosen from what the panel knows, in this order: Loading,
// Planning…, Couldn't plan, Out of date, plan again, Route ready, then No plan yet, or no status at all when the runs are
// unreadable. Pure, so that the rules are tested without a DOM.
import type { Corners, PlanRunDetail, RunFailure } from './api';
import { noPavedRoadSentences, type SurfaceRefusal } from './noPavedRoad';

export type PlanStateName =
  'loading' | 'planning' | 'failed' | 'stale' | 'success' | 'empty' | 'unknown';
export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';
export type Fill = 'filled' | 'outline' | 'dashed';

export interface PlanFacts {
  /** The run list is being read for the first time. */
  loading: boolean;
  /** A job of this panel is running. */
  planning: boolean;
  /** The latest plan could not be made: its run Failed, or its job ended without a run. */
  failed: boolean;
  /** The ready run on show is Stale. */
  stale: boolean;
  /** The number of the ready run on show, if any. */
  readyRunNumber: number | undefined;
  /** The run list could not be read: nothing is known, so nothing is claimed (US-21). */
  unreadable: boolean;
  /** The latest job of this panel ended with no run (failed, timed out or stopped before the solve). */
  stoppedWithoutRun: boolean;
}

export interface PlanLook {
  state: PlanStateName;
  label: string;
  /** The colour role; it is never the only cue: fill and glyph tell the states apart too. */
  role: Tone;
  fill: Fill;
  glyph: string | undefined;
}

const CHECK = '✓';
const CROSS = '✕';

export function planState(facts: PlanFacts): PlanLook {
  if (facts.loading)
    return { state: 'loading', label: 'Loading', role: 'info', fill: 'outline', glyph: undefined };
  if (facts.planning)
    return {
      state: 'planning',
      label: 'Planning…',
      role: 'info',
      fill: 'filled',
      glyph: undefined,
    };
  // A plan that stopped with no run over an out-of-date route leaves that route Out of date, to plan again (D359).
  if (facts.failed && !(facts.stoppedWithoutRun && facts.stale))
    return {
      state: 'failed',
      label: "Couldn't plan",
      role: 'danger',
      fill: 'filled',
      glyph: CROSS,
    };
  if (facts.stale)
    return {
      state: 'stale',
      label: 'Out of date, plan again',
      role: 'warning',
      fill: 'filled',
      glyph: '!',
    };
  if (facts.readyRunNumber !== undefined)
    return {
      state: 'success',
      label: 'Route ready',
      role: 'success',
      fill: 'filled',
      glyph: CHECK,
    };
  if (facts.unreadable)
    return { state: 'unknown', label: '', role: 'neutral', fill: 'dashed', glyph: undefined };
  return {
    state: 'empty',
    label: 'No plan yet',
    role: 'neutral',
    fill: 'dashed',
    glyph: undefined,
  };
}

/** The one word of the estimate marker, on the pill and on the map's chip. */
export const ESTIMATE_LABEL = 'Estimate';
export const ESTIMATE_NOTE = 'estimate: road legs are straight-line guesses, not real roads';

export interface EstimateMarker {
  label: string;
  /** The title and the accessible name of the pill and of the map's chip. */
  note: string;
  role: Tone;
  fill: Fill;
  glyph: string;
}

/** The marker of a run on the offline road map (D267): the browser reads `estimate` from the run detail, never the provider line. */
export function estimateMarker(estimate: boolean | undefined): EstimateMarker | undefined {
  if (estimate !== true) return undefined;
  return {
    label: ESTIMATE_LABEL,
    note: ESTIMATE_NOTE,
    role: 'warning',
    fill: 'dashed',
    glyph: '≈',
  };
}

/** A count as the screens write it: en-GB thousands separators (4,210). */
export const countText = (n: number): string => n.toLocaleString('en-GB');

/** What a Most corners route shows of its corners (D33): the extra driving time it cost and the corners it bought
 * against the fastest route. A trip that drives no road at all has no extra time to show, so it names the corners
 * alone. Nothing at all for a route planned for another goal. */
export function cornersText(corners: Corners | null | undefined): string | undefined {
  if (!corners) return undefined;
  const bends = `${countText(corners.bends)} corners instead of ${countText(corners.fastest_bends)}`;
  if (corners.extra_pct === null) return `Most corners · ${bends}`;
  return `Most corners · ${corners.extra_pct}% more driving time · ${bends}`;
}

/** What a Most corners route tells the rider about his extra-time limit, under the figures line (D68): the planner's
 * own sentences, in its own order. Nothing at all for a route planned for another goal and for an answer older than
 * the notes. */
export function cornerNotes(corners: Corners | null | undefined): string[] {
  return corners?.notes ?? [];
}

/** The look-up's counts of the poll (D353): `legs_new` found so far, `legs_cached` known without asking. */
export interface LookUpCounts {
  legs_total?: number | null;
  legs_new?: number | null;
  legs_cached?: number | null;
}

const LOOKING_UP = 'Looking up roads';

/** The planning line while roads are looked up (D353, D363): {done} of {new} new while some are still to come. */
export function lookingUpLine(job: LookUpCounts): string {
  const { legs_total: total, legs_new: found, legs_cached: known } = job;
  if (total == null || known == null) return LOOKING_UP;
  const fresh = total - known;
  const done = found ?? 0;
  const newPart =
    done < fresh ? `${countText(done)} of ${countText(fresh)} new` : `${countText(fresh)} new`;
  return `${LOOKING_UP}: ${newPart}, ${countText(known)} already known`;
}

/** The counts of the surface check of the poll (D593): `drives_checked` of `drives_total` drives read so far. */
export interface SurfaceCheckCounts {
  drives_total?: number | null;
  drives_checked?: number | null;
}

const CHECKING_SURFACES = 'Checking the surface of the roads';

/** The planning line while the surface of every drive is checked (D593): how many drives of how many are read. */
export function checkingSurfacesLine(job: SurfaceCheckCounts): string {
  const { drives_total: total, drives_checked: done } = job;
  if (total == null) return CHECKING_SURFACES;
  return `${CHECKING_SURFACES}: ${countText(done ?? 0)} of ${countText(total)} drives`;
}

function joined(names: string[]): string {
  return names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`;
}

const NO_ROAD = 'No road reaches these from your other stops';

/** Why no road reaches the failed items, from the trip's coverage (D360): all inside, some outside (named, with the
 * served regions), or, the coverage unknown, the first sentence only. */
export function unreachableLine(
  failed: { id: string; name: string }[],
  outsideIds: string[],
  coverageKnown: boolean,
  regions: string[],
): string {
  if (!coverageKnown || failed.length === 0) return `${NO_ROAD}.`;
  const outside = failed.filter((item) => outsideIds.includes(item.id)).map((item) => item.name);
  if (outside.length === 0)
    return `${NO_ROAD}, though they are inside the road map. Exclude them, or check where they start and end.`;
  const where = regions.length > 0 ? ` (${joined(regions)})` : '';
  const one = outside.length === 1;
  return (
    `${NO_ROAD}. ${joined(outside)} ${one ? 'is' : 'are'} outside the road map${where}: ` +
    `add ${one ? 'its' : 'their'} region on the Road map screen, or exclude ${one ? 'it' : 'them'}.`
  );
}

/** A failed item as the run report considered it: `off_road_m` its distance from the nearest road (0 beyond the
 * search), null or absent when it has none or the run was stored before slice 06b. */
export interface FailedItem {
  id: string;
  name: string;
  off_road_m?: number | null;
}

export interface Coverage {
  outsideIds: string[];
  known: boolean;
  regions: string[];
}

/** The run's limits (D459, D482): how far the planner can bridge, how far it looked; absent on a run stored before. */
export interface BridgeLimits {
  bridge_m?: number | null;
  search_m?: number | null;
}

/** Metres as km rounded up to one decimal, so a place just beyond the limit never reads as the limit (1,501 m: 1.6). */
const kmUp = (metres: number): string => (Math.ceil(metres / 100) / 10).toFixed(1);
/** A limit as km, one decimal only when it has one (1.5 km, 10 km). */
const kmLimit = (metres: number): string => String(Math.round(metres / 100) / 10);

/** How far a place no road reaches is from the nearest road, in product words; none when the run's report cannot
 * tell (stored before 06b, no distance, or the place is outside the served road map). */
function offRoadDistance(
  item: FailedItem,
  coverage: Coverage,
  limits: BridgeLimits,
): string | undefined {
  const { bridge_m: bridge, search_m: search } = limits;
  const metres = item.off_road_m;
  const outside = coverage.known && coverage.outsideIds.includes(item.id);
  if (bridge == null || metres == null || outside) return undefined;
  if (metres > 0) return `${kmUp(metres)} km`;
  return search == null ? undefined : `more than ${kmLimit(search)} km`;
}

/** Whether the failure lines name at least one place too far from a road: those lines replace the failure sentence
 * under Couldn't plan (D489). */
export function namesTooFar(
  failed: FailedItem[],
  coverage: Coverage,
  limits: BridgeLimits,
): boolean {
  return failed.some((item) => offRoadDistance(item, coverage, limits) !== undefined);
}

/** The failure lines of a plan no road reaches, per failed item in this order (D459): outside the road map (D360),
 * else too far from any road ("<name> is X km from the nearest road.", the limit once after them; D464, D483), else
 * the D360 inside-the-map line. A run stored before reads no distance and shows the D360 lines. */
export function failureLines(
  failed: FailedItem[],
  coverage: Coverage,
  limits: BridgeLimits,
): string[] {
  const { bridge_m: bridge } = limits;
  const distance = (item: FailedItem): string | undefined =>
    offRoadDistance(item, coverage, limits);
  const far = failed.flatMap((item) => {
    const away = distance(item);
    return away === undefined ? [] : [`${item.name} is ${away} from the nearest road.`];
  });
  const rest = failed.filter((item) => distance(item) === undefined);
  const lines =
    rest.length > 0 || far.length === 0
      ? [unreachableLine(rest, coverage.outsideIds, coverage.known, coverage.regions)]
      : [];
  if (far.length === 0) return lines;
  const one = far.length === 1;
  const limit = `The planner can bridge up to ${kmLimit(bridge as number)} km. Move ${one ? 'it' : 'them'} closer to a road, or exclude ${one ? 'it' : 'them'}.`;
  return one ? [...lines, `${far[0]} ${limit}`] : [...lines, ...far, limit];
}

/** What a failed run stored of its failure: the run list's `failure` (D499), or the same facts read from a run detail. */
export type StoredFailure = RunFailure;

/** A failed run's stored failure as the run list serves it (D499), read from its detail: its reason code, its lines,
 * its report's reason, the items it could not reach and its bridge limits. */
export function storedFailureOf(run: PlanRunDetail): StoredFailure {
  const report = run.report;
  return {
    reason: run.failure_reason,
    messages: run.messages ?? [],
    report_reason: report?.reason ?? null,
    failed: (report?.considered ?? [])
      .filter((item) => item.status === 'failed')
      .map((item) => ({
        item_id: item.item_id,
        name: item.name,
        off_road_m: item.off_road_m ?? null,
        type: item.type,
        reason: item.reason,
        surface: item.surface ?? null,
      })),
    bridge_m: report?.bridge_m ?? null,
    search_m: report?.search_m ?? null,
  };
}

const NO_COVERAGE: Coverage = { outsideIds: [], known: false, regions: [] };

/** The planner's own lines of a failed run (D211, D223 b), or for a run stored before its messages the D211 line that
 * names its reason. */
function plannerSentences(failure: StoredFailure): string[] {
  if (failure.messages.length > 0) return failure.messages;
  const reason = failure.report_reason ?? failure.reason;
  return [`This plan failed${reason ? ` (${reason})` : ''}.`];
}

/** The planner's sentence for a place no order can connect (run_messages.py `_UNREACHABLE`, D504 1), composed only for
 * a run stored before its lines; tests/unit/domain/planning/test_run_messages.py checks it is the planner's. */
const unconnected = (name: string): string => `'${name}' cannot be connected to any other stop.`;

/** The planner's sentence for a place whose every road is unpaved (run_messages.py `_NO_PAVED_ROAD`, D594). */
const noPavedRoad = (name: string): string => `'${name}' has no paved road.`;

/** The planner's own line for each reason a place can fail for; the planner writes the same sentence. */
const ITEM_LINES: Record<string, (name: string) => string> = {
  unreachable: unconnected,
  no_paved_road: noPavedRoad,
};

/** The line of one failed place: the sentence of the reason that place itself holds, so two places of one name keep
 * their own lines; for a place of a run stored before the reasons, the planner's line naming it, and for a run
 * stored before its lines the same sentence composed. */
function plannerLineOf(
  failure: StoredFailure,
  item: { name: string; reason?: string | null },
): string {
  const line = ITEM_LINES[item.reason ?? ''];
  if (line) return line(item.name);
  return (
    failure.messages.find((text) => text.startsWith(`'${item.name}'`)) ?? unconnected(item.name)
  );
}

/** A failed run's sentences, each place reading the line of its own failure: the approved sentences of the places
 * with no paved road, and beside them, for every other place, the line it reads when it fails alone (outside the
 * road map with its region, how far from a road with the bridge limit, else the planner's own line). The closing
 * advice stays last, and nothing is said twice. `coverage` is the road map the page serves today: the live card
 * passes it, known regions or not, and a view of a stored plan passes none, because an earlier plan and a history
 * row show what that run stored and never today's road map (D499, D513 2). */
export function failureSentences(
  failure: StoredFailure | null | undefined,
  coverage?: Coverage,
): string[] {
  if (!failure) return [];
  const noPaved = failure.failed.filter((item) => item.surface);
  const others = otherSentences(
    failure,
    failure.failed.filter((item) => !item.surface),
    coverage,
    noPaved.length > 0,
  );
  if (noPaved.length > 0)
    return noPavedRoadSentences(
      noPaved.map((item) => ({
        name: item.name,
        type: item.type,
        surface: item.surface as SurfaceRefusal,
      })),
      others,
    );
  return others.length > 0 ? others : plannerSentences(failure);
}

/** The lines of the places this run failed on for a reason other than their surface, as every failure of this kind
 * has read since D360, D459, D489 and D504 1. On the live card, which is given the road map served today, the lines
 * of the places too far from a road stand in for the failure sentence; where none is too far, the run's own lines
 * are followed by the coverage sentence, which names the region to add for a place outside the road map. A view of
 * a stored plan is given no road map: it reads the planner's line of each place, and the stored distance of a place
 * too far from a road in that place's stead. Where a place with no paved road is named too, the other places keep
 * their own lines under those sentences instead of the run's, whose lines name the unpaved roads as well. */
function otherSentences(
  failure: StoredFailure,
  others: StoredFailure['failed'],
  coverage: Coverage | undefined,
  beside: boolean,
): string[] {
  const known = coverage ?? NO_COVERAGE;
  const items = others.map((item) => ({ ...item, id: item.item_id }));
  const far = items.filter((item) => offRoadDistance(item, known, failure) !== undefined);
  const named = (kept: typeof items): string[] => kept.map((item) => plannerLineOf(failure, item));
  if (far.length > 0) {
    const advised = coverage === undefined ? far : items;
    const kept = coverage === undefined ? named(items.filter((item) => !far.includes(item))) : [];
    return [...kept, ...failureLines(advised, known, failure)];
  }
  const lines = beside ? named(items) : plannerSentences(failure);
  return coverage === undefined || items.length === 0
    ? lines
    : [...lines, ...failureLines(items, known, failure)];
}

/** A failed run's sentences from what it stored only, never today's road map (D499, D513 2). The history row and an
 * earlier failed plan show these. */
export function storedFailureSentences(failure: StoredFailure | null | undefined): string[] {
  return failureSentences(failure);
}
