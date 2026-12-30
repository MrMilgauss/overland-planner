#!/usr/bin/env bash
# Quarterly map-data refresh of the Valhalla tileset (D83, D92, D166, D237, D239, D240; ADR-013 Amendment 3). Run by
# `make tiles-refresh`, at a start time the owner names (about 40 minutes without routing):
#
#   cd ~/apps/overland-planner && bash scripts/tiles-refresh.sh
#
#  1 preflight, read-only: routing.env exists (make tiles-seed came first); the new tileset is named by the UTC date, or
#    when that name is served (routing.env), kept for rollback (routing.env.prev) or already in the volume, by the date
#    and the first free -2, -3 ... -99 (any number of rebuilds a day, D576: nothing is overwritten); disk free >= 25 GB;
#    MemAvailable >= build cap + 1 GiB; the planner's /api/diagnostics is asked (a note when it does not answer)
#  1b one data day for every region (t-1301, D580-D584), still read-only but for the two mount points of the service
#    container: valhalla-fetch asks the service (HEAD only, one request at a time, nothing downloaded) where each
#    region's `-latest` address leads, reads the day YYMMDD from the final name, takes the oldest of those days and
#    asks that every region has its file of it. The download then uses the dated addresses alone, so a download that
#    lasts past midnight or for days still carries one day. No single day to be had: code mixed_days, before the
#    merge and before the engine is stopped; a service that does not answer at all: code download
#  2 while valhalla serves: valhalla-fetch (the only service with egress) downloads the eight Geofabrik extracts into
#    build/src and default_speeds.json into build/ (the build has no network and would fail without it), and merges the
#    extracts into build/alps.osm.pbf (MemAvailable >= 7 GiB checked again just before the merge); the extracts are deleted.
#    The time-zone db is carried over from the serving tileset into build/ (the build has no network and cannot download it)
#  3 valhalla stopped, valhalla-build makes the tiles under its cap, the deltas of valhalla/valhalla.overrides.json are
#    applied to the built valhalla.json with jq inside the Valhalla image
#  4 promote the five tileset files to tilesets/<YYYYMMDD[-N]>/ (with SHA256SUMS), build/ deleted; routing.env -> routing.env.prev, new pointer,
#    valhalla started and waited for, /status read (version 3.9.3)
#  5 only then: every tileset but the new and the previous one is deleted; tiles.log gets `ok`
# Any failure before 4 starts valhalla again on the old tileset (routing.env untouched); a failed switch restores
# routing.env and .prev, starts the old tileset and keeps the new directory for inspection. One tiles.log line per run.
# An interrupted run (the ssh session drops) is a failed run: valhalla starts on the old tileset, the pointers come back.
# After the switch /status must name other map data (tileset_last_modified) than before the stop.
# With REGIONS_FILE (the helper's list, D303/D313: one region per line, six tab-separated fields: key, name, parent name,
# .osm.pbf address, .poly address, bytes) the extracts are the file's, saved as src/<n>.osm.pbf by position, each .poly
# is fetched into /meta/outlines/ (road-map-meta of the volume) first, and the disk needed is max(25 GB, 3.9 x bytes);
# a held lock exits 75 and logs nothing. Without it the eight EXTRACTS below are the default.
# The towns of the new map (D5, D6, D7; REGIONS_FILE only): the merge container keeps the place nodes of the merged file
# as build/towns.geojsonseq (one GeoJSON feature per line), the promote moves it into the new tileset under its
# SHA256SUMS, and a merge step that left no such file stops the rebuild with the code towns, the old map still serving.
# The ways whose surface the map does not say (D586) travel the same way, as build/unknown-surfaces.bin: the commands
# that make them are scripts/unknown-surfaces.sh, appended to the same container's commands, and a merge step that
# left no such file stops the rebuild with the code surfaces.
# Under the helper (ROAD_MAP_PROGRESS=on, D562, D565, D570, D573) the progress note gets each step's start and, while the
# fetch runs, the list's total and what has arrived in build/src (measured read-only at most every 15 s); the owner's stop
# (stop.txt of the changes folder naming ROAD_MAP_REQUESTED_AT, the request the helper runs) is looked for before each step, by that download sampler and by a watcher beside the
# tile build (at most every 5 s), which stops the build container itself; the refresh then leaves through its exit path
# with code=cancelled: the partial build goes, valhalla starts on the old tileset. The switch (seconds, atomic) is never
# interrupted: a stop that arrives once it began is too late (the helper removes it when it finishes).
# Kept downloads (D578, D581): with REGIONS_FILE, each region's .osm.pbf and .poly are kept after a rebuild that ended
# well in extracts/ of the volume (<file>.osm.pbf, <file>.poly and <file>.txt, its record: key=, address=, bytes=,
# date=, the extract's Last-Modified, and day=, the data day of the update it came from), until the region leaves the
# map (removed only once the new map serves) or a fresh download replaces it. With ROAD_MAP_REUSE=on (the helper's word
# for a change of regions) a region whose kept files are there, plain, of the recorded size and from the request's
# address is not downloaded again (hard-linked into build/src); anything else is. The kept ones are used again only
# when they all record the same data day and the service still has that day for every region to download; otherwise
# every region is downloaded, of one fresh day. Without it (a refresh, or by hand) every region is fetched fresh. The disk needed is then
# max(25 GB, 3.9 x what is downloaded + 2.9 x what is kept). A new download waits in extracts/.new until the switch
# passed; a failed or cancelled run deletes only that, so the next try still finds the kept ones. The new tileset gets
# data-date.txt, the date of its oldest region data (what the planner shows as the map's date). Under the helper the
# refresh notes for the planner (lib.sh note_downloads) the measured speed of a download of 100 MB or more and, after a
# rebuild that ended well, the kept regions. One download at a time, never in parallel (Geofabrik asks so).
# The planner is never touched. Seams for the offline tests: TILES_DATE (the UTC date), MEMINFO (/proc/meminfo),
# DOCKER_ROOT (the disk checked), ROAD_MAP_STOP_POLL and ROAD_MAP_SAMPLE_EVERY (the watcher's and the sampler's seconds).
set -uo pipefail

cd "$(dirname "$0")/.." || exit 1
# shellcheck source=deploy/scripts/lib.sh disable=SC1091 # followed by make lint-ci; the pre-commit hook gets no -x
. scripts/lib.sh

DAY=${TILES_DATE:-$(date -u +%Y%m%d)}
NEW=$DAY # the first free name of DAY, chosen in the preflight
GEOFABRIK=https://download.geofabrik.de
SPEEDS_URL=https://raw.githubusercontent.com/OpenStreetMapSpeeds/schema/master/default_speeds.json
EXTRACTS=(europe/italy-latest europe/spain-latest europe/switzerland-latest europe/austria-latest europe/france/rhone-alpes-latest
  europe/france/provence-alpes-cote-d-azur-latest europe/france/languedoc-roussillon-latest europe/france/midi-pyrenees-latest)
