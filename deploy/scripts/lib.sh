# shellcheck shell=bash disable=SC2034 # the variables below are read by the scripts that source this file
# Shared by scripts/deploy.sh (02-05) and scripts/rollback.sh (02-06) on the Pi, sourced from the install dir
# (~/apps/overland-planner). Kept bash-3.2 compatible so the offline tests on macOS run this exact code.
#
# Scope (D99): only compose project `overland`, volume overland_planner-data, images of PLANNER_REPO and files
# under the install dir. Never prune, never touch /etc/docker/daemon.json.

PLANNER_REPO=ghcr.io/mrmilgauss/overland-planner
COMPOSE_PROJECT=overland
DATA_VOLUME=overland_planner-data
# alpine 3.22 manifest list, pinned (tar for the predeploy snapshot, D91).
SNAPSHOT_IMAGE=alpine:3.22@sha256:2e0b81d60597f449baa56dc25d355367869d2dca4cd57e866f1e2b52af3eb55f
LOOPBACK=127.0.0.1
WAIT_TIMEOUT=180
# Reason of the last failed check, for releases.log.
FAIL_REASON=

say() { printf '%s\n' "$*" >&2; }

fail() {
  FAIL_REASON=$1
  return 1
}

valid_digest() {
  local hex=${1#sha256:}
  [ "$1" = "sha256:$hex" ] && [ ${#hex} -eq 64 ] || return 1
  case $hex in *[!0-9a-f]*) return 1 ;; esac
}

# env_value FILE KEY: the last KEY=value of a dotenv file (surrounding quotes stripped); the file is never sourced.
env_value() {
  [ -f "$1" ] || return 0
  awk -v key="$2" '
    index($0, key "=") == 1 { value = substr($0, length(key) + 2) }
    END {
      sub(/\r$/, "", value)
      if (value ~ /^".*"$/ || value ~ /^\047.*\047$/) value = substr(value, 2, length(value) - 2)
      print value
    }' "$1"
}

# docker compose for this install: always `-p overland`, .env, then routing.env (06a-ops) and release.env if present.
# routing.env also turns the compose profile `routing` on (valhalla, D239); without it the call is the planner's alone.
# With COMPOSE_TIMEOUT=SECONDS in the environment of the call the compose command runs under `limited` (the road-map helper).
planner_compose() {
  local files=(--env-file .env) wrap=()
  if [ -f routing.env ]; then files+=(--env-file routing.env --profile routing); fi
  if [ -f release.env ]; then files+=(--env-file release.env); fi
  if [ -n "${COMPOSE_TIMEOUT:-}" ]; then wrap=(limited "$COMPOSE_TIMEOUT"); fi
  ${wrap[@]+"${wrap[@]}"} docker compose -p "$COMPOSE_PROJECT" "${files[@]}" "$@"
}

planner_port() {
  local port
  port=$(env_value .env PLANNER_PORT)
  printf '%s\n' "${port:-8080}"
}

# start_routing WHO: bring valhalla to its definition once the planner is published, without --wait. It never changes
# the outcome of the caller: a failure prints one line (D234).
start_routing() {
  [ -f routing.env ] || return 0
  planner_compose up -d valhalla >&2 || say "$1: valhalla did not start (the planner is not affected)"
  return 0
}

# ---- registry access (D196): per-deploy login with the Mac's gh token, nothing stored on the Pi -----------------

REGISTRY=ghcr.io
REGISTRY_USER=MrMilgauss
# Set while docker may hold a ghcr.io login of ours (from the login attempt until a successful logout).
REGISTRY_LOGGED_IN=

# registry_login TOKEN: the token reaches docker on stdin only (printf is a builtin: no argv, no ps).
registry_login() {
  REGISTRY_LOGGED_IN=yes
  printf '%s\n' "$1" | docker login "$REGISTRY" -u "$REGISTRY_USER" --password-stdin >&2
}

# registry_logout: drop docker's ghcr.io login state; a no-op when we never logged in or already logged out.
registry_logout() {
  [ -n "$REGISTRY_LOGGED_IN" ] || return 0
  if docker logout "$REGISTRY" >&2; then
    REGISTRY_LOGGED_IN=
  else
    say "deploy: docker logout $REGISTRY failed; remove the $REGISTRY entry from ~/.docker/config.json by hand"
    return 1
  fi
}

# ---- release pointers (D166, D176) ------------------------------------------------------------------------------

# release.env.prev -> release.env.prev2, release.env -> release.env.prev (whole files: every line kept).
rotate_pointers() {
  if [ -f release.env.prev ]; then cp -p release.env.prev release.env.prev2; fi
  if [ -f release.env ]; then cp -p release.env release.env.prev; fi
}

# write_release FILE IMAGE GIT_SHA COMMIT_TS ALEMBIC_HEAD: rewrite only the four PLANNER_* release keys in place,
# append the missing ones, keep every other line as it is.
write_release() {
  local file=$1 source=$1 tmp="$1.tmp.$$"
  [ -f "$source" ] || source=/dev/null
  awk -v image="$2" -v sha="$3" -v ts="$4" -v head="$5" '
    BEGIN {
      n = split("PLANNER_IMAGE PLANNER_GIT_SHA PLANNER_COMMIT_TS PLANNER_ALEMBIC_HEAD", keys, " ")
      value["PLANNER_IMAGE"] = image; value["PLANNER_GIT_SHA"] = sha
      value["PLANNER_COMMIT_TS"] = ts; value["PLANNER_ALEMBIC_HEAD"] = head
    }
    {
      key = $0; sub(/=.*/, "", key)
      if (index($0, "=") && (key in value)) {
        if (!(key in written)) { print key "=" value[key]; written[key] = 1 }
        next
      }
      print
    }
    END { for (i = 1; i <= n; i++) if (!(keys[i] in written)) print keys[i] "=" value[keys[i]] }
  ' "$source" >"$tmp" && mv "$tmp" "$file"
}

# ---- releases.log (D176: ts, action, digest, git_sha, commit_ts, alembic_head, result, reason), one JSON line ----

json_text() { printf '%s' "$1" | tr '\n\r\t' '   ' | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }

# append_release_log ACTION DIGEST GIT_SHA COMMIT_TS ALEMBIC_HEAD RESULT REASON
append_release_log() {
  printf '{"ts":"%s","action":"%s","digest":"%s","git_sha":"%s","commit_ts":"%s","alembic_head":"%s","result":"%s","reason":"%s"}\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(json_text "$1")" "$(json_text "$2")" "$(json_text "$3")" \
    "$(json_text "$4")" "$(json_text "$5")" "$(json_text "$6")" "$(json_text "$7")" >>releases.log
}

# ---- predeploy snapshot (D91, D165): planner stopped, alpine tar of the volume, current + previous kept ----------

# snapshot_volume NAME: snapshots/NAME (a .tgz of overland_planner-data).
snapshot_volume() {
  mkdir -p snapshots
  docker run --rm --network none -v "$DATA_VOLUME:/data:ro" -v "$PWD/snapshots:/backup" "$SNAPSHOT_IMAGE" \
    tar czf "/backup/$1" -C /data .
}

# restore_snapshot NAME: replace the volume content with snapshots/NAME (lossless only before the LAN publish).
restore_snapshot() {
  # shellcheck disable=SC2016 # $1 is expanded by the container's sh
  docker run --rm --network none -v "$DATA_VOLUME:/data" -v "$PWD/snapshots:/backup:ro" "$SNAPSHOT_IMAGE" \
    sh -c 'find /data -mindepth 1 -delete && tar xzf "/backup/$1" -C /data' sh "$1"
}

# Keep the two newest predeploy and the two newest prerollback snapshots (names sort by their UTC timestamp); any
# other file under snapshots/ is never touched.
prune_snapshots() {
  local kind all i
  for kind in predeploy prerollback; do
    all=()
    for i in snapshots/"$kind"-*.tgz; do
      if [ -f "$i" ]; then all+=("$i"); fi
    done
    i=0
    while [ $((i + 2)) -lt ${#all[@]} ]; do
      rm -f "${all[$i]}"
      i=$((i + 1))
    done
  done
}

# ---- start, smoke, publish (D165) -------------------------------------------------------------------------------

# The planner on 127.0.0.1 only (the shell PLANNER_BIND overrides .env): nobody on the LAN can write yet.
start_loopback() {
  PLANNER_BIND=$LOOPBACK planner_compose up -d --wait --wait-timeout "$WAIT_TIMEOUT" planner ||
    fail "loopback start: planner not healthy within ${WAIT_TIMEOUT} s"
}

# curl_planner URL: GET with the household password when .env sets one. The credentials reach curl as a config on
# stdin, so they never appear on a command line (ps) or in the output.
curl_planner() {
  local user password
  user=$(env_value .env PLANNER_BASIC_AUTH_USER)
  password=$(env_value .env PLANNER_BASIC_AUTH_PASSWORD)
  if [ -n "$user" ] && [ -n "$password" ]; then
    printf 'user = "%s:%s"\n' "$(curl_config_text "$user")" "$(curl_config_text "$password")" |
      curl -fsS --max-time 10 -K - "$1"
  else
    curl -fsS --max-time 10 "$1"
  fi
}

curl_config_text() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }

# healthz_ok WHERE URL: /healthz answers {"status":"ok"} (open path, no password needed).
healthz_ok() {
  local body
  body=$(curl -fsS --max-time 10 "$2") || fail "$1: /healthz did not answer 200 at $2" || return 1
  [ "$(printf '%s' "$body" | tr -d ' \n\r')" = '{"status":"ok"}' ] || fail "$1: /healthz answered $body"
}

# The loopback smoke: /healthz ok, /api/health without a fatal component, the last app.started line of this start
# carries app_version == PLANNER_GIT_SHA of release.env.
smoke_loopback() {
  local base body version expected
  base="http://$LOOPBACK:$(planner_port)"
  healthz_ok "loopback smoke" "$base/healthz" || return 1
  body=$(curl_planner "$base/api/health") || fail "loopback smoke: /api/health did not answer 200" || return 1
  body=$(printf '%s' "$body" | tr -d ' \n\r')
  case $body in *'"components":'*) ;; *) fail "loopback smoke: /api/health has no components" || return 1 ;; esac
  case $body in *'"outcome":"fatal"'*) fail "loopback smoke: /api/health reports a fatal component" || return 1 ;; esac
  expected=$(env_value release.env PLANNER_GIT_SHA)
  version=$(planner_compose logs --no-color --no-log-prefix planner 2>/dev/null |
    grep -E '"event": *"app\.started"' | tail -n 1 | sed -nE 's/.*"app_version": *"([^"]*)".*/\1/p')
  if [ -z "$expected" ] || [ "$version" != "$expected" ]; then
    fail "loopback smoke: app.started app_version '$version', expected '$expected'"
  fi
}

