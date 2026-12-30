import { surfaceKmText } from './surfaceKm';

/** What a failed plan kept about the road of one place with no paved road (D594): which road it is, its unpaved
 * metres (null when nobody could read it, D587), how many of those the map leaves unread as a minor road, and the
 * kinds of road those metres run over. */
export interface SurfaceRefusal {
  direction: 'to_it' | 'away_from_its_end';
  unpaved_m: number | null;
  by_kind_m?: number;
  kinds?: string[];
}

/** One place a plan that avoids unpaved roads reaches over no paved road. */
export interface NoPavedRoadItem {
  name: string;
  type?: 'track' | 'poi' | null;
  surface: SurfaceRefusal;
}

const ROAD_WORDS: Record<string, string> = {
  unread_track: 'a track',
  unread_service: 'a service road',
  unread_other_minor: 'a minor road',
};

const CLOSING = 'Plan again with unpaved roads allowed, or exclude these stops.';

/** The sentences of a plan that failed because unpaved roads are avoided (D594, the approved screens): how many
 * stops have no paved road, one line per stop with the road the planner first proposed for it, and what to do. The
 * lines of the places that failed for another reason are given as `others` and keep their own words. */
export function noPavedRoadSentences(items: NoPavedRoadItem[], others: string[] = []): string[] {
  if (items.length === 0) return others;
  const count =
    items.length === 1 ? '1 stop has no paved road' : `${items.length} stops have no paved road`;
  return [`Unpaved roads are avoided, and ${count}.`, ...items.map(lineOf), ...others, CLOSING];
}

function lineOf(item: NoPavedRoadItem): string {
  const road = item.surface.direction === 'to_it' ? 'the road to it' : 'the road away from its end';
  const named = item.type === 'track' ? `${item.name} (trail)` : item.name;
  if (item.surface.unpaved_m === null) {
    return `${named}: the surface of ${road} could not be checked.`;
  }
  const unpaved = surfaceKmText(item.surface.unpaved_m / 1000);
  return `${named}: ${road} has ${unpaved} unpaved.${byKind(item.surface)}`;
}

/** The second sentence of a line, for the metres the map leaves unread as a minor road; nothing when it has none. */
function byKind(surface: SurfaceRefusal): string {
  const metres = surface.by_kind_m ?? 0;
  const kinds = (surface.kinds ?? []).map((kind) => ROAD_WORDS[kind] ?? 'a minor road');
  if (metres <= 0 || kinds.length === 0) return '';
  const counts = kinds.length === 1 ? 'it counts' : 'they count';
  return ` The map does not record the surface of ${surfaceKmText(metres / 1000)} of that; ${joined(kinds)}, so ${counts} as unpaved.`;
}

function joined(kinds: string[]): string {
  const said = kinds.length === 1 ? `it is ${kinds[0]}` : `they are ${list(kinds)}`;
  return said;
}

function list(kinds: string[]): string {
  return `${kinds.slice(0, -1).join(', ')} and ${kinds.at(-1)}`;
}
