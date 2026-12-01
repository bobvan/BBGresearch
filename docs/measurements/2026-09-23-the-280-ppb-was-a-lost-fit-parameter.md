# The +280 ppb was a lost fit parameter — `wwvrun` implements half of a model established on 2026-09-11

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**Date:** 2026-09-23 · **Confidence:** the 2026-09-11 record is explicit; the numerical
consequence is derived and awaits a per-block validation run. · **This resolves the
+0.12 ppb / +280 ppb conflict that the PTTI abstract carries as its headline external-truth
claim.**

## The conflict

| | receiver | tune | n | corrected |
|---|---|---|---|---|
| 2026-09-11 | BBG2 | 10.300 MHz (per memory; **not in the doc**) | 8 | **+0.12 ppb** |
| 2026-09-21 | BBG0/BBG1 | 9.984 MHz | 460 / 94 | **+279.90 / +280.19 ppb** |
| 2026-09-23 | BBG0 | interleaved | 601 | +172 / +274 ppb |
| 2026-09-23 | **BBG2** | interleaved | 300 | **+169 / +282 ppb** |

A 2300× disagreement. Tune was excluded by the BBG0 interleaved run; **dongle identity was
excluded by BBG2 reading +169 ppb today on the unit that gave +0.12 ppb twelve days ago**,
with its crystal unchanged (3.6 ppm then, +3.59 measured now).

## The cause is the ANALYSIS, and it was written down on 2026-09-11

`2026-09-11-broadcast-timestamped-against-comb.md`, section *"Why two parameters, not one"*:

> The dongle's LO **and** its sample clock come from one cheap crystal, so its frequency axis
> is both offset and stretched:
>
>     f_true = A + B * f_baseband     A = the LO it ACTUALLY mixed by
>                                     B = R_true / R_reported
>
> Fitting only `B` — a pure scale through the origin, which assumes the DDC mixed by exactly
> the frequency requested — leaves a **3.7 Hz** residual on lines the PHC defines exactly.
> The RTL2832U programs its LO as a fraction of the crystal, and the measured LO came out
> **1199991.26 Hz against 1200000 requested, an error of −8.7 Hz**. No scale factor can
> absorb a constant offset.

**`wwvrun` fits only `B`.** It computes `corrected = apparent × r_clock`, which is a pure
scale through the origin — precisely the model the 09-11 work rejected, by name, after
measuring its residual.

So the +0.12 ppb and the +280 ppb are not two measurements of one quantity. **They are two
different estimators applied to the same phenomenon**, and the 2026-09-11 one is the correct
one. The abstract's external-truth claim rests on the two-parameter fit; the tool that has
produced every WWV number since does not implement it.

## This re-frames the intercept correction as a REGRESSION, not a novelty

The candidate demoted in `7991c74` —

```
  true = (reported − intercept) · r_clock
```

— is the two-parameter inversion. It is not an unvalidated new idea: **it is the method that
produced +0.12 ppb with n=8 and a 30 000× improvement, re-derived from `clock_ratio`'s own
docstring and then lost when `wwvrun` was written.**

Its BBG0 result is consistent with that history: **+13.4 and +14.3 ppb across two tunes,
spread 0.92 ppb**, against slope-only's 102 ppb of tune dependence.

**What remains genuinely open is smaller than the original conflict by 20×:** +14 ppb today
against +0.12 ppb on 09-11. That is an ordinary residual gap between two configurations, not
a contradiction.

## And the mechanism behind `A` is derivable

`librtlsdr`'s `rtlsdr_set_if_freq` programs the DDC NCO into a **22-bit** register (demod
`0x19`/`0x1a`/`0x1b`) as `if_freq = (f · 2²²) / xtal` with **integer** division, so the DDC
lands on a grid of `xtal / 2²² = 6.866455 Hz` at 28.8 MHz and the requested tune truncates
onto it:

| tune | computed truncation | BBG0 fitted intercept |
|---|---|---|
| 9.984 MHz | **2.655 Hz** | 2.604 Hz |
| 10.300 MHz | **1.526 Hz** | 1.573 Hz |
| difference | **1.129 Hz** | 1.031 Hz |

Measured carrier shift between tunes: **+1.133 Hz (BBG0)**, **+1.120 Hz (BBG2)** — agreeing
with the register arithmetic to ~10 mHz **on two units**. The 09-11 doc anticipated this in
words (*"programs its LO as a fraction of the crystal"*); this supplies the register width.

**It is a datasheet-level fact, not a fitted one:** deterministic, computable from the
requested frequency alone, and identical on every RTL2832 with a 28.8 MHz crystal.

### Why two units with DIFFERENT clocks was the decisive design

A rival term — the clock-scaled shift of band centre, `fc·(r−1)`, over the 316 kHz step —
predicts **−0.049 Hz on BBG0** and **+1.134 Hz on BBG2**. On BBG2 the two mechanisms are
degenerate to **5 mHz**: a BBG2-only experiment could not distinguish them. **Only BBG0
discriminates, and it selects the register.** Credit: the lead, for running both and for
finding the degeneracy.

## Validation still required before this is applied

**Prediction:** `intercept_hz − ddc_offset_hz` should be **constant across tunes on any one
unit**. Both are now recorded per block (`7991c74`); no earlier data carries either. One
short run on two units settles it, and if it fails the model is wrong.

Until then `err_corrected_ppb` keeps its historical slope-only definition and the candidate
rides alongside as `err_corrected_with_intercept_ppb`.

## ⚠ What the 2026-09-11 record does NOT contain

Checked by Survey and confirmed here: the measurement doc records **no antenna, no pad, no
splitter, and no tune**. "Tune 10.3 MHz" comes from a memory note, corroborated only
indirectly — the doc says the DDC "mixed nowhere near" the carrier, and a 10.000 MHz tune
would hit the half-spacing degeneracy and return zero lines, which n=8 valid fits rules out.

**So the abstract's headline external-truth number has no recorded conditions.** By this
project's own standing rule, that is not a result. It should either be reproduced under
recorded conditions before submission, or replaced by a figure whose conditions are written
down.

## Two other 09-11 findings that close open questions

- **Band-edge lines are untrustworthy, and it is documented**: dropping the two lowest lines
  took a fit residual from **2.02 Hz to 0.041 Hz** — 50× better from discarding 2 of 24
  points — because the window is an exact number of comb spacings wide and the injector's
  high-pass *inverts* the harmonic-to-fundamental ratio at the aliased bin. **This explains
  the 470× degradation measured on 2026-09-22 when `nlines` was raised from 41 to 67**: the
  added lines are the band-edge ones this doc had already condemned.
- **Jacobsen on a Hanning window is a rate-dependent systematic.** Switching to the
  Hanning-matched estimator took line residuals from 41–65 mHz to **0.2–6.8 mHz** and a
  two-rate disagreement from 63 mHz to 9 mHz. Independent support for the 2026-09-21
  correction that `peak_at` beats Jacobsen by ~34 000× on a stepped synthetic tone.
