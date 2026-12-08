"""pytest-bdd binding of the slices still waiting for their DISTILL: none since the slice 11 DISTILL (2026-12-08, D545).

Every slice of the MVP feature is bound in its own module: slice 06b in test_slice_06b.py since its DISTILL (2026-12-05,
D465), the slice 09 scenario that waited for it, "Marco reviews the route with its warnings on the map and exports it",
being a browser scenario of tests/e2e/compromise-legs.spec.ts (D467); slice 10 in test_slice_10.py (D505), its @ui
scenarios in tests/e2e/plan-history.spec.ts; slice 11 in test_slice_11.py (D545), its @ui scenarios in
tests/e2e/device-gpx.spec.ts. The module stays as the place a new pending slice is parsed until its own DISTILL, and the
CI checks of tests/ci/test_ci_workflow.py read it to prove that no enabled slice is bound here.
"""
