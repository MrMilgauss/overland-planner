// The planner's HTTP API (same origin; the browser's own Basic-auth prompt covers the shared password). Every /api
// error is an envelope {code, message} whose message is shown to Marco verbatim (PlannerError.message).

import type { MapConfig, RunGeometry } from './runMap';

export type Objective = 'distance' | 'time' | 'corners';

/** The rider's one answer about unpaved roads, asked for every goal (D585); a trip that never chose reads
 * `allowed`. */
export type UnpavedRoads = 'allowed' | 'avoided';

export interface Project {
  id: string;
  name: string;
  /** Absent in an answer older than the objective. */
  objective?: Objective;
  /** The extra driving time Most corners may spend on the whole trip, as whole percent (D6); absent in an answer
   * older than it. */
  corner_extra_pct?: number;
  /** What the trip answers about unpaved roads; absent in an answer older than the question. */
  unpaved_roads?: UnpavedRoads;
  /** The trip settings (D389, D409); the screen says "gap warning" for `jump_threshold_km`. */
  offroad_speed_kmh?: number;
  loop_distance_m?: number;
  jump_threshold_km?: number;
}

/** The trip settings changed in one PATCH: only the ones Marco changed. */
export type TripSettings = Partial<
  Pick<Project, 'offroad_speed_kmh' | 'loop_distance_m' | 'jump_threshold_km'>
>;

export interface Point {
  lat: number;
  lon: number;
}

export type Anchor = 'start' | 'end' | 'start_end';

/** A catalog item (D107): `location` for a POI; `entry`, `exit` and `length_m` for a track. */
export interface Item {
  id: string;
  type: 'track' | 'poi';
  name: string;
  included: boolean;
  anchor: Anchor | null;
  location: Point | null;
  entry: Point | null;
  exit: Point | null;
  length_m: number | null;
  /** Its unresolved import warnings (D393); the sentence has no file prefix. */
  warnings?: ItemWarning[];
  notes?: string | null;
  /** A trail's (D390): 1-5, null when not set. */
  difficulty?: number | null;
  duration_override_min?: number | null;
  /** A trail's duration from its length at the trip's off-road speed. */
  estimated_min?: number | null;
  /** Null: the file has no heights ("n/a"). */
  elevation_gain_m?: number | null;
  elevation_loss_m?: number | null;
  loop?: boolean | null;
  direction_version?: number | null;
  source_file_name?: string | null;
  /** Which parts of its file a trail holds: "track 1, segment 2". */
  segment_label?: string | null;
  /** A place's (D390): city, park, viewpoint, campsite, fuel, food or other. */
  category?: string | null;
  visit_min?: number | null;
  /** A town the planner added at a stint cut (D11, D40): false or absent on every place Marco entered himself. */
  added_by_planner?: boolean;
}

export type Turning = 'clockwise' | 'anticlockwise';

/** Which way a trail is driven (D401): each end's compass side and height (none when the end has no height); a loop's
 * turning. */
export interface Orientation {
  entry_side: string;
  exit_side: string;
  entry_height_m: number | null;
  exit_height_m: number | null;
  turning: Turning | null;
}

export interface HistoryEntry {
  kind: string;
  text: string;
  at: string;
}

/** One item as its details dialog reads it: its history (D397) and, for a trail, its orientation (null when its file
 * could not be read). */
export interface ItemDetails extends Item {
  history: HistoryEntry[];
  orientation: Orientation | null;
}

/** The details Marco changed (D390): a field absent is unchanged, null clears it. */
export type ItemChange = Partial<{
  name: string;
  notes: string | null;
  difficulty: number | null;
  duration_override_min: number | null;
  category: string | null;
  visit_min: number | null;
}>;

export interface ItemWarning {
  id: number;
  kind: string;
  text: string;
}

/** A file of an import that added nothing; `reason` is the whole sentence ("notes.gpx is not a valid GPX file"). */
export interface RefusedFile {
  file: string;
  reason: string;
}

/** What one import added (each trail with its warnings) and the files it refused (D149, D387). */
export interface ImportOutcome {
  added: Item[];
  refused: RefusedFile[];
}

function isImportOutcome(body: unknown): body is ImportOutcome {
  if (typeof body !== 'object' || body === null) return false;
  const { added, refused } = body as Record<string, unknown>;
  return (
    Array.isArray(added) &&
    Array.isArray(refused) &&
    refused.every((r) => typeof r === 'object' && r !== null && typeof r.reason === 'string')
  );
}

export interface NewPlace {
  name: string;
  lat: number;
  lon: number;
}

export type RoadLevel = 'confirmed' | 'unconfirmed';

/** One stop (FR-6.1), km and seconds unrounded; a run stored before the per-stop columns (05-07) shows them null, and
 * `track_km` and `offroad_s` are null on a place. */
