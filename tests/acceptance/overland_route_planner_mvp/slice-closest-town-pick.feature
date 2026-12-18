@slice-closest-town-pick
Feature: The town Marco picks ends his stint

  Marco cuts his route where he wants to sleep and the planner offers him the towns near the last stop of that
  stint. The town he picks becomes the end of that stint at once: it is the last stop of the stint in his
  itinerary, a place of his trip, a stop on his map and the last waypoint of the stint file his phone reads, each
  of them marked as added by the planner so that he can tell it from the places he entered himself. The stint
  shows what the town costs him, the first road of the next stint starts at the town, his route still reads up to
  date and History gets no new plan. When the planner cannot work the road to the town out, when somebody else
  changed the stints, or when a newer route exists, nothing at all is added. A town he no longer wants he deletes
  in his place list: it leaves that stint at once, the stint shows its km and time without it, his own places are
  untouched, his route still reads up to date and History still gets no new plan.

  Background:
    Given the route of "Alpi Occidentali giugno 2027" is planned
    And five towns lie near "Lago del Moncenisio" and the road map reaches none of two of them
    And the road map holds a 20 km road into each of those towns and a 100 km road on from it

  @driving_port
  Scenario: Marco ends his first stint in the town he picked for the night
    When Marco picks "Bardonecchia" at the cut after "Lago del Moncenisio"
    Then "Bardonecchia" is the last stop of stint 1, added by the planner
    And "Bardonecchia" is a place of his trip, added by the planner
    And every other stop and place is one Marco entered himself
    And stint 1 holds the road into "Bardonecchia"
    And the first road of stint 2 is measured from "Bardonecchia"
    And the map draws "Bardonecchia" among the stops of his route
    And the file of stint 1 ends at "Bardonecchia"
    And his route is still up to date and History shows no new plan

  @driving_port
  Scenario: Marco picks a town for his second night too
    Given Marco has picked "Bardonecchia" at the cut after "Lago del Moncenisio"
    And five towns lie near "Via del Sale" and the road map reaches all of them
    And the road map holds a 20 km road into each of those towns and a 100 km road on from it
    When Marco picks the nearest town offered at the cut after "Via del Sale"
    Then the town he picked is the last stop of stint 2, added by the planner
    And "Bardonecchia" is still the last stop of stint 1
    And his route is still up to date and History shows no new plan

  @driving_port
  Scenario: No town is added when a newer route has been planned since
    Given Marco has opened "Split into stints" on the route of "Alpi Occidentali giugno 2027"
    And the route has been planned again since
    When Marco picks "Bardonecchia" at the cut after "Lago del Moncenisio" on the route he opened
    Then he is told "A newer route exists. Stints can be changed on the latest route only." and no town is added
    And his trip is exactly as it was before he picked

  @driving_port
  Scenario: No town is added when the stints were changed elsewhere since the dialog opened
    Given Marco has opened "Split into stints" on the route of "Alpi Occidentali giugno 2027"
    And Giulia has since started a new stint at "Via del Sale" on her phone
    When Marco picks "Bardonecchia" at the cut after "Lago del Moncenisio" from the dialog he opened
    Then he is told "The stints were changed elsewhere. Open them again." and no town is added
    And his trip is exactly as it was before he picked

  @driving_port
  Scenario: No town can be picked for the stint that ends at the End Marco chose
    When Marco picks "Bardonecchia" for the stint that ends at the End
    Then Marco is turned away and no town is added
    And his trip is exactly as it was before he picked

  @driving_port
  Scenario: No town can be picked at a row Marco did not cut
    When Marco picks "Bardonecchia" at a row he did not cut
    Then Marco is turned away and no town is added
    And his trip is exactly as it was before he picked

  @driving_port
  Scenario: No town is added when the road to it cannot be worked out
    Given the road map has no road to the towns near "Lago del Moncenisio"
    When Marco picks "Bardonecchia" at the cut after "Lago del Moncenisio"
    Then he is told "The road to the town cannot be worked out now." and no town is added
    And his trip is exactly as it was before he picked

  @driving_port
  Scenario: Marco deletes the town he picked and ends his stint at his own stop again
    Given Marco has picked "Bardonecchia" at the cut after "Lago del Moncenisio"
    When Marco deletes "Bardonecchia" in his place list
    Then "Bardonecchia" is gone from his place list and stint 1 ends at "Lago del Moncenisio" again
    And his route reads exactly as it did before he picked the town
    And the file of stint 1 ends at "Lago del Moncenisio"
    And his route is still up to date and History still shows no new plan

  @driving_port
  Scenario: No town is deleted when a newer route has been planned since
    Given Marco has picked "Bardonecchia" at the cut after "Lago del Moncenisio"
    And the route has been planned again since
    When Marco deletes "Bardonecchia" on the route he picked it on
    Then he is told "A newer route exists. Stints can be changed on the latest route only." and the town stays
    And his trip is exactly as it was before he deleted

  @driving_port
  Scenario: No town is deleted when the road that takes its place cannot be worked out
    Given Marco has picked "Bardonecchia" at the cut after "Lago del Moncenisio"
    And the road map has lost the road on from "Lago del Moncenisio"
    When Marco deletes "Bardonecchia" in his place list
    Then he is told "The road to the town cannot be worked out now." and the town stays
    And his trip is exactly as it was before he deleted

  @driving_port
  Scenario: A place Marco entered himself is never deleted as a town of his route
    Given Marco has picked "Bardonecchia" at the cut after "Lago del Moncenisio"
    When Marco deletes "Lago del Moncenisio" as a town of his route
    Then the planner knows no such town of that route and nothing is deleted
    And "Bardonecchia" is still the last stop of stint 1
    And his trip is exactly as it was before he deleted
