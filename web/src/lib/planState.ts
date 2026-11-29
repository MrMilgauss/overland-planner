// The one status of the trip's plan (D266, D284 words), chosen from what the panel knows, in this order: Loading,
// Planning…, Couldn't plan, Out of date, plan again, Route ready, then No plan yet, or no status at all when the runs are
// unreadable. Pure, so that the rules are tested without a DOM.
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

/** The heading of the ready run on show (shown at the top of the run's Details). */
export const planRunLabel = (number: number): string => `Plan run #${number}`;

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

/** The Details row "Roads" of a run (D353); none without the counts of its job. */
export function roadsLine(counts: LookUpCounts | undefined): string | undefined {
  if (counts?.legs_new == null || counts.legs_cached == null) return undefined;
  return `${countText(counts.legs_new)} looked up, ${countText(counts.legs_cached)} already known`;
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
