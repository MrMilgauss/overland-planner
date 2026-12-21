@slice-closest-town-replan
Feature: A new plan starts from the places Marco entered himself

  Marco cut his route where he wanted to sleep and the planner added the closest town to two of those cuts, so that
  he could find a hotel for each night. Those towns suited that route and that route only. When he changes his trip
  and plans it again, the planner warns him that his stints and the towns it added will be cleared, and then it plans
  his own places only: no town the planner added is a stop of the new route, none is left in his place list, and no
  route of his trip, the ones he planned earlier included, still holds one. A plan the planner refuses because his
  trip has no Start clears them just the same, so he never finds yesterday's night waiting for him. What he entered
  himself is his: a place he put at the very spot a town stands at stays in his list.

  Background:
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And five towns lie near "Lago del Moncenisio" and the road map reaches none of two of them
    And the road map holds a 20 km road into each of those towns and a 100 km road on from it
    And Marco has cut his route after "Lago del Moncenisio" and after "Via del Sale"
    And Marco has picked "Bardonecchia" for the night at the cut after "Lago del Moncenisio"
    And five towns lie near "Via del Sale" and the road map reaches all of them
    And the road map holds a 20 km road into each of those towns and a 100 km road on from it
    And Marco has picked the nearest town offered for the night at the cut after "Via del Sale"

  @driving_port
  Scenario: Planning again leaves Marco with the places he entered himself
    When Marco gives "Briancon" an hour to look around and plans his route again
    Then every stop of his new route is one he entered himself
    And his place list holds no place the planner added
    And no route of his trip holds a town the planner added

  @driving_port
  Scenario: A plan the planner refuses clears the towns it added just the same
    When Marco takes the Start off his trip and presses Plan the route
    Then he is told "Set the Start before calculating" and no new route is made
    And his place list holds no place the planner added
    And no route of his trip holds a town the planner added

  @driving_port
  Scenario: A place Marco entered himself where a town stands stays in his list
    Given Marco has entered "Rifugio di Giulia" where "Bardonecchia" stands, and left it out of this trip
    When Marco gives "Briancon" an hour to look around and plans his route again
    Then "Rifugio di Giulia" is still in his place list, where he put it
    And his place list holds no place the planner added
    And no route of his trip holds a town the planner added
