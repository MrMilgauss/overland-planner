# Acceptance brief: local\-towns

## Slices

### S1

##### Covers

P1

```text
Marco has planned his route and cut a stint after a stop in a region his road map holds, with nothing outside the house that answers, and asks for the towns at that cut.
```

```text
The planner offers the towns his road map holds within 30 km of that stop, the nearest first, each with its name and how far it lies from it; a town the map holds farther away than that is not offered; not one request reaches outside the house, and no line the planner writes holds the point of that stop.
```

```text
Marco reads the real towns near his stop and can look for a hotel there, with no internet at all and with nothing about his trip leaving the house.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_marco\_is\_offered\_the\_towns\_his\_road\_map\_holds

```text
the planner reads the towns of a map once and keeps answering them after another map serves, which is observed at the adapter and not at this cut
```

###### Obligations


##### Covers

P6

```text
Marco plans his route, cuts a stint and asks for the towns at that cut, while the one service outside the house records everything it is asked.
```

```text
That server was asked nothing at all, from the start of the planner to the offer Marco reads.
```

```text
Marco keeps no address for an outside town service, so a busy service can never stop the offer and no point of his trip can leave the house.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_marco\_is\_offered\_the\_towns\_his\_road\_map\_holds

```text
the planner still carries a setting for a town service it never reads, which the settings of the compose file and of the example environment file are checked for instead
```

###### Obligations

None.

##### Covers

P3

```text
Marco asks for the towns at a cut whose last stop his road map holds no town within 30 km of, the towns of his map lying near another stop of the trip.
```

```text
The planner answers no town at all, nothing reaches outside the house, and his places, stops, stints, revision and plan runs are exactly as they were.
```

```text
Marco is told plainly that no town of his road map is near that stop, and his stints stay exactly as he cut them.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_no\_town\_of\_his\_road\_map\_lies\_near\_the\_stop

```text
a planner that answers an empty list at every cut, which the offer of the first scenario of the same oracle refuses
```

###### Obligations


##### Covers

P3

```text
Marco asks for the towns at a cut while his road map holds no town list yet, as every map built before this change does.
```

```text
The planner answers that the town list is not ready yet and that it is made with the next road map update, told apart by its own name from a lookup that went wrong; nothing reaches outside the house, and his trip is exactly as it was.
```

```text
Marco reads that the towns are not ready yet and what makes them, and his stints stay exactly as he cut them.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_his\_road\_map\_holds\_no\_town\_list\_yet

```text
a planner that answers not ready for a map that does hold a town list, which the offer of the first scenario of the same oracle refuses
```

###### Obligations



##### Covers

P3

```text
Marco asks for the towns at a cut while the town list of his road map cannot be opened at all.
```

```text
The planner answers that it cannot look towns up now, nothing reaches outside the house, and his trip is exactly as it was.
```

```text
Marco reads one plain sentence, is offered no town he could mistake for a real one, and his stints stay exactly as he cut them.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_the\_town\_list\_of\_his\_road\_map\_cannot\_be\_read

```text
a planner that answers that sentence for every state of the town list, which the not ready scenario of the same oracle refuses
```

###### Obligations



##### Covers

P3

```text
Marco asks for the towns at a cut while the town list of his road map holds lines, none of which reads as a town.
```

```text
The planner answers that it cannot look towns up now, nothing reaches outside the house, and his trip is exactly as it was.
```

```text
A town list that says nothing readable never becomes an invented town on his route; he reads the plain sentence instead.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_the\_town\_list\_holds\_nothing\_that\_reads\_as\_a\_town

```text
a planner that refuses any list holding a line it cannot read, which the dropped line scenario of the same oracle refuses
```

###### Obligations


##### Covers

P1

```text
Marco asks for the towns at a cut while the town list of his road map holds one real town beside a line that is no town, a line with no name and a name longer than a name may be.
```

```text
Only the real town is offered, with its name and how far it lies, and his trip is exactly as it was.
```

```text
A broken line of his road map never reaches his trip as a town, and the towns that read are still offered to him.
```

##### Disposition

Tested

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_local\_towns\_from\_the\_map\.py

test\_a\_line\_that\_reads\_as\_no\_town\_is\_left\_out\_of\_the\_offer

```text
a planner that drops a line for the wrong reason, for example every line past the first, which the offer of two towns in the first scenario refuses
```

###### Obligations


## Expectations

None.

## Charter

None.

## Examination

None.
