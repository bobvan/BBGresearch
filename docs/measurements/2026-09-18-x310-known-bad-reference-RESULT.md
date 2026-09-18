# RESULT: comb+PPS recovers a reference we deliberately broke

**Pre-registered** at `2026-09-18-x310-known-bad-reference-preregistered.md`
(commit `e043ed1`), before any data. This reports against those predictions and
changes none of them. **Date:** 2026-09-18. **Instrument:** USRP X310 F4BF0A,
WBX-120 on RF A, RX2, gain 31.5 of 37.5 dB. **Chain:** 7 dB comb pad, Wilkinson
divider 3 (shared with BBG0). **Tuning:** 516.5 MHz, 4 MS/s, 524 ms analysed.
**Tool:** `tools/x310ref.py`. **Data:** `x310ref-pad7-v2.jsonl`.
**Confidence:** measured.

28 blocks, arms **alternating every block**, 24 usable — 4 rejected by the coarse
grid gate, none by hand.

## The three predictions

| | predicted | measured | |
|---|---|---|---|
| **[1]** uncorrected internal−external | ≈ +1.35 ppm (≈ +700 Hz) | **+690.31 Hz = +1.3318 ppm** | pass |
| **[2]** corrected arms agree | better than 0.05 ppm | **+1.65 Hz = +0.0032 ppm** | pass, 16× inside the threshold |
| **[3]** comb-derived ratio reports the error | ≈ 1.35 ppm | **1.3356 ppm**, sd 0.0221 | pass, 1.4% |

**Prediction 3 is the one that matters.** 1 and 2 could both be satisfied by a
method that merely regresses everything toward a common answer; 3 requires it to
report the *right magnitude* for an error whose size was established by other
means. It did, to 1.4%. The sign is negative in our convention because `r` is the
correction factor — the reciprocal of the apparent shift; the magnitudes agree.

Correcting improves agreement between the two arms by **418×**. The corrected
difference, +1.65 Hz against a pooled block-to-block sd of 9.59 Hz, is **0.17 σ** —
statistically indistinguishable from zero, so the residual is scatter and not a
floor we have hit.

**This is the control arm the project did not have.** Every earlier demonstration
removed an error we did not control; here the error was set on purpose, of known
size, and the comb measured it.

## The reference sensor is not evidence — now measured in both directions

`ref_locked` reads **true on internal and true on external**, tested directly. It
reports the internal PLL locked to whatever source is selected. An operator
following the obvious indicator cannot tell which state they are in. Worse, read
*immediately* after a source switch it returns **false** for about a second while
the PLL relocks — which on this day looked exactly like a missing reference and
cost a false alarm. Both states are captured in every row.

The X310 was found on `clock_source = internal` when it was plugged in. Nothing on
the host sets it.

## AN UNRESOLVED SYSTEMATIC, which this experiment does NOT settle

The differential result above is immune to it, because both arms share the fitter
and any common-mode bias cancels. The **absolute** numbers are not.

The comb-corrected ch22 pilot lands at **518,323,287 Hz**, which is **+13,846 Hz**
above the nominal 518,309,441 Hz. That is not credible for an ATSC pilot. The
cause is visible in one number: the anchor comb line's apparent frequency is
518,001,563.9 Hz, and

    518,001,563.9 / 32,000 = 16187.549

**0.549 of a spacing — very nearly a coin flip.** The anchor's harmonic number is
assigned by a single rounding of that, so the assignment is barely determined, and
the fitted LO offset (−14,436 Hz = −0.4405 spacings) is the same quantity seen
from the other side. An offset of −14.4 kHz and one of +17.6 kHz differ by exactly
one comb spacing and the fit cannot separate them.

Three facts that constrain it, and do not yet explain it:

* **The spacing is not in doubt.** The fit residual is 0.015–0.025 Hz over ~41
  lines, so the lines are evenly spaced to parts in 10⁹. Only the absolute
  position is ambiguous.
* **A spacing error cannot produce it.** To displace line 16188 by 14.4 kHz needs
  ε ≈ 27.9 ppm, while the slope measures the spacing to 4 ppb. The intercept says
  *constant frequency shift*, not scaling — which is what an LO offset looks like.
* **But the X310's LO is GNSS-disciplined**, so −14.4 kHz (= −28 ppm at
  516.5 MHz) cannot be a real LO error. And three different receivers — RTL-SDR
  (−14.8 kHz), RSPduo (−14.4 kHz) and now the X310 (−14.4 kHz) — report nearly
  the same value at UHF, while the RSPduo reads +0.9 Hz at 10 MHz. A shared value
  across three architectures is not a coincidence to wave away.

**Do not quote any absolute comb-referenced frequency at UHF until this is
resolved.** The clock ratio (slope) and every differential result are unaffected;
the anchor-referenced absolute frequency is.

### The decisive test, not yet run

Sweep the X310's requested frequency in small steps **in shuffled order** — the
design that broke the drift/RF confound in
`2026-09-18-rspduo-clock-and-lo.md` — and watch the fitted LO offset. If it
tracks the request in a sawtooth, it is a synthesiser tuning raster that
`get_rx_freq()` is not fully reporting, and the X310's GNSS-locked LO is innocent.
If it does not move, the offset belongs to the comb and the injector is where to
look. The X310 is the right instrument for this precisely because its reference is
known good.

## Conditions

X310 F4BF0A · WBX-120 RF A RX2 · gain 31.5/37.5 dB · `clock_source`/`time_source`
external and asserted per block · 4.000 MS/s · 516.5 MHz (tuned BELOW ch22 so the
fitted comb lines sit outside the occupied channel) · 524 ms analysed · anchor
stood off 10 comb lines from the pilot · 32 kHz GNSS-disciplined comb, 7 dB pad ·
NewHat · `tools/x310cap.py` and `tools/x310ref.py` at this commit.
