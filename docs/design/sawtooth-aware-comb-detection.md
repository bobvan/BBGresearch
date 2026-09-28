# Comb detection by the sub-tick sawtooth — the PHC's own quantisation as a spreading code

**2026-09-28, lead, from Bob's question:** *"Maybe there's another way to do comb detection: look for the PM created by the
occasional PHC adj step? Would it be hard to mistake for noise? Would it be hard to detect? What if adj is at or near one of
those places where there is no PM?"* Status: **TESTED 2026-09-28 — the ladder is there** (`docs/measurements/2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md`): satellites at exactly ±8000.0 Hz, −22 dBc at 10 MHz; M=1/M=2 split at 175 MHz; buried at 519 MHz as predicted; f_m = 8000.0 → adj = 0. The "recovers ch22 to within ~6 dB" prediction below is **withdrawn as mis-specified** (a plain fold is blind to a uniform displacement, so it never lost that power); the method's value is the fingerprint and the adj read. Confidence
tags: derived unless marked.

## The idea, in its strong form

Every PEROUT edge is truncated onto the i210's SYSTIM tick (8 ns, settled 2026-09-26): edge *k* lands at
`floor(k·T_edge/(1+adj) / 8 ns)·8 ns`. Given `adj`, the **entire edge sequence is predictable** — a Bresenham-like pattern
repeating every `1/f_m`, with `f_m = f_edge·frac(N/(1+adj))`, `N = T_edge/tick` (formula divides; positive adj speeds the
clock; ts2phc *prints* the negative of what it applies). Today's detectors fold the capture on the **nominal** grid and treat
that sawtooth as a nuisance (the "M-th sideband displaced by M·f_m" mechanism). The proposal inverts it: **fold on the
predicted irregular grid** — treat the sawtooth as a known spreading code and correlate against it.

## Bob's three questions

**Mistaken for noise?** No. (a) The pattern is deterministic and keyed to *our* servo's adj sequence; nothing off-air
phase-modulates itself in lockstep with our PHC, and a lone strong carrier — the failure mode behind every grid-detector
false positive so far — has no sawtooth at f_m at all. (b) At UHF the match is a knife-edge: 8 ns is 4.15 cycles at 519 MHz,
so a fold with the wrong adj decorrelates to nothing. That is a false-positive guard **and an adj estimator from the RF**,
independent of the servo log.

**Hard to detect?** Band-dependent, and the dependence is the finding:

| band | modulation index (8 ns × 2π·f) | the PM is… | sawtooth-blind fold |
|---|---|---|---|
| 1 MHz | 0.05 rad | invisible | fine — already works |
| 10 MHz | 0.5 rad | small sidebands | fine |
| 175 MHz | 8.8 rad | most of the signal | degraded (measured 23 dB on ch7 — still strong) |
| 519 MHz | 26 rad | **all of the signal** | sees only the leak onto the nominal grid |

Computationally trivial: build the predicted edge template at the capture rate, bandpass to the capture, correlate over t0
with one FFT, search adj coarse-to-fine (hundreds of trials). Receiver ε_scale separates from adj because ε_scale scales
time *linearly* while adj changes the truncation *pattern* (nonlinear) — a 1-D search each.

**At or near a null?** Nulls are where `N/(1+adj)` is an integer: **+64 ppm** (the `combnull` null) and then every ±512 ppm
— outside any servo's range. Our XOs sit around ±20 ppm, so we do not land there by accident (a future board could; `combnull`
flags it). *At* the null there is no PM, but the comb is then a **pure** comb on the scaled grid, so the plain fold is at its
best and its UHF blindness lifts. *Near* it (`f_m < 1/T_capture`) the sawtooth degenerates to a slow within-block ramp — a
slightly displaced pure comb with a snap-back — again fine for the plain fold. **The two detectors are complementary; run
both.** Neither is blind where the other is.

## Two cautions

- **Fit adj; do not read it from the log.** The exact pattern depends on how the i210 realises fractional adj (TIMINCA
  accumulator); Caleb's period-2 subharmonic (~0.27 ns) may be exactly that. So adj is a fitted parameter with the log as its
  prior, and the sign convention (printed = −applied) must be pinned in the code.
- **Deliberate dither is possible but costs time**: 10 ppb for one second is 10 ns, the whole gen-1 budget. The natural servo
  sequence (adj updates every second, tens of ppb) is free and sufficient; in free-run adj is constant and the pattern is fixed.

## Pre-registered prediction (testable on retained raw, no bench)

Survey's median 32 kHz fold on NewHat run1 (indoors, disciplined) scored **ch7 174.8 MHz 23.3 dB** and **ch22 518.8 MHz
5.6 dB** — "present, ~18 dB weaker at UHF". **Prediction:** a sawtooth-aware fold on the *same* ch22 blocks recovers a score
within ~6 dB of the ch7 one (less any genuine chain rolloff, which the pad step measures separately); the fitted adj agrees
with the ts2phc journal for that hour to ~0.1 ppm after the sign flip; and the fold with adj deliberately wrong by 1 ppm
(f_m off by ~60–125 Hz) drops to the sawtooth-blind score or below. If the score does **not** recover, the UHF deficit is
real (chain), not the detector — either answer closes an open item.

Who: Caleb (calibration remit; it is his "name the false-negative mechanism" item). Inputs: run1 raw on NewHat, the ts2phc
journal for 06:15–11:29Z 2026-09-27, `tools/uhfcombfold.py` as the sawtooth-blind baseline.
