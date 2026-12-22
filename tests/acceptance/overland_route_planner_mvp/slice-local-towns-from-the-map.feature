@slice-local-towns-from-the-map
Feature: The towns Marco is offered come from the road map on his planner

  Marco's planner keeps the map of the regions he loaded, and those maps hold every town. Where he cuts his route,
  the towns offered to him for the night are read from the map he already has, so the offer works while the internet
  is slow or down and nothing about his trip ever leaves the house. The towns he can be offered are the towns of the
  regions he loaded, and no others: where his map holds no town near the stop, he is told so in plain words. Until a
  map update has written the towns of his map, a cut tells him the towns are not ready and what makes them.

  Background:
    Given the route of "Alpi Occidentali giugno 2027" is planned

  @driving_port
  Scenario: Marco is offered the towns his road map holds near the stop, with nothing outside the house asked
    Given his road map holds three towns near "Lago del Moncenisio", one of them farther away than 30 km
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered "Susa 8 km", then "Bardonecchia 12 km"
    And nothing at all was asked outside the house
    And the planner wrote no line holding that point
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: No town of his road map lies near the stop he cut after
    Given the only towns his road map holds lie near "Lago del Moncenisio"
    When Marco asks for the towns at the cut after "Briancon"
    Then Marco is offered no town at all
    And nothing left the house
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: His road map holds no town list yet
    Given his road map holds no town list yet
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then the planner says the town list is not ready yet
    And nothing left the house
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The town list of his road map cannot be read
    Given the town list of his road map cannot be read
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then the planner says it cannot look towns up now
    And nothing left the house
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The town list of his road map holds nothing that reads as a town
    Given the town list of his road map holds nothing that reads as a town
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then the planner says it cannot look towns up now
    And nothing left the house
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: A line of the town list that reads as no town is left out of the offer
    Given his road map holds one town near "Lago del Moncenisio" and three lines that read as no town
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered "Susa 8 km"
    And his trip is exactly as it was before he asked
