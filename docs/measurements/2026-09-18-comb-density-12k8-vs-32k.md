# A denser comb hurts, and the reason is the sidebands are a fixed frequency

**Date:** 2026-09-18 · **Question (Bob):** does a denser comb hurt the fit?
**Method:** the comb was moved 32 kHz → 12.8 kHz on SDP1, measured, and moved
back, with a baseline taken before and a verification after so drift could not
masquerade as the effect. **Instrument:** X310 BasicRX (LO-free), 4 MS/s, 524 ms
analysed, 3 blocks per point. **Confidence:** measured.

12.8 kHz was chosen because it is an unusually clean control: `f_m` is set by the
distance from the nearest TIMINCA null, and 12.8 kHz and 32 kHz **both have a null
at +64 ppm** with the crystal sitting at +28.8 ppm — so both give **f_m = 4400 Hz**
and the artefact is held constant while only the density changes.

## Result: it fails outright

| | 32 kHz baseline | **12.8 kHz** | 32 kHz restored |
|---|---|---|---|
| 50 MHz | resid 0.00060 Hz, disc 9.17 dB | **grid fit REFUSED** — measured 11965 Hz vs 12800 declared, 6.5% out | resid 0.00073, disc 10.36 |
| 59 MHz | resid 0.00127 Hz, disc 8.65 dB | **grid fit REFUSED** — measured 13632 Hz, 6.5% out | resid 0.00134, disc 8.13 |
| 80 MHz | resid 0.0033 Hz, disc 8.86 dB, ppm sd **0.0015** | resid 0.0093, disc **1.78 dB**, ppm sd **1791** | resid 0.0029, disc 8.75 |

Two of three frequencies could not be fitted at all. The third fitted its grid but
returned a clock ratio with a standard deviation of **1791 ppm** — a million times
worse than the 0.0015 ppm baseline — and a discriminant collapsed from 8.9 to
1.8 dB. `comb_guard()` caught both failures by refusing rather than folding a 6.5%
error into the fitted scale.

## Why: f_m is a fixed FREQUENCY, so a narrower comb gives it more room

`f_m = 125 MHz × (distance from the nearest null)` is **independent of the comb
frequency**. So the sidebands stay at 4407 Hz while the spacing shrinks, and as a
fraction of the spacing they grow:

| | sideband / spacing | 2nd harmonic lands at |
|---|---|---|
| 32 kHz | 4407/32000 = **13.8%** | +8814 Hz — still well short of the midpoint |
| 12.8 kHz | 4407/12800 = **34.4%** | 8814 → **−3986 Hz**, only 421 Hz from the −4407 sideband |

At 12.8 kHz the third harmonic (13221 Hz) aliases to **+421 Hz — right beside the
carrier**. The folded profile confirms it: at 50 MHz the strongest peak sits at
**+637 Hz, not at 0**, and the ten strongest peaks (−4964, −3700, −2164, −501,
+637, +1761, +2955, +3200, +3440, +6243 Hz) match neither the carrier nor any
harmonic of f_m. The modulation harmonics wrap inside the narrower spacing, pile
up on each other and on the midpoint control, and no clean line survives.

## Consequence: the comb should be HIGHER, not lower

This is the second independent argument pointing the same way.

1. **Null spacing.** Nulls sit every `8/per_ns`, so a lower comb frequency packs
   them closer and the crystal can never be far from one — and distance from a
   null *is* f_m. 3.2 kHz would force f_m down to 1200 Hz, a dither 3.7× slower
   and correspondingly harder to average away.
2. **Sideband crowding**, measured here.

Both favour 32 or 64 kHz over anything denser, and agree with the PHY-raster
argument already behind the PCB choice.

## A correction this test forced

An earlier note in this series proposed "change the comb frequency so the null is
reachable by TIMINCA". **That was wrong.** `adj` is not ours to choose — ts2phc
sets TIMINCA to whatever makes SYSTIM track GNSS, so it *equals the crystal's
error*. We can only pick a comb whose nulls sit near or far from where the crystal
already is, and with a free-running crystal we want to be **far**. A true null
needs the crystal steered to a target (Bob's external-frequency-control idea)
paired with an r = 0 comb at adj = 0.

## Chain state

Restored to 32 kHz and verified by re-measurement, not by assumption: all three
frequencies returned within scatter of the baseline, `lo_err` at 80 MHz reads
+4399.8 Hz against +4406.8 Hz before. Pin functions unchanged throughout
(SDP0 perout ch0, SDP1 perout ch1, SDP2 extts ch0, SDP3 none) and ts2phc stayed
active across both changes. Both `sdpout.py` runs reported
`1 s / period → INTEGER, an edge lands on every whole second`, so the epoch
argument held in both configurations.