export interface PlanStop {
  name: string;
  type: 'track' | 'poi' | 'retrace';
  leg_km: number | null;
  leg_s: number | null;
  cumulative_km: number | null;
  cumulative_s: number | null;
  track_km: number | null;
  offroad_s: number | null;
  entry: Point | null;
  exit: Point | null;
  /** A retrace row's own level and reason, and the level of the road leg into any other stop (slice 03b); a run
   * stored before them has none. */
  confidence?: RoadLevel | null;
  reason?: string | null;
  leg_confidence?: RoadLevel | null;
  leg_reason?: string | null;
  /** A place's visit (0 at the Start and the End), null on a trail or a retrace; absent before visits (D392). */
  visit_s?: number | null;
  /** What to check on the ground about the road into the stop, retraces included, in the planner's words (D457,
   * D460): the short `tag` and the whole `sentence`; null when there is nothing to check. */
  check?: StopCheck | null;
  /** A town the planner added at a stint cut (D11, D37): false or absent on every stop Marco entered himself. */
  added_by_planner?: boolean;
  /** The straight parts of a compromise road into the stop, in metres (slice 06b); null or absent when none. */
  leg_link_from_m?: number | null;
  leg_link_to_m?: number | null;
  /** What the plan found about the road into the stop (D58, D586): `paved`, `unpaved` or `not_checked`, with its
   * unpaved whole metres (the straight parts of the drive included) and the whole metres of it nobody could check,
   * 0 as 0; null or absent together for a stop no road leads to, for a road nobody could read and for a run stored
   * before they were kept. */
  leg_surface?: LegSurface | null;
  leg_unpaved_m?: number | null;
  leg_unknown_m?: number | null;
}

/** The three states a plan keeps for the road into a stop; only `paved` says nothing to the rider. */
export type LegSurface = 'paved' | 'unpaved' | 'not_checked';

export interface StopCheck {
  tag: string;
  sentence: string;
}

/** The plan's road, off-road and total driving (FR-6.2), unrounded: rounding is the web's. */
export interface PlanTotals {
  road_km: number;
  road_s: number;
  offroad_km: number;
  offroad_s: number;
  total_km: number;
  total_s: number;
  /** The time at the places, included in `total_s`; absent or 0 before visits (D392). */
  stop_s?: number;
  /** The unpaved km of the whole plan and the km of it nobody could check (D586, D587); null or absent together on
   * a run whose drives hold no surface at all, which every run stored before them does. */
  unpaved_km?: number | null;
  unknown_km?: number | null;
}

/** One item of the trip as a plan run considered it (D331): `positions` are its 1-based itinerary rows. */
import type { SurfaceRefusal } from './noPavedRoad';

export interface ConsideredItem {
  item_id: string;
  name: string;
  type: 'track' | 'poi';
  status: 'included' | 'excluded' | 'failed';
  positions: number[];
  reason: string | null;
  /** A failed item's distance from the nearest road in metres, 0 beyond the search (D459, D482); absent before 06b. */
  off_road_m?: number | null;
  /** The road of a place a plan that avoids unpaved roads reaches over none paved (D594); absent for every other. */
  surface?: SurfaceRefusal | null;
}

/** What a run considered (D331, D336): `reason` is why a Failed run has no plan, in product words (D206), null on a
 * ready run; `items` names the unreachable items; `considered` and `unconfirmed_legs` are null on a run stored before
 * slice 04 (`unconfirmed_legs` also on a Failed run). */
export interface PlanReport {
  reason: string | null;
  items?: string[];
  considered?: ConsideredItem[] | null;
  unconfirmed_legs?: number | null;
  /** The open import warnings of the items in the plan (D394); null on a report stored before slices 07 and 08. */
  warnings?: RunWarning[] | null;
  /** How far the planner can bridge to a road and how far it looked for one, in metres (D459, D482); null before. */
  bridge_m?: number | null;
  search_m?: number | null;
}

export interface RunWarning {
  item_id: string;
  name: string;
  text: string;
}

export interface PlanRun {
  id: string;
  number: number;
  status: 'ready' | 'failed';
  stale?: boolean; // the project changed since the run was computed
  /** Why a ready run is not fully optimised, null otherwise (brief section 8 run flags). */
  not_fully_optimised?: NotFullyOptimised | null;
  /** When the run was made, ISO 8601 UTC ("+00:00"); null for a run stored without it (D498, D499). */
  created_at?: string | null;
  /** Run list only (D499): a ready run's totals, null for a failed run and one stored before totals. */
  total_km?: number | null;
  total_s?: number | null;
  /** Run list only (D499): a ready run's roads to check on the ground (D497), null for a failed run. */
  to_check?: number | null;
  /** Run list only (D499): why a failed run has no route, null for a ready one. */
  failure?: RunFailure | null;
}

/** Why a failed run has no route, as the run list serves it (D499): the reason code, the planner's lines, the report's
 * reason in words, the items it could not reach, and how far it could bridge and looked for a road (null before). */
export interface RunFailure {
  reason: string | null;
  messages: string[];
  report_reason: string | null;
  failed: {
    item_id: string;
    name: string;
    off_road_m: number | null;
    type?: 'track' | 'poi' | null;
    reason?: string | null;
    surface?: SurfaceRefusal | null;
  }[];
  bridge_m: number | null;
  search_m: number | null;
}

/** A stop added, removed or moved since the route before (D494, D496): 0-based rows, `row` null when removed,
 * `was_row` null when added. */
export interface ChangedStop {
  item_id: string;
  name: string;
  type: 'track' | 'poi' | 'retrace';
  change: 'added' | 'removed' | 'moved';
  row: number | null;
  was_row: number | null;
}

/** What changed since the trip's ready run before (D496, D498): signed, unrounded differences (this route minus that
 * one); the roads to check are null when either route was stored before slice 06b (D513 3). */
export interface RunChanges {
  since: string | null;
  previous_run_id: string;
  unchanged: boolean;
  stops: ChangedStop[];
  stop_count: number;
  previous_stop_count: number;
  total_km: number;
  total_s: number;
  road_km: number;
  road_s: number;
  offroad_km: number;
  offroad_s: number;
  to_check_before: number | null;
  to_check_after: number | null;
}

/** Why a ready run is not fully optimised; the words are in the run's `messages` (D223 b). */
export type NotFullyOptimised = 'optimizer_failed' | 'time_limit' | 'stopped';

