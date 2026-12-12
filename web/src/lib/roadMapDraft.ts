/** The changes Marco is choosing on the Road map screen (slice 12d, D559, D561): one list of the regions after the
 * change, each Kept, Removing, Adding or "Replaced by <region>", and the words of the change bar, the download and the
 * idle screen. Nothing here talks to the planner: the containment of a search result (`inside`, `replaces`) is the
 * planner's answer (D561), so the draft never holds a set the planner's region check would refuse.
 *
 * RED scaffold written by DISTILL (Mandate 7): every member throws until DELIVER builds it. */
export const __SCAFFOLD__ = true;

const RED = 'Not yet implemented -- RED scaffold (slice 12d DISTILL)';

export interface RegionRef {
  key: string;
  name: string;
}

export interface Region extends RegionRef {
  bytes: number;
}

/** A search result as the planner answers it beside the changes (D561 PIN). */
export interface Offer extends Region {
  inside: RegionRef | null;
  replaces: RegionRef[];
  can_add: boolean;
}

export type Mark =
  { kind: 'kept' } | { kind: 'removing' } | { kind: 'adding' } | { kind: 'replaced'; by: string };

export interface DraftRow {
  region: Region;
  mark: Mark;
  canRemove: boolean;
  canUndo: boolean;
}

/** The last rebuild that ended well (D563 PIN `last_change`). */
export interface LastChange {
  kind: 'refresh' | 'regions';
  started_at: string | null;
  finished_at: string;
}

export class RegionDraft {
  constructor(loaded: Region[]) {
    void loaded;
  }

  /** Marks a loaded region Removing; the last region left is never offered for removal. */
  remove(key: string): void {
    void key;
    throw new Error(RED);
  }

  /** Adds a search result; the regions of the changes it contains are marked "Replaced by" it. */
  add(offer: Offer): void {
    void offer;
    throw new Error(RED);
  }

  /** Undoes a Removing or an Adding; undoing an added region brings back the regions it replaced. */
  undo(key: string): void {
    void key;
    throw new Error(RED);
  }

  rows(): DraftRow[] {
    throw new Error(RED);
  }

  /** The one line saying why regions are replaced ("France contains ..., so they are replaced"), or null. */
  replacedLine(): string | null {
    throw new Error(RED);
  }

  /** The regions of the map after the change: what the planner is asked about (preview and plan). */
  keys(): string[] {
    throw new Error(RED);
  }

  /** "No changes · 6.4 GB", "1 change · 6.4 GB → 5.7 GB". */
  barText(): string {
    throw new Error(RED);
  }

  hasChanges(): boolean {
    throw new Error(RED);
  }
}

/** "2.1 of 5.1 GB · 41 %"; "Downloading" when the Pi gave no figures. */
export function downloadText(doneBytes: number | null, totalBytes: number | null): string {
  void doneBytes;
  void totalBytes;
  throw new Error(RED);
}

/** "15 days old", "1 day old", "from today", counted in UTC days from the map date to now. */
export function ageText(mapDateIso: string, now: number): string {
  void mapDateIso;
  void now;
  throw new Error(RED);
}

/** "Last change: refreshed on 27 Nov, took 88 min"; without a start time, no "took". */
export function lastChangeText(last: LastChange, timeZone?: string): string {
  void last;
  void timeZone;
  throw new Error(RED);
}
