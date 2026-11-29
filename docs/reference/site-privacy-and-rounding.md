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
| a bearing or direction from a site to anything | never published |
| a ranking or statement of which site is nearer to a transmitter | never published |
| a distance from a site to a transmitter or landmark | never published, with the one exception below |
| a delay, arrival time, or difference of arrival between sites | published only when rounded to, or uncertain at, **0.1 ms or coarser** |
| sunrise and sunset times at a site, to the minute | not published (they are a longitude); "early evening" or a time for a public place instead |
| raw captures and the unrounded values behind a rounded one | withheld; held by the author |

Not withheld, because it is public geography and applies to the whole metro area: a compass-point direction or a
round distance from the metro area to a place far outside it ("Fort Collins is roughly west of Chicago, about 1,400 km"),
and an antenna orientation stated to a compass point. What locates a site is a direction or distance to something
NEARBY, or anything given to the degree.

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

## For anyone writing here

- Round the **published quantity**, and carry the same rounding into every figure, table and file derived from it. A
  plot with a fine vertical axis publishes the unrounded value.
- Say on the page that the value is rounded for site privacy, so that it is not mistaken for the measurement's
  precision.
- A pre-registration or scorer that holds a finer value cannot be rounded without breaking its hash. It stays out of
  the repository and is marked "available from the author".
- Commit messages are published too.

Raw data may be available from the author for a stated research purpose.
