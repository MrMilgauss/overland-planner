@most-corners
Feature: The much curvier route the extra-time limit ruled out
  Marco set a limit on the extra driving time, and the planner found a far curvier route that does not
  fit it. He cannot decide whether to allow more time unless the result tells him that the route is
  there and how much extra time it needs.

  Scenario: Marco reads what a higher limit would give him
    Given the road map draws, for every drive of Marco's trip, a fast road and much curvier ones that cost far more time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners and allows at most 10 percent more driving time
    When Marco presses Plan
    Then the result says that a much curvier route was ruled out and needs 29 percent more driving time
    And the result also says what the extra driving time he allowed bought
    And the result page shows that sentence under the figures, and nothing else

  Scenario: With no extra driving time allowed Marco still reads what a curvier route would cost
    Given the road map draws, for every drive of Marco's trip, a fast road and much curvier ones that cost far more time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners and allows no extra driving time at all
    When Marco presses Plan
    Then the plan drives the fastest roads only
    And the result says that no curvier route fits
    And the result says that a much curvier route was ruled out and needs 29 percent more driving time
    And the result page shows both sentences under the figures, the one about what fits first

  Scenario: Marco allows the extra driving time the result named and gets that route
    Given the road map draws, for every drive of Marco's trip, a fast road and much curvier ones that cost far more time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners and allows at most 29 percent more driving time
    When Marco presses Plan
    Then the much curvier route is driven, 50 corners for 28 percent more driving time
    And the result says nothing about a route that was ruled out
    And the result page shows no sentence under the figures

  Scenario: A route with only a fifth more corners is not worth telling Marco about
    Given the road map draws curvier roads that hold only a fifth more corners than the plan can drive
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners and allows at most 10 percent more driving time
    When Marco presses Plan
    Then the result says nothing about a route that was ruled out
    And the result also says what the extra driving time he allowed bought
    And the result page shows no sentence under the figures

  Scenario: With unpaved roads Avoided there is no curvier route to tell Marco about, with unpaved roads Allowed there is
    Given the road map draws, for every drive of Marco's trip, a fast road and much curvier ones that cost far more time
    And Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and Lago del Moncenisio, which only an unpaved road reaches
    And Marco has chosen Most corners with unpaved roads Avoided and allows at most 10 percent more driving time
    And Marco has pressed Plan
    When Marco allows unpaved roads and plans this trip again
    Then the Avoided plan said nothing about a much curvier route
    And the result says that a much curvier route was ruled out and needs 29 percent more driving time
    And the result page shows that sentence under the figures, and nothing else
