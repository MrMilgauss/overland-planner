@slice-closest-town-suggest
Feature: A town for the night where Marco cut his route

  Marco enters only the places he really cares about and decides himself where a stint ends. Where he cuts, the
  planner offers him up to three real towns near the last stop of that stint, each with its name and how far it
  lies from that stop, so that he can look for a hotel there. Nothing of his trip changes while he looks: no
  place, no stop, no stint, no revision and no plan. The stint that ends at the End he chose is never asked
  about, and neither is the Start.

  Background:
    Given the route of "Alpi Occidentali giugno 2027" is planned

  @driving_port
  Scenario: Marco is offered the towns near the stop where he cut
    Given five towns lie near "Lago del Moncenisio" and the road map reaches none of two of them
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered "Bardonecchia 12 km", then "Lanslebourg 18 km", then "Chambery 26 km"
    And only the point of that stop and the radius left the house
    And the planner wrote no line holding that point
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: No town is offered when a road comes near none of the towns around the stop
    Given five towns lie near "Lago del Moncenisio" and the road map reaches none of them
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered no town at all
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: Only the three nearest towns are offered when more lie near the stop
    Given five towns lie near "Lago del Moncenisio" and the road map reaches all of them
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered "Susa 8 km", then "Bardonecchia 12 km", then "Lanslebourg 18 km"
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The towns are offered for a stint that ends on a trail
    Given five towns lie near "Via del Sale" and the road map reaches none of two of them
    When Marco asks for the towns at the cut after "Via del Sale"
    Then Marco is offered "Bardonecchia 12 km", then "Lanslebourg 18 km", then "Chambery 26 km"
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: No town is offered for the last stint, which ends at the End Marco chose
    Given five towns lie near "Lago del Moncenisio" and the road map reaches all of them
    When Marco asks for the towns of the stint that ends at the End
    Then Marco is turned away and no town is offered
    And nothing was asked of the towns service
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: No town is offered at the Start of the trip
    Given five towns lie near "Lago del Moncenisio" and the road map reaches all of them
    When Marco asks for the towns at the Start
    Then Marco is turned away and no town is offered
    And nothing was asked of the towns service
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The planner finds no town near the last stop of the stint Marco cut
    Given no town lies near "Lago del Moncenisio"
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered no town at all
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The towns lookup is switched off
    Given five towns lie near "Lago del Moncenisio" and the road map reaches all of them
    And Marco has switched the planner's town lookup off on the Road map screen
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then the planner answers that the town lookup is switched off
    And nothing was asked of the towns service
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The towns service does not answer
    Given the towns service does not answer at all
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then the planner says it cannot look towns up now
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The towns service answers something that is not towns
    Given the towns service answers something that is not towns
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then the planner says it cannot look towns up now
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: Marco asks again after the towns service turned him away as busy
    Given the towns service is busy and has already turned Marco away
    When Marco asks for the towns at the cut after "Lago del Moncenisio" again
    Then the planner says it cannot look towns up now
    And the towns service was asked only the first time
    And his trip is exactly as it was before he asked
