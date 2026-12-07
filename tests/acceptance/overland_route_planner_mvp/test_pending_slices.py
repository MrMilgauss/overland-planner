"""pytest-bdd binding: scenarios of slice 11. All @pending: their step definitions and RED scaffolds are written
when DELIVER reaches each slice (user decision 2026-11-02). Collected here so the Gherkin is parsed in every run.

Slice 06b is bound in test_slice_06b.py since its DISTILL (2026-12-05, D465); the slice 09 scenario that waited for it,
"Marco reviews the route with its warnings on the map and exports it", is a browser scenario checked by
tests/e2e/compromise-legs.spec.ts and is no longer bound here (D467). Slice 10 is bound in test_slice_10.py since its
DISTILL (2026-12-07, D505); its @ui scenarios are checked by tests/e2e/plan-history.spec.ts.
"""

from pytest_bdd import scenarios

scenarios("slice-11-device-ready-gpx.feature")
