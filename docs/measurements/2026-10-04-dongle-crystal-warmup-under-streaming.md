# A dongle's crystal in the first ten minutes of streaming — the warm-up number `bbgsd`'s epoch needs

**2026-10-04 00:12:19–00:22:19Z, NewHat at FoB1 (attic), BBG0 (RTL-SDR Blog V3), direct-sampling Q branch at
5.000 MHz, 2.048 MS/s.** Survey. Confidence: **measured** unless marked. Tool: `tools/warmup_eps.py` — one open, 8 s
captures back-to-back (0.25 s settle, ~3 s of fitting between), `comb_scale.py`'s slope on each; the comb is the
GNSS-disciplined 32 kHz PEROUT on the L leg, so every change in its apparent spacing is the dongle's crystal. Took only
`rtl-BBG0`'s radiolock; no pin touched; servo untouched (tm2servo, phase −117 ns at start). The dongle had been
USB-powered but not streaming for 12 h 13 min (run10 ended 11:59Z) — **"cold" here means powered-idle, not
unplugged**; see the comparison with BBG1 below.

## Why

`bbgsd-capture-daemon.md` §8 R1 keeps the USB stream running across retunes and carries an epoch from a
watermark-carrying capture to a tuner-mode one by sample count at `f_s·(1+ε_scale)`. On run10's raw that passed for a
warm dongle (+15 ppb over a 105 s gap → 1.6 µs against the 15.6 µs comb half-cell) and failed 40 s after a cold open
(+176 ppb → 18 µs). run10 could not say how long "cold" lasts; this can.

## Result

55 captures over 599 s, 49–55 comb lines per fit, residuals ≤ 0.0054 Hz (≈ 2–3 ppb slope precision), ADC peak 0.35–0.47.

| t since open (s) | ε_scale (ppb) | lines | resid (Hz) |
|---|---|---|---|
| 1 | -212.1 | 52 | 0.0035 |
| 34 | -189.3 | 52 | 0.0047 |
| 67 | -175.3 | 54 | 0.0039 |
| 100 | -163.9 | 51 | 0.0034 |
| 134 | -171.8 | 52 | 0.0053 |
| 167 | -156.6 | 49 | 0.0020 |
| 200 | -134.1 | 52 | 0.0037 |
| 233 | -128.5 | 52 | 0.0030 |
| 266 | -137.7 | 53 | 0.0038 |
| 299 | -122.0 | 50 | 0.0018 |
| 333 | -115.5 | 51 | 0.0031 |
| 366 | -116.6 | 50 | 0.0026 |
| 399 | -117.3 | 54 | 0.0032 |
| 433 | -110.5 | 52 | 0.0020 |
| 466 | -114.7 | 52 | 0.0022 |
| 499 | -118.7 | 50 | 0.0022 |
| 532 | -95.1 | 51 | 0.0044 |
| 566 | -64.8 | 51 | 0.0021 |
| 599 | -76.2 | 50 | 0.0037 |


- **Total change +136 ppb in ten minutes** (−212 → −76 ppb) and **not settled**: an exponential fit gives
  τ ≈ 540 s toward ≈ −28 ppb (residual sd 10 ppb), but the run is barely longer than τ, so **τ is poorly constrained
  — read it as "5–10 minutes", not 540 s** (assumed form; the asymptote is extrapolated).
- **Drift rate** (local, over ~35 s): **~40 ppb/min in the first minute**, ~20 at 1–3 min, ~10 at 5 min — with
  **±20 ppb excursions between captures 11 s apart superimposed throughout** (e.g. +42 ppb/min at 500 s, −20 at 566 s),
  above the fit's 2–3 ppb precision and so real. The attic at FoB1 is the environment where the lead measured 5–20 min
  kicks on the i210's XO the same week (`2026-10-02-newhat-phc-servo-excursion-reference-cleared.md`); the dongle's
  crystal sits in the same air, and this is consistent with it, **not shown to be the same cause**.
- **Two dongles, two "colds" (derived):** BBG1 at FoB0 on run10's first cycle moved **+176 ppb in 105 s ≈ 100 ppb/min**
  — it had been plugged in that evening, i.e. unpowered-cold; BBG0 here, powered-idle for 12 h, started at 40 ppb/min.
  So the first-minute rate spans ~40–100 ppb/min depending on how cold, and the budget should assume the larger.

## What it means for the daemon (R1)

Over a **105 s** HF-to-UHF gap: 100 ppb/min → **17 µs**, outside the 15.6 µs half-cell (run10 cycle 0, measured);
40 ppb/min → **7 µs**, inside; after ~7 min (~10 ppb/min) → **1.8 µs**; warm (+15 ppb over the gap) → 1.6 µs.
So:

1. **Refresh the stream epoch at least every ~60 s for the first ~15 min after a stream opens** (100 ppb/min × 60 s
   = 6 µs, inside the half-cell with margin), then every cycle is enough. **The daemon must know when each stream
   opened** — the per-open `stream_epoch` record is not optional.
2. **Better: measure `ε_scale` on every watermark-carrying capture (it is free — the comb is in them) and propagate
   with the *measured* rate, not a constant.** 1.2 ppm uncorrected is 72 µs/min; the correction is the comb slope,
   every cycle.
3. **At FoB1 the ±20 ppb excursions set a floor** of ~2 µs on any epoch carried 105 s on an uncorrected crystal,
   warm or not; the per-capture slope removes most of it.

## Limits

One dongle, one environment, one open, ten minutes. τ and the asymptote are extrapolated. The excursions are not
separated from the attic's air by this run. A 30-minute repeat on both FoB1 dongles, and one on a lab dongle at FoB0,
would turn "5–10 minutes" into a number and "consistent with the attic" into a yes or a no.
