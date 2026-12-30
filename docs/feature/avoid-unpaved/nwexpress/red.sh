#!/usr/bin/env bash
# One JUnit report for a run that covers both stacks of this repository (card t-1302).
#
# The oracle of this delivery promises both a stored answer, proven by the Python cases, and a screen, proven by a
# web case; nwexpress reads one report, so this script runs the two commands and merges their reports into one.
# It runs in the tree it is called from, which for a RED is the pre-feature tree: a checkout of the base commit with
# the declared test files copied over it. That tree has no virtual environment and no node modules of its own, so the
# lane's own are used: the Python sources come from the tree ($PWD/src on PYTHONPATH, which is read before the
# interpreter reads its site packages), and the node modules are hard-linked into the tree, because a symlinked
# node_modules lies outside the project root and vite then resolves nothing.
#
#   red.sh REPORT [PYTEST PATH ...] [--web WEB TEST PATH ...]
#
# REPORT is where the merged report is written, relative to the tree. The exit status is 1 when either command
# failed, so a RED run reports a failure to the tool as well as in its report.
set -u

LANE=${RED_LANE:-/Users/pandino/Developer/TravellingOffroaderProblem/lanes/avoid-unpaved}
report=$1
shift

python_paths=()
web_paths=()
collecting=python
for argument in "$@"; do
  if [ "$argument" = "--web" ]; then
    collecting=web
  elif [ "$collecting" = python ]; then
    python_paths+=("$argument")
  else
    web_paths+=("$argument")
  fi
done

status=0
mkdir -p "$(dirname "$report")"
reports=()

if [ ${#python_paths[@]} -gt 0 ]; then
  PYTHONPATH="$PWD/src" "$LANE/.venv/bin/python" -m pytest -q -p no:randomly \
    --junitxml=red-python.xml "${python_paths[@]}" || status=1
  reports+=(red-python.xml)
fi

if [ ${#web_paths[@]} -gt 0 ]; then
  rsync -a --link-dest="$LANE/web/node_modules/" "$LANE/web/node_modules/" web/node_modules/ || status=1
  (cd web && npx vitest run "${web_paths[@]}" --reporter=junit --outputFile=../red-web.xml) || status=1
  reports+=(red-web.xml)
fi

{
  printf '%s\n' '<?xml version="1.0" encoding="UTF-8"?>' '<testsuites>'
  for part in ${reports[@]+"${reports[@]}"}; do
    [ -f "$part" ] || continue
    sed -e 's#<?xml[^>]*?>##g' -e 's#</*testsuites[^>]*>##g' "$part"
  done
  printf '%s\n' '</testsuites>'
} >"$report"

exit $status
