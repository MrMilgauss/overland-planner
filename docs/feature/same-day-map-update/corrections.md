# Corrections to the delivery record

`nwexpress/summary.md` is generated from the recorded steps. Two facts of the third review round could not
both reach it: the first was corrected at its source, the second cannot be, because the tool refuses to
record the hand-off again while the frozen candidate has no accepted verdict. This page holds the second.

## 1. The sentence of a mixed-day update (corrected at the source)

The oracle was recorded again with the sentence the product really prints. The Definition of done and the
Edge matrix of the summary now read, for SC16:

> THEN the sentence names the "same day", says "Your current map is kept (map data 26 November 2026)" and
> asks to press "Try again" in a while

The earlier text, "The previous road map is back (map data 26 November 2026)", was wrong: a mixed-day update
stops before any map is switched, so the map the owner has keeps serving.

## 2. The tier of each new test

The hand-off record of the summary is of the earlier candidate and is marked stale there. These are the
tiers it does not yet name:

| New tests | Tier | Time |
|---|---|---|
| The cases of the refresh script in `tests/deploy` | integration | the slowest case 3.82 s |
| The planner cases in `tests/unit` | unit | 105 cases in 1.37 s |
| The two browser cases, one corrected and one new | end-to-end | about 0.6 s each |

## 3. The browser job

The `not_verified` list of the summary says the browser cases are left to the CI run of the candidate. The
true state: the browser job of CI ran on `d8549d09` and failed there on a note without a day; that is
corrected in `a9f58e8f`, where the complete CI run passed on 2026-12-29. Every other line of that list holds
as written.
