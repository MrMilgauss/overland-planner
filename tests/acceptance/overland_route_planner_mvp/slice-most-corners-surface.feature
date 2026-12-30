@most-corners
Feature: The rider decides whether unpaved roads are used
  Marco rides for the corners, but not on any surface. Before every plan he says whether unpaved roads
  are Allowed or Avoided. With them Avoided he still wants the curviest roads that fit his extra driving
  time, and he wants to be told whenever a road he is given is not paved, or could not be checked at all.

  Scenario: Marco says whether unpaved roads may be used, and the trip remembers it
    Given Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    When Marco chooses Most corners with unpaved roads Avoided and allows at most 11 percent more driving time
    Then the trip reads Allowed until he answers, and keeps Avoided afterwards

  Scenario: An answer about unpaved roads the planner cannot plan for is refused
    Given Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    When Marco's screen sends an answer about unpaved roads the planner does not know
    Then the planner refuses it and the trip keeps the answer it had

  Scenario: With unpaved roads Avoided Marco gets the curviest paved roads his extra time pays for
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with unpaved roads Avoided and allows at most 11 percent more driving time
    When Marco presses Plan
    Then the route visits the stops in the order the motorcycle roads give, not the order the 4x4 roads give
    And the paved road is driven out of Torino, although the gravel road there is faster and has more corners
    And Pragelato is reached by a paved road, although the gravel road there holds more corners
    And the plan drives the roads of Avoided within the extra time he allowed
    And each stop says what was read of the road into it
    And the result says that some roads could not be compared, and not that no curvier route fits
    And the trail is driven in full, in its own direction

  Scenario: The map and the exported file of an Avoided plan hold the roads it was measured on
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with unpaved roads Avoided and allows at most 11 percent more driving time
    And Marco has pressed Plan
    When Marco opens the map of the plan and exports it
    Then the map and the exported file follow the roads of Avoided

  Scenario: With unpaved roads Allowed Marco gets the gravel roads where they hold more corners
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with unpaved roads Allowed and allows at most 11 percent more driving time
    When Marco presses Plan
    Then the plan drives the roads of Allowed within the extra time he allowed
    And the gravel road is driven where it holds more corners
    And every stop shows the metres of the road into it and no stop carries surface words
    And the trail is driven in full, in its own direction

  Scenario: The same trip planned again with unpaved roads Avoided says the same about every road
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with unpaved roads Avoided and allows at most 11 percent more driving time
    And Marco has pressed Plan
    When Marco plans the same trip again
    Then the plan says exactly what it said the first time, stop by stop

  Scenario: After an Avoided plan, the same trip with unpaved roads Allowed is planned on them
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with unpaved roads Avoided and allows at most 11 percent more driving time
    And Marco has pressed Plan
    When Marco allows unpaved roads and plans the same trip again
    Then the plan drives the roads of Allowed within the extra time he allowed
    And every stop shows the metres of the road into it and no stop carries surface words

  Scenario: A plan for Shortest time says nothing about the road surface
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Shortest time
    When Marco presses Plan
    Then the route and its driving time are the ones the 4x4 roads give
    And every stop shows the metres of the road into it and no stop carries surface words
    And the result says nothing about corners
