# The comb estimator's own noise, measured: 5.31 ppb at 1.748 s

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**Date:** 2026-09-21 · RTL-SDR direct sampling (BBG1), 2.4 MS/s, tuned 9.984 MHz,
32 kHz comb, 40 blocks · **Confidence:** measured · `tools/splithalf.py`

## Why this measurement exists

Every figure we had for the comb estimator's precision was an upper **bound**, not a
measurement, and one of them was wrong in a way that took two corrections to see.

The comb estimate's block-to-block scatter is 19.97 ppb. I first reported that as the
estimator's precision. It is not: **r = 0.979 against the dongle's true wander, so ~96% of
that scatter is the thing being measured.** Scatter in an OUTPUT is not noise in the
INSTRUMENT.

The corrected residual (4.07 ppb) is a genuine upper bound, but it still contains whatever
real error the comb failed to remove, so it cannot separate estimator from chain.

## The method removes the reference entirely

**Fit two comb grids to disjoint halves of one capture and difference them.** The dongle's
true clock wander is common to both halves and cancels; what survives is √2 × the
estimator's own noise. No reference, no servo, no second instrument — so nothing else can
contaminate it.

```
  sigma_est(T_half) = sd(ppm_A − ppm_B) / sqrt(2)
```

Design credit: the lead. Pre-registration: Survey.

## Result at 1.748 s halves

| | |
|---|---|
| blocks | 40 (0 rejected by the residual gate) |
| **sd(A − B)** | **0.007512 ppm** |
| **σ_est(1.748 s)** | **0.005312 ppm = 5.31 ppb** |
| median difference | −0.00137 ppm |

### It falsifies a prediction registered before the data

Survey fitted within-snapshot estimator noise as **σ = 0.0039 · T^−1.69 ppm** over
0.032–0.256 s, and registered — *before* this run — that it implied **sd(A−B) = 0.0021 ppm**,
with **≥0.006 ppm meaning "the law broke below 1.75 s."**

**Measured 0.007512 ppm, 3.58× the prediction.** The law does not reach 1.75 s; it breaks
somewhere between 0.256 and 1.748 s. The fit is not wrong, it is **out of range** — and it
had to break, because it cannot continue past the point where all ~75 lines are found and
the comb's own phase noise dominates.

## The obvious alternative explanation, ruled out with data already in hand

Survey's own caveat: differencing halves cancels wander only insofar as the source is
stable across the ~1.748 s separation. A large residual could be real wander, not the
estimator.

The 460-block run gives the dongle's **true** clock error every 38 s (WWV is caesium, so
the uncorrected error *is* the truth). Successive blocks differ by:

| | |
|---|---|
| real frequency change over 38 s | **sd 2.850 ppb** |
| split-half difference over 1.748 s | **sd 7.512 ppb** — 2.64× larger |

**Real wander over 1.748 s cannot exceed its value over 38 s** under any drift or
random-walk model, and the 2.850 ppb is itself an over-estimate because it also contains
the carrier measurement noise. Crediting the entire 2.850 ppb to wander — which is
impossible — still leaves **σ_est ≥ 4.91 ppb**.

**So σ_est(1.748 s) = 4.91–5.31 ppb, and it is the estimator.**

## What this does NOT yet settle

The number that matters is σ_est at **3.495 s**, where the 4.07 ppb corrected scatter
lives. Extrapolating one octave is exactly where this goes soft, and the two candidate
slopes give **opposite physical readings**:

