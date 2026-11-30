"""pytest-bdd binding: scenarios of slices 06b, 10 and 11. All @pending: their step definitions and RED scaffolds
are written when DELIVER reaches each slice (user decision 2026-11-02). Collected here so the Gherkin is parsed in
every run.
"""

from pytest_bdd import scenario, scenarios

for _feature in (
    "slice-06b-compromise-legs.feature",
    "slice-10-run-diff-history.feature",
    "slice-11-device-ready-gpx.feature",
):
    scenarios(_feature)


# Slice 09 is enabled in CI (step 10-06); this one waits for slice 06b and carries its own `@pending` (D256, D378).
SLICE_09 = "slice-09-directional-map.feature"


@scenario(SLICE_09, "Marco reviews the route with its warnings on the map and exports it")
def test_marco_reviews_the_route_with_its_warnings_on_the_map_and_exports_it() -> None:
    """Waits for slice 06b's Unconfirmed legs (D378)."""
