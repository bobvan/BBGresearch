# The pad trade at UHF: neither setting lets us calibrate and receive at once

**Date:** 2026-09-17 · **Confidence:** measured · **Status:** resolves a pre-registered test,
and raises a harder problem

## The pre-registered test, answered

`2026-09-17-ch26-pn511-preregistered.md` predicted, before the pad was refitted: if the
comb's pedestal was the dominant cause of ch26 losing PN511, refitting the 30 dB pad should
restore it to **13–22 σ**; if ch26's own received level was the cause, it should stay near
**7.5 σ**.

| | no pad (6.2 h, 446 blocks) | **30 dB pad** (54 blocks) |
|---|---|---|
| **ch26 PN511** | **7.5 σ, 168/446 detecting** | **14.4 σ (13.0–15.6), 54/54** |
| ch26 pilot SNR | 45.7 dB | **50.4 dB** (+4.7) |
| ch26 pedestal | 22.6 dB over floor | **11.7 dB** (the pure-noise value) |
| ch22 PN511 | 14.5 σ, 447/447 | 18.7 σ, 54/54 |
| ch22 pilot SNR | 53.7 dB | 54.8 dB |

**14.4 σ, detecting in every block. The "restored" branch, and close to Survey's original
13.5 σ.** The pedestal fell 10.9 dB on ch26, back to the noise statistic.

So **the comb's broadband pedestal was costing a cheap node its ambiguity rung on the
weaker channel.** That is a real operational cost of running without the pad, measured
rather than argued, and the prediction was on record before the test.

## The harder problem: the comb does not survive the pad

The same blocks show what the pad costs:

| comb discriminant at UHF | no pad | 30 dB pad |
|---|---|---|
| ch22 (519 MHz) | 23.7 dB | **2.8 dB** |
| ch26 (543 MHz) | 17.1 dB | **9.2 dB** |

At 2.8 dB the comb is not usable. The grid fit degrades accordingly and the slope-derived
clock ratio becomes meaningless — **+2103 ppm with a standard deviation of 1366 ppm** on
ch22, against a true value near +0.1 ppm. That is not a marginal measurement, it is no
measurement.

**Note this is worse than the pad arm measured earlier the same day**, which gave a 15.7 dB
discriminant at 521 MHz. That run had the injector's **antenna port terminated**; this one
has a **real antenna fitted**. Ambient broadcast fills in between the comb lines and raises
the control, so the comb has to compete with the band rather than with receiver noise.
Terminated-port comb measurements overstate what a deployed node will see.

## So neither configuration works at UHF with a real antenna

- **No pad:** comb usable (23.7 dB), but the pedestal costs the weaker channel its PN511
  entirely and 4.7 dB of pilot SNR.
- **30 dB pad:** pilot and PN511 fully restored, but the comb is gone (2.8 dB) and the
  calibration it exists to provide cannot be made. Worse, it is not merely weak but
  **unstable** — the ch22 discriminant wanders 1.9–8.2 dB minute to minute against the
  ambient band.

**We have not yet found a setting that delivers both at UHF.** Every measurement to date has
had one or the other.

## The PPS is not the lever — tested, and it is a clean negative

The comb is not the only thing injected: the PPS runs through its own **3 dB** pad, ten
times less attenuation than the comb now has, and a 1 Hz pulse is broadband by construction.
If it were contributing to the noise the pilot is measured against, padding the *pulse*
would buy reception back without spending the comb. It had never been controlled for —
every leakage and pedestal measurement today switched the comb and left the PPS running in
both arms.

Switched off (SDP0 chan 0, restored from the recorded map; ts2phc takes its reference on
SDP2 as an input and is untouched), the between-line level moves by **−0.08, −0.12 and
−0.27 dB** across three tunings. **The PPS does not raise the UHF noise floor.** That lever
is closed.

### And a non-result worth recording, because it nearly became a result

The first run also showed the comb's on-grid level *rising* 5.6 dB when the PPS was switched
off (14.00 → 19.63 dB at 519 MHz), with the floor unmoved and the restore returning it to
13.81. That looks exactly like the pulse suppressing the comb — a real lever, and a
surprising one.

