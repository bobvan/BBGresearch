# RSPduo clock ratio and LO offset, measured against the injected comb

**Date:** 2026-09-18 · **Instrument:** SDRplay RSPduo 1905005D32, API 3.15,
`mode=ST`, Tuner 1 50 Ω, **IFGR 40 dB** (a gain *reduction*), RFGR 0, AGC off,
2.000 MS/s, 1.536 MHz anti-alias filter, on the injector RF chain (where BBG1
was). 2.2 s captured per block, first 2^20 samples (524 ms) analysed.
**Analysis:** `tools/rspclock.py`, importing `zp_spectrum`/`peak_at`/`clock_ratio`
from `combrun` **unchanged** — a receiver comparison is only a comparison if the
estimator is identical, so the only thing that differs from the dongle runs is
the radio. **Data:** `rspclock.jsonl` on NewHat. **Confidence:** measured.

## Headline

| | resolution on the sample clock |
|---|---|
| wall-clock arithmetic (elapsed time vs sample count) | ±2000 ppm |
| comb, **slope** of the two-parameter fit, 524 ms block | **0.035 ppm** |
| comb, **intercept** of the same fit, at 521 MHz | **0.004 ppm** |

The RSPduo has **no usable reference input** — it takes 24 MHz, which no
reference in this lab produces — and no hardware timestamps. The injected comb is
the only thing that can calibrate it, and it improves the best figure otherwise
available by **five hundred thousand times**.

## Sample-clock ratio: one answer at four frequencies

Five blocks at each centre, same tuning throughout each group:

| centre | clock error (ppm) | sd over 5 blocks | LO offset (Hz) | sd | fit resid (Hz) | discriminant |
|---|---|---|---|---|---|---|
| 10.000 MHz | −0.0415 | 0.0082 | **+0.9** | 0.0 | 0.001 | 20.5 dB |
| 80.000 MHz | −0.0309 | 0.0181 | **+4406.1** | 1.6 | 0.003 | 4.6 dB |
| 190.000 MHz | −0.0137 | 0.0144 | **+8820.0** | 1.9 | 0.010 | 7.3 dB |
| 521.000 MHz | −0.0553 | 0.0627 | **−14354.9** | 2.1 | 0.095 | 9.0 dB |

Pooled over all 20 blocks: **−0.035 ppm**, sd 0.035, range −0.138 to +0.006.

The point is not the value, it is that **there is one value across a 52:1 span of
RF**. The two-parameter fit is doing its job. Fitting `r` as the mean of
`n·32000/f` instead folds the LO offset into the clock and made the RTL-SDR read
+28.233 ppm at 519 MHz against +27.127 ppm at 543 MHz — one oscillator, two
answers. Nothing like that happens here.

## The LO offset is large, RF-dependent, and NOT a fractional error

+0.9 Hz at 10 MHz, +4406 Hz at 80 MHz, +8820 Hz at 190 MHz, −14355 Hz at
521 MHz. As a fraction of RF that is +0.09, +55076, +46421, −27553 ppb — nothing
like constant, so it is not the reference oscillator scaling the LO. It is the
synthesiser landing somewhere other than where it was asked, by a different
amount at each tuning.

It is also **highly repeatable within a tuning**: sd 1.6–2.1 Hz across five
blocks. So it is a correction, not noise — but a correction that must be
re-derived for every centre frequency. `getFrequency()` reports the request, not
the reality, exactly as `rtlsdr_get_center_freq` does.

The −14.4 kHz at 521 MHz is uncomfortably close to the RTL-SDR's −14.8 kHz, which
invites the worry that both are an artefact of the comb or the fitter rather than
of either receiver. They are not: an artefact of the analysis would be the same at
every RF, and this ranges from +0.9 Hz to −14.4 kHz across the four centres.

## Is there a tuning raster? No — and the first test that said "maybe" was confounded

Stepping 521.000 → 521.009 MHz in 1 kHz steps, the offset moved −24 Hz, which fits
"−2.5 Hz per kHz tuned" with a 1.9 Hz residual. It also fits "−24 Hz per minute"
with a 1.8 Hz residual, because **the sweep went up in frequency and forward in
time at once**: correlation between RF and time was +1.000, and the two
hypotheses are the same straight line. The test could not have distinguished them.