MIN_FREE_KB=$((25 * 1024 * 1024))
REGIONS=()    # key, pbf address, poly address per region (REGIONS_FILE only)
REGION_FIELDS=()    # name, parent name, bytes per region, in the same order (the record's)
DOWNLOAD_BYTES=0  # what is downloaded: the list's bytes of the regions not kept
REUSE=${ROAD_MAP_REUSE:-} # on: a change of regions, whose kept downloads are used again (D578)
KEPT_AT=()        # per region (REGIONS_FILE only): the date of its kept download when it is used again, else empty
KEPT_DAY=()       # per region: the data day its kept record holds, empty when the record holds none (D581)
SHARED_DAY=       # the one data day every kept download used again holds; empty when they do not share one
LATEST=()         # per region of this update: its `-latest` address (the regions file's, or EXTRACTS below)
FINAL=()          # per region: the dated address its `-latest` address leads to, as the service answers
NEWEST_DAY=()     # per region: the day in that name, the newest the service has
DATED=()          # per region: the dated address of DATA_DAY the download uses (D580)
DATA_DAY=         # the one data day of this update (YYMMDD, as the service names its files)
DATA_AT=()        # per region: the date of its map data
REUSED_BYTES=0    # the list's bytes of the regions kept
MEASURED_FROM=100000000 # a download this big or bigger says how fast the line is (D579)
NEED_GB=25
MERGE_MIN_KB=$((7 * 1024 * 1024))
MODIFIED=
OLD_MODIFIED=
# on from the start of the download until the switch has passed: any exit in between starts valhalla on the old tileset
# again (the engine may be stopped) and puts the pointers back when they were backed up.
GUARD=off
POINTERS_BACKED_UP=no
PROMOTING=no # the promote began: a failure from here deletes tilesets/.NEW.partial
FAIL_WHY="refresh failed (interrupted)"
FAIL_CODE=    # the code progress reports for the failure; empty at exit with the guard on: interrupted
FAIL_FACTS=()
FAILED_LOGGED=no
STOP_POLL=${ROAD_MAP_STOP_POLL:-5}
SAMPLE_EVERY=${ROAD_MAP_SAMPLE_EVERY:-15}
WATCHING=    # a file that exists while a watcher runs beside the fetch or the build
WATCHER=     # its pid

record() {
  append_tiles_log refresh "$NEW" "$MODIFIED" "$1" "${2:-}"
  if [ "$1" = failed ]; then FAILED_LOGGED=yes; fi
}

# refuse WHY CODE [k=v...]: a preflight refusal, nothing was changed; the code and its numbers go to progress.
refuse() {
  say "tiles-refresh: $1"
  record failed "$1"
  progress failed "$2" "${@:3}"
  exit 1
}

# fail_stage STAGE WHY [CODE [k=v...]]: the old tileset keeps (or gets back) the serving; the exit trap starts it, logs
# the line and reports the code (STAGE unless CODE says otherwise).
fail_stage() {
  say "tiles-refresh: $2; starting valhalla on the old tileset again"
  FAIL_WHY="refresh failed ($1)"
  FAIL_CODE=${3:-$1}
  FAIL_FACTS=("${@:4}")
  exit 1
}

# undo_switch WHY: pointers back as they were, valhalla on the old tileset, the new directory stays for inspection.
undo_switch() {
  say "tiles-refresh: $1; restoring routing.env, tilesets/$NEW is kept for inspection"
  FAIL_WHY="refresh failed (switch)"
  FAIL_CODE=switch
  exit 1
}

on_exit() {
  local status=$?
  trap - EXIT HUP INT TERM
  end_watch
  if [ "$GUARD" = on ]; then
    GUARD=off
    if [ "$FAIL_CODE" = cancelled ]; then
      # shellcheck disable=SC2016 # the script is expanded by the container's sh
      volume_sh rw 'rm -rf /vol/build "/vol/tilesets/.$1.partial"' drop-partial "$NEW" >&2 ||
        say "tiles-refresh: the partial build could not be deleted (the next refresh deletes it)"
    elif [ "$PROMOTING" = yes ]; then
      # a promote cut off half way: nothing else ever deletes tilesets/.NEW.partial (the build stays for inspection)
      # shellcheck disable=SC2016 # the script is expanded by the container's sh
      volume_sh rw 'rm -rf "/vol/tilesets/.$1.partial"' drop-promote "$NEW" >&2 ||
        say "tiles-refresh: tilesets/.$NEW.partial could not be deleted"
    fi
    if [ -n "${REGIONS_FILE:-}" ]; then
      # the new downloads were never kept: the kept ones stay as they were, for the next try (D578)
      volume_sh rw 'rm -rf /vol/extracts/.new' drop-new >&2 ||
        say "tiles-refresh: extracts/.new could not be deleted (the next refresh deletes it)"
    fi
    if [ "$POINTERS_BACKED_UP" = yes ]; then
      restore_routing || say "tiles-refresh: routing.env could not be restored; check routing.env and routing.env.prev"
    fi
    planner_compose up -d valhalla >&2 || say "tiles-refresh: the old valhalla did not start either"
    if [ "$FAILED_LOGGED" = no ]; then record failed "$FAIL_WHY"; fi
    progress failed "${FAIL_CODE:-interrupted}" ${FAIL_FACTS[@]+"${FAIL_FACTS[@]}"}
    [ "$status" -ne 0 ] || status=1
  fi
  exit "$status"
}
trap on_exit EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

# stop_asked: the planner's stop.txt in the changes folder names the request this refresh runs (requested_at= equal to
# ROAD_MAP_REQUESTED_AT; under the helper only). A stop naming another request, or a check that fails, is no stop.
stop_asked() {
  [ "${ROAD_MAP_PROGRESS:-}" = on ] || return 1
  case ${ROAD_MAP_REQUESTED_AT:-} in '' | *[!0-9]*) return 1 ;; esac
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  changes_run '[ -f /vol/stop.txt ] && [ ! -L /vol/stop.txt ] && [ "$(head -c 64 /vol/stop.txt)" = "requested_at=$1" ]' \
    stop-check "$ROAD_MAP_REQUESTED_AT" >/dev/null 2>&1
}

# cancel_if_asked: before each step: the owner's stop leaves through the exit path with code cancelled.
cancel_if_asked() {
  stop_asked || return 0
  if [ "$GUARD" = on ]; then fail_stage cancelled "the owner asked to stop the rebuild" cancelled; fi
  refuse "the owner asked to stop the rebuild; nothing was changed" cancelled
}