# Publish (write gate): recreate with the .env PLANNER_BIND, then smoke on http://PLANNER_BIND:PLANNER_PORT (F-20).
publish() {
  local bind
  bind=$(env_value .env PLANNER_BIND)
  [ -n "$bind" ] || fail "publish: PLANNER_BIND is not set in .env" || return 1
  planner_compose up -d --wait --wait-timeout "$WAIT_TIMEOUT" planner ||
    fail "publish: planner not healthy on $bind" || return 1
  healthz_ok "publish smoke" "http://$bind:$(planner_port)/healthz"
}

# ---- the refresh's progress hook (D303, D314; ADR-013 Amendment 5) ---------------------------------------------------

CHANGES_VOLUME=overland_road-map
# Set by the script that reports: the tileset served now and the one being made.
PROGRESS_SERVING=
PROGRESS_NEW=

# limited SECONDS COMMAND...: the command under `timeout` where there is one (the Pi has it, the Mac has not).
limited() {
  if command -v timeout >/dev/null 2>&1; then timeout "$@"; else shift && "$@"; fi
}

# changes_run SCRIPT LABEL ARG...: the one wrapper that writes into the changes volume: the pinned image, no network, the
# planner's uid (10001, who owns the volume), no capabilities, a read-only root, no new privileges, pids and memory caps,
# only overland_road-map mounted, at most 60 s. Shared by the progress hook and the road-map helper.
changes_run() {
  limited 60 docker run --rm --network none --user 10001:10001 --cap-drop ALL --read-only \
    --security-opt no-new-privileges --pids-limit 32 --memory 64m -v "$CHANGES_VOLUME:/vol" "$SNAPSHOT_IMAGE" \
    sh -c "$@"
}

