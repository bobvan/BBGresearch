# FoB0–FoB1 common-view stability from bbgnd's pn511 cache

**2026-10-11 · the lead · MEASURED (post-processing only) · interactive page:
https://claude.ai/artifact/153KAy7hK7Y2H14LzdK8Ci**

## What was measured

bbgnd's cache on gt (`~/.cache/bbgnd/{NewHat,MadHat}-obs-rtcm.csv`) holds every pn511 session from both clocks.

- **Span:** 10-08 20:48Z → 10-11 01:55Z, ~53 h. It starts after the callback-timed sample-0 fix and NANO1's real
  antenna. It ends at NewHat's glitch-correction deploy, which steps NewHat's PHC ~7 ns.
- **Series:** for each channel, **D = y_NewHat − y_MadHat** per 240 s slot.
- **D includes:** NewHat's PHC − MadHat's PHC, plus per-site receive terms, plus a geometry constant.
- **D is not a free-running clock.** Both PHCs are GNSS-steered, so the deviations are **link noise plus the
  difference between the two GNSS servos** (Caleb).

## Results

| series | ADEV 240 s | TDEV 240 s | TDEV ~1 h | TDEV ~6 h | ADEV ~15 h |
|---|---|---|---|---|---|
| ch19 | 4.5e−10 | 63 ns | 22 ns | 21 ns | 2.7e−12 |
| ch33 | 1.0e−9 | 144 ns | 53 ns | 59 ns | 6.0e−12 |
| inverse-variance weighted (0.84 ch19) | 5.1e−10 | 70 ns | 26 ns | 27 ns | 3.1e−12 |

- **ADEV** falls roughly as 1/τ, i.e. white phase noise.
- **ch19's TDEV** levels off at **~20–25 ns** from about 1 h.

## Method

- **Station drift.** MadHat's sessions start 15 s late at :00, :20 and :40, so each station's drift times the
  start-time difference must be removed. That uses the **unaliased** rate: +92.85 ns/s on ch19 and +22.82 ns/s on ch33,
  on which the two sites agree to 0.07 ns/s. It is chosen as the alias that flattens D; the wrong one adds 911 ns per
  late session (CLAUDE.md, *fit a RATE from a WRAPPED observable*).
- **Unwrapping.** D is unwrapped slot to slot; no step exceeds a quarter cell (0 of 514 per channel).
- **Estimators.** ADEV (overlapping) and TDEV (from m-averaged phases) skip any term that touches a missing slot.
- **Code:** `tools/cvdev.py`.

## ch24: excluded here, but NOT because the sites see different clocks (⚠ CORRECTED 2026-10-11, Survey)

**The original claim, kept for the record.** The two sites see different ch24 drift (+13.2 against −9.8 ns/s) and no
alias flattens D, *"so FoB0 and FoB1 are timing different ch24 clocks"*.

**That inference is RETRACTED.** Survey measured it from the same logs (`2026-10-11-rf24-reference-switches-between-two-states.md`
on docs/run6):
- ch24 is **one transmitter** whose reference **switches between two states**, at ~−90 and ~+10 ppb. station_rate is
  bimodal at both sites.
- In 569 shared slots both sites are in the same state **93 %** of the time (51 % if independent), in runs of hours.
- The pilot steps with it, by ~+50 Hz at both sites.

My per-site medians were the two modes in different proportions; comparing medians of a bimodal mixture is the error.
ch24 should rejoin the common view once it is **segmented by state**: the pilot frequency is a clean per-session state
detector, ±10 Hz MAD against a 50 Hz step. Until then it is left out of these curves.

## Caveats

- **Uncorrected glitch.** NewHat's EXTINT glitch (two populations 16 ns apart) was uncorrected in this span, which
  inflates short-τ noise.
- **Restarts.** No step is visible at the 10-10 03:03–03:16Z bbgld restarts, but ~100 ns per-session noise hides
  anything under ~50 ns.
- **Smoothing (checked by Caleb): none.** `bbgad_pn511` builds y with the session's own ep0 ε (`fse = fs*(1 - eps)`,
  one 2 s fit). Only bbgnd's solver loads the smoothed series, and cvdev does not. τ < 1 h is therefore not biased low.
- **Part of the ch19/ch33 difference is the arm's ε placement (DERIVED, Caleb).** A ~5 ppb per-fit ε error scales with
  each segment's offset from ep0: ch19 starts ~2.7 s in, giving ~19 ns in D; ch33 starts ~7.5 s in, giving ~53 ns in D.
  - ⚠ **Corrected the same night (Caleb): this is a SMALL part of ch33's excess.** In quadrature it is only ~1/7 of
    ch33's 144 ns variance at 240 s (53² against 144²), so the excess is mostly something else: weaker detection,
    multipath, or the channel's own fit.
  - **Deployed** as the ep0/ep1 mean (deploy/2026-10-11a, 02:24Z). It should cut placement noise ~30 %, so 63 → ~62 ns
    and 144 → ~139 ns. A null on the re-run is therefore expected, not a failed fix.
  - It is the same fix as the closure-noise item.
