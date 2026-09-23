# The comb correction degraded the run — and my diagnosis of WHY was wrong

> ## ⚠ CORRECTION, same day: the comb IS frequency-disciplined
>
> The title below and the attribution in "What this means" are **withdrawn**. Bob pointed
> out that he had seen PPS and comb on a scope with **perfect edge alignment**, and that
> settles it by argument rather than by correlation:
>
> - `1e9 mod 31250 = 0`, so the comb has **exactly 32000 cycles per PHC second** — verified
>   again today, the divisor rule still holds.
> - ts2phc held PHC **time** to 2–9 ns against GNSS throughout this run.
>
> An edge landing on every whole second, where the second is itself correct, means the comb
> is at 32000 Hz SI. The discipline cannot fail to reach the PEROUT under those two facts.
>
> There is also independent evidence I failed to weigh: `wwv-external-truth` records a
> comb-calibrated dongle measuring caesium-referenced WWV to **+0.12 ppb** = 0.00012 ppm. A
> comb drifting 0.31 ppm could not have produced that.
>
> **So `corr(r, ts2phc) = −0.998` was common thermal drive, not causation.** Everything in
> that room drifts with temperature: the i210 crystal ts2phc is compensating, the dongle's
> TCXO, and the R820T2's LO error. I read a correlation as a mechanism — the same error this
> project has made repeatedly, and I made it while holding the disproof in our own notes.
>
> **The real cause is the fault I had already proven and then under-weighted**: `r` differs
> by **1.1049 ppm between 519 and 543 MHz, stable to 0.0108 ppm**, which is an LO error. I
> treated its magnitude as established and its drift as someone else's problem; there was
> never a reason for one to be real and the other not.
>
> The measurements below stand. The fault attribution does not.

**Date:** 2026-09-17 · **Confidence:** measured · **Status:** the run's headline, and it is negative

## What was being tested

A 6.2 h comb-referenced run on two ATSC channels, one RTL-SDR (BBG0), alternating ch22
(519 MHz tune, pilot 518.309441 MHz) and ch26 (543 MHz, pilot 542.309441 MHz), one block
per 25 s. The premise: the comb's lines sit at exact multiples of 32 kHz in PHC time, which
is GNSS-disciplined, so fitting them measures the dongle's clock error and the carrier can
be corrected by it.

Health was excellent — **524 of 524 blocks usable at 3.6 h, no unclean captures, no
clipping** — so none of what follows is an artefact of a marginal run.

## The correction made every result worse

| τ (s) | ch22 uncorrected | ch22 comb-corrected | "gain" |
|---:|---|---|---|
| 25 | 5.24e−10 | 1.33e−08 | **0.04×** |
| 400 | 1.75e−09 | 1.78e−08 | 0.10× |
| 3200 | 1.18e−08 | 2.57e−08 | 0.46× |

Pilot scatter: uncorrected 15.5 Hz, corrected **52.8 Hz**. ch26 the same within a few
percent. Survey pre-registered that the comb would buy little at short τ and much at long
τ; this is neither — it is worse everywhere.

## Three measurements that locate the cause

**1. The comb tracks the dongle's clock beautifully, but with 4.4× too much amplitude.**
`corr(apparent pilot, r) = −0.991`, yet the apparent pilot varies by 0.030 ppm while `r`
varies by 0.132 ppm. Correcting by a ratio that moves 4.4× too far overshoots, and the
residual is what appears as degraded stability.

**2. `r` is frequency-dependent, which a single crystal cannot be.**

| measured at | `r` |
|---|---|
| 519 MHz (ch22) | **+28.2210 ppm** |
| 543 MHz (ch26) | **+27.1161 ppm** |
| difference | **+1.1049 ppm, stable to 0.0108 ppm** |

Same dongle, same crystal, blocks 25 s apart. One oscillator cannot have two clock errors.
A stable frequency-dependent offset is an **LO error**: the R820T2 PLL does not land exactly
on the requested frequency, and `rtlsdr_get_center_freq` reports what was asked for.

**3. And the drift in `r` is the INJECTOR's, not the dongle's.**

| | ch22 | ch26 |
|---|---|---|
| `corr(r, ts2phc freq correction)` | **−0.998** | **−0.998** |
| `corr(apparent pilot, ts2phc)` | +0.985 | +0.985 |
| drift in `r` over the run | +0.390 ppm | +0.370 ppm |
| drift in ts2phc's correction | −0.316 ppm | −0.312 ppm |
| drift in the apparent pilot | **−0.080 ppm** | **−0.080 ppm** |

`r` is very nearly a perfect inverse image of ts2phc's frequency correction. Meanwhile the
apparent pilot — which sees the dongle's clock and nothing else — drifted only 0.080 ppm.

**So the dongle drifted ~0.08 ppm and the comb drifted ~0.31 ppm.** The quantity I was
calling "the dongle's clock error" is dominated by the injector's own frequency behaviour.
Correcting a carrier by it injects the i210's uncorrected crystal drift into a measurement
that did not have it.

## ~~What this means~~ WITHDRAWN — see the correction at the top

~~**The comb's frequency is not reaching us GNSS-disciplined on this hardware.**~~ ts2phc keeps
PHC *time* correct — offsets ran 2–9 ns throughout — but the comb we receive carries the
drift that ts2phc is compensating for, rather than the compensated rate.

This contradicts `perout-not-on-disciplined-timebase`, which records that PEROUT frequency
mode *does* follow the frequency discipline. **That was measured on the i226/igc; this bench
is an i210/igb.** Whether the difference is the driver, the part, or something in how this
PEROUT was armed is not established here, and the mechanism should not be assumed from this
evidence alone — what is established is the correlation and the magnitudes.

## What survives from this run

- **Health, and the acquisition chain.** 100% usable blocks over hours; grid fits on 41
  lines with 0.003 ppm per-block standard error; the estimator validated to 0.06 mHz.
- **The uncorrected pilot data** is unaffected and stands on its own.
- **PN511 availability**: ch22 detected in 262/262 blocks (mean 14.6 σ, range 12.7–17.0);
  ch26 in 72/262 (mean 7.6 σ), which the pre-registered test will interpret.
- **The pedestal**, tracked per block: ch22 13.6 dB, ch26 22.7 dB over floor.

## The fix, and why it is not just a bug fix

A **difference formulation** removes fault 2 for free. Writing δ for the LO error,

    f_apparent = LO_actual + δ + (F − LO_actual)/r

so δ **cancels** in `f_pilot_apparent − f_comb_apparent`, and

    F_pilot = F_comb + (f_pilot_apparent − f_comb_apparent) · r

needs only a coarse `r`, because it multiplies a ~690 kHz difference rather than a 518 MHz
absolute: `r` known to 1 ppm leaves 0.69 Hz.

~~That does not fix fault 3.~~ **With fault 3 withdrawn, the difference formulation is
expected to be the whole fix**, and that is a testable prediction rather than a hope: if the
LO error was the cause, correcting via the difference form should turn the correction from
harmful into helpful. If it does not, something else is wrong and the attribution is still
open.

**Next:** store a comb-line frequency per block and re-run with the difference form.