# progress STEP | progress download DONE TOTAL | progress failed CODE [free_gb=N] [need_gb=N] [have_gb=N]: a no-op unless
# ROAD_MAP_PROGRESS=on. A step writes progress.txt (step, step_at, serving, new for the 12c reader; <step>_at, the UTC
# epoch second it began, with the earlier steps' carried unchanged, as are build_started_at and the download figures);
# checking starts a new note. download notes download_total_bytes (the list's total) and download_done_bytes (what has
# arrived) in the note, the rest kept. A failure writes failure.txt (the code and its numbers). Codes and numbers only,
# never free text: anything else writes nothing. A write that fails is one warning: it never changes the outcome.
progress() {
  [ "${ROAD_MAP_PROGRESS:-}" = on ] || return 0
  local kind=$1 serving new fact label=progress # a step's run is labelled progress (the 12c readers count steps by it)
  local args=()
  case $kind in
    checking | downloading | building | switching)
      serving=$PROGRESS_SERVING new=$PROGRESS_NEW
      case $serving in *[!A-Za-z0-9_.-]*) serving= ;; esac
      case $new in *[!A-Za-z0-9_.-]*) new= ;; esac
      args=("$serving" "$new")
      ;;
    download)
      for fact in "${2:-}" "${3:-}"; do
        case $fact in '' | *[!0-9]*) return 0 ;; esac
      done
      args=("$2" "$3") label=download-progress
      ;;
    failed)
      case ${2:-} in '' | *[!a-z_]*) return 0 ;; esac
      for fact in "${@:3}"; do
        case $fact in free_gb=* | need_gb=* | have_gb=*) ;; *) return 0 ;; esac
        case ${fact#*=} in '' | *[!0-9]*) return 0 ;; esac
      done
      args=("${@:2}")
      ;;
    *) return 0 ;;
  esac
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  changes_run 'set -e; cd /vol; kind=$1; at=$2; shift 2
    if [ "$kind" = failed ]; then
      code=$1; shift
      { printf "code=%s\n" "$code"; for fact in "$@"; do printf "%s\n" "$fact"; done; } >.failure.tmp
      mv .failure.tmp failure.txt
      exit 0
    fi
    [ -f progress.txt ] && [ ! -L progress.txt ] && note=$(head -c 4096 progress.txt) || note=
    if [ "$kind" = download ]; then
      { printf "%s\n" "$note" | grep -v -e "^download_" -e "^\$" || true
        printf "download_total_bytes=%s\ndownload_done_bytes=%s\n" "$2" "$1"; } >.progress.tmp
      mv .progress.tmp progress.txt
      exit 0
    fi
    serving=$1; new=$2; started=; earlier=
    case $kind in
      checking) rm -f failure.txt; note= ;;
      downloading) earlier=checking ;;
      building) started=$at; earlier="checking downloading" ;;
      switching)
        started=$(printf "%s\n" "$note" | sed -n "s/^build_started_at=\([0-9]\{1,12\}\)\$/\1/p" | head -n 1)
        earlier="checking downloading building" ;;
    esac
    { printf "step=%s\nstep_at=%s\nserving=%s\nnew=%s\n" "$kind" "$at" "$serving" "$new"
      [ -z "$started" ] || printf "build_started_at=%s\n" "$started"
      for step in $earlier; do
        printf "%s\n" "$note" | grep -m 1 -E "^${step}_at=[0-9]{1,12}\$" || true
      done
      printf "%s_at=%s\n" "$kind" "$at"
      printf "%s\n" "$note" | grep -E "^download_(total|done)_bytes=[0-9]{1,15}\$" || true; } >.progress.tmp
    mv .progress.tmp progress.txt' "$label" "$kind" "$(date +%s)" "${args[@]}" >&2 ||
    say "progress could not be written for '$kind' (the refresh carries on)"
  return 0
}

