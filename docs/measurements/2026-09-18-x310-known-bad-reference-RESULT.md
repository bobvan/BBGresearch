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

### RESULT of the decisive test: there is no tuning raster

Run 2026-09-18, `tools/x310raster.py`. 49 points, deltas from ±1 Hz to ±100 kHz
in **shuffled order**, with the base frequency re-measured every four points so
drift is measured rather than assumed. 49/49 usable.

```
  DRIFT, from the base points ALONE: +12.50 Hz/min (scatter about it 5.67 Hz)
  d(lo_err) / d(request) = +0.0098      (-1 = LO stuck on a raster; 0 = LO tracks)
```

**+0.0098, not −1.** Move the request by a full comb spacing and the fitted offset
does not follow. `get_rx_freq()` returns the request exactly at every point. Per
delta, once drift is removed, every step from ±50 Hz to ±64 kHz gives a ratio of
0.000 to 0.04; the ±1 to ±20 Hz points scatter by ±5–10 Hz, which is the
measurement noise (5.67 Hz) and carries no information either way. Two outliers of
38 — the −64 kHz and +100 kHz points, +4354 and +6389 Hz — are not multiples of a
spacing and are unexplained; they do not change the slope.

**So the X310's LO tracks where it is told, and the offset is not a synthesiser
raster.** Combined with the reference being GNSS-disciplined, the tuning path is
exonerated.

### A second, independent argument from the same run

The base points — one frequency, measured eleven times across the run — drift at
**+12.50 Hz/min**, which at 516.5 MHz is **+0.024 ppm/min**. A GNSS-disciplined
reference does not drift at 1.5 ppm/hour. So whatever is drifting, it is not the
X310's reference either.

Both arguments point the same way: **away from the receiver, toward the comb or
the analysis.** Note that this morning's RSPduo run measured −12.8 Hz/min at
521 MHz — the same magnitude, the opposite sign, hours apart on a different
receiver. Suggestive, but two points is not a pattern and the sign disagrees.

### What separates the last two candidates — and the instrument is already here

At one tuning the fit determines the offset only **modulo one comb spacing**:
−14,580 Hz and +17,420 Hz are the same measurement. So a real comb offset and a
harmonic-numbering artefact cannot be told apart at UHF from this data.

**The BasicRX on the X310's slot B settles it by construction.** It is LO-free —
no mixer, no synthesiser, straight to the ADC — so the LO-offset term *cannot
exist*. If `lo_err` still reads non-zero there, the offset lives in the comb or in
the analysis and every receiver is exonerated at once. If it reads zero, the
tuning path is implicated after all and the two arguments above are wrong.

It also covers DC–250 MHz, bracketing the 10 MHz point where the RSPduo read
**+0.9 Hz** — so one board, one clock, one analysis can measure the offset where
it is negligible and where it is large. It has hardware timestamps too
([the two-rate separation on BasicRX](2026-09-11-two-rate-basicrx.md)).

Requires moving the feed from RF A RX2 to RF B RX2. Nothing else changes.



## Conditions

X310 F4BF0A · WBX-120 RF A RX2 · gain 31.5/37.5 dB · `clock_source`/`time_source`
external and asserted per block · 4.000 MS/s · 516.5 MHz (tuned BELOW ch22 so the
fitted comb lines sit outside the occupied channel) · 524 ms analysed · anchor
stood off 10 comb lines from the pilot · 32 kHz GNSS-disciplined comb, 7 dB pad ·
NewHat · `tools/x310cap.py` and `tools/x310ref.py` at this commit.
