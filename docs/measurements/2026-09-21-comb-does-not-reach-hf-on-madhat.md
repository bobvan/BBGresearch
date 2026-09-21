# ⛔ RETRACTED the same day: the comb DOES reach 10 MHz — it was a PEROUT phase bug, not the chain

> **The conclusion below is wrong and is retracted.** It attributed a missing HF comb to
> MadHat's RF path being ~17 dB worse than NewHat's. The cause was a **PEROUT
> falling-edge start bug**; the SDPs were re-armed with corrected phase at **08:18:20**,
> after these measurements were taken. Re-measured immediately afterwards, same pad,
> same chain, same dongle model:
>
> | frequency | before the fix (06:24) | after the fix (08:40) |
> |---|---|---|
> | 1.024 MHz | +12.90 dB, sd 9.38 | **+52.18 dB, sd 1.09** |
> | 9.984 MHz | **−0.16 dB**, sd 2.54 | **+25.09 dB**, sd 2.35 |
>
> **+25.09 dB at 10 MHz beats NewHat's +23.6 dB**, so the chain was never the problem and
> a WWV run on MadHat IS viable. The scatter also collapsed (sd 9.38 → 1.09 at 1 MHz),
> which is the tell that the earlier signal was a fragment of a mis-phased comb rather
> than a weak one.
>
> **What survives:** both gate defects found below are real and remain fixed — the gate
> now medians over 9 captures rather than betting a night on one, and `nl` is derived
> from Nyquist so the grid cannot clamp out-of-band points onto the edge bin. Those
> fixes are what made the before/after comparison trustworthy.
>
> **The lesson is mine:** I had four uncontrolled variables between NewHat and MadHat
> (pad, host, PPS presence, injector connectivity) and reached for a fifth explanation —
> path loss — without considering that the comb's own *generation* might be faulty. I
> was measuring the comb and never asked whether it was being emitted correctly.


**Date:** 2026-09-21 06:24–06:50 CDT · BBG0 direct sampling, 2.4 MS/s, 2^19 samples,
**13 dB comb pad** (swapped from 30 dB at ~20:45 on 2026-09-20), SDP0 and SDP1 both armed
· **Confidence:** measured, 12 captures per frequency.

## Result

| frequency | n | median discriminant | sd | range |
|---|---|---|---|---|
| **1.024 MHz** | 12 | **+12.90 dB** | 9.38 | +9.6 … +38.4 |
| **9.984 MHz** | 12 | **−0.16 dB** | 2.54 | −2.15 … +5.70 |

**The comb is unambiguously present at 1 MHz and is not detectable at 10 MHz.** Every one
of 12 captures at 1 MHz was positive; the 10 MHz distribution straddles zero.

Confirmed independently by the rival-grid test at 1 MHz, which picks 32 kHz over every
rival (+10.3 to +34.6 dB depending on capture), with 64 kHz at exactly 0.00 and 16 kHz
intermediate — the signature only a 32 kHz comb produces.

## This corrects last night's stand-down, which was right for the wrong reason

I stood the WWV run down on a single capture reading **+3.1 dB at 10 MHz**, describing it
as "the comb collapsed from +23.6 dB". That number sits **inside the single-capture
spread** of a distribution whose median is −0.16 dB. The decision was correct — a run
would have produced nothing — but the figure it rested on was not a measurement.

**A gate that bets a night on one capture is reading noise.** Fixed: the gate now takes
the **median of 9 captures** and requires a majority to be clean.

## Second defect found and fixed: the grid ran past Nyquist

The scorer used a fixed `nl = 40`, i.e. grid points to ±1.28 MHz against a ±1.2 MHz
Nyquist. Out-of-band points do not error — `argmin` **clamps** them onto the edge bin,
folding filter-rolloff samples into the median. Measured on one capture:

| nl | reach | discriminant |
|---|---|---|
| 37 (last in-band) | ±1184 kHz | **+15.17 dB** |
| 40 | ±1280 kHz | +12.87 |
| 45 | ±1440 kHz | +9.09 |

`nl` is now derived from Nyquist and the spacing rather than fixed.

## The pad is not the explanation, and the chain is

| | pad | 10 MHz discriminant |
|---|---|---|
| NewHat, 2026-09-20 morning | 7 dB | **+23.6 dB** |
| MadHat, 2026-09-20 night | 30 dB | +3.1 (single capture, ≈ noise) |
| MadHat, 2026-09-21 morning | **13 dB** | **−0.16** (median of 12) |

Six dB of pad cannot account for ~24 dB. **MadHat's HF path is roughly 17 dB worse than
NewHat's at 10 MHz**, and adding 17 dB of comb (30 → 13 dB pad) did not recover it.

This is *not* the "injector not connected" hypothesis: the comb is strong at 1 MHz, so
the injector is plainly in the RF path. The 1/f envelope predicts ~20 dB of fall from
1 MHz to 10 MHz, and +12.9 dB at 1 MHz less ~20 dB lands near the ~0 dB observed — so
the observation is consistent with the comb simply running out of envelope on this chain,
where NewHat's had ~17 dB more to spend.

## Consequence

**A WWV comb-calibration run on MadHat is not viable as the chain stands**, at any pad —
the shortfall is ~20 dB and the pad has ~13 dB left in it. What would change it: more
comb drive at HF, a lower-loss HF path, or moving the measurement back to a chain like
NewHat's. **The ~40× block-length question therefore remains open and now needs a chain
fix before a night is worth spending.**
