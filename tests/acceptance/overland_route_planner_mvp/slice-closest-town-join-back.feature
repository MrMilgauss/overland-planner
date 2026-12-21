@slice-closest-town-join-back
Feature: The night goes away with the cut it was added for

  Marco cut his route where he wanted to sleep and the planner added the closest town to that stint. When he changes
  his mind and joins the two stints back together, the night goes with the cut: the town is gone from his itinerary,
  gone from the places of his trip and gone from the file his phone reads, and the joined stint ends at the last stop
  he entered himself. The cuts he keeps are still his, each with the town he picked for it. Nothing of this is a
  change he has to plan again for: his route still reads up to date and History holds no new plan. A save the planner
  refuses changes nothing at all, the night included.

  Background:
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And five towns lie near "Lago del Moncenisio" and the road map reaches none of two of them
    And the road map holds a 20 km road into each of those towns and a 100 km road on from it
    And Marco has cut his route after "Lago del Moncenisio" and after "Via del Sale"
    And Marco has picked "Bardonecchia" for the night at the cut after "Lago del Moncenisio"

  @driving_port
  Scenario: A night Marco no longer needs leaves no stop behind in his plan
    When Marco joins the stint of "Bardonecchia" back into the next one and saves
    Then "Bardonecchia" is gone from his itinerary and from his place list
    And stint 1 ends at "Via del Sale", the stop Marco entered himself
    And his route is cut after "Via del Sale"
    And the file of stint 1 ends at "Lago del Moncenisio"
    And the last thing the file of stint 1 holds is the trail "Via del Sale"
    And no file of his route holds "Bardonecchia"
    And his route still reads up to date and History holds no new plan

  @driving_port
  Scenario: The town of the cut Marco keeps stays where he picked it
    Given five towns lie near "Via del Sale" and the road map reaches all of them
    And the road map holds a 20 km road into each of those towns and a 100 km road on from it
    And Marco has picked the nearest town offered for the night at the cut after "Via del Sale"
    When Marco joins the stint of "Bardonecchia" back into the next one and saves
    Then "Bardonecchia" is gone from his itinerary and from his place list
    And "Susa" is still the last stop of stint 1
    And "Susa" is a place of his trip, added by the planner
    And his route is cut after "Susa"
    And his route still reads up to date and History holds no new plan

  @driving_port
  Scenario: A split the planner refuses takes no night away
    When stints are saved where a new stint begins right after the Start
    Then he is told "The first stint needs a stop after the Start" and the town stays
    And his trip is exactly as it was before he saved