# note_downloads speed BYTES_PER_SECOND | note_downloads kept DAY KEY...: the refresh's note for the planner,
# downloads.txt of the changes folder (D578, D579, D583): the measured speed of the last download
# (`speed_bytes_per_second=`, first line), the data day of the kept downloads (`kept_day=<YYMMDD>`) and the regions
# whose download is kept on the Pi (`kept=<key>`, one line each). Each call replaces its own part and carries the
# other. A no-op unless ROAD_MAP_PROGRESS=on; a number above 0, six digits of a day and region keys only, anything
# else writes nothing; a write that fails is one warning, it never changes the outcome.
note_downloads() {
  [ "${ROAD_MAP_PROGRESS:-}" = on ] || return 0
  local fact pattern='^[a-z0-9-]+(/[a-z0-9-]+)?$'
  case ${1:-} in
    speed) case ${2:-} in '' | 0 | *[!0-9]*) return 0 ;; esac ;;
    kept)
      case ${2:-} in
        [0-9][0-9][0-9][0-9][0-9][0-9]) ;;
        *)
          say "note_downloads: '${2:-}' is no data day (six digits); the planner is told nothing of the kept" \
            "downloads, so its figures count every region. The caller must pass the day of the update."
          return 0
          ;;
      esac
      for fact in "${@:3}"; do [[ $fact =~ $pattern ]] || return 0; done
      ;;
    *) return 0 ;;
  esac
  # shellcheck disable=SC2016 # the script is expanded by the container's sh
  changes_run 'set -e; cd /vol; kind=$1; shift
    [ -f downloads.txt ] && [ ! -L downloads.txt ] && note=$(head -c 4096 downloads.txt) || note=
    { if [ "$kind" = speed ]; then
        printf "speed_bytes_per_second=%s\n" "$1"
        printf "%s\n" "$note" | grep -m 1 -E "^kept_day=[0-9]{6}\$" || true
        printf "%s\n" "$note" | grep -E "^kept=[a-z0-9/-]{1,64}\$" || true
      else
        printf "%s\n" "$note" | grep -m 1 -E "^speed_bytes_per_second=[1-9][0-9]{0,11}\$" || true
        printf "kept_day=%s\n" "$1"
        shift
        for key in "$@"; do printf "kept=%s\n" "$key"; done
      fi; } >.downloads.tmp
    mv .downloads.tmp downloads.txt' downloads "$@" >&2 ||
    say "the downloads note could not be written for '$1' (the refresh carries on)"
  return 0
}

