# High-pass vs 7 dB flat pad: the high-pass wins AT UHF and destroys HF — **neither** makes ch26 usable

**Date:** 2026-09-20 · Arm A 11:54–12:57, arm B 13:09–14:16 CDT, one hardware swap
between · RTL-SDR BBG0, 2.4 MS/s, 2^18 samples, ch26 measurement / ch22 control, 25 s
cadence, comb-off brackets at **both ends of each arm** · 168 records per arm, **336
total, 100% clean** · **Confidence:** measured.

## The headline, and the part that matters most

**The high-pass delivers more comb AND costs less desense — it dominates the flat pad.
But ch26 detected 0 of 330 slots in arm A and 0 of 333 in arm B.** Neither
configuration leaves ch26 usable while the comb is on. The A/B picks a winner between
two configurations that both fail the test's own criterion (ch26 above ~12 σ).

## What the high-pass bought

| | arm A (7 dB flat) | arm B (high-pass, no pad) | change |
|---|---|---|---|
| ch26 comb discriminant | 16.2 dB | **17.7 dB** | **+1.5 dB** |
| ch22 comb discriminant | 10.8 dB | **17.4 dB** | **+6.7 dB** |

Unambiguous: the discriminant is a within-block ratio measured comb-on in both arms, so
it carries no between-arm confound. This reproduces the +25.6 dB filter result in the
direction it predicted.

## What it cost — and why the obvious statistic is the wrong one

**The comb-off reference moved between arms**: ch26 went 10.41 → 9.00 σ and its floor
14.2 → 16.9 dB, with the comb *off* in both. Conditions were not identical across the
swap. That matters because the naive statistic inherits it:

| statistic | arm A | arm B | change | trustworthy? |
|---|---|---|---|---|
| σ difference (comb off − on) | +4.94 | +3.90 | −1.04 σ | **no** — the reference itself moved −1.41 σ, more than the claimed effect |
| σ ratio (fraction retained) | 0.525 | 0.566 | +0.041 | scale-free, agrees |
| **noise-floor rise, dB** | **+4.78** | **+3.69** | **−1.09 dB** | **yes** — desense *is* a floor rise, measured within each arm |
| ch22 control floor rise | +0.15 | +0.75 | both ≈0 | control holds |

All three agree in direction. The floor rise is the one to quote: it is the physical
quantity compression produces, it is in dB, and it is referenced to each arm's own
comb-off floor.

**Honest limit on the desense half.** Within arm B the comb-off floor drifted 1.7 dB
(15.8 → 17.5 dB) across the hour, so a median-referenced floor rise carries roughly
±0.85 dB of drift uncertainty — against a 1.09 dB effect. **The desense improvement is
suggestive, not decisive.** The comb gain is decisive; the desense gain is not.

That asymmetry is enough to decide the configuration anyway: the high-pass is **clearly
better on comb reach and at worst neutral on desense**, so it dominates. It is not
enough to claim a measured desense improvement of 1.09 dB.

## What this does NOT settle

**ch26 remains unusable with the comb on in both arms** — 0/330 and 0/333 slots. The
original question was whether 7 dB was too hot; the answer is that the high-pass is
better and still not good enough. So the choice is not "flat pad vs high-pass" but
whether any comb-on configuration permits UHF signal work at this injection level.

**The untested configuration is high-pass PLUS a pad**, which keeps the spectral shaping
while lowering total drive. Nothing here measures it, and it is the obvious next
experiment: the filter supplies the shape, the pad supplies the level, and they are
independent knobs that have only ever been tested as alternatives.

## Method notes worth reusing

* **Bracketing both ends was Bob's call and it is what exposed the confound.** A
  start-only bracket — `desense7`'s native behaviour — would have hidden both the
  within-arm 1.7 dB drift and the between-arm reference shift, and the −1.04 σ figure
  would have been quoted as the result.
* **Obtained without modifying the tool**, via a second invocation with `--hours 0
  --comb-off-blocks 6` tagged by `--config`.
* **336/336 captures clean**, against 27/150 on 2026-09-19 with the pre-fix
  `rtldirect`. Both arms ran on the repaired capture path.


## ⛔ CORRECTION, same day — "dominates" is WRONG, it is a BAND TRADE

Bob asked whether the filter's cutoff is itself a cost. **It is, and it invalidates the
word "dominates" above.** This A/B measured **only ch22 and ch26, both UHF**, so it is
structurally blind to what the filter does below its corner.

Measured response (`2026-09-16-highpass-filter-measured.md`, SOLT-calibrated):
**−3 dB at 89.8 MHz, −20 dB at 40.3 MHz, −40 dB at 16.7 MHz**, stopband below 100 MHz
≥ 55 dB (instrument-limited).

Every HF/MF measurement this project makes sits deep in that stopband:

| work | frequency | comb discriminant with the 7 dB pad | with the high-pass |
|---|---|---|---|
| WWV comb calibration | 2.5 / 5 / **9.984 MHz** | **+23.6 dB** | ≤ −16 dB — **gone** |
| Survey's AM census | 0.53–1.7 MHz | **+33.4 dB** | ≤ −7 dB, and deeper — **gone** |

**So the high-pass buys +1.5 dB of UHF comb and −1.09 dB of UHF desense by giving up
the comb below ~40 MHz entirely.** That is a band-selective trade, not a dominant
option, and the correct conclusion is that **the filter must be switchable per campaign
rather than fitted permanently.** With it in the line, the WWV calibration and the AM
census cannot run at all.

The A/B's UHF conclusions stand. The word "dominates" does not, and it was reached by
measuring only the band the filter favours — the same shape of error as a decision rule
that cannot return one of its verdicts (`selecting-on-a-two-cause-statistic`).

### Pad sizing for a third arm, if the bench is committed to UHF

From arm B's measured +3.69 dB floor rise (P_comb/N = 1.34):

| pad | predicted ch26 floor rise | ch26 discriminant |
|---|---|---|
| 0 dB | 3.69 dB | 17.7 dB |
| 3 dB | 2.23 dB | 14.7 dB |
| **6 dB** | **1.26 dB** | **11.7 dB** |
| 10 dB | 0.55 dB | 7.7 dB |

**6 dB** is the recommended first trial: it removes two thirds of the desense while
keeping the discriminant near 12 dB. Note the discriminant column is a warning, not a
limit — the usable-comb floor in `injector-level-budget` is ~20 dB per *line*, and
discriminant is not line SNR.
