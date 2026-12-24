@most-corners
Feature: A curvier route within the extra driving time the rider allows
  Marco rides for the corners. He wants the planner to visit everything he asked for, but to reach
  it on the curviest roads it can find, as long as the whole trip does not take much longer than
  the fastest way round.

  Scenario: Marco asks for the most corners and the trip keeps his extra-time limit
    Given Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    When Marco chooses Most corners and allows at most 25 percent more driving time
    Then the trip keeps Most corners and the 25 percent, and asks him nothing about the road surface

  Scenario: The curvier plan visits everything in the fastest order and spends the extra time where it buys the most corners
    Given the road map draws, for every drive of Marco's trip, a fast road and curvier ones that cost extra time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners and allows at most 25 percent more driving time
    When Marco presses Plan
    Then the route visits home, Bardonecchia, the Assietta and Lago del Moncenisio and ends in Cuneo, in the order of the fastest way round, which is not the shortest
    And the whole trip takes longer than the fastest way round, but no more than the extra driving time he allowed
    And the curvier road is driven out of Torino and into Cuneo, while the drive into the Assietta keeps its fast road
    And the road into Lago del Moncenisio is an ordinary road with nothing to check on the ground

  Scenario: The result says what the corners cost and how many Marco drives
    Given the road map draws, for every drive of Marco's trip, a fast road and curvier ones that cost extra time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners and allows at most 25 percent more driving time
    When Marco presses Plan
    Then the result says the extra driving time as a percentage of the fastest way round
    And it says the plan drives more corners than the fastest way round

  Scenario: The map and the exported file follow the roads the plan was measured on
    Given the road map draws, for every drive of Marco's trip, a fast road and curvier ones that cost extra time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners and allows at most 25 percent more driving time
    And Marco has pressed Plan
    When Marco opens the map of the plan and exports it
    Then every drive on the map follows the road whose time the plan counted
    And the exported file holds those same roads

  Scenario: With no extra driving time allowed the plan is the fastest route and says that no curvier route fits
    Given the road map draws, for every drive of Marco's trip, a fast road and curvier ones that cost extra time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners and allows no extra driving time at all
    When Marco presses Plan
    Then the plan is the fastest way round and nothing is left to compare
    And the result says that no curvier route fits

  Scenario: A plan for Shortest time is the one Marco has always had
    Given the road map draws, for every drive of Marco's trip, a fast road and curvier ones that cost extra time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Shortest time
    When Marco presses Plan
    Then the route and its driving time are the ones Shortest time has always given
    And the result says nothing about corners
