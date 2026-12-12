/** The words of the Road map screen: sizes in decimal GB (as Geofabrik and the planner count them), the map's day. */

/** "2.2 GB"; under a tenth of a GB in whole MB; "size unknown" while the planner cannot say. */
export function sizeText(bytes: number | null): string {
  if (bytes === null) return 'size unknown';
  if (bytes >= 100_000_000) return `${(bytes / 1_000_000_000).toFixed(1)} GB`;
  return `${Math.round(bytes / 1_000_000)} MB`;
}

/** The map's day as the page says it ("27 November 2026"), in UTC as the planner dates a map. */
export function mapDateText(isoDate: string): string {
  return new Date(isoDate).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  });
}

/** "1 region", "8 regions": a count with its noun. */
export const counted = (count: number, noun: string): string =>
  `${count} ${noun}${count === 1 ? '' : 's'}`;

export const minutesText = (count: number): string => counted(count, 'minute');

/** Review's lines (D559): "+ Portugal" per added region, "− Austria" per removed one, and "− Rhone-Alpes (inside
 * France)" for a removed region the changes replace with the region that contains it (`insideOf`: key to name). */
export function reviewLines(
  change: { added: { key: string; name: string }[]; removed: { key: string; name: string }[] },
  insideOf: Record<string, string>,
): string[] {
  return [
    ...change.added.map((region) => `+ ${region.name}`),
    ...change.removed.map((region) =>
      region.key in insideOf
        ? `− ${region.name} (inside ${insideOf[region.key]})`
        : `− ${region.name}`,
    ),
  ];
}

/** "Austria, Europe, 2.2 GB": a region with its parent (when it has one) and its size. */
export function regionLine(name: string, parentName: string | null, bytes: number | null): string {
  return [name, parentName, sizeText(bytes)]
    .filter((part) => part !== null && part !== '')
    .join(', ');
}

/** The map's regions and size: "8 regions · 6.4 GB". */
export function regionsText(count: number, bytes: number): string {
  return `${counted(count, 'region')} · ${sizeText(bytes)}`;
}

/** The map after the change: "9 regions, 6.8 GB". */
export function resultLine(count: number, bytes: number): string {
  return `${counted(count, 'region')}, ${sizeText(bytes)}`;
}

/** The offset of a zone from UTC at an instant, in minutes ("GMT+05:30" is 330); the browser's zone when none is named. */
function offsetMinutes(moment: Date, timeZone?: string): number {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone,
    timeZoneName: 'longOffset',
  }).formatToParts(moment);
  const name = parts.find((part) => part.type === 'timeZoneName')?.value ?? 'GMT';
  const match = /GMT([+-])(\d{2}):(\d{2})/.exec(name);
  if (!match) return 0;
  return (match[1] === '-' ? -1 : 1) * (Number(match[2]) * 60 + Number(match[3]));
}

/** The clock time of an instant in a zone (the browser's when none is named): "01:00". */
function clockTime(moment: Date, timeZone?: string): string {
  return moment.toLocaleTimeString('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone,
  });
}

/** " (Pi time)" when the Pi's clock is on another offset than the zone's at that instant, else nothing. */
function piNote(moment: Date, piOffsetMinutes: number, timeZone?: string): string {
  return offsetMinutes(moment, timeZone) === piOffsetMinutes ? '' : ' (Pi time)';
}

/** An instant as Marco reads it, in the browser's zone: "01:00 on 28 November"; "(Pi time)" is added only when the
 * Pi's clock is on another offset than the browser's at that instant. */
export function whenText(iso: string, piOffsetMinutes: number, timeZone?: string): string {
  const moment = new Date(iso);
  const day = moment.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone });
  return `${clockTime(moment, timeZone)} on ${day}${piNote(moment, piOffsetMinutes, timeZone)}`;
}

/** "Tonight" at a time typed as "HH:MM": the next instant the browser's clock shows it after `now`, as the UTC instant
 * the planner is sent; null while no time is typed. */
export function tonightAt(time: string, now: number = Date.now()): string | null {
  const typed = /^(\d{2}):(\d{2})$/.exec(time);
  if (!typed) return null;
  const moment = new Date(now);
  moment.setHours(Number(typed[1]), Number(typed[2]), 0, 0);
  if (moment.getTime() <= now) moment.setDate(moment.getDate() + 1);
  return moment.toISOString();
}

const EVENING_FROM = 18; // a start from 18:00 on the same day, or before noon on the next, is "tonight"
const NOON = 12;

/** The calendar day of an instant in a zone, in days. */
function dayNumber(moment: Date | number, timeZone?: string): number {
  const day = new Date(moment).toLocaleDateString('sv-SE', { timeZone });
  return Date.parse(`${day}T00:00:00Z`) / 86_400_000;
}

/** A start in Marco's words relative to now: "tonight 02:00" (later this evening, or before noon tomorrow), "today 16:00",
 * "tomorrow 12:00"; any later day with its date ("02:00 on 29 November"). */
function startWords(moment: Date, now: number, piOffsetMinutes: number, timeZone?: string): string {
  const days = dayNumber(moment, timeZone) - dayNumber(now, timeZone);
  const time = clockTime(moment, timeZone);
  const hour = Number(time.slice(0, 2));
  const note = piNote(moment, piOffsetMinutes, timeZone);
  if ((days === 0 && hour >= EVENING_FROM) || (days === 1 && hour < NOON))
    return `tonight ${time}${note}`;
  if (days === 0) return `today ${time}${note}`;
  if (days === 1) return `tomorrow ${time}${note}`;
  return whenText(moment.toISOString(), piOffsetMinutes, timeZone);
}

/** What a change waiting for the helper says: a start now (or already due) waits for the helper's next look, within a
 * minute; a later one says when, in Marco's time ("Rebuild planned for tonight 02:00"). */
