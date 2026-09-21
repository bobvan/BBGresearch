# Comb referencing: two ends of a bracket, and an unmeasured crossover

**Date:** 2026-09-21
**Status:** PRELIMINARY — the 3.5 s figures come from ~11 blocks of a run still in
progress and will firm up to ~480 blocks. The *bracket* is expected to survive; the
individual sds are not yet settled.
**Supersedes:** the claim that "a comb sharpens the long-tau bound but adds noise at
short tau" (asserted and retracted the same day — see *What was retracted*, below).

## The question

Does referencing a dongle's frequency estimate against the injected comb **improve** it,
and if so over what averaging times? The comb is a correction, and a correction can only
help if the thing it estimates is more signal than noise at that timescale.

## The answer, so far: it depends on T, and the sign flips

| block length T | uncorrected sd | comb-corrected sd | effect of the comb |
|---|---|---|---|
| **0.218 s** | 17 ppb | 635 ppb | **48x WORSE** |
| **3.495 s** | 12.01 ppb | 4.18 ppb | **2.9x BETTER** |

Both ends are measurements, taken on 2026-09-21 on the same bench, with the same
direct-sampling dongle, **after** the PEROUT falling-edge phase fix (without which the
injected PPS sat 500 ms from GPS time and nothing on this bench meant what it said —
see `2026-09-21-two-phase-bugs-and-the-21ppm-anomaly.md`).

**The crossover between them has not been measured.** It lies somewhere between 0.218 s
and 3.495 s, a factor of 16. Do not interpolate: the two ends differ by a factor of 140
in the comb's effect, so any smooth guess through the middle is a guess.

## Conditions

- Receiver: RTL-SDR, direct sampling, on the injector's Wilkinson leg.
- Comb: 32 kHz from SDP1, PPS from SDP0, both verified phased (`2 1` / `2 0`).
- Comb gate at capture time: +23.79 dB with 34.9 dB spread; SDP pin state written into
  each output record, so the pins are auditable per block rather than assumed.
- 3.495 s figures: ~11 blocks. 0.218 s figures: earlier the same morning.
- Comb fit residual, 3.495 s blocks: median 0.00017 Hz.

## The three sds are mutually consistent

The 3.495 s case reports three standard deviations, computed independently:

```
uncorrected measurement   sd  12.01 ppb
comb estimate (output)    sd  10.45 ppb
corrected residual        sd   4.18 ppb
```

Since `corrected = uncorrected - comb_estimate`,

```
var(corr) = var(unc) + var(est) - 2 cov
  17.47   =  144.24  + 109.20   - 2 cov      ->  cov = 118.0
  r(uncorrected, comb estimate) = 118.0 / (12.01 x 10.45) = 0.94
```

A correlation of 0.94 between two separately computed quantities is a strong internal
check: the comb estimate is tracking the same physical dongle-clock wander the
uncorrected measurement sees. That is *why* subtracting it helps, and it is not a result
a broken pipeline produces by accident.

## An output's scatter is not the instrument's noise

The 10.45 ppb above is the scatter of what the comb estimator **output**, and ~88% of its
variance (r^2 = 0.88) is the real wander it is there to measure. It is therefore **not**
the estimator's precision, and quoting it as one inverts the conclusion.

The tell is visible without any algebra: **the corrected residual (4.18 ppb) is smaller
than the supposed "estimator noise" (10.45 ppb)**. If 10.45 ppb were noise, subtracting it
could only ever have made things worse.

The usable statement is a bound, not a point value:

> estimator noise <= 4.18 ppb at T = 3.5 s

and even that is an upper bound, because the 4.18 ppb residual still contains whatever
true wander the comb failed to capture.

This same misattribution — scatter in an output read as noise in the instrument — is what
produced the retracted claim below. It has now occurred twice in one day from two
different directions, which is why it is written down here rather than left in a
transcript.

## What was retracted

Earlier on 2026-09-21 it was asserted that a comb "sharpens the long-tau bound, not the
short-tau noise", on the basis of a measured 0.088 ppm attributed to the estimator. That
was withdrawn by its author, and the withdrawal was independently checked: splitting
snapshots into segments gives within-snapshot scatter scaling as **T^-1.69**, far too
steep to be an estimator floor. The 0.088 ppm was the **reference** — a PHC servo that
was, at the time, running 500 ms out of phase — not the estimator.

The replacement extrapolation (0.012 ppm at 0.512 s, falling as T^-1.69) was flagged as
unsafe to plan around because a T^-1.69 law must break once all comb lines are found and
the comb's own phase noise dominates. **It does break.** Extrapolated to 3.495 s it
predicts 0.00047 ppm; the measured bound there is <= 0.0042 ppm, at least **8.9x above
it**. The law is broken somewhere below 3.5 s.

Neither of the two competing guesses was right. The pessimistic one was
reference-limited; the optimistic one over-extrapolates by roughly an order of magnitude.

## What would close it

Two comb estimates from **disjoint halves of the same block**, differenced. The true
dongle wander is common to both halves and cancels; what remains is sqrt(2) x the
estimator noise, with no reference anywhere in the comparison. This is the only form seen
so far that separates estimator noise from the signal it estimates, and it requires no
bench time and no additional capture — only that the per-block data support fitting two
grids instead of one.

Repeating that at a ladder of block lengths between 0.218 s and 3.495 s would also locate
the crossover directly.

## Methodological note

Both errors in this document's history share one shape, already recorded elsewhere in
this project as *effort is not error* and *nothing wrong, only the scope*:

> **A quantity's scatter belongs to whatever dominates its variance, which is not
> necessarily the instrument that reported it.** Before calling a scatter a noise floor,
> ask how it SCALES — an instrument floor and a wandering reference scale differently with
> capture length, and the exponent separates them where argument does not.