Repeating the identical sweep in **shuffled order** (correlation between RF and
time −0.066) separates them:

| model | slope | residual sd |
|---|---|---|
| vs time | **−12.6 Hz/min** | 3.65 Hz |
| vs RF tuned | −0.185 Hz/kHz | 5.27 Hz |
| both together | time −12.8 Hz/min, RF −0.275 Hz/kHz | 3.56 Hz |

Time carries it; adding RF improves the residual from 3.65 to 3.56 Hz, which is
nothing. **There is no tuning raster at 1 kHz granularity.** What there is, is
drift.

## The reference is drifting, and the comb watches it happen

Every group of blocks at 521 MHz shows the offset moving the same direction:

| run | span | drift |
|---|---|---|
| 4-frequency run, 5 blocks | 40 s | −7.6 Hz/min |
| monotonic sweep, 10 points | 57 s | −23.8 Hz/min |
| shuffled sweep, 10 points | 57 s | −12.8 Hz/min |

and the absolute value moved from −14353 Hz to −14400 Hz over the ~10 minutes of
the session. At 521 MHz, −12.8 Hz/min is **−0.025 ppm/min**, consistent with a
warm-up transient in a receiver that had just started capturing.

This is the case the technique exists for, stated as plainly as it can be: a
receiver with no reference input cannot know this is happening, and a one-time
factory or bench calibration would be wrong within minutes. The comb measures it
in every block, for free, alongside the signal being timed.

## Use the intercept, not the slope, to watch the oscillator

The two parameters of the same fit have very different sensitivity:

* the **slope** spans the comb, ±768 kHz of leverage → 0.035 ppm per 524 ms block;
* the **intercept** is anchored at the tuned RF, 521 MHz of leverage → 2 Hz,
  which is 0.004 ppm.

They are consistent, and the consistency is the useful part: the intercept bounds
the oscillator's block-to-block variation at ≤0.004 ppm, which proves the
0.035 ppm scatter in the slope is **estimator noise, not the oscillator**. So for
a receiver whose LO and sample clock share one reference — which the RSPduo's
single 24 MHz TCXO makes almost certain (*derived*, not measured) — the intercept
is roughly a 12× better probe of the reference at UHF, and better still higher up.
The fixed synthesiser error stays put per tuning while the oscillator term drifts,
so the two are separable over time.

## Secondary observations

* **Comb strength falls sharply above HF**: discriminant 20.5 dB at 10 MHz, then
  4.6 / 7.3 / 9.0 dB at 80 / 190 / 521 MHz, with the fit residual tracking it
  (0.001 → 0.095 Hz). 80 MHz being the *worst* is consistent with the injector's
  high-pass filter plus the 1/f comb envelope.
* **Both comb parities are present** at every centre, the weaker 4–15 dB below the
  stronger. The fitter picks the lower-residual parity, which happened to be odd
  at 10/80 MHz and even at 190/521 MHz; the label is relative to the grid index
  and should not be read as a property of the comb.
* The `interferer` field reports ~32000 Hz spacing at every centre — that is our
  own other parity, not a foreign comb.

## One bug of mine, corrected before any number above was believed

`fit_grid`'s line picker thresholds at `median + 12`, and `on_and_mid` subtracts a
median: **both are dB statements**. I first handed them linear magnitude. They did
not fail — a grid came back, the clock and LO numbers came back barely changed —
and the only visible symptom was a discriminant of **2612 dB**. Had the
discriminant not been printed, a wrong-units spectrum would have gone unnoticed.
Every number in this document is from the corrected path.

## Conditions

RSPduo 1905005D32 · `mode=ST` · Tuner 1 50 Ω · 2.000 MS/s · 1.536 MHz bandwidth ·
IFGR 40 dB · RFGR 0 · AGC off · CS16 native · 2.2 s captured, 524 ms analysed ·
32 kHz GNSS-disciplined comb on SDP1 · NewHat · `tools/rspclock.py` at this commit.