export function plannedText(
  startAt: string | null,
  piOffsetMinutes: number,
  now: number = Date.now(),
  timeZone?: string,
): string {
  if (startAt === null || Date.parse(startAt) <= now) return 'Waiting to start within a minute';
  return `Rebuild planned for ${startWords(new Date(startAt), now, piOffsetMinutes, timeZone)}`;
}

/** The planner is asked again every 10 seconds while a change is planned or running. */
export const POLL_MS = 10_000;
export const keepsPolling = (state: string): boolean => state === 'planned' || state === 'running';

export type StepMark = 'done' | 'current' | 'next';

/** The four steps of a rebuild, in order (D562). */
const REBUILD_STEPS = ['checking', 'downloading', 'building', 'switching'] as const;
export type RebuildStep = (typeof REBUILD_STEPS)[number];

/** The Applying panel's four steps (D562): the one the Pi is in is current, those before it done, each said with the
 * time it ended in Marco's time ("done 22:01"), or "done" when the Pi did not say; a planned change has none begun. */
export function applyingSteps(
  change: {
    state: string;
    step?: string | null;
    steps?: { step: string; ended_at: string | null }[];
  },
  timeZone?: string,
): { step: RebuildStep; mark: StepMark; done: string }[] {
  const on =
    change.state === 'running' ? REBUILD_STEPS.indexOf((change.step ?? '') as RebuildStep) : -1;
  return REBUILD_STEPS.map((step, index) => {
    const mark: StepMark = index < on ? 'done' : index === on ? 'current' : 'next';
    const ended = change.steps?.find((entry) => entry.step === step)?.ended_at ?? null;
    const done =
      mark !== 'done'
        ? ''
        : ended === null
          ? 'done'
          : `done ${clockTime(new Date(ended), timeZone)}`;
    return { step, mark, done };
  });
}

/** "Started 21:00 · ready about 21:58", in Marco's time; without a ready time only when it started. */
export function startedLine(
  startedAt: string,
  readyAbout: string | null,
  timeZone?: string,
): string {
  const started = `Started ${clockTime(new Date(startedAt), timeZone)}`;
  if (readyAbout === null) return started;
  return `${started} · ready about ${clockTime(new Date(readyAbout), timeZone)}`;
}

/** From the building step: "about 31 minutes left", counted to the planner's time of planning back (never under a
 * minute); nothing before or after it. */
export function remainingText(step: string | null, backAt: string | null, now: number): string {
  if (step !== 'building' || backAt === null) return '';
  const minutes = Math.max(1, Math.ceil((Date.parse(backAt) - now) / 60_000));
  return `about ${minutesText(minutes)} left`;
}

/** The one line while planning is paused (D309), in the browser's time. */
export function pausedLine(backAt: string | null, timeZone?: string): string {
  const back =
    backAt === null ? 'when it ends' : `at about ${clockTime(new Date(backAt), timeZone)}`;
  return `The road map is being rebuilt; planning is back ${back}.`;
}

export interface ChangeResult {
  code: string | null;
  message: string;
  finished_at: string;
}

/** How a rebuild ended, as the page shows it: the planner's own sentence verbatim (never a code), or a plain one when
 * the planner sent none; a change that is not over, or was cancelled, has no result to show. */
export function resultOf(change: {
  state: string;
  result?: ChangeResult | null;
}): { kind: 'done' | 'failed'; text: string } | null {
  if (change.state === 'done' && change.result)
    return { kind: 'done', text: change.result.message };
  if (change.state !== 'failed') return null;
  return {
    kind: 'failed',
    text:
      change.result?.message ??
      "The rebuild didn't finish. The previous road map is back; nothing is lost.",
  };
}

/** "took 64 min" from when the last change began to when it ended; nothing when the planner did not say when it began. */
export function tookText(last: { started_at: string | null; finished_at: string }): string {
  if (last.started_at === null) return '';
  const minutes = Math.round((Date.parse(last.finished_at) - Date.parse(last.started_at)) / 60_000);
  return `took ${minutes} min`;
}

/** The phases of the Road map screen (slice 12d, D559): Your map, Choose changes, Review, Applying, then Done or Not
 * applied. */
export type RoadMapPhase = 'map' | 'choose' | 'review' | 'applying' | 'done' | 'failed';

/** The phase is the planner's while a change is planned, running or ended (done, failed), except that a change not
 * applied may be opened again for choosing ("Edit changes"); otherwise it is Marco's: the changes he is choosing, or
 * reviewing, or his map. */
export function phaseOf(
  roadMap: { change?: { state: string } | null },
  local: { choosing: boolean; reviewing: boolean },
): RoadMapPhase {
  const state = roadMap.change?.state;
  if (state === 'planned' || state === 'running') return 'applying';
  if (state === 'done' || (state === 'failed' && !local.choosing && !local.reviewing)) return state;
  if (local.reviewing) return 'review';
  return local.choosing ? 'choose' : 'map';
}

const PHASE_STEPS: { phase: RoadMapPhase; label: string }[] = [
  { phase: 'map', label: 'Your map' },
  { phase: 'choose', label: 'Choose changes' },
  { phase: 'review', label: 'Review' },
  { phase: 'applying', label: 'Applying' },
  { phase: 'done', label: 'Done' },
];

/** The step bar's five items with the current one; "Not applied" in place of "Done" after a failure. */
export function phaseSteps(phase: RoadMapPhase): { label: string; current: boolean }[] {
  return PHASE_STEPS.map((step) =>
    step.phase === 'done' && phase === 'failed'
      ? { label: 'Not applied', current: true }
      : { label: step.label, current: step.phase === phase },
  );
}
