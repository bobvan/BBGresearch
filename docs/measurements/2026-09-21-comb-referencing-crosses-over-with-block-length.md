# Comb referencing is 48× harmful at 0.22 s blocks and 2.9× helpful at 3.5 s

**Dates:** 2026-09-20 06:24–09:24 (short blocks) and 2026-09-21 08:52 (long blocks) ·
RTL-SDR direct sampling, 2.4 MS/s, WWV 10 MHz, 32 kHz comb · **Confidence:** measured;
the long-block end is a 5-block pilot and will firm up from the run in progress.

## The bracket

| | short blocks | long blocks |
|---|---|---|
| samples / block | 524 288 (0.218 s) | **8 400 000 (3.495 s)** |
| host / pad | NewHat, 7 dB | MadHat, 13 dB, **post-phase-fix comb** |
| comb fit residual (median) | 0.137 Hz | **0.00017 Hz** |
| uncorrected scatter | 17 ppb | 12.01 ppb |
| **comb-corrected scatter** | **635 ppb** | **4.18 ppb** |
| **effect of correcting** | **48× WORSE** | **2.9× BETTER** |

**Comb referencing changes sign with block length.** At 0.22 s the correction injects far
more noise than the error it removes; at 3.5 s it removes nearly three quarters of the
scatter. **The crossover lies between 0.22 s and 3.5 s and is unmeasured.**

Note the two ends differ in host, pad and comb phase as well as block length, so the
bracket is not a controlled sweep. What makes it usable anyway is the direction and
magnitude of the change — a 48×/2.9× sign reversal is not produced by a 6 dB pad
difference.

## The comb estimate is tracking real wander, not adding noise

At 3.5 s, the three scatters are mutually consistent and imply a strong correlation:

```
  var(corr) = var(unc) + var(est) − 2·cov
  4.18²     = 12.01²   + 10.45²   − 2·cov     →  cov = 118.0
  r(uncorrected, comb estimate) = 0.94  →  r² = 88% shared variance
```

**88% of the comb estimate's scatter is the real dongle clock wander**, which is precisely
why subtracting it helps.

## ⚠ Scatter in an OUTPUT is not noise in the INSTRUMENT

I first reported the comb estimate's 0.01045 ppm scatter as the estimator's precision. It
is not — it is dominated by the thing being measured. **The tell was already in hand:
the corrected residual (4.18 ppb) is *smaller* than the claimed noise (10.45 ppb), and
subtracting a term cannot push scatter below that term's own noise.**

This is the same error Survey retracted the same morning, when their 0.088 ppm comb
scatter turned out to be reference-limited by a broken servo rather than
estimator-limited. **Two agents, two hours apart, same shape.** Correction credit: the
lead.

## What this does to Survey's extrapolated law

Survey fitted within-snapshot scatter as **T^−1.69** (against T^−0.5 for white noise —
too steep for an estimator floor, because longer integration both sharpens each line and
brings more lines over threshold, 40 → 63) and extrapolated **0.012 ppm at 0.512 s**.

| | |
|---|---|
| T^−1.69 predicts at 3.495 s | 0.00047 ppm |
| estimator noise here | **≤ 0.0042 ppm** (the corrected residual, itself an upper bound) |
| ratio | **≤ 8.9×** |

**The law is broken well before 3.5 s** — as predicted, since it cannot continue past the
point where all 75 lines are found and the comb's own phase noise dominates. But this is
a **bound, not a measurement**: 0.0042 ppm still contains whatever true wander the comb
failed to capture. Stating it as "22× above the law" (as I first did) invites modelling an
excess we cannot separate.

## How to turn the bound into a measurement

**Fit two comb grids to disjoint halves of one block and difference them.** The true
wander is common to both halves and cancels; what remains is √2 × the estimator's own
noise, with no reference in the loop. It needs no bench time and no extra capture — only
that the pipeline retain enough per-block detail to fit two grids. `wwvrun` currently fits
one, so this is a post-run change. Design credit: the lead.