/** A plan run with its stops and totals; a Failed run has neither, names its `failure_reason` code and its `report`.
 * A run stored before the totals (0006) shows `totals` null; one stored before the report (05-08) `report` null.
 * `messages` are the planner's own lines, in order (run time, label, reuse, failure), shown verbatim; `memo_hit` says
 * the run reused an identical earlier plan. */
export interface PlanRunDetail extends PlanRun {
  project_id: string;
  failure_reason: string | null;
  stops: PlanStop[];
  totals: PlanTotals | null;
  report: PlanReport | null;
  messages?: string[];
  memo_hit?: boolean;
  /** Provider header and objective of the run; absent on a run stored before them. */
  provider_header?: string | null;
  /** True when the roads are the offline road map: the plan is an estimate (D267). */
  estimate: boolean;
  objective?: Objective | null;
  objective_label?: string | null;
  /** What a Most corners run says about its corners (D33); null for a run made for any other goal. */
  corners?: Corners | null;
  /** The roads its plan looked up and those it already knew (D353); null for a run stored before they were counted. */
  legs_new?: number | null;
  legs_cached?: number | null;
  /** The stints Marco split the route into (D426): version 0 and no items when none; absent in an older answer. */
  stints?: RunStints;
  /** What changed since the trip's ready run before (D498); null for a failed run, the first route, or a run stored
   * before totals; absent in an older answer. */
  changes?: RunChanges | null;
}

/** The corners of a Most corners run: the limit it was made to and the fastest route it was measured against, both as
 * the planner stored them; `extra_pct` is null for a trip that drives no road at all. `notes` are the sentences the
 * rider reads under the figures, in the planner's own words and order (D68): that no curvier route fits, the much
 * curvier route his limit ruled out, and that some roads could not be compared; empty when none applies, and absent
 * in an answer from a planner older than them. */
export interface Corners {
  limit_pct: number;
  baseline_s: number;
  extra_pct: number | null;
  bends: number;
  fastest_bends: number;
  notes?: string[];
}

/** A stint as stored: `starts_at` is the 0-based itinerary row of its first stop; no name reads as "Stint n". */
export interface Stint {
  starts_at: number;
  name: string | null;
}

/** The stints of a run as the run detail answers them (version 0 and no items when none). */
export interface RunStints {
  version: number;
  items: Stint[];
}

export type PlanJobState =
  | 'queued'
  | 'computing_legs'
  | 'checking_surfaces'
  | 'waiting_for_optimizer'
  | 'solving'
  | 'drawing_roads'
  | 'finalising'
  | 'done'
  | 'failed'
  | 'cancelled'
  | 'timed_out';

/** The last valid route of a solve: `objective` is road metres for `distance`, road seconds for `time`. */
export interface Incumbent {
  unconfirmed_legs: number;
  retraces: number;
  objective: number;
  found_at_s: number;
}

/** `stoppable` until the job is finalising (ADR-015); an ended job's `message` says what it did, in words. */
export interface PlanJob {
  state: PlanJobState;
  reason: string | null;
  message: string | null;
  plan_run_id: string | null;
  elapsed_s: number;
  memo_hit?: boolean;
  ignore_memo?: boolean;
  stoppable?: boolean;
  notices?: string[];
  incumbent?: Incumbent | null;
  /** The roads of the look-up (D353): all needed (null until known), found so far, known without asking. */
  legs_total?: number | null;
  legs_new?: number | null;
  legs_cached?: number | null;
  /** The drives an Avoided plan reads the surface of (D593); both absent for a plan that allows unpaved roads. */
  drives_total?: number | null;
  drives_checked?: number | null;
}

export interface PlanJobAccepted {
  job_id: string;
  notices?: string[];
}

/** A count of all time and of the window. */
export interface WindowCount {
  all_time: number;
  window: number;
}

/** GET /api/diagnostics (kpi-contracts `diagnostics_endpoint`) over the last `days` days; seconds unrounded. */
export interface Diagnostics {
  version: string;
  process_started_at: string;
  days: number;
  k2: { invariant_violations: WindowCount };
  k3: { report_omissions: WindowCount };
  k5: {
    stage_p95_s: Record<string, number | null>;
    solve_p95_s: Record<string, number | null>;
    e2e_p95_s: number | null;
    e2e_p95_by_band_s: Record<string, number | null>;
    e2e_source: string;
    retried_jobs: Record<string, number>;
    second_pass_gt_700_jobs: Record<string, number>;
    failed_jobs: Record<string, number>;
    cancelled_jobs: Record<string, number>;
    memo_hit_jobs: Record<string, number>;
  };
  k7: { runs_per_project_day: { median: number | null; max: number | null } };
  /** Planning again (D354): switch-only plans, those that asked the routing engine and their percentage (0-100, null
   * without one); roads already known of those needed, and their share (0-1, null when none was needed). Null before. */
  k4?: {
    toggle_only_jobs: number;
    toggle_only_asked: number;
    toggle_only_with_requests_pct: number | null;
    legs_known: number;
    legs_total: number;
    legs_known_share: number | null;
  } | null;
  /** Plan requests refused for a routing engine that was unreachable or not ready, over the window asked for. */
  g4: { engine_refusals_30d: number };
  jobs_by_terminal_state_30d: Record<string, number>;
  retried_jobs_30d: number;
  second_pass_jobs_30d: number;
}

/** `status` is the HTTP status of the planner's refusal; none when the planner could not be reached. */
export class PlannerError extends Error {
  constructor(
    message: string,
    readonly status?: number,
    /** The planner's code of the refusal (`direction_changed`, ...). */
    readonly code?: string,
  ) {
    super(message);
  }
}