# ---- the data day of a map update (D580: Geofabrik names each extract <region>-YYMMDD.osm.pbf) ----------------------
# An address the service leads to is input from outside: these three read it by a fixed pattern alone and evaluate
# nothing. They are pure, so the same reading can be run by hand against the real service.

# extract_day ADDRESS: the six digits of the day in the name of a dated extract; nothing, and a failure, for a name
# that is not one (a `-latest` name among them).
extract_day() {
  local name=${1##*/}
  case $name in
    *-[0-9][0-9][0-9][0-9][0-9][0-9].osm.pbf) ;;
    *) return 1 ;;
  esac
  name=${name%.osm.pbf}
  printf '%s' "${name##*-}"
}

# same_origin ADDRESS FINAL: whether the address the service leads to stays on the host of the region's own address.
same_origin() {
  local origin=${1#https://}
  origin="https://${origin%%/*}/"
  case $2 in "$origin"?*) ;; *) return 1 ;; esac
}

# dated_extract ADDRESS DAY: the same extract of another day (the day in the name replaced).
dated_extract() {
  printf '%s' "${1%-*}-$2.osm.pbf"
}

# ---- tilesets (06a-ops: make tiles-seed, make spike-cleanup; D92, D166, D178, D237; ADR-013 Amendment 3) -------------

