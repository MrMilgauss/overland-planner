/** The changes Marco is choosing on the Road map screen (slice 12d, D559, D561): one list of the regions after the
 * change, each Kept, Removing, Adding or "Replaced by <region>", and the words of the change bar, the download and the
 * idle screen. Nothing here talks to the planner: the containment of a search result (`inside`, `replaces`) is the
 * planner's answer (D561), so the draft never holds a set the planner's region check would refuse. */
import { sizeText, tookText } from './roadMapView';

const GB = 1_000_000_000;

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
  private readonly loaded: Region[];
  private readonly removing = new Set<string>();
  private readonly added: Offer[] = [];
  /** A loaded region replaced by an added one: its key and the key of the region that replaces it. */
  private readonly replacedBy = new Map<string, string>();

  constructor(loaded: Region[]) {
    this.loaded = [...loaded];
  }

  /** Marks a loaded region Removing; the last region left is never offered for removal. */
  remove(key: string): void {
    if (!this.isKept(key) || this.keys().length <= 1)
      throw new Error(`${key} cannot be removed from these changes`);
    this.removing.add(key);
  }

  /** Adds a search result; the regions of the changes it contains are marked "Replaced by" it. */
  add(offer: Offer): void {
    if (!offer.can_add) throw new Error(`${offer.name} cannot be added to these changes`);
    this.added.push(offer);
    for (const { key } of offer.replaces) if (this.isKept(key)) this.replacedBy.set(key, offer.key);
  }

  /** Undoes a Removing or an Adding; undoing an added region brings back the regions it replaced. */
  undo(key: string): void {
    this.removing.delete(key);
    const at = this.added.findIndex((offer) => offer.key === key);
    if (at < 0) return;
    this.added.splice(at, 1);
    for (const [replaced, by] of [...this.replacedBy])
      if (by === key) this.replacedBy.delete(replaced);
  }

  rows(): DraftRow[] {
    const removable = this.keys().length > 1;
    const loaded = this.loaded.map((region): DraftRow => {
      const mark = this.markOf(region.key);
      return {
        region,
        mark,
        canRemove: mark.kind === 'kept' && removable,
        canUndo: mark.kind === 'removing',
      };
    });
    const added = this.added.map((offer): DraftRow => ({
      region: { key: offer.key, name: offer.name, bytes: offer.bytes },
      mark: { kind: 'adding' },
      canRemove: false,
      canUndo: true,
    }));
    return [...loaded, ...added];
  }

  /** The one line saying why regions are replaced ("France contains ..., so they are replaced"), or null. */
  replacedLine(): string | null {
    const lines = this.added.flatMap((offer) => {
      const names = this.loaded
        .filter((region) => this.replacedBy.get(region.key) === offer.key)
        .map((region) => region.name);
      return names.length === 0
        ? []
        : [
            `${offer.name} contains ${listText(names)}, so ${
              names.length === 1 ? 'it is' : 'they are'
            } replaced.`,
          ];
    });
    return lines.length === 0 ? null : lines.join(' ');
  }

  /** The regions of the map after the change: what the planner is asked about (preview and plan). */
  keys(): string[] {
    return [
      ...this.loaded.filter((region) => this.isKept(region.key)).map((region) => region.key),
      ...this.added.map((offer) => offer.key),
    ];
  }

  /** "No changes · 6.4 GB", "1 change · 6.4 GB → 5.7 GB". */
  barText(): string {
    const before = sizeText(bytesOf(this.loaded));
    const count = this.changeCount();
    if (count === 0) return `No changes · ${before}`;
    const after = bytesOf([
      ...this.loaded.filter((region) => this.isKept(region.key)),
      ...this.added,
    ]);
    return `${count} change${count === 1 ? '' : 's'} · ${before} → ${sizeText(after)}`;
  }

  hasChanges(): boolean {
    return this.changeCount() > 0;
  }

  private changeCount(): number {
    return this.removing.size + this.replacedBy.size + this.added.length;
  }

  private isKept(key: string): boolean {
    return this.markOf(key).kind === 'kept' && this.loaded.some((region) => region.key === key);
  }

  private markOf(key: string): Mark {
    if (this.removing.has(key)) return { kind: 'removing' };
    const by = this.replacedBy.get(key);
    if (by === undefined) return { kind: 'kept' };
    return { kind: 'replaced', by: this.added.find((offer) => offer.key === by)!.name };
  }
}

const bytesOf = (regions: Region[]): number =>
  regions.reduce((sum, region) => sum + region.bytes, 0);

/** "A", "A and B", "A, B and C". */
const listText = (names: string[]): string =>
  names.length === 1 ? names[0] : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`;

const gbText = (bytes: number): string => (bytes / GB).toFixed(1);

/** How much of the download has arrived, in whole percent; null when the Pi gave no figures. */
export function downloadPercent(
  doneBytes: number | null,
  totalBytes: number | null,
): number | null {
  if (doneBytes === null || !totalBytes) return null;
  return Math.round((doneBytes / totalBytes) * 100);
}

/** "2.1 of 5.1 GB · 41 %"; "Downloading" when the Pi gave no figures. */
export function downloadText(doneBytes: number | null, totalBytes: number | null): string {
  const percent = downloadPercent(doneBytes, totalBytes);
  if (doneBytes === null || totalBytes === null || percent === null) return 'Downloading';
  return `${gbText(doneBytes)} of ${gbText(totalBytes)} GB · ${percent} %`;
}

const DAY_MS = 86_400_000;
const utcDay = (moment: number): number => Math.floor(moment / DAY_MS);

/** "15 days old", "1 day old", "from today", counted in UTC days from the map date to now. */
export function ageText(mapDateIso: string, now: number): string {
  const days = utcDay(now) - utcDay(Date.parse(mapDateIso));
  if (days <= 0) return 'from today';
  return `${days} day${days === 1 ? '' : 's'} old`;
}

/** "Last change: refreshed on 27 Nov, took 88 min"; without a start time, no "took". */
export function lastChangeText(last: LastChange, timeZone?: string): string {
  const what = last.kind === 'refresh' ? 'refreshed' : 'regions changed';
  const day = new Date(last.finished_at).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    timeZone,
  });
  const words = `Last change: ${what} on ${day}`;
  const took = tookText(last);
  return took === '' ? words : `${words}, ${took}`;
}