| assumed slope | σ_est(3.495 s) | implied real residual |
|---|---|---|
| T^−0.5 (white) | 3.76 ppb | **1.55 ppb** — the corrected scatter is 85% estimator |
| T^−1.69 (Survey's fit) | 1.65 ppb | **3.72 ppb** — the corrected scatter is mostly real |

One says the technique is ~3× better than the number we quote and the effort belongs in the
estimator; the other says 4.07 ppb is real and the estimator is nearly free. **Picking by
assumption is the error this document exists to stop**, so the 3.495 s point is being
measured directly rather than extrapolated. Result to be appended here.

## The gate is relative, and that is the point

`splithalf.py` gates at **6 × the run's own median residual**, never a constant. The comb
fit residual runs **0.137 Hz at 0.218 s blocks to 0.00024 Hz at 3.495 s — a 570× span** —
and a fixed threshold has been wrong in both directions within three days: 0.002 Hz
destroyed all 11,273 blocks of one run, and 0.5 Hz passed 11 of 12 blocks whose corrected
error reached ±10⁶ ppb. See
`2026-09-21-comb-referencing-crosses-over-with-block-length.md`.

## ⚠ CORRECTION, same night — EVERY σ_est ABOVE IS CONDITIONED ON A WEAK COMB

**The estimator is SNR-limited, not floor-limited, and the comb level was 30 dB below what
the bench can deliver.** Measured on the same 3.495 s blocks with the same analysis:

| | comb verified at | comb-corrected scatter |
|---|---|---|
| BBG0, morning | **+22.25 dB** | **4.07 ppb** (n=460) |
| BBG1, night | **+53.83 dB** | **2.91 ppb** (n=94) |

A 31.6 dB stronger comb gives 1.40× less scatter. **So the σ_est figures in this document —
5.31 ppb at 1.748 s and 3.66 ppb at 3.495 s — are properties of THAT CONFIGURATION, not of
the method.** Anyone budgeting from them under-rates the technique.

Three consequences:

- **The floor hypothesis is dead at every level we tested.** Survey proposed the estimator
  bottoms out near 5 ppb; the between-capture bound killed that, and 2.91 ppb on a stronger
  comb kills any floor above ~3 ppb too.
- **The lever is comb LEVEL, not integration time.** The slope argument we spent the evening
  on — T^−0.5 versus T^−1.69 versus a floor — was measuring the wrong axis. The 1.748→3.495 s
  slope had a 95% CI of [−0.98, +0.02] and could not distinguish white from flat; a 31.6 dB
  comb change moved the scatter by a clear 1.40× in one step.
- **Every σ_est must be quoted with its comb level attached.** A number without its
  conditions is not a result, and "comb discriminant" is one of the conditions.

**And the comb is ~30 dB hotter than it needs to be for desense reasons**
(`comb-desense-and-compression`: the excess eats 8-bit dynamic range and drops PPS detection
from 92 to 24 σ). This result says backing the comb *down* costs estimator precision — so
the pad setting is a genuine trade between calibration precision and receiver dynamic range,
not a free choice. That trade was previously scored on comb quality alone.

## The +280 ppb is chain-independent

| | | |
|---|---|---|
| BBG0, morning, comb +22.25 dB | n=460 | **+279.90 ppb** |
| BBG1, night, comb +53.83 dB | n=94 | **+280.19 ± 0.30 ppb** |

Fourteen hours, two dongles, two injector legs, 30 dB of comb level — and it moves by
0.3 ppb. **Whatever it is, it is not the chain.** The comb's own estimate also agrees with
itself to **1.7 ppb** across 5 and 10 MHz on one crystal, so the reference is sound and the
carrier is sound at 10 MHz; it is their difference that is unexplained. Diagnostic in
progress: hold the carrier fixed and vary the comb reference across 6.4 / 32 / 160 kHz,
which separates an additive-Hz error in the slope fit (residual ∝ 1/f_comb) from a
fractional error in the reference (residual constant in ppb).

## ⛔ DOWNGRADED 2026-09-22 — "SNR-limited" is CONFOUNDED and internally inconsistent

The correction above concluded the estimator is SNR-limited from 4.07 ppb at +22.25 dB comb
against 2.91 ppb at +53.83 dB. **That attribution does not survive its own standard.** The
two measurements differ in at least four things besides comb level:

| | morning run | night run |
|---|---|---|
| dongle | **BBG0** | **BBG1** — different unit |
| injector leg | BBG0's | BBG1's |
| chain state | before the fault | **after Bob reseated a partially seated SMA** |
| comb | +22.25 dB | +53.83 dB |
| time | midday | night |

**The comb-level change is almost certainly an effect of the SMA repair rather than an
independent variable** — the fault appeared at ~16:55, between the two runs, and the repair
is what restored comb level. So this compares a broken chain to a repaired one and attributes
the difference to a symptom of the break.

**And it is inconsistent with the only other comb-level datapoint we have:**

```
  pad 13 -> 7 dB   (+6 dB of comb)    claimed  3.5x better clock scatter
  comb +22 -> +54 dB (+31.6 dB)       measured 1.40x better
```

**A monotonic relationship cannot have the smaller change produce the larger gain.** Six dB
giving 3.5× while 31.6 dB gives 1.40× means at least one of the two is dominated by something
other than comb level. Both are confounded: the pad A/B was a different day and the 13 dB
figure has its own dated correction, and the 1.40× spans a dongle swap and a repair.

**So the claim reverts to unestablished**, and the three consequences drawn from it must go
with it:

- "the lever is comb LEVEL, not integration time" — **not shown.** The slope CI [−0.98, +0.02]
  genuinely could not separate white from flat, but that does not license the alternative.
- "the pad is a genuine trade between calibration precision and dynamic range" — **premature.**
  The precision side of that trade has no clean measurement.
- "every σ_est is conditioned on a weak comb" — **this part stands**, and independently of the
  causal claim: 5.31 and 3.66 ppb were measured at a particular comb level, and conditions
  belong with numbers whether or not they are causal.

**THE CLEAN TEST, and it is cheap:** one dongle, one chain, one session, two pad settings
back to back, ~15 minutes each. Everything except comb level held. Nothing else will settle
it, and the PCB pad decision should not be made on the confounded version.

**Why this was worth catching on myself:** the rule I applied to two siblings' results all
day — *ask what else changed between two runs* — is in CLAUDE.md's recognition table
because of pad, host, antenna and PPS presence silently differing. I wrote a correction in
those terms at 21:19 and committed this claim at 23:57 without applying it.