VALHALLA_VOLUME=overland_valhalla-data
VALHALLA_VERSION_WANTED=3.9.3
# default_speeds.json belongs to a tileset: the engine's start script downloads it when it is missing (and the engine has
# no network).
TILES_FILES=(valhalla_tiles.tar admins.sqlite timezones.sqlite valhalla.json default_speeds.json)
# Set by valhalla_status.
VALHALLA_VERSION=
VALHALLA_MODIFIED=

# The tileset files and the spike directory are owned by root: every read of them that needs it, every copy and every
# removal goes through a pinned helper container without network (never sudo).
# volume_sh ro|rw SCRIPT ARGS...: one short container of the pinned image, no network, the valhalla volume at /vol,
# running SCRIPT with sh -c (ARGS become $0, $1, ...).
volume_sh() {
  local suffix='' script=$2
  case $1 in
    ro) suffix=:ro ;;
    rw) ;;
    *) echo "volume_sh: the mode is ro or rw, not '$1'" >&2; return 2 ;;
  esac
  shift 2
  docker run --rm --network none -v "$VALHALLA_VOLUME:/vol$suffix" "$SNAPSHOT_IMAGE" sh -c "$script" "$@"
}

# dir_sums LABEL DIR: "<sha256>  <name>" of the five tileset files of the host directory DIR (mounted read-only).
dir_sums() {
  # shellcheck disable=SC2016 # "$@" is expanded by the container's sh
  docker run --rm --network none -v "$2:/seed:ro" "$SNAPSHOT_IMAGE" \
    sh -c 'cd /seed && sha256sum "$@"' "$1" "${TILES_FILES[@]}"
}

# volume_sums LABEL SUBDIR: the same listing for SUBDIR (e.g. tilesets/20261101) of the valhalla volume.
volume_sums() {
  # shellcheck disable=SC2016 # "$@" is expanded by the container's sh
  volume_sh ro 'cd "/vol/$1" && shift && sha256sum "$@"' "$1" "$2" "${TILES_FILES[@]}"
}

# volume_present_sums LABEL SUBDIR: the listing of the tileset files that SUBDIR holds (a missing file is left out).
volume_present_sums() {
  # shellcheck disable=SC2016 # "$@" is expanded by the container's sh
  volume_sh ro 'cd "/vol/$1" && shift && for f in "$@"; do if [ -f "$f" ]; then sha256sum "$f"; fi; done' "$1" "$2" "${TILES_FILES[@]}"
}

# volume_stored_sums SUBDIR: the lines of the five tileset files in the SHA256SUMS written at seed time (a refresh adds
# the record and the borders: the list may be longer, only the five names are compared).
volume_stored_sums() {
  # shellcheck disable=SC2016 # $1 is expanded by the container's sh
  volume_sh ro 'cd "/vol/$1" && shift && sums=$(cat SHA256SUMS) && for f in "$@"; do printf "%s\n" "$sums" | awk -v n="$f" "\$2 == n"; done' \
    stored-sums "$1" "${TILES_FILES[@]}"
}

# sums_diff A B: the file names whose "<sha256>  <name>" line is not the same in both listings.
sums_diff() {
  { printf '%s\n' "$1"; printf '%s\n' "$2"; } | sort | uniq -u | awk 'NF > 1 { print $2 }' | sort -u | tr '\n' ' '
}

