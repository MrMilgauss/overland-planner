@slice-closest-town-switch
Feature: Marco keeps the town lookup under his own hand, in the app

  The planner offers Marco a town for the night where he cut his route, and it asks the public towns service about
  the last stop of that stint to do it. Marco decides whether it may: the Road map screen, where he already keeps
  what the planner fetches from outside, carries the on and off switch of that lookup. While it is off a cut says
  nothing about towns at all, no question and no message, and nothing about his stop leaves the house. The choice is
  his and the planner keeps it: it is still as he left it after a restart, whatever the home server was installed
  with, until he switches it back on in the app himself.

  Background:
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And five towns lie near "Lago del Moncenisio" and the road map reaches all of them

  @driving_port
  Scenario: Marco switches the planner's town lookup off in the app
    When Marco switches the planner's town lookup off on the Road map screen
    Then the Road map screen shows the town lookup off
    And nothing was asked of the towns service

  @driving_port
  Scenario: A cut asks nothing about towns while the lookup is off
    Given Marco has switched the planner's town lookup off on the Road map screen
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then the planner answers that the town lookup is switched off
    And nothing was asked of the towns service
    And his trip is exactly as it was before he asked

  @driving_port
  Scenario: The lookup Marco switched off is still off after the planner restarts
    Given Marco has switched the planner's town lookup off on the Road map screen
    When the planner is restarted
    Then the Road map screen shows the town lookup off
    And nothing was asked of the towns service

  @driving_port
  Scenario: Marco switches the lookup back on and his next cut is offered towns again
    Given Marco has switched the planner's town lookup off on the Road map screen
    And the planner has been restarted
    And Marco has switched the planner's town lookup back on on the Road map screen
    When Marco asks for the towns at the cut after "Lago del Moncenisio"
    Then Marco is offered "Susa 8 km", then "Bardonecchia 12 km", then "Lanslebourg 18 km"
    And the Road map screen shows the town lookup on
