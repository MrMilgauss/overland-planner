# Engine trials for Release 2

Date: 2026-12-29. Slice 2 of the [roadmap](roadmap.md). No product code was written and nothing changed on the Pi.

## In short

| Question | Answer |
| --- | --- |
| 1. Can the engine avoid unpaved roads strictly? | **Not alone; yes with a check by the planner.** The engine's own switch lets a drive start and end on unpaved road and says nothing. |
| 1b. How often is a surface unknown? | **Often, and it depends on the area.** On the fastest drives: 9.4% of the km in Hautes-Alpes, 0.4% in Piemonte. |
| 2. Can Most corners leave out motorcycle-only paths? | **Yes, with a check by the planner.** The engine has no switch for it. |
| 3. Can the engine really seek unpaved roads? | **Not with its own switches; yes with a workaround.** Its times on tracks are far too slow and must be corrected. |
| 4. Does the map know when passes are closed? | **Partly.** Where dates are written, the engine obeys nearly all of them. Many high passes have none. |

The engine never says that a surface is unknown: it fills in a guess. The planner needs a small extra list, made from
the map files at each map update, for unknown surfaces, motorcycle-only paths and unpaved roads.

## How it was tested

- On a Mac, with the engine version the Pi uses (Valhalla 3.9.3) and the same public speed file.
- Two map areas of 29 December 2026: Hautes-Alpes in France (46 MB) and Piemonte in Italy (241 MB).
- Drives between villages and passes picked at random, plus known roads such as the Assietta and the Finestre.
- Not tested: the Pi, whole trips of 60 stops, and any road on the ground. "Paved" and "closed" mean what the map says.
- These are trials. Nobody reviewed them independently.

## 1. Avoiding unpaved roads

**What does not work: the engine's switch alone.** It exists only for the car setting, which Shortest time and Shortest
distance use. The motorcycle setting, used by Most corners, ignores it.

- It is silent at both ends of a drive. Of 150 drives from a village to a pass, 77 in Hautes-Alpes and 95 in Piemonte
  "succeeded" with more than 200 m of unpaved road. Example: Sestriere to the Colle dell'Assietta, 9.2 km of gravel,
  the same answer with the switch on or off.
- It is also too strict in the middle. Mont-Dauphin to Ceillac fails for 15 m of unpaved road, although 200 m are
  accepted. This happened on 6 of 600 drives between villages.

**What works: read, ban, ask again.** The planner reads the surface of the drawn road. If more than 200 m are unpaved,
it bans the longest unpaved piece and asks again, until the road is good or no road is left.

- Tested in Piemonte on 180 drives between villages and 90 to passes, each for the fastest and the curviest road. No
  accepted road had more than 200 m of unpaved. At most 4 questions and 0.1 seconds per drive.
- One known false failure: Crova to Cuzzago, with 207 m unpaved at first. Banning one point of the road instead of the
  whole piece found a paved road. Slice 3 must try both before it says "no paved road".

The table of distances that orders the stops has the same silence at both ends, so the check must be made on the drawn
roads.

### How often the surface is unknown

| | Hautes-Alpes | Piemonte |
| --- | --- | --- |
| Unknown km on the fastest drives (150) | 9.4% | 0.4% |
| Unknown km on the curviest drives (150) | 39.2% | 1.0% |
| Fastest drives with more than 200 m unknown | 99% | 40% |
| Curviest drives with more than 200 m unknown | 100% | 63% |

What is behind "unknown"? Where the map does record the surface, this share of the km is unpaved:

| Kind of road | Hautes-Alpes | Piemonte |
| --- | --- | --- |
| Primary, secondary, tertiary | 0% | 0 to 0.2% |
| Small public road ("unclassified") | 10.5% | 13.0% |
| Residential street | 5.6% | 5.5% |
| Service road (access, parking, farm) | 38.2% | 36.7% |
| Track | 96.6% | 95.9% |

If unknown roads are like recorded ones, a "paved only" plan hides 30 to 60 m of unpaved road per 100 km on the fastest
roads and 100 to 190 m on the curviest. **This is an estimate**, and an average: one bad road can hold it all.

**Open decision for the owner:** does an unknown surface make the plan fail? Failing on every unknown would refuse
nearly every drive in Hautes-Alpes. The recommendation is to go by the kind of road: an unknown track or service road
counts as unpaved; an unknown public road counts as paved, and the plan always shows its unknown km.

## 2. Motorcycle-only paths

These are ways the map closes to cars but not to motorcycles. They are rare: 89 km in Piemonte, 1.2 km in Hautes-Alpes.
On 400 ordinary curviest drives in Piemonte, 2 used one.