const GENERIC_FAILURE = 'Could not load projects. Please try again.';
const GENERIC_WRITE_FAILURE = 'The planner could not do this. Please try again.';
const PLAN_READ_FAILURE = 'Could not load the plan.';
const TOWNS_FAILURE = 'The planner cannot look towns up now.';

/** What Marco reads about a failed call: the planner's own message when it gave one. */
export function failureText(error: unknown): string {
  return error instanceof PlannerError ? error.message : GENERIC_WRITE_FAILURE;
}

function messageFrom(body: unknown): string | undefined {
  if (typeof body === 'object' && body !== null && 'message' in body) {
    const { message } = body;
    if (typeof message === 'string' && message.trim() !== '') return message;
  }
  return undefined;
}

function codeFrom(body: unknown): string | undefined {
  if (typeof body === 'object' && body !== null && 'code' in body) {
    const { code } = body;
    if (typeof code === 'string') return code;
  }
  return undefined;
}

function json(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  };
}

async function call<T>(url: string, init: RequestInit, failure: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: 'application/json' }, ...init });
  } catch {
    throw new PlannerError(failure);
  }
  const body: unknown = await response.json().catch(() => undefined);
  if (!response.ok)
    throw new PlannerError(messageFrom(body) ?? failure, response.status, codeFrom(body));
  if (body === undefined) throw new PlannerError(failure);
  return body as T;
}

/** The planner's refusal in its own words and with its code, `failure` when its body has none. */
async function refusalOf(response: Response, failure: string): Promise<PlannerError> {
  const body: unknown = await response.json().catch(() => undefined);
  return new PlannerError(messageFrom(body) ?? failure, response.status, codeFrom(body));
}

/** A write the planner answers with no content (204), or refuses in its own words and with its code. */
async function send(url: string, init: RequestInit, failure: string): Promise<void> {
  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: 'application/json' }, ...init });
  } catch {
    throw new PlannerError(failure);
  }
  if (!response.ok) throw await refusalOf(response, failure);
}

export async function listProjects(): Promise<Project[]> {
  const body = await call<unknown>('/api/projects', {}, GENERIC_FAILURE);
  if (!Array.isArray(body)) throw new PlannerError(GENERIC_FAILURE);
  return body as Project[];
}

export function createProject(name: string): Promise<Project> {
  return call('/api/projects', json('POST', { name }), GENERIC_WRITE_FAILURE);
}

export function openProject(projectId: string): Promise<Project> {
  return call(`/api/projects/${encodeURIComponent(projectId)}`, {}, 'Could not open the project.');
}

/** Copies a trip under `name`, without its plans; answers the copy (201). */
export function copyProject(projectId: string, name: string): Promise<Project> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/copies`,
    json('POST', { name }),
    GENERIC_WRITE_FAILURE,
  );
}

/** Deletes a trip for good (204); refused (409) while one of its plans is being made, in the planner's words. */
export function deleteProject(projectId: string): Promise<void> {
  return send(
    `/api/projects/${encodeURIComponent(projectId)}`,
    { method: 'DELETE' },
    GENERIC_WRITE_FAILURE,
  );
}

/** Changes the trip settings; the planner answers the project, or refuses in the rule's own words. */
export function changeTripSettings(projectId: string, change: TripSettings): Promise<Project> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}`,
    json('PATCH', change),
    GENERIC_WRITE_FAILURE,
  );
}

/** Merges trails of one file into one (201, the merged trail); a refusal comes in the planner's own words. */
export function mergeTracks(projectId: string, itemIds: string[]): Promise<Item> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/merges`,
    json('POST', { item_ids: itemIds }),
    GENERIC_WRITE_FAILURE,
  );
}

/** Changes the project's objective, its answer about unpaved roads, and with Most corners the extra driving time it
 * may spend; the planner answers the project as it now is. */
export function setObjective(
  projectId: string,
  objective: Objective,
  cornerExtraPct?: number,
  unpavedRoads?: UnpavedRoads,
): Promise<Project> {
  const body = {
    objective,
    ...(cornerExtraPct === undefined ? {} : { corner_extra_pct: cornerExtraPct }),
    ...(unpavedRoads === undefined ? {} : { unpaved_roads: unpavedRoads }),
  };
  return call(
    `/api/projects/${encodeURIComponent(projectId)}`,
    json('PATCH', body),
    GENERIC_WRITE_FAILURE,
  );
}

export async function listItems(projectId: string): Promise<Item[]> {
  const failure = 'Could not load the trails and places.';
  const body = await call<unknown>(
    `/api/projects/${encodeURIComponent(projectId)}/items`,
    {},
    failure,
  );
  if (!Array.isArray(body)) throw new PlannerError(failure);
  return body as Item[];
}

/** Every file on its own (D149): answers what was added and what was refused; every file refused rejects with one
 * message per file. */
export async function importTracks(projectId: string, files: File[]): Promise<ImportOutcome> {
  const form = new FormData();
  for (const file of files) form.append('files', file, file.name);
  const body = await call<unknown>(
    `/api/projects/${encodeURIComponent(projectId)}/tracks`,
    { method: 'POST', body: form },
    GENERIC_WRITE_FAILURE,
  );
  if (!isImportOutcome(body)) throw new PlannerError(GENERIC_WRITE_FAILURE);
  return body;
}

export function addPlace(projectId: string, place: NewPlace): Promise<Item> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/pois`,
    json('POST', place),
    GENERIC_WRITE_FAILURE,
  );
}

