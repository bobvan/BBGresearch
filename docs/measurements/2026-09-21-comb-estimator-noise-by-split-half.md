# The comb estimator's own noise, measured: 5.31 ppb at 1.748 s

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
