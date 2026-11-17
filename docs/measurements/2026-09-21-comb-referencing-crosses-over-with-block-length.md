# Comb referencing is 48× harmful at 0.22 s blocks and 2.9× helpful at 3.5 s

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** Where this page takes a 10 MHz carrier for WWV: unverified as WWV; presumed the laboratory carrier. A result that uses it only as a steady tone stands. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**Dates:** 2026-09-20 06:24–09:24 (short blocks) and 2026-09-21 08:56–13:55 (long blocks) ·
RTL-SDR direct sampling, 2.4 MS/s, WWV 10 MHz, 32 kHz comb · **Confidence:** measured.
**Long-block end SETTLED 2026-09-21 on 460 blocks over 5.0 h** (was a 5-block pilot).

## The bracket

| | short blocks | long blocks |
|---|---|---|
| samples / block | 524 288 (0.218 s) | **8 400 000 (3.495 s)** |
| host / comb pad | NewHat, 7 dB | MadHat, **7 dB** (same card, relocated), **post-phase-fix comb** |
| blocks | 1787 | **460** (of 472; 12 rejected, below) |
| comb fit residual (median) | 0.137 Hz | **0.00024 Hz** |
| uncorrected scatter | 17 ppb | **19.70 ppb** |
| **comb-corrected scatter** | **635 ppb** | **4.07 ppb** |
| **effect of correcting** | **48× WORSE** | **4.85× BETTER** |

The 5-block pilot said 2.9×. On 460 blocks it is **4.85×** — the pilot understated it, and the
sign and order of magnitude were right.

**Comb referencing changes sign with block length.** At 0.22 s the correction injects far
more noise than the error it removes; at 3.5 s it removes nearly three quarters of the
scatter. **The crossover lies between 0.22 s and 3.5 s and is unmeasured.**

Note the two ends differ in host and comb phase as well as block length, so the bracket is
not a controlled sweep. But **the pad is not one of the differences, and that is measured,
not remembered** — see below. What makes the bracket usable is the direction and magnitude
of the change: a 48×/2.9× sign reversal is not produced by the ~2 dB of comb level that
separates the two ends.

## ⚠ CORRECTION 2026-09-21 — the long-block arm ran behind 7 dB, not 13 dB

The table first recorded the long-block arm as "MadHat, 13 dB". **That was wrong**, and it
was wrong in the way this project keeps retracting numbers for: I wrote a condition from
memory instead of reading it off the data. 13 dB is a real value the comb pad has held —
it was the settled setting from 2026-09-17 until Bob moved it to 7 dB on 2026-09-18 — and
a separate 30 dB→13 dB swap was discussed the night before the long-block arm and **did
not happen**. Either could have put the number in my head; neither was true of the run.

The comb's own level settles it, on the same dongle at the same 10 MHz:

| run | block | host | comb discriminant (median) | carrier SNR |
|---|---|---|---|---|
| 2026-09-19 22:12 → 09-20 05:12 | 0.110 s | NewHat | 23.64 dB (sd 3.77, n=3515) | 53.02 dB |
| 2026-09-20 06:23 → 09:23 · **short arm** | 0.218 s | NewHat | **24.28 dB** (sd 4.72, n=1787) | 54.91 dB |
| 2026-09-21 08:52 · **long arm** | 3.495 s | MadHat | **26.20 dB** (sd 1.90, n=5) | 59.64 dB |
| 2026-09-21 09:08 → (run in progress) | 3.495 s | MadHat | 25.43 dB (n=28) | 59.85 dB |

**Total spread 2.6 dB across a 32× change in block length, a host change and the comb
phase fix.** A 6 dB pad step does not fit inside that, and the 17 dB step of a 30→13 dB
swap is not close. The pad did not move: **both arms ran behind the same 7 dB comb pad.**

Two consequences, and the first is the one that matters:

- **The caveat above gets stronger, not weaker.** Pad comes off the list of uncontrolled
  differences entirely, leaving host, comb phase and date. The sign reversal now has to be
  explained against ~2 dB of comb level rather than 6.
- **"Different host" overstates the change.** The same i210 card, comb generation and
  injector chain were physically moved from NewHat to MadHat between the two arms. The
  comb source is not a second instrument; it is the same one, relocated.

Correction prompted by the lead, who noticed the table asserted a pad it could not source
and asked for it to be checked against something measured. A pad value is a condition, and
a number without its conditions is not a result — including when the number is mine.

## The comb estimate is tracking real wander, not adding noise

On 460 blocks the three scatters close exactly, and the correlation is higher than the
pilot suggested:

```
  uncorrected sd 19.701 ppb    comb estimate sd 19.971 ppb    corrected sd 4.065 ppb
  var(corr) = var(unc) + var(est) − 2·cov   →   16.53 = 16.53     (exact)
  r(uncorrected, comb estimate) = 0.979   →   r² = 95.9%
```

**96% of the comb estimate's scatter is the real dongle clock wander** — the estimate and
the truth are very nearly the same signal, which is precisely why subtracting it helps.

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

## ⚠ A SILENT FAILURE MODE THE GATES DID NOT CATCH

Of 472 blocks, **12 returned corrected errors up to ±10⁶ ppb** — six orders of magnitude
wrong — in two consecutive bursts (09:26–09:29 and 10:45–10:49). **Eleven of the twelve
passed every gate**: capture clean, 20 lines used, carrier SNR normal, discriminant normal.
Only one tripped `fit_resid`.

They are not subtle once you look at the right statistic. The fit residual separates them
**perfectly, with a factor-2.2 gap and no overlap**:

| | residual |
|---|---|
| good blocks, median | 0.00023 Hz |
| good blocks, p99 | 0.00058 Hz |
| good blocks, **maximum** | **0.00067 Hz** |
| bad blocks, **minimum** | **0.00148 Hz** |

Any cut between 0.0007 and 0.0014 Hz catches **12 of 12 bad and discards 0 good**. The run
used `--max-resid 0.5`, which is **700× too loose**.

### The lesson is that an ABSOLUTE residual threshold cannot work

The same gate was wrong in the opposite direction two days earlier: `MAX_FIT_RESID_HZ =
0.002`, earned on a GNSS-disciplined X310 at 1.2 s blocks, discarded **all 11,273 blocks**
of a free-running dongle at 0.109 s.

The reason is visible in this very bracket — **the residual scales with block length**:

| block | median fit residual |
|---|---|
| 0.218 s | 0.137 Hz |
| 3.495 s | 0.00024 Hz |

**A 570× range.** No constant can sit above one and below the other. The gate must be
**relative to the run's own residual distribution** — a multiple of the median — which is
what `tools/splithalf.py` now does (`RESID_MULT × median`, computed after the fact).

**Confidence: measured.** Cause of the two bursts not established; they are time-clustered
rather than scattered, which argues for something transient rather than a per-block
coin-flip.
