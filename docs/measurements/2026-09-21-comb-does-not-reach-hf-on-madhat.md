# The comb does not reach 10 MHz on MadHat — and last night's gate read one capture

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
