# The ~45 ns two-level effect, characterised on the M600

**Documented 2026-09-13 from the overnight run of 2026-09-12** (49 blocks, 1225
measurements), ahead of swapping the reference to an AtomiChron GNSSDO. This is the one
unexplained thing in the results, and the swap is a clean A/B — so the M600 side needs to be
on record first.

The quantity is the X310's **comb+PPS epoch minus its own GPS epoch**, measured directly in
samples. It is unambiguous: no carrier, no modulo, no ladder.

## It is two discrete levels, not drift

| X310 rate | lower level | upper level | **separation** | within-block scatter |
|---|---|---|---|---|
| 12.5 MS/s | 1825.5 ± 9.2 ns (n=15) | 1869.4 ± 2.9 ns (n=17) | **43.8 ns** | 2.73 ns median |
| 25 MS/s | 898.6 ± 3.5 ns (n=7) | 945.7 ± 2.9 ns (n=10) | **47.0 ns** | 2.84 ns median |

Within a block the quantity is stable to **2.7–2.8 ns**. Between blocks it sits at one of two
values about **45 ns** apart. Seven blocks showed 10–26 ns of internal scatter — those caught
a switch part-way through, which is itself evidence the transition is fast rather than a
slow drift between levels.

Sequences over the night, one character per ~9-minute block:

```
12.5 MS/s   UUUUUUllllUUUUlllUUUUllllUUUllll     7 transitions, ~41 min apart
25   MS/s   UUUUllUUlUUllUUll                    7 transitions, ~22 min apart
```

## The separation is a fixed *time*, not a fixed number of samples

This is the diagnostic result:

| rate | separation in ns | the same in samples |
|---|---|---|
| 12.5 MS/s | 43.8 ns | 0.548 samples |
| 25 MS/s | 47.0 ns | 1.176 samples |

The two agree in nanoseconds and differ two-fold in samples. **So it does not live in the
X310's sample-domain processing** — not the DDC, not decimation, not the timestamp
arithmetic, all of which would give a fixed sample count. It is upstream of the converter, in
the reference and PHC domain:

1. the **M600's own PPS output** — jitter or a bistable divider state,
2. the **i226's EXTTS timestamping** of that PPS, whose granularity is the standing suspect,
3. **PEROUT generation** on the way back out.

A supporting coincidence, noted rather than leaned on: ts2phc's own offset distribution over
four hours has a median of 0 ns and p10/p90 at ∓5 ns, but a tail reaching **min −47, max
+51 ns** — the same quantum. Both the servo and our epoch appear to see it.

## What the swap will decide

One reference feeds both the X310's time input and SDP2, so replacing it moves candidates (1)
and part of (2) while leaving the i226's timestamping hardware unchanged.

- **If the two levels vanish or change separation** → it was the M600's PPS.
- **If they persist at ~45 ns** → it is the i226's EXTTS timestamping or PEROUT, and no
  reference will fix it. The fix would then be in how we read the pulse, not what generates it.

**The run must be long.** Dwell times are 22–41 minutes, so an hour could easily sample a
single level and prove nothing. Several hours are needed, and if the AtomiChron run shows no
jumps we should switch back to the M600 for a matched long run rather than accept the
absence — one quiet interval is not evidence.

## Why this matters beyond tidiness

It does not affect any headline result: within a block everything is stable to 2.7 ns, and the
level shift is common to both arms of a differential. But it is a 45 ns systematic in an
absolute measurement, and a calibration paper that reports nanosecond timestamps with an
unexplained 45 ns step in the record invites exactly the question we would rather answer
first.