# valhalla_status: /status of the engine, read from inside the compose network (nothing is published); sets
# VALHALLA_VERSION and VALHALLA_MODIFIED (tileset_last_modified). Fails when it does not answer or has no version.
valhalla_status() {
  local body
  VALHALLA_VERSION=
  VALHALLA_MODIFIED=
  body=$(planner_compose exec -T valhalla curl -fsS --max-time 10 http://127.0.0.1:8002/status) || return 1
  body=$(printf '%s' "$body" | tr -d ' \n\r')
  VALHALLA_VERSION=$(printf '%s' "$body" | sed -nE 's/.*"version":"([^"]*)".*/\1/p')
  VALHALLA_MODIFIED=$(printf '%s' "$body" | sed -nE 's/.*"tileset_last_modified":([0-9]+).*/\1/p')
  [ -n "$VALHALLA_VERSION" ] && [ -n "$VALHALLA_MODIFIED" ]
}

# volume_has_dir SUBDIR: does the valhalla volume hold SUBDIR (e.g. tilesets/20261101)? Exit 0 present, 1 absent, 2 when
# the probe itself failed (docker, the volume): that is "cannot inspect", never "absent".
volume_has_dir() {
  local status=0
  # shellcheck disable=SC2016 # $1 is expanded by the container's sh
  volume_sh ro 'test -d "/vol/$1"' tileset-exists "$1" >/dev/null 2>&1 || status=$?
  case $status in 0 | 1) return "$status" ;; *) return 2 ;; esac
}

# logged_modified TILESET: the tileset_last_modified of the last ok or unchanged seed/refresh/rollback line of
# tiles.log for TILESET (what the engine was proven to serve); empty when there is none.
logged_modified() {
  grep -F "\"tileset\":\"$1\"" tiles.log 2>/dev/null | grep -E '"action":"(seed|refresh|rollback)"' |
    grep -E '"result":"(ok|unchanged)"' | tail -n 1 | sed -nE 's/.*"tileset_last_modified":"([^"]*)".*/\1/p'
}

# routing.env (D166): exactly VALHALLA_TILESET=<name>; the previous file stays as routing.env.prev.
# backup_routing keeps both files as they are until discard_routing_backup (success) or restore_routing (failure).
# All three return non-zero when a copy or move failed; a failed backup leaves no copy behind.
backup_routing() {
  local file
  rm -f .routing.env.orig .routing.env.prev.orig
  for file in routing.env routing.env.prev; do
    if [ -f "$file" ] && ! cp -p "$file" ".$file.orig"; then
      rm -f .routing.env.orig .routing.env.prev.orig
      return 1
    fi
  done
}

write_routing() {
  if [ -f routing.env ]; then cp -p routing.env routing.env.prev || return 1; fi
  if ! { printf 'VALHALLA_TILESET=%s\n' "$1" >"routing.env.tmp.$$" && mv "routing.env.tmp.$$" routing.env; }; then
    rm -f "routing.env.tmp.$$"
    return 1
  fi
}

restore_routing() {
  local file status=0
  rm -f routing.env routing.env.prev || status=1
  for file in routing.env routing.env.prev; do
    if [ -f ".$file.orig" ]; then mv ".$file.orig" "$file" || status=1; fi
  done
  return "$status"
}

discard_routing_backup() { rm -f .routing.env.orig .routing.env.prev.orig; }

# ---- tiles.log (ts, action, tileset, tileset_last_modified, result, reason), one JSON line ----------------------

# append_tiles_log ACTION TILESET MODIFIED RESULT REASON
append_tiles_log() {
  printf '{"ts":"%s","action":"%s","tileset":"%s","tileset_last_modified":"%s","result":"%s","reason":"%s"}\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(json_text "$1")" "$(json_text "$2")" "$(json_text "$3")" \
    "$(json_text "$4")" "$(json_text "$5")" >>tiles.log
}
