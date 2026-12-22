@slice-local-towns-map-change
Feature: The towns Marco is offered follow the road map he loads

  Marco chooses which regions his planner keeps, and the towns he can be offered are the towns of those regions. When
  he adds a region, the next map update makes the towns of that region too, and they are offered from the moment the
  new map serves; when he removes one, its towns go with it. Until a map update has made the towns of his map, a cut
  tells him so, and the next update is what gives him his towns.

  Background:
    Given the route of "Alpi Occidentali giugno 2027" is planned

  @driving_port
  Scenario: The towns of the region Marco added are offered as soon as the new map serves
    Given the map he had holds "Susa" near "Lago del Moncenisio"
    And the rebuild of his change has made the new map, which holds "Modane" near that stop
    And the new map serves
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered "Modane 10 km"
    And the town of the region he removed is not offered any more
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: While the map update is still running, the map Marco has keeps answering
    Given the map he had holds "Susa" near "Lago del Moncenisio"
    And the rebuild of his change is still running, with the new map already made
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered "Susa 8 km"
    And the towns of the map still being built are not offered
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The towns of his regions arrive with the next map update
    Given his planner serves a map made before the towns came from the road map
    And that cut was answered that the town list is not ready yet
    And the rebuild of his change has made the new map, which holds "Modane" near that stop
    And the new map serves
    When Marco asks for the towns at the cut after "Lago del Moncenisio" again
    Then Marco is offered "Modane 10 km"
    And his trip is exactly as it was before he asked
