# Site privacy: what this repository withholds and rounds

Status: policy (Bob, 2026-11-29). It applies to every page, table, figure, tool output and commit message here.

The observation sites in this work are private homes. A timing measurement good to nanoseconds is also a position
measurement good to meters, so publishing everything we measure would publish where those homes are. This repository
therefore **withholds the raw data and publishes location-revealing values only in rounded form**. The rounding is
deliberate. It is not the precision of the measurement, and it must not be "improved" later.

## The test

A published set of values must leave each site somewhere in an area of **at least about 10 square miles (26 km²), or
about 10,000 homes**. Judge the whole set, not one number: every value toward a different transmitter is another
constraint, and the constraints intersect.

A time value that is uncertain or rounded to ±u places the receiver in a band 2·c·u wide (c is the speed of light):

| uncertainty or rounding | band width | what it leaves |
|---|---|---|
| 0.1 ms | 60 km | about 2,300 square miles across a metro area; hundreds where two or three bands cross |
| 10 µs | 6 km | about 16 square miles where two bands cross: at the limit |
| 1 µs | 0.6 km | well under one square mile where two bands cross |
| 10 ns | 6 m | a building |

## What is withheld or rounded

| class | rule |
|---|---|
| site positions, addresses, coordinates | never published |
| a direction from a site to anything within about 100 km | never published, at any precision; to a distant source, see *Directions* below |
| a ranking or statement of which site is nearer to a transmitter | never published |
| a distance from a site to a transmitter or landmark | never published, with the one exception below |
| a delay, arrival time, or difference of arrival between sites | published only when rounded to, or uncertain at, **0.1 ms or coarser** |
| sunrise and sunset times at a site, to the minute | not published (they are a longitude); "early evening" or a time for a public place instead |
| raw captures and the unrounded values behind a rounded one | withheld; held by the author |

### Directions

A direction locates a site in proportion to how far away its target is. A direction known to ±δ toward a source at
range R confines the site to a strip about 2·R·δ wide (δ in radians), so it is judged by the same area test as a
delay, and as part of the whole published set.

| source and precision | strip width |
|---|---|
| 1,400 km away, to a compass point (±22.5°) | about 1,100 km: nothing beyond "in the metro area" |
| 1,400 km away, to ±3° | about 150 km: the metro's own size |
| 30 km away, to a compass point (±22.5°) | about 24 km |
| 30 km away, to ±1° | about 1 km |

- **Not withheld:** a direction or round distance from the metro area to a place far outside it, where the strip is
  wider than the metro itself. Fort Collins is roughly west of Chicago, about 1,400 km; a loop set broadside to it.
  Rule of thumb: the source is more than about 500 km away and the direction is no finer than about ±5°.
- **Withheld:** any direction, at any precision, from a site to a transmitter or landmark inside or near the metro area
  (within about 100 km). One compass point there is a strip 15 to 45 km wide, and several of them cross. This includes
  an antenna's azimuth when it is aimed at a local tower. Saying WHAT an antenna is aimed at ("aimed at the downtown
  towers") gives no azimuth and is fine; the number or compass point is not.
- **Count the set:** directions to different sources intersect just as delays do. If in doubt, compute the strips and
  apply the area test.

The one exception: the survey paper states that the two sites are 16 to 40 km apart, so that a reader knows the
two-site results are not from receivers on the same bench. Nothing narrower is published anywhere.

## What is published at full precision

Most of what this project measures does not locate anything, and none of it is rounded:

- stability and noise: ADEV, TDEV, scatter, floors, and their dependence on averaging time;
- frequency offsets and drifts of transmitters, receivers and references;
- residuals after a constant has been removed, and changes over time of any delay;
- receiver and instrument delays, cable and filter delays, the watermark's own timing;
- signal levels, station lists and frequencies, and which signals are usable at which site.

A constant path delay locates a site; its stability does not. Where a page gives a time series, it is given about its
own mean or with the constant removed.

A station list locates a site too, much more coarsely: the site lies where the coverage contours of the stations heard
overlap. Check it before a list from a new or once-visited site is published (Bob, 2026-12-25, relayed by Survey): **an
observed station list may be published as long as the intersection of the stations' coverage contours holds at least
100 homes.** Bob expects few if any places he goes to fail it. Make the check privately, say on the page that it was
made, and keep a list that fails out of the repository. Call it the stations heard, never what is on the air: an antenna
on a window ledge misses stations that are there. A list published on the same page as timing values is part of that
page's set, so the test above (about 10 square miles, or 10,000 homes) applies to them together.

## For anyone writing here

- Round the **published quantity**, and carry the same rounding into every figure, table and file derived from it. A
  plot with a fine vertical axis publishes the unrounded value.
- Say on the page that the value is rounded for site privacy, so that it is not mistaken for the measurement's
  precision.
- A pre-registration or scorer that holds a finer value cannot be rounded without breaking its hash. It stays out of
  the repository and is marked "available from the author".
- Commit messages are published too.

Raw data may be available from the author for a stated research purpose.
