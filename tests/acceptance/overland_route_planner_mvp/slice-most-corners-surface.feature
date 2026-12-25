@most-corners
Feature: The rider decides whether unpaved roads are used
  Marco rides for the corners, but not on any surface. When he asks for the most corners he also says
  whether the planner may send him down unpaved roads. With Paved only he still wants the curviest
  roads that fit his extra driving time, and he wants to be told whenever a road he is given is not
  paved, or could not be checked at all.

  Scenario: Marco says whether unpaved roads may be used, and the trip remembers it
    Given Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    When Marco chooses Most corners with Unpaved allowed and allows at most 11 percent more driving time
    Then the trip reads Paved only until he answers, and keeps Unpaved allowed afterwards

  Scenario: A road surface the planner cannot plan for is refused
    Given Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    When Marco's screen sends a road surface the planner does not know
    Then the planner refuses it and the trip keeps the surface it had

  Scenario: With Paved only Marco gets the curviest paved roads his extra time pays for
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with Paved only and allows at most 11 percent more driving time
    When Marco presses Plan
    Then the route visits the stops in the order the motorcycle roads give, not the order the 4x4 roads give
    And the curvier paved road is driven out of Torino, although the gravel road there is faster and has more corners
    And Pragelato is reached by the curvier paved road, although it has fewer corners than the gravel road
    And the plan drives the roads of Paved only within the extra time he allowed
    And each stop says what was found about the road into it
    And the result says that some roads could not be compared, and not that no curvier route fits
    And the trail is driven in full, in its own direction

  Scenario: The map and the exported file of a Paved only plan hold the roads it was measured on
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with Paved only and allows at most 11 percent more driving time
    And Marco has pressed Plan
    When Marco opens the map of the plan and exports it
    Then the map and the exported file follow the roads of Paved only

  Scenario: With Unpaved allowed Marco gets the gravel roads where they hold more corners
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with Unpaved allowed and allows at most 11 percent more driving time
    When Marco presses Plan
    Then the plan drives the roads of Unpaved allowed within the extra time he allowed
    And the gravel road is driven where it holds more corners
    And no stop says anything about the road surface
    And the trail is driven in full, in its own direction

  Scenario: The same trip planned again for Paved only says the same about every road
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with Paved only and allows at most 11 percent more driving time
    And Marco has pressed Plan
    When Marco plans the same trip again
    Then the plan says exactly what it said the first time, stop by stop

  Scenario: After a paved-only plan, the same trip with unpaved roads allowed is planned on them
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Most corners with Paved only and allows at most 11 percent more driving time
    And Marco has pressed Plan
    When Marco allows unpaved roads and plans the same trip again
    Then the plan drives the roads of Unpaved allowed within the extra time he allowed
    And no stop says anything about the road surface

  Scenario: A plan for Shortest time says nothing about the road surface
    Given the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, Sauze d'Oulx and Lago del Moncenisio
    And Marco has chosen Shortest time
    When Marco presses Plan
    Then the route and its driving time are the ones the 4x4 roads give
    And no stop says anything about the road surface
    And the result says nothing about corners