# arrived_bytes: what has arrived in build/src, read-only (the download itself is never touched); the kept downloads
# linked there (kept-<n>.osm.pbf) did not arrive.
arrived_bytes() {
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  volume_sh ro 'find /vol/build/src -type f ! -name "kept-*" -exec ls -ln {} + 2>/dev/null | awk "{ s += \$5 } END { printf \"%.0f\n\", s }"' \
    arrived 2>/dev/null
}

# watch SERVICE SECONDS [TOTAL]: beside the fetch or the build, while $WATCHING exists: every SECONDS the owner's stop is
# looked for (seen: the SERVICE containers of the project are stopped, then their compose client, and the watch ends);
# with a TOTAL above 0 what has arrived is noted against it.
watch() {
  trap - EXIT HUP INT TERM
  local ids
  while sleep "$2" && [ -e "$WATCHING" ]; do
    if stop_asked; then
      say "tiles-refresh: the owner asked to stop the rebuild; stopping $1"
      ids=$(limited 30 docker ps -q --filter "label=com.docker.compose.project=$COMPOSE_PROJECT" \
        --filter "label=com.docker.compose.service=$1")
      # shellcheck disable=SC2086 # one container id per word
      [ -z "$ids" ] || limited 60 docker stop $ids >&2 || say "tiles-refresh: the $1 container did not stop"
      pkill -TERM -P "$$" -f "compose .*run .*$1" 2>/dev/null
      return 0
    fi
    [ "${3:-0}" -eq 0 ] || progress download "$(arrived_bytes)" "$3"
  done
}

# watch_beside SERVICE SECONDS [TOTAL] | end_watch: start the watcher (under the helper only) and end it with the step.
watch_beside() {
  [ "${ROAD_MAP_PROGRESS:-}" = on ] || return 0
  WATCHING=$(mktemp) || return 0
  watch "$@" &
  WATCHER=$!
}

end_watch() {
  [ -n "$WATCHER" ] || return 0
  rm -f "$WATCHING"
  pkill -P "$WATCHER" -x sleep 2>/dev/null
  wait "$WATCHER" 2>/dev/null
  WATCHER=
}

mem_available_kb() { awk '$1 == "MemAvailable:" { print $2 }' "${MEMINFO:-/proc/meminfo}" 2>/dev/null; }

# build_cap_kb: the valhalla-build memory cap (VALHALLA_BUILD_MEM like compose reads it, default 9g) in KiB.
build_cap_kb() {
  local cap n=
  cap=${VALHALLA_BUILD_MEM:-$(env_value .env VALHALLA_BUILD_MEM)}
  cap=${cap:-9g}
  case $cap in
    *[gG]) n=${cap%?} && echo $((n * 1024 * 1024)) ;;
    *[mM]) n=${cap%?} && echo $((n * 1024)) ;;
  esac
  case $n in '' | *[!0-9]*) return 1 ;; esac
}

# usable_address ADDRESS: https and only the characters of a plain address (it travels as an argument, never evaluated).
usable_address() {
  case $1 in
    https://?*) ;;
    *) return 1 ;;
  esac
  case $1 in *[!A-Za-z0-9._/:-]*) return 1 ;; esac
}

# read_regions: REGIONS_FILE line by line (never sourced or evaluated) into REGIONS and DOWNLOAD_BYTES.
read_regions() {
  local line key pbf poly bytes name parent
  [ -f "$REGIONS_FILE" ] || refuse "REGIONS_FILE $REGIONS_FILE is not a file" download
  while IFS= read -r line || [ -n "$line" ]; do
    [ -n "$line" ] || continue
    key=$(printf '%s' "$line" | cut -f1)
    pbf=$(printf '%s' "$line" | cut -f4)
    poly=$(printf '%s' "$line" | cut -f5)
    bytes=$(printf '%s' "$line" | cut -f6)
    name=$(printf '%s' "$line" | cut -f2)
    parent=$(printf '%s' "$line" | cut -f3)
    case $key in '' | *[!a-z0-9/-]* | /* | */ | *..*) refuse "the regions file names a region key '$key' that is not a key" download ;; esac
    usable_address "$pbf" || refuse "region $key: the .osm.pbf address is not usable" download
    usable_address "$poly" || refuse "region $key: the .poly address is not usable" download
    case $bytes in '' | *[!0-9]*) refuse "region $key: the download size is not a number of bytes" download ;; esac
    REGIONS+=("$key" "$pbf" "$poly")
    REGION_FIELDS+=("$name" "$parent" "$bytes")
    KEPT_AT+=("")
    KEPT_DAY+=("")
    LATEST+=("$pbf")
    FINAL+=("")
    NEWEST_DAY+=("")
    DATED+=("")
    DOWNLOAD_BYTES=$((DOWNLOAD_BYTES + bytes))
  done <"$REGIONS_FILE"
  [ "${#REGIONS[@]}" -gt 0 ] || refuse "the regions file lists no region" download
}

# The kept downloads that can be used again: per FILE ADDRESS pair, "FILE DATE" when extracts/FILE.osm.pbf and its
# record are plain files, its border is not empty, and the record names that address and the extract's size.
# shellcheck disable=SC2016 # the script is expanded by the container's sh
KEPT_SH='d=/vol/extracts
while [ $# -ge 2 ]; do
  name=$1 address=$2
  shift 2
  f="$d/$name.osm.pbf" record="$d/$name.txt"
  [ -f "$f" ] && [ ! -L "$f" ] && [ -f "$record" ] && [ ! -L "$record" ] && [ -s "$d/$name.poly" ] || continue
  size=$(ls -ln "$f" | awk "{ print \$5 }")
  grep -qxF "address=$address" "$record" && grep -qxF "bytes=$size" "$record" || continue
  date=$(sed -n "s/^date=\([0-9]\{1,12\}\)\$/\1/p" "$record" | head -n 1)
  day=$(sed -n "s/^day=\([0-9]\{6\}\)\$/\1/p" "$record" | head -n 1)
  [ -z "$date" ] || echo "$name $date $day"
done'

# file_of KEY: the file name of a region in the volume (us/utah -> us-utah), as its border.
file_of() { printf '%s' "${1//\//-}"; }

# find_kept: a change of regions uses again each kept download that can be: its date goes to KEPT_AT, its data day to
# KEPT_DAY and its bytes from DOWNLOAD_BYTES to REUSED_BYTES. A check that fails keeps that region's download, which
# is downloaded again. Then (D581) the kept ones must all hold the same data day, or none of them is used again.
find_kept() {
  local args=() found name date day i
  for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do args+=("$(file_of "${REGIONS[i]}")" "${REGIONS[i + 1]}"); done
  found=$(volume_sh ro "$KEPT_SH" kept-check "${args[@]}" 2>/dev/null) || found=
  while read -r name date day; do
    case $date in '' | *[!0-9]*) continue ;; esac
    for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do
      [ "$(file_of "${REGIONS[i]}")" = "$name" ] && [ -z "${KEPT_AT[i / 3]}" ] || continue
      KEPT_AT[i / 3]=$date
      KEPT_DAY[i / 3]=$day
      DOWNLOAD_BYTES=$((DOWNLOAD_BYTES - REGION_FIELDS[i + 2]))
      REUSED_BYTES=$((REUSED_BYTES + REGION_FIELDS[i + 2]))
    done
  done <<<"$found"
  one_kept_day
}