**A repeat inverted it**: 19.22 → 15.07 dB, the opposite sign. So there is no PPS effect on
the comb. What there is, is **instability**: the ch22 comb discriminant wanders between
**1.9 and 8.2 dB** across measurements minutes apart in this configuration, which is what
competing against a live ambient band looks like. The apparent effect was that wander
sampled twice.

This is the third surprising result today that did not survive its own repeat, and the only
reason it did not get written up as a finding is that it was repeated before being believed.

## What this says about the injector PCB

It is the strongest argument so far for a **settable** injection level, and it reverses a
lean I had taken earlier today toward a fixed pad chosen at build time.

The useful level is somewhere strictly between 0 and 30 dB of attenuation, it has to be
found empirically, and — because the ambient band differs by site and the pedestal competes
against *ambient* rather than against receiver noise — **it will differ from site to site.**
A fixed pad chosen on this bench would be wrong at the next one. That is precisely what a
digital step attenuator is for, and it is worth its place on the board on this evidence
rather than on the "headroom for a deficit" argument, which was withdrawn earlier today.

**Rough target for the next measurement:** something near 10–15 dB of pad should drop the
pedestal most of the way while leaving the comb 10 dB or more above the control. That is a
prediction to test, not a recommendation.

## RESOLVED the same evening: 13 dB is the setting

Bob fitted a **13 dB pad**, inside the 10–15 dB window predicted above before the test.

| | no pad | 30 dB pad | **13 dB pad** |
|---|---|---|---|
| ch22 PN511 | 14.5 σ | 18.7 σ | **18.3 σ, 13/13** |
| ch22 pilot | 53.7 dB | 54.8 dB | **54.7 dB** |
| ch22 comb discriminant | 23.7 dB | **2.8 dB** (unstable 1.9–8.2) | **14.5 dB (13.1–16.2), stable** |
| ch22 pedestal | 13.6 | 11.7 | **12.1** (noise value) |
| ch22 clock fit | — | **+2103 ppm, sd 1366** | **+0.043 ppm, sd 0.032** |

**13 dB delivers calibration and reception together at UHF**, which neither 0 nor 30 dB
could. The prediction was recorded before the pad was fitted, so it counts as a test.

### And it exposed a fit bug that had been hiding behind the pad

At 13 dB, ch26 still refused to give a clock reading — **despite a better comb discriminant
than ch22** (16.6 vs 14.5 dB). Lines found on both; the straight-line fit residual was
0.07 Hz on ch22 and **860.84 Hz** on ch26. The grid was wrong, not the peaks.

Cause: harmonic numbers were assigned per line as `round(f/32000)`. With the LO −14.8 kHz
off, every line lands at `n − 0.46` — **0.04 from flipping to n−1** — so one line pulled
~1.2 kHz by an ambient signal flips, and one flip among 41 wrecks the fit. Indexing off the
grid makes one rounding decision instead of 41:

| ch | residual before | after | clock after |
|---|---|---|---|
| 22 | 0.07 Hz | **0.06 Hz** | +0.0693 ppm |
| 26 | **860.84 Hz** | **0.03 Hz** | +0.0701 ppm |

Both channels now agree on the crystal to **0.0008 ppm**, 24 MHz apart through one dongle.

**The shape of the error is the lesson**: it presented as a property of ch26 and was a
coin flip landing badly on one of two channels — the same shape as the ch26 PN511 claim
withdrawn earlier the same day.

## What is not established

- One site, one antenna, one evening. The ambient band is the confounder and it is exactly
  what varies.
- The intermediate-pad setting is untested; the 10–15 dB figure is interpolation between two
  measured points, not a measurement.
- ch26's own received level also moved between runs (its pilot was 46.7 dB last night,
  45.7 dB without the pad, 50.4 dB with it), so the pad is not the only thing that changed
  across the day. The pre-registered comparison holds because both arms are from today, but
  the diurnal term is real and unmodelled.