**What works:** the planner knows the list of these ways, bans the ones a road uses and asks again. The start and the end
must first be attached to a road open to cars. Tested on 981 short drives placed around such paths: 310 of the curviest
and 344 of the fastest used one at first, and all 654 were planned again without one, in at most 0.2 seconds.
Example: a drive of 1.8 km over a farm track (13 minutes) became 6.8 km by road (30 minutes).

**What to know:**

- Shortest time and Shortest distance use the car setting, so they already leave these paths out. Switching the paths
  *on* for them means using the motorcycle setting.
- Without the first step (attaching to a car road), half of the drives failed although a car road existed.
- A ban on a line made of several road pieces is silently turned into a preference *for* that line. Bans must be sent
  piece by piece.
- Most of these ways are tracks marked "cars: farm use only" or "no cars", with nothing about motorcycles. The engine
  reads that as allowed; the law may not.
- The known limit stays: a narrow mule track mapped as a normal track still passes.

## 3. Seeking unpaved roads

**What does not work: the engine's switches.** At full strength, "prefer tracks" and "prefer trails" changed none of 15
drives. With the Pi's speed file the engine drives every track at 8 to 9 km/h, so a track always loses.

**What works:** the planner sends the unpaved roads around a drive and asks the engine to prefer them, with all roads at
one speed. It tries several strengths and keeps the most unpaved road within the time limit, as Most corners does.

| Limit: +50% time per drive | Hautes-Alpes (16 drives) | Piemonte (12 drives) |
| --- | --- | --- |
| Unpaved, normal fastest road | 0.9 km | 0.1 km |
| Unpaved, with the workaround | 142 km (21% of the way) | 81 km (15% of the way) |
| Drives that gained unpaved road | 15 | 11 |
| Extra time (**estimate**) | +26% | +26% |

Example: Barengo to Nicorvo, 45 km both ways of going. Normal: 57 minutes, no unpaved. With the workaround: 79 minutes
(**estimate**), 16.2 km unpaved.

**What to know:**

- **All times on unpaved roads here are estimates.** They use speeds assumed for the trial: 35 km/h on compacted road,
  30 on gravel, 25 on dirt, 12 on rough paths. The owner should choose the real ones before slice 5.
- "Unpaved" here includes tracks whose surface is not recorded.
- It is slower: about half a second per question, 1.5 at worst, against a few milliseconds for a normal road. With 8
  questions per drive, a trip of 60 stops needs 4 to 5 minutes one after the other (**estimate**, on the Mac).
- The Pi's engine needs one changed setting: today it refuses any preference below neutral.
- A track in the map can be closed or impassable on the ground. The trials cannot see that.

## 4. Closed passes

**What works:** the map can hold closing dates and the engine obeys them for a given travel date.

- In Hautes-Alpes all 8 passes with dates were right. Arvieux to Cervières goes over the Izoard in July (20 km) and
  around it in January (65 km). With the Galibier or the Agnel as the destination, January answers "no road".
- In Piemonte, Finestre, Lombarda and Agnello were also right, and the Assietta was closed on a Wednesday and a Saturday
  in July and open on the Thursday, as the map says.

**What does not work:** many high passes have no dates.

| Passes above 2,000 m, by the map | With dates, Hautes-Alpes | With dates, Piemonte |
| --- | --- | --- |
| On a road | 4 of 7 | 5 of 13 |
| On a track | 0 of 18 | 4 of 44 (days in July and August, not winter) |

- Nivolet, Fauniera, Esischie and Sampeyre have no dates, and the Assietta has no winter closure. In January the engine
  drives 9.2 km of gravel to the Assietta at 2,472 m. That these roads close in winter is general knowledge, not
  something the trials checked.
- Some dates are written in a way the engine cannot read. The Colle del Preit says "NOV-mid JUN" and stays open in
  January.
- A closure covers only the road that carries it. Col Basset and Costa Treceira were reached on a closed day over other
  tracks without dates.
- Dates are fixed in the map; the real opening depends on the snow of the year.
- The table that orders the stops ignores the date with today's settings. One setting turns it on; the table then took
  0.4 to 0.5 seconds instead of 0.1 (12 by 12 places).

**For slice 8:** the data is good enough to close passes that have dates, and not good enough to promise that the others
are open. If it is built, a high pass without dates needs a warning when the trip is in the cold months.

## What the next slices should take from this

- **Slice 3:** check every drawn road; read, ban, ask again; make the list of unknown surfaces at the map update.
- **Slice 4:** the same check with the list of motorcycle-only ways; attach places to car roads first.
- **Slice 5:** correct the track speeds, change the engine setting, and watch the planning time.
- **Slice 8:** the owner decides; the promise can only be partial.