# one_kept_day: SHARED_DAY, the data day every kept download to be used again holds (D581). Kept downloads of two days,
# or one whose record holds no day at all (written before this rule), are not used again: every region is downloaded.
one_kept_day() {
  local n
  SHARED_DAY=
  for ((n = 0; n < ${#KEPT_AT[@]}; n++)); do
    [ -n "${KEPT_AT[n]}" ] || continue
    [ -n "$SHARED_DAY" ] || SHARED_DAY=${KEPT_DAY[n]}
    if [ -z "${KEPT_DAY[n]}" ] || [ "${KEPT_DAY[n]}" != "$SHARED_DAY" ]; then
      say "tiles-refresh: the kept downloads are not all of one data day; every region is downloaded again"
      SHARED_DAY=
      break
    fi
  done
  [ -n "$SHARED_DAY" ] || forget_kept
}

# forget_kept: no kept download is used again; the figures count every region (D584).
forget_kept() {
  local n
  for ((n = 0; n < ${#KEPT_AT[@]}; n++)); do
    [ -n "${KEPT_AT[n]}" ] || continue
    KEPT_AT[n]=
    KEPT_DAY[n]=
    DOWNLOAD_BYTES=$((DOWNLOAD_BYTES + REGION_FIELDS[n * 3 + 2]))
    REUSED_BYTES=$((REUSED_BYTES - REGION_FIELDS[n * 3 + 2]))
  done
  SHARED_DAY=
}

# ---- one data day for every region of the update (D580, D581) --------------------------------------------------
# service_asks LABEL ADDRESS...: valhalla-fetch, the only service with egress (D239), asks the service about each
# address in turn, one request at a time and with HEAD alone (nothing is downloaded), and prints one "ADDRESS ANSWER"
# line per address. The label is the question: `data-day` asks where a `-latest` address leads (redirects followed,
# the final name), `day-files` asks for the status of a dated file. A service that does not answer fails the run.
service_asks() {
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  planner_compose --profile valhalla-build run --rm -T valhalla-fetch sh -c 'set -e
    apt-get update -qq >&2 && apt-get install -y -qq --no-install-recommends curl ca-certificates >&2
    for address in "$@"; do
      if [ "$0" = data-day ]; then
        answer=$(curl -sS -I -L --retry 3 -o /dev/null -w "%{url_effective}" "$address") || exit 22
      else
        answer=$(curl -sS -I -L --retry 3 -o /dev/null -w "%{http_code}" "$address") || exit 22
      fi
      printf "%s %s\n" "$address" "$answer"
    done' "$@"
}

# mount_points: valhalla-fetch mounts build/ and road-map-meta/ of the volume, which must be there before it runs; the
# download step empties them again, so nothing of an earlier run reaches the new map.
mount_points() {
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  volume_sh rw 'mkdir -p /vol/build /vol/road-map-meta' make-mounts >&2 ||
    refuse "cannot prepare the volume $VALHALLA_VOLUME (docker did not answer); nothing was changed" routing_status
}

# where_they_lead INDEX...: the service says where the `-latest` address of each of those regions leads (D580); the
# dated name it answers goes to FINAL and its day to NEWEST_DAY. An answer that is not a dated extract of the region's
# own host is no day at all: the update stops before it downloads anything.
where_they_lead() {
  local answers address final day n asked=()
  for n in "$@"; do asked+=("${LATEST[n]}"); done
  answers=$(service_asks data-day "${asked[@]}") ||
    refuse "the map-data service did not answer where the regions lead; nothing was changed" download
  while read -r address final; do
    [ -n "$final" ] || continue
    for ((n = 0; n < ${#LATEST[@]}; n++)); do
      [ "${LATEST[n]}" = "$address" ] || continue
      if ! usable_address "$final" || ! same_origin "$address" "$final"; then
        refuse "the service leads $address outside its own host; nothing was changed" mixed_days
      fi
      day=$(extract_day "$final") ||
        refuse "the service leads $address to '$final', which names no data day; nothing was changed" mixed_days
      FINAL[n]=$final
      NEWEST_DAY[n]=$day
    done
  done <<<"$answers"
  for n in "$@"; do
    [ -n "${NEWEST_DAY[n]}" ] ||
      refuse "the service did not say which day ${LATEST[n]} leads to; nothing was changed" mixed_days
  done
}

# oldest_day INDEX...: the oldest of the days the service leads those regions to: the day of the update (D580).
oldest_day() {
  local n oldest=
  for n in "$@"; do
    if [ -z "$oldest" ] || [[ ${NEWEST_DAY[n]} < $oldest ]]; then oldest=${NEWEST_DAY[n]}; fi
  done
  printf '%s' "$oldest"
}

# dated_files_there DAY INDEX...: whether the service has the file of DAY of every one of those regions (HEAD answers
# 200); their dated addresses go to DATED. 1: one of them is not there. 2: the service did not answer at all.
dated_files_there() {
  local day=$1 answers address n asked=()
  shift
  for n in "$@"; do
    DATED[n]=$(dated_extract "${FINAL[n]}" "$day")
    asked+=("${DATED[n]}")
  done
  answers=$(service_asks day-files "${asked[@]}") || return 2
  for address in "${asked[@]}"; do
    printf '%s\n' "$answers" | grep -qxF "$address 200" || return 1
  done
  return 0
}

# choose_data_day: the one data day of this update, found before anything is downloaded (D580). A change whose kept
# downloads all hold one day keeps them when the service still has that day for every region to download (D581);
# otherwise every region is downloaded, of the oldest day the regions lead to. Nothing to download (a change that only
# removes regions): no request to the service at all.
choose_data_day() {
  local n status to_fetch=() again=()
  for ((n = 0; n < ${#LATEST[@]}; n++)); do
    [ -n "${KEPT_AT[n]:-}" ] || to_fetch+=("$n")
  done
  if [ "${#to_fetch[@]}" -eq 0 ]; then
    DATA_DAY=$SHARED_DAY # nothing to download (a change that only removes regions): the day of the kept downloads
    return 0
  fi
  mount_points
  where_they_lead "${to_fetch[@]}"
  if [ -n "$SHARED_DAY" ]; then
    dated_files_there "$SHARED_DAY" "${to_fetch[@]}"
    status=$?
    [ "$status" -ne 2 ] ||
      refuse "the map-data service did not answer about the files of $SHARED_DAY; nothing was changed" download
    if [ "$status" -eq 0 ]; then
      DATA_DAY=$SHARED_DAY
      return 0
    fi
    say "tiles-refresh: the service no longer has every region of $SHARED_DAY; every region is downloaded again"
    forget_kept
    to_fetch=()
    for ((n = 0; n < ${#LATEST[@]}; n++)); do
      to_fetch+=("$n")
      [ -n "${NEWEST_DAY[n]}" ] || again+=("$n")
    done
    [ "${#again[@]}" -eq 0 ] || where_they_lead "${again[@]}"
  fi
  DATA_DAY=$(oldest_day "${to_fetch[@]}")
  dated_files_there "$DATA_DAY" "${to_fetch[@]}"
  status=$?
  [ "$status" -ne 2 ] ||
    refuse "the map-data service did not answer about the files of $DATA_DAY; nothing was changed" download
  [ "$status" -eq 0 ] ||
    refuse "the regions cannot all be had of one data day ($DATA_DAY); nothing was changed" mixed_days
}

# data_dates: DATA_AT, the date of each region's map data: a kept one's from its record, a fresh one's Last-Modified (its
# file's date, curl -R), or when the download began if that cannot be read.
data_dates() {
  local numbers=() found n date i
  for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do
    DATA_AT[i / 3]=${KEPT_AT[i / 3]:-$fetch_began}
    [ -n "${KEPT_AT[i / 3]}" ] || numbers+=("$((i / 3 + 1))")
  done
  [ "${#numbers[@]}" -gt 0 ] || return 0
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  found=$(volume_sh ro 'for n in "$@"; do printf "%s %s\n" "$n" "$(stat -c %Y "/vol/build/src/$n.osm.pbf")"; done' \
    data-dates "${numbers[@]}" 2>/dev/null) || return 0
  while read -r n date; do
    case $n in '' | *[!0-9]*) continue ;; esac
    case $date in '' | *[!0-9]*) continue ;; esac
    DATA_AT[n - 1]=$date
  done <<<"$found"
}

# oldest_data: the date of the oldest region data of the new map (what the planner shows as its date).
oldest_data() {
  local date oldest=
  for date in "${DATA_AT[@]}"; do
    if [ -z "$oldest" ] || [ "$date" -lt "$oldest" ]; then oldest=$date; fi
  done
  printf '%s' "$oldest"
}

# region_record: the record of the map's regions (schema 1, what the planner reads), one region per REGIONS_FILE line.
region_record() {
  local i key parent sep=
  printf '{"schema":1,"regions":['
  for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do
    key=${REGIONS[i]}
    # per region REGION_FIELDS holds the name, the parent name (empty: none) and the bytes
    parent=null
    [ -z "${REGION_FIELDS[i + 1]}" ] || parent="\"$(json_text "${REGION_FIELDS[i + 1]}")\""
    printf '%s{"key":"%s","name":"%s","parent_name":%s,"pbf_url":"%s","outline":"%s.poly","bytes":%s}' "$sep" \
      "$(json_text "$key")" "$(json_text "${REGION_FIELDS[i]}")" "$parent" "$(json_text "${REGIONS[i + 1]}")" \
      "$(json_text "${key//\//-}")" "${REGION_FIELDS[i + 2]}"
    sep=,
  done
  printf ']}'
}

# The new map serves: each new download (extracts/.new) replaces the region's kept one, with its record (key, address,
# bytes, date, and the data day of the update it came from, D581); the files of a region that left the map go; the keys
# kept are printed. Arguments: FILE KEY ADDRESS DATE DAY per region of the map.
# shellcheck disable=SC2016 # the script is expanded by the container's sh
KEEP_SH='d=/vol/extracts
mkdir -p "$d"
names=" "
while [ $# -ge 5 ]; do
  name=$1 key=$2 address=$3 date=$4 day=$5
  shift 5
  names="$names$name "
  [ -f "$d/.new/$name.osm.pbf" ] || continue
  mv "$d/.new/$name.osm.pbf" "$d/$name.osm.pbf" && mv "$d/.new/$name.poly" "$d/$name.poly" || continue
  size=$(ls -ln "$d/$name.osm.pbf" | awk "{ print \$5 }")
  printf "key=%s\naddress=%s\nbytes=%s\ndate=%s\nday=%s\n" "$key" "$address" "$size" "$date" "$day" >"$d/.$name.txt" &&
    mv "$d/.$name.txt" "$d/$name.txt"
done
for f in "$d"/*; do
  [ -f "$f" ] || continue
  name=${f##*/}
  name=${name%.txt}
  name=${name%.poly}
  name=${name%.osm.pbf}
  case $names in *" $name "*) ;; *) rm -f "$f" ;; esac
done
rm -rf "$d/.new"
for f in "$d"/*.txt; do [ -f "$f" ] && sed -n "s/^key=//p" "$f" | head -n 1; done
true'

# keep_downloads: after the switch, the downloads of the new map are kept (D578) and the planner is told which regions
# are; a failure is one warning (the new map serves all the same; the next change downloads what is not kept).
keep_downloads() {
  local args=() kept i
  for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do
    args+=("$(file_of "${REGIONS[i]}")" "${REGIONS[i]}" "${REGIONS[i + 1]}" "${DATA_AT[i / 3]:-0}" "$DATA_DAY")
  done
  if ! kept=$(volume_sh rw "$KEEP_SH" keep-downloads "${args[@]}"); then
    say "tiles-refresh: the downloads could not all be kept (the next change downloads them again)"
  fi
  # shellcheck disable=SC2086 # one region key per word
  note_downloads kept "$DATA_DAY" $kept
}

# 1. Preflight.
exec 9>>.deploy.lock
if ! flock -n 9; then
  say "tiles-refresh: a deploy, rollback or tiles run is already running; nothing was done"
  exit 75
fi
cancel_if_asked
current=$(env_value routing.env VALHALLA_TILESET)
previous=$(env_value routing.env.prev VALHALLA_TILESET)
# shellcheck disable=SC2034 # read by progress of lib.sh: followed by make lint-ci; the pre-commit hook gets no -x
PROGRESS_SERVING=$current PROGRESS_NEW=$NEW
progress checking
if [ -n "${REGIONS_FILE:-}" ]; then
  read_regions
  [ "$REUSE" != on ] || find_kept
fi
[ -n "$current" ] || refuse "no routing.env: nothing is served yet, run make tiles-seed first" routing_status
case $DAY in
  [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]) ;;
  *) refuse "the new tileset name must be 8 digits (YYYYMMDD), got '$DAY'" date ;;
esac
# A served, rollback or present tileset is never overwritten: a second refresh the same UTC day takes DAY-2, -3 ...
taken=2
while [ "$NEW" = "$current" ] || [ "$NEW" = "$previous" ] || {
  present=0
  volume_has_dir "tilesets/$NEW" || present=$?
  case $present in
    0) true ;;
    1) false ;;
    *) refuse "cannot inspect the volume $VALHALLA_VOLUME (docker did not answer); nothing was changed" routing_status ;;
  esac
}; do
  [ "$taken" -le 99 ] || refuse "tilesets $DAY to $DAY-99 are all taken; nothing was changed" date
  NEW=$DAY-$taken
  taken=$((taken + 1))
done
# shellcheck disable=SC2034 # read by progress of lib.sh: followed by make lint-ci; the pre-commit hook gets no -x
PROGRESS_NEW=$NEW
root=${DOCKER_ROOT:-/var/lib/docker}
[ -d "$root" ] || root=$HOME
# enough_disk: the free disk of the docker root against MIN_FREE_KB, else a refusal naming both figures in GB. Asked
# twice: with the 25 GB floor before the service is asked anything, and with the need of this update once it is known.
enough_disk() {
  local free_kb
  free_kb=$(df -Pk "$root" 2>/dev/null | awk 'NR == 2 { print $4 }')
  if [ "${free_kb:-0}" -lt "$MIN_FREE_KB" ]; then
    refuse "disk: only $((${free_kb:-0} / 1024 / 1024)) GB free (need $NEED_GB GB)" disk \
      "free_gb=$((${free_kb:-0} / 1024 / 1024))" "need_gb=$NEED_GB"
  fi
}
enough_disk
cap_kb=$(build_cap_kb) || refuse "VALHALLA_BUILD_MEM is not a size like 9g" memory
need_kb=$((cap_kb + 1024 * 1024))
available_kb=$(mem_available_kb)
if [ "${available_kb:-0}" -lt "$need_kb" ]; then
  refuse "MemAvailable: $((${available_kb:-0} / 1024 / 1024)) GB, need $((need_kb / 1024 / 1024)) GB (build cap + 1 GiB)" memory \
    "have_gb=$((${available_kb:-0} / 1024 / 1024))" "need_gb=$((need_kb / 1024 / 1024))"
fi
# The one data day of this update, before anything is downloaded (D580, D581), and after the checks that need nothing
# from outside: a Pi without disk or memory asks the service nothing. The need of this update follows from the day
# (D584), so it is checked once that day is known. Without a regions file the eight default extracts are the regions.
if [ -z "${REGIONS_FILE:-}" ]; then
  for extract in "${EXTRACTS[@]}"; do
    LATEST+=("$GEOFABRIK/$extract.osm.pbf")
    FINAL+=("")
    NEWEST_DAY+=("")
    DATED+=("")
  done
fi
choose_data_day
if [ -n "${REGIONS_FILE:-}" ]; then
  # 3.9 x what is downloaded and 2.9 x what is kept (it is on the disk already; its merge and tiles are not), in decimal
  # GB as the list counts them, never below 25 GB
  need_bytes=$((DOWNLOAD_BYTES * 39 / 10 + REUSED_BYTES * 29 / 10))
  if [ "$need_bytes" -gt $((25 * 1024 * 1024 * 1024)) ]; then
    MIN_FREE_KB=$((need_bytes / 1024))
    NEED_GB=$((need_bytes / 1000000000))
    enough_disk
  fi
fi
if ! curl_planner "http://$(env_value .env PLANNER_BIND):$(planner_port)/api/diagnostics" >/dev/null 2>&1; then
  say "tiles-refresh: note: the planner's /api/diagnostics did not answer; carrying on"
fi
# The map data served now: after the switch /status must name other map data, or the new tileset is not what answers.
valhalla_status || refuse "valhalla /status did not answer (or names no tileset_last_modified); nothing was changed" routing_status
OLD_MODIFIED=$VALHALLA_MODIFIED

# 2. Download and merge while valhalla serves.
cancel_if_asked
GUARD=on
progress downloading
[ "$DOWNLOAD_BYTES" -eq 0 ] || progress download 0 "$DOWNLOAD_BYTES"
say "tiles-refresh: tileset $NEW; downloading and merging while the old tileset serves"
# road-map-meta/ and the downloads waiting in extracts/.new are emptied on every run: a leftover of a failed run never
# reaches the record or the kept downloads
PREPARE_SH='rm -rf /vol/build /vol/road-map-meta /vol/extracts/.new && mkdir -p /vol/build/src /vol/road-map-meta/outlines'
# shellcheck disable=SC2016 # the script is expanded by the container's sh
volume_sh rw "$PREPARE_SH" prepare-build >&2 ||
  fail_stage download "cannot prepare build/ in the volume"
# The build has no network (D239) and valhalla_build_timezones downloads: the serving tileset's db is reused.
# shellcheck disable=SC2016 # the script is expanded by the container's sh
volume_sh rw 'test -s "/vol/tilesets/$1/timezones.sqlite" && cp "/vol/tilesets/$1/timezones.sqlite" /vol/build/timezones.sqlite' \
  carry-timezones "$current" >&2 ||
  fail_stage download "tilesets/$current/timezones.sqlite is missing or empty; the build has no network to download it"
# A kept download used again is hard-linked into build/src as kept-<n>.osm.pbf (the kept file is never moved: a failed run
# leaves it as it was) and its border copied beside the ones the download brings.
reused=()
for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do
  [ -z "${KEPT_AT[i / 3]}" ] || reused+=("$(file_of "${REGIONS[i]}")" "$((i / 3 + 1))")
done
if [ "${#reused[@]}" -gt 0 ]; then
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  volume_sh rw 'set -e; while [ $# -ge 2 ]; do
      ln "/vol/extracts/$1.osm.pbf" "/vol/build/src/kept-$2.osm.pbf"
      cp "/vol/extracts/$1.poly" "/vol/road-map-meta/outlines/$1.poly"
      shift 2
    done' link-kept "${reused[@]}" >&2 || fail_stage download "the kept downloads could not be used"
fi
# The download is a list of DESTINATION ADDRESS pairs: the borders first (a 404 stops the refresh before anything is
# stopped), then default_speeds.json, then the extracts, one after the other (never in parallel). A refused pair names
# its destination on stderr. -R gives each file the server's Last-Modified: the date of its map data.
pairs=()
for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do
  [ -n "${KEPT_AT[i / 3]}" ] || pairs+=("/meta/outlines/$(file_of "${REGIONS[i]}").poly" "${REGIONS[i + 2]}")
done
pairs+=(/work/default_speeds.json "$SPEEDS_URL")
# Every extract is fetched from its dated address of DATA_DAY (D580): the `-latest` address moves to the next day
# shortly after midnight, and regions of two days cannot be merged.
if [ -n "${REGIONS_FILE:-}" ]; then
  for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do
    [ -n "${KEPT_AT[i / 3]}" ] || pairs+=("/work/src/$((i / 3 + 1)).osm.pbf" "${DATED[i / 3]}")
  done
else
  for ((i = 0; i < ${#EXTRACTS[@]}; i++)); do
    pairs+=("/work/src/${EXTRACTS[i]##*/}.osm.pbf" "${DATED[i]}")
  done
fi
fetch_err=$(mktemp) || fail_stage download "cannot make a temporary file"
watch_beside valhalla-fetch "$SAMPLE_EVERY" "$DOWNLOAD_BYTES"
fetch_began=$(date +%s)
# shellcheck disable=SC2016 # the script is expanded by the container's sh
planner_compose --profile valhalla-build run --rm -T valhalla-fetch sh -c 'set -e
  apt-get update -qq && apt-get install -y -qq --no-install-recommends curl ca-certificates
  while [ $# -gt 0 ]; do
    echo "tiles-refresh: downloading $2" >&2
    curl -fL -R --retry 3 -o "$1" "$2" || { echo "tiles-refresh: not fetched: $1" >&2; exit 22; }
    shift 2
  done' download "${pairs[@]}" >&2 2>"$fetch_err"
fetch_status=$?
fetch_seconds=$(($(date +%s) - fetch_began))
end_watch
cat "$fetch_err" >&2
if [ "$fetch_status" -ne 0 ]; then
  border=$(sed -n 's|.*not fetched: /meta/outlines/\(.*\)\.poly$|\1|p' "$fetch_err" | head -n 1)
  # a dated extract the service answers 404 for went while the download ran: no one day for every region (D582).
  # Only curl's own words for the status say so; a 404 inside a byte count or a speed says nothing.
  gone=no
  if grep -q 'not fetched: /work/src/' "$fetch_err" && grep -q 'returned error: 404' "$fetch_err"; then gone=yes; fi
  # a 404 that names no file at all: the borders are fetched first, so the region of the list is named as missing
  if [ -z "$border" ] && [ "$gone" = no ] && [ -n "${REGIONS_FILE:-}" ] && grep -q 'returned error: 404' "$fetch_err"; then
    for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do border="${border:+$border, }${REGIONS[i]}"; done
    border="(one of: $border)"
  fi
  rm -f "$fetch_err"
  cancel_if_asked # the sampler stopped the download
  if [ -n "$border" ]; then fail_stage download "the border file of region $border was not found (region_missing)" region_missing; fi
  if [ "$gone" = yes ]; then
    fail_stage download "the file of day $DATA_DAY of a region is no longer there" mixed_days
  fi
  fail_stage download "the download failed"
fi
rm -f "$fetch_err"
[ "$DOWNLOAD_BYTES" -eq 0 ] || progress download "$(arrived_bytes)" "$DOWNLOAD_BYTES"
# the line's speed, from the list's bytes over the whole download (D579)
if [ "$DOWNLOAD_BYTES" -ge "$MEASURED_FROM" ] && [ "$fetch_seconds" -gt 0 ]; then
  note_downloads speed $((DOWNLOAD_BYTES / fetch_seconds))
fi
if [ -n "${REGIONS_FILE:-}" ]; then
  data_dates
  # the record of the regions: written by this refresh only, from the list, once the borders it names are there; beside
  # it the date of the map's oldest region data
  outlines=()
  for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do outlines+=("$(file_of "${REGIONS[i]}").poly"); done
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
    volume_sh rw 'set -e; record=$1; date=$2; shift 2
      for f in "$@"; do [ -s "/vol/road-map-meta/outlines/$f" ] || { echo "tiles-refresh: border not saved: $f" >&2; exit 1; }; done
      printf "%s\n" "$date" >/vol/road-map-meta/data-date.txt
      printf "%s\n" "$record" >/vol/road-map-meta/road-map.json.partial
      mv /vol/road-map-meta/road-map.json.partial /vol/road-map-meta/road-map.json' write-record "$(region_record)" \
      "$(oldest_data)" "${outlines[@]}" >&2 ||
    fail_stage download "the record of the regions could not be written (a border file is missing)"
fi
available_kb=$(mem_available_kb)
if [ "${available_kb:-0}" -lt "$MERGE_MIN_KB" ]; then
  fail_stage merge "MemAvailable $((${available_kb:-0} / 1024 / 1024)) GB, need 7 GB before the merge" memory \
    "have_gb=$((${available_kb:-0} / 1024 / 1024))" need_gb=7
fi
watch_beside valhalla-fetch "$STOP_POLL"
# shellcheck disable=SC2016 # the script is expanded by the container's sh
# The same container keeps the place nodes of the merged map as the town list of the new map (D5, D6): the tool that
# reads the map files is already installed here, the merged file is already here, and no step is added to the rebuild.
# The intermediate extract and the export's settings stay in the container (/tmp): only the merged file may be below
# /work when the build runs. Measured on the Pi (osmium-tool 1.15.0, 2026-12-23): the export takes the name and the
# kind of settlement alone, because a France line with every tag of a town is 4493 bytes and the planner refuses a line
# past 4096 (K4); with these two tags the longest line of France or Italy is 192 bytes.
merge_steps='set -e
  apt-get update -qq && apt-get install -y -qq --no-install-recommends osmium-tool
  cd /work && osmium merge src/*.osm.pbf -o alps.osm.pbf --overwrite
  if [ "$1" = towns ]; then
    printf "%s" "{\"attributes\":{},\"include_tags\":[\"name\",\"place\"]}" >/tmp/towns-export.json
    osmium tags-filter --overwrite -o /tmp/places.osm.pbf alps.osm.pbf n/place=city,town,village
    osmium export --overwrite -o towns.geojsonseq.partial -f geojsonseq -x print_record_separator=false \
      -c /tmp/towns-export.json /tmp/places.osm.pbf
    mv towns.geojsonseq.partial towns.geojsonseq
  fi'
# The ways the map leaves unread are made by the same container, from the commands of their own file, so that a test
# can run exactly those commands with a real osmium (D586).
if [ -n "${REGIONS_FILE:-}" ]; then
  merge_steps="$merge_steps
$(cat scripts/unknown-surfaces.sh)
cd /work && unknown_surfaces alps.osm.pbf unknown-surfaces.bin"
fi
planner_compose --profile valhalla-build run --rm -T valhalla-fetch sh -c "$merge_steps" merge \
  "${REGIONS_FILE:+towns}" >&2
merge_status=$?
end_watch
if [ "$merge_status" -ne 0 ]; then
  cancel_if_asked # the watcher stopped the merge
  fail_stage merge "the merge failed"
fi
# D7: a new map without its towns never serves; the merge step is where they are made, so it is where it stops.
if [ -n "${REGIONS_FILE:-}" ]; then
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  volume_sh ro '[ -s /vol/build/towns.geojsonseq ]' towns-made >&2 ||
    fail_stage merge "the towns of the new map could not be made (no town list beside the merged map)" towns
  # D586: a new map without the ways it leaves unread never serves either. The file is there or it is not: the
  # commands write it under another name and move it, and a map whose every way says its surface holds no record.
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  volume_sh ro '[ -f /vol/build/unknown-surfaces.bin ]' surfaces-made >&2 ||
    fail_stage merge "the unread surfaces of the new map could not be listed (no list beside the merged map)" surfaces
fi
# The scripted image may build from every *.pbf it finds: only the merged file stays. The new downloads wait in
# extracts/.new (with their borders) to be kept once the new map serves; the kept ones' links go.
fresh=()
for ((i = 0; i < ${#REGIONS[@]}; i += 3)); do
  [ -n "${KEPT_AT[i / 3]}" ] || fresh+=("$(file_of "${REGIONS[i]}")" "$((i / 3 + 1))")
done
# shellcheck disable=SC2016 # the script is expanded by the container's sh
volume_sh rw 'set -e
  if [ $# -gt 0 ]; then mkdir -p /vol/extracts/.new; fi
  while [ $# -ge 2 ]; do
    mv "/vol/build/src/$2.osm.pbf" "/vol/extracts/.new/$1.osm.pbf"
    cp "/vol/road-map-meta/outlines/$1.poly" "/vol/extracts/.new/$1.poly"
    shift 2
  done
  rm -rf /vol/build/src' drop-src ${fresh[@]+"${fresh[@]}"} >&2 || fail_stage merge "cannot delete the extracts"

# 3. Stop serving, build, apply the overrides.
cancel_if_asked
progress building
say "tiles-refresh: stopping the routing engine; a plan being calculated now ends with 'Routing engine unreachable - nothing was changed'"
planner_compose stop valhalla >&2 || fail_stage build "valhalla did not stop"
watch_beside valhalla-build "$STOP_POLL"
planner_compose --profile valhalla-build run --rm -T valhalla-build >&2
build_status=$?
end_watch
cancel_if_asked
if [ "$build_status" -eq 137 ]; then fail_stage build "the tile build ran out of memory" build_oom; fi
[ "$build_status" -eq 0 ] || fail_stage build "the tile build failed"
# shellcheck disable=SC2016 # the script is expanded by the container's sh
planner_compose --profile valhalla-build run --rm -T -v "$PWD/valhalla/valhalla.overrides.json:/overrides.json:ro" \
  --entrypoint sh valhalla-build -c 'set -e
  jq -s ".[0] * .[1]" /custom_files/valhalla.json /overrides.json >/custom_files/valhalla.json.new
  mv /custom_files/valhalla.json.new /custom_files/valhalla.json' overrides >&2 ||
  fail_stage overrides "applying valhalla.overrides.json failed"

# 4. Promote, switch, check (never interrupted by a stop: from here on it is too late). The note says switching first
# (from then on the planner refuses a stop as too late), then the stop is looked for a last time: a stop the planner
# accepted before that word was written is always honoured.
progress switching
cancel_if_asked
PROMOTING=yes
# the town list and the unread surfaces of the new map are two more files of the same move and of the same SHA256SUMS
# (D5, D6, D586; law L5)
town_list=()
[ -z "${REGIONS_FILE:-}" ] || town_list=(towns.geojsonseq unknown-surfaces.bin)
# shellcheck disable=SC2016 # the script is expanded by the container's sh
volume_sh rw 'set -e; name=$1; shift; part="/vol/tilesets/.$name.partial"
    [ ! -e "/vol/tilesets/$name" ] || exit 1
    rm -rf "$part"; mkdir -p "$part"
    for f in "$@"; do mv "/vol/build/$f" "$part/$f"; done
    if [ -f /vol/road-map-meta/road-map.json ]; then
      mv /vol/road-map-meta/road-map.json "$part/road-map.json"; mv /vol/road-map-meta/outlines "$part/outlines"
      set -- "$@" road-map.json
      if [ -f /vol/road-map-meta/data-date.txt ]; then
        mv /vol/road-map-meta/data-date.txt "$part/data-date.txt"; set -- "$@" data-date.txt
      fi
      for o in "$part"/outlines/*.poly; do set -- "$@" "outlines/${o##*/}"; done
    fi
    (cd "$part" && sha256sum "$@" >SHA256SUMS)
    mv "$part" "/vol/tilesets/$name"; rm -rf /vol/build' promote "$NEW" "${TILES_FILES[@]}" \
    ${town_list[@]+"${town_list[@]}"} >&2 ||
  fail_stage promote "could not move the built files to tilesets/$NEW"
backup_routing || fail_stage switch "cannot back up routing.env"
POINTERS_BACKED_UP=yes
write_routing "$NEW" || undo_switch "cannot write routing.env"
planner_compose up -d --wait --wait-timeout "$WAIT_TIMEOUT" valhalla >&2 ||
  undo_switch "valhalla did not become healthy within ${WAIT_TIMEOUT} s on tileset $NEW"
valhalla_status || undo_switch "valhalla /status did not answer"
MODIFIED=$VALHALLA_MODIFIED
if [ "$VALHALLA_VERSION" != "$VALHALLA_VERSION_WANTED" ]; then
  undo_switch "valhalla reports version '$VALHALLA_VERSION', expected $VALHALLA_VERSION_WANTED"
fi
if [ "$VALHALLA_MODIFIED" = "$OLD_MODIFIED" ]; then
  undo_switch "valhalla still serves the old map data (tileset_last_modified $OLD_MODIFIED)"
fi
discard_routing_backup
GUARD=off

# 5. The new tileset passed: only it and the previous one stay.
# shellcheck disable=SC2016 # the script is expanded by the container's sh
volume_sh rw 'for d in /vol/tilesets/*; do
    name=${d##*/}
    case $name in
      "$1" | "$2") ;;
      [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9] | [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9]*)
        echo "tiles-refresh: deleting tileset $name" >&2; rm -rf "$d" ;;
    esac
  done' prune-tilesets "$NEW" "$current" >&2 || say "tiles-refresh: old tilesets could not be deleted (nothing is lost)"
[ -z "${REGIONS_FILE:-}" ] || keep_downloads
record ok
say "tiles-refresh: ok: valhalla $VALHALLA_VERSION serves tileset $NEW (tileset_last_modified $MODIFIED; rollback tileset $current)"
say "tiles-refresh: next: make contract-live, then one make acceptance-pi (D95)"