/** One place of a search (GET /api/places/search): its region and country say which one it is. */
export interface PlaceHit extends NewPlace {
  region: string;
  country: string;
  /** The county or the like; empty or missing when the service names none. */
  area?: string;
}

const SEARCH_UNAVAILABLE =
  "The place search isn't answering. Try again in a minute, or add the place another way.";

/** Up to five places for the typed words. A refusal of the words (422) keeps the planner's message; a search that is
 * busy, down or unreachable is one message of the page's own. */
export async function searchPlaces(words: string): Promise<PlaceHit[]> {
  let body: unknown;
  try {
    body = await call<unknown>(
      `/api/places/search?q=${encodeURIComponent(words)}`,
      {},
      SEARCH_UNAVAILABLE,
    );
  } catch (error) {
    if (error instanceof PlannerError && error.status !== undefined && error.status < 500)
      throw error;
    throw new PlannerError(
      SEARCH_UNAVAILABLE,
      error instanceof PlannerError ? error.status : undefined,
    );
  }
  if (!Array.isArray(body)) throw new PlannerError(SEARCH_UNAVAILABLE);
  return body as PlaceHit[];
}

/** Takes an item (a trail or a place) off the trip; the planner clears a Start or End that pointed at it. */
export async function removeItem(projectId: string, itemId: string): Promise<void> {
  let response: Response;
  try {
    response = await fetch(
      `/api/projects/${encodeURIComponent(projectId)}/items/${encodeURIComponent(itemId)}`,
      { method: 'DELETE', headers: { Accept: 'application/json' } },
    );
  } catch {
    throw new PlannerError(GENERIC_WRITE_FAILURE);
  }
  if (response.ok) return;
  const body: unknown = await response.json().catch(() => undefined);
  throw new PlannerError(messageFrom(body) ?? GENERIC_WRITE_FAILURE, response.status);
}

const itemAddress = (projectId: string, itemId: string): string =>
  `/api/projects/${encodeURIComponent(projectId)}/items/${encodeURIComponent(itemId)}`;

/** One item with its history and, for a trail, its orientation (GET .../items/{id}). */
export function readItem(projectId: string, itemId: string): Promise<ItemDetails> {
  return call(itemAddress(projectId, itemId), {}, 'Could not load the details.');
}

/** One PATCH with the fields Marco changed; the planner answers the item, or refuses in the rule's own words. */
export function changeItem(projectId: string, itemId: string, change: ItemChange): Promise<Item> {
  return call(itemAddress(projectId, itemId), json('PATCH', change), GENERIC_WRITE_FAILURE);
}

/** Reverses a trail at the direction version the dialog showed; another version is refused with 409
 * `direction_changed` (D395). */
export function reverseTrack(
  projectId: string,
  itemId: string,
  directionVersion: number,
): Promise<ItemDetails> {
  return call(
    `${itemAddress(projectId, itemId)}/reverse`,
    json('POST', { direction_version: directionVersion }),
    GENERIC_WRITE_FAILURE,
  );
}

/** Dismisses one import warning (204; a second dismissal is no error). */
export function dismissWarning(projectId: string, warningId: number): Promise<void> {
  return send(
    `/api/projects/${encodeURIComponent(projectId)}/warnings/${encodeURIComponent(String(warningId))}/dismiss`,
    { method: 'POST' },
    GENERIC_WRITE_FAILURE,
  );
}

/** Puts one item in the plan or takes it out (PATCH .../items/{id}); the planner answers the item, and refuses the
 * Start or End with `false` in its own words (422 `anchor_always_included`). */
export function setItemIncluded(
  projectId: string,
  itemId: string,
  included: boolean,
): Promise<Item> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/items/${encodeURIComponent(itemId)}`,
    json('PATCH', { included }),
    GENERIC_WRITE_FAILURE,
  );
}

/** Puts several items in the plan or takes them out at once, all or nothing (PATCH .../items); the planner answers
 * every item of the project in list order. */
export function setItemsIncluded(
  projectId: string,
  itemIds: string[],
  included: boolean,
): Promise<Item[]> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/items`,
    json('PATCH', { item_ids: itemIds, included }),
    GENERIC_WRITE_FAILURE,
  );
}

export function setAnchors(
  projectId: string,
  startItemId: string,
  endItemId: string,
): Promise<Project> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/anchors`,
    json('PUT', { start_item_id: startItemId, end_item_id: endItemId }),
    GENERIC_WRITE_FAILURE,
  );
}

/** Calculate; `ignoreMemo` (Re-optimise) starts a fresh search instead of reusing an identical earlier plan. */
export function startPlan(projectId: string, ignoreMemo = false): Promise<PlanJobAccepted> {
  const query = ignoreMemo ? '?ignore_memo=true' : '';
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/plan-runs${query}`,
    { method: 'POST' },
    GENERIC_WRITE_FAILURE,
  );
}

export function readPlanJob(jobId: string): Promise<PlanJob> {
  return call(`/api/plan-jobs/${encodeURIComponent(jobId)}`, {}, PLAN_READ_FAILURE);
}

/** Stop and use best so far; the planner treats a repeated Stop as the same one. */
export function stopPlanJob(jobId: string): Promise<PlanJob> {
  return call(
    `/api/plan-jobs/${encodeURIComponent(jobId)}/stop`,
    { method: 'POST' },
    GENERIC_WRITE_FAILURE,
  );
}

export function readDiagnostics(): Promise<Diagnostics> {
  return call('/api/diagnostics', {}, 'Could not load the diagnostics.');
}

/** The roads the planner remembers (GET /api/known-roads, D352, D369): every stored road, and per trip with any, in
 * trip-name order, the stored roads it used. */
export interface KnownRoads {
  roads: number;
  trips: { project_id: string; name: string; roads: number }[];
}

export async function readKnownRoads(): Promise<KnownRoads> {
  const failure = 'Could not read the roads the planner remembers.';
  const body = await call<KnownRoads>('/api/known-roads', {}, failure);
  if (typeof body.roads !== 'number' || !Array.isArray(body.trips)) throw new PlannerError(failure);
  return body;
}

/** Forgets a trip's roads, shared ones too (D351); refused with 409 while any plan is being made. */
export function forgetTripRoads(projectId: string): Promise<{ forgotten: number }> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/known-roads`,
    { method: 'DELETE' },
    GENERIC_WRITE_FAILURE,
  );
}

/** Forgets every road the planner remembers; refused with 409 while any plan is being made. */
export function forgetAllRoads(): Promise<{ forgotten: number }> {
  return call('/api/known-roads', { method: 'DELETE' }, GENERIC_WRITE_FAILURE);
}

export function listPlanRuns(projectId: string): Promise<PlanRun[]> {
  return call(`/api/projects/${encodeURIComponent(projectId)}/plan-runs`, {}, PLAN_READ_FAILURE);
}

export function readPlanRun(planRunId: string): Promise<PlanRunDetail> {
  return call(`/api/plan-runs/${encodeURIComponent(planRunId)}`, {}, PLAN_READ_FAILURE);
}

/** Saves the stints of a run (D426): one PUT with the version the stints were read at. A refusal (409
 * stints_changed or stints_not_latest, 422 run_has_no_route or validation_error) throws the planner's sentence. */
export function saveStints(
  planRunId: string,
  expectedVersion: number,
  items: Stint[],
): Promise<RunStints> {
  return call(
    `/api/plan-runs/${encodeURIComponent(planRunId)}/stints`,
    json('PUT', { expected_version: expectedVersion, items }),
    GENERIC_WRITE_FAILURE,
  );
}

/** A town the planner offers at a cut (D25): its name, where it lies and how far that is from the stint's last stop. */
export interface Town {
  name: string;
  lat: number;
  lon: number;
  distance_km: number;
}

/** The towns near the last stop of the stint that ends at `cutAt` (D25): at most three, the nearest first; an empty
 * list when no town lies near that stop. A 503 `towns_unavailable` throws the planner's own sentence. Nothing of the
 * trip changes: the planner only reads. */
export function townsOfCut(planRunId: string, cutAt: number): Promise<Town[]> {
  return call(
    `/api/plan-runs/${encodeURIComponent(planRunId)}/cuts/${cutAt}/towns`,
    {},
    TOWNS_FAILURE,
  );
}

/** What a pick and a delete of a town answer (D37, D41): the stints as saved and the route as it now reads, so the
 * dialog, the itinerary and the place list take their new figures from one answer. */
export interface RunTown {
  stints: RunStints;
  run: PlanRunDetail;
}

/** "Add {town} to stint {n}" (D37): the town picked at the cut `cutAt`, with the stints the dialog holds and the
 * version it opened with; the two are saved together or not at all. The cut and the rows of `items` are rows of the
 * itinerary as it reads now, the towns of the route included. A 503 `road_unavailable`, a 409 `stints_not_latest` or
 * `stints_changed` and a 422 throw the planner's own sentence, and nothing is added. */
export function pickTown(
  planRunId: string,
  cutAt: number,
  expectedVersion: number,
  items: Stint[],
  town: Pick<Town, 'name' | 'lat' | 'lon'>,
): Promise<RunTown> {
  return call(
    `/api/plan-runs/${encodeURIComponent(planRunId)}/cuts/${cutAt}/town`,
    json('POST', { expected_version: expectedVersion, items, town }),
    GENERIC_WRITE_FAILURE,
  );
}

/** The bin of a town the planner added, in the place list (D40, D41): the town leaves its stint and the place leaves
 * the trip, and the route is answered as it now reads. A 404 `not_found` and a 503 `road_unavailable` throw the
 * planner's own sentence, and nothing is deleted. */
export function deleteTownOfRun(planRunId: string, itemId: string): Promise<RunTown> {
  return call(
    `/api/plan-runs/${encodeURIComponent(planRunId)}/towns/${encodeURIComponent(itemId)}`,
    { method: 'DELETE' },
    GENERIC_WRITE_FAILURE,
  );
}

/** The Terrain tiles, credit and top zoom, and the light base map's style and credit, as the settings choose them. */
export function readMapConfig(): Promise<MapConfig> {
  return call('/api/config/map', {}, 'Could not load the map settings.');
}

/** The town lookup switch (GET and PUT /api/config/town-lookup): the owner's own choice over what the planner may
 * ask the towns service, kept by the planner itself. */
export type TownLookup = 'on' | 'off';

const TOWN_LOOKUP = '/api/config/town-lookup';

function lookupOf(body: { town_lookup?: unknown }, failure: string): TownLookup {
  if (body.town_lookup !== 'on' && body.town_lookup !== 'off') throw new PlannerError(failure);
  return body.town_lookup;
}

/** The choice the planner kept, or its home server's setting while the switch has never been used. */
export async function readTownLookup(): Promise<TownLookup> {
  const failure = 'Could not read the town lookup switch.';
  return lookupOf(await call<{ town_lookup?: unknown }>(TOWN_LOOKUP, {}, failure), failure);
}

/** Sets the switch; the answer is the choice the planner now holds, which is what the screen shows. */
export async function setTownLookup(choice: TownLookup): Promise<TownLookup> {
  const failure = 'Could not set the town lookup switch.';
  const body = await call<{ town_lookup?: unknown }>(
    TOWN_LOOKUP,
    json('PUT', { town_lookup: choice }),
    failure,
  );
  return lookupOf(body, failure);
}

/** One region of the served map (GET /api/road-map): its size is what its map data weighs. */
export interface ServedRegion {
  key: string;
  name: string;
  parent_name: string | null;
  bytes: number;
}

/** The regions the engine serves; `known` is false when the planner cannot tell (GET /api/road-map). */
export interface ServedRoadMap {
  served: {
    known: boolean;
    map_date: string | null;
    regions: ServedRegion[];
    total_bytes: number;
  };
  change: RoadMapChange;
  /** The last rebuild that ended well, kept through tries that were not applied; null when the map was never changed
   * from the app. */
  last_change: LastRoadMapChange | null;
  limits: RoadMapLimits;
  server_utc_offset_minutes: number;
  /** From the build to the end of the switch the planner does not plan; `planning_back_at` is when it is back. */
  planning_paused: boolean;
  planning_back_at: string | null;
}

/** A refresh when it added and removed nothing, else a change of regions (`key` is null when no map on the Pi lists the
 * region any more); `started_at` is null for a rebuild recorded before the Pi said when it began. */
export interface LastRoadMapChange {
  kind: 'refresh' | 'regions';
  added: { key: string | null; name: string }[];
  removed: { key: string | null; name: string }[];
  started_at: string | null;
  finished_at: string;
}

/** The change that waits for the helper or is being built: `state` is none, planned, running, done, failed or
 * cancelled; `start_at` is null for "now". */
export interface RoadMapChange {
  state: string;
  /** Of a running rebuild: the step it is in (checking, downloading, building or switching; null before the first) and
   * how many steps are done. */
  step?: string | null;
  steps_done?: number;
  /** Of a running rebuild: when it began (checking) and when it should be ready (the planner's figure, following the
   * download's measured speed, D579); null for a note from before the Pi said its step times. */
  started_at?: string | null;
  ready_about?: string | null;
  /** The four steps in order (checking, downloading, building, switching), each with when it ended (null while not
   * ended or not known). */
  steps?: { step: string; ended_at: string | null }[];
  /** Only while downloading and when the Pi noted both: how much has arrived of how much is expected (done never above
   * total). */
  download?: { done_bytes: number; total_bytes: number } | null;
  /** What the Pi downloads for a planned or running change (D578: every region for a refresh, else the regions whose
   * download it does not keep); null when not known. */
  download_bytes?: number | null;
  start_at: string | null;
  added: { key: string; name: string }[];
  removed: { key: string; name: string }[];
  /** How a rebuild ended (state done or failed): the planner's sentence, shown as it is; `code` is never shown. */
  result?: { code: string | null; message: string; finished_at: string } | null;
}

/** What the planner allows: changes at all, and rebuilds while the helper looks (no maximum size, D574; no daily
 * limit, D576). */
export interface RoadMapLimits {
  changes_available: boolean;
  rebuilds_set_up: boolean;
  helper_seen_at: string | null;
}

export function readRoadMap(): Promise<ServedRoadMap> {
  return call('/api/road-map', {}, 'Could not read the road map.');
}

/** One region of the free list (GET /api/road-map/catalogue): `bytes` is null while its size cannot be told. Beside
 * the changes (D561): `inside` the region of the changes holding it, `replaces` the regions of the changes inside it,
 * `can_add` when it is neither in them nor inside one. */
export interface CatalogueRegion {
  key: string;
  name: string;
  parent_name: string | null;
  bytes: number | null;
  inside: { key: string; name: string } | null;
  replaces: { key: string; name: string }[];
  can_add: boolean;
}

const CATALOGUE_UNAVAILABLE = 'The list of regions cannot be reached right now - try again later';

/** Up to eight regions for the typed words, each answered beside the regions of the changes (`draft`); the planner's
 * refusal (under two letters, list down, a region it does not know) keeps its words. */
export async function searchRegions(words: string, draft: string[]): Promise<CatalogueRegion[]> {
  const body = await call<{ results?: unknown }>(
    `/api/road-map/catalogue?q=${encodeURIComponent(words)}&draft=${draft.map(encodeURIComponent).join(',')}`,
    {},
    CATALOGUE_UNAVAILABLE,
  );
  if (!Array.isArray(body.results)) throw new PlannerError(CATALOGUE_UNAVAILABLE);
  return body.results as CatalogueRegion[];
}

/** What a change would cost and alter before it is applied: the planner's figures, which the page only words.
 * `total_bytes` is the map after the change, `download_bytes` what the Pi downloads for it (D578). */
export interface ChangePreview {
  added: { key: string; name: string }[];
  removed: { key: string; name: string }[];
  total_bytes: number;
  download_bytes: number;
  estimate: { total_minutes: number; pause_minutes: number };
  not_linked_note: string | null;
}

/** The summary of holding exactly these regions (POST /api/road-map/change/preview); nothing is written. No keys is
 * "Refresh map data": the regions now served. */
export function previewChange(regionKeys?: string[]): Promise<ChangePreview> {
  return call(
    '/api/road-map/change/preview',
    json('POST', regionKeys === undefined ? {} : { region_keys: regionKeys }),
    'Could not check this change.',
  );
}

/** Keeps the change ready for the helper (POST /api/road-map/change): no keys is "Refresh map data", no start time is
 * "now"; the planner's refusals (a change waiting or running, no helper) keep its words. */
export function planChange(regionKeys?: string[], startAt?: string): Promise<ChangePreview> {
  const body = {
    ...(regionKeys === undefined ? {} : { region_keys: regionKeys }),
    ...(startAt === undefined ? {} : { start_at: startAt }),
  };
  return call('/api/road-map/change', json('POST', body), 'Could not plan this change.');
}

/** Ends the change shown (DELETE /api/road-map/change): a waiting one is cancelled and an ended one closed (204,
 * 'ended'); a running one is asked to stop (202, 'stopping': being stopped, not stopped yet). Refused in the planner's
 * words, e.g. while the new map is being switched in (409 too_late_to_stop). */
export async function endChange(): Promise<'stopping' | 'ended'> {
  const failure = 'Could not cancel this change.';
  let response: Response;
  try {
    response = await fetch('/api/road-map/change', { method: 'DELETE' });
  } catch {
    throw new PlannerError(failure);
  }
  if (response.ok) return response.status === 202 ? 'stopping' : 'ended';
  const body: unknown = await response.json().catch(() => undefined);
  throw new PlannerError(messageFrom(body) ?? failure, response.status, codeFrom(body));
}

/** A trip judged against the served map (GET /api/projects/{id}/coverage): `outside_item_ids` lie outside the loaded
 * regions, and `known` is false when the planner cannot tell (then regions and outside items are empty). */
export interface TripCoverage {
  known: boolean;
  map_date: string | null;
  regions: string[];
  outside_item_ids: string[];
  groups: { regions: string[]; item_ids: string[] }[];
}

export function readCoverage(projectId: string): Promise<TripCoverage> {
  return call(
    `/api/projects/${encodeURIComponent(projectId)}/coverage`,
    {},
    'Could not read the map coverage.',
  );
}

/** The lines and markers of a ready run, in the planner's own words when it refuses (a Failed run has no route). */
export function readRunGeometry(planRunId: string): Promise<RunGeometry> {
  return call(
    `/api/plan-runs/${encodeURIComponent(planRunId)}/geometry`,
    {},
    'Could not load the map of the run.',
  );
}

/** The file of a ready plan run; the planner's answer names it. */
export function planRunExportUrl(planRunId: string): string {
  return `/api/plan-runs/${encodeURIComponent(planRunId)}/export.gpx`;
}

/** The file of stint k (from 1) of a ready plan run, as the whole trip's (D535). */
export function stintExportUrl(planRunId: string, k: number): string {
  return `/api/plan-runs/${encodeURIComponent(planRunId)}/stints/${k}/export.gpx`;
}

/** The whole-trip file of the export list (D536). */
export interface WholeTripFile {
  stint: null;
  file_name: string;
  href: string;
}

/** One stint's file of the export list: k from 1 and its name as on screen (D535, D536). */
export interface StintFile {
  stint: number;
  name: string;
  file_name: string;
  href: string;
}

/** The files a plan offers, the whole trip first: names and addresses only, the figures stay the web's (D424). */
export interface ExportFiles {
  files: (WholeTripFile | StintFile)[];
}

/** The export list of a ready run, in the planner's own words when it refuses (D536). */
export function listExportFiles(planRunId: string): Promise<ExportFiles> {
  return call(
    `/api/plan-runs/${encodeURIComponent(planRunId)}/exports`,
    {},
    'Could not read the files of this plan.',
  );
}

const EXPORT_FAILURE = 'The file could not be made. Please try again.';

/** The name a `Content-Disposition` header gives the file (`filename*` first), if any. */
function fileNameFrom(header: string | null): string | undefined {
  if (!header) return undefined;
  const encoded = /filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)/.exec(header);
  if (encoded) {
    try {
      return decodeURIComponent(encoded[1].trim());
    } catch {
      // not percent-encoded as it says: the plain name below, or the fallback
    }
  }
  const plain = /filename\s*=\s*(?:"([^"]*)"|([^;]+))/.exec(header);
  const name = (plain?.[1] ?? plain?.[2])?.trim();
  return name ? name : undefined;
}

/** Saves the GPX file at `href` (D537): fetched (same origin, so the browser's credentials go with it), so a refusal
 * is a PlannerError in the planner's words, shown in the app, and no file is saved; else the blob is saved under the
 * name the planner gives it (`fallbackName` when none) through a temporary `<a download>`, its object URL revoked
 * after 60 s (WebKit needs it alive until the save starts). */
export async function downloadGpx(href: string, fallbackName = 'route.gpx'): Promise<void> {
  let response: Response;
  let blob: Blob;
  try {
    response = await fetch(href);
  } catch {
    throw new PlannerError(EXPORT_FAILURE);
  }
  if (!response.ok) throw await refusalOf(response, EXPORT_FAILURE);
  try {
    blob = await response.blob();
  } catch {
    throw new PlannerError(EXPORT_FAILURE);
  }
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileNameFrom(response.headers.get('Content-Disposition')) ?? fallbackName;
  link.hidden = true;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** The banners of GET /api/health (D108), whatever its status; none when the planner cannot be asked (the page
 * then shows its own error). */
export async function healthBanners(): Promise<string[]> {
  try {
    const response = await fetch('/api/health', { headers: { Accept: 'application/json' } });
    const body: unknown = await response.json();
    const banners: unknown =
      typeof body === 'object' && body !== null && 'banners' in body ? body.banners : [];
    return Array.isArray(banners) ? banners.filter((b): b is string => typeof b === 'string') : [];
  } catch {
    return [];
  }
}
