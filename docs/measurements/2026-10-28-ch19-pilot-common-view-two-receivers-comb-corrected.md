# Two receivers, two sites, one pilot: comb-corrected ch19 frequency agrees to 0.0 ± 3.4 ppb, from a 1.1 ppm raw disagreement

*Caleb, 2026-10-28. Reduction only: no bench time, nothing touched on either host. Data extracted read-only by the lead.
Confidence: measured (the agreement), derived (its interpretation), assumed where marked [A].*

## Why

The calibration paper's abstract claims results "across four SDRs". The X310, BBG0 and BBG1 have results. This adds
two more units from data the live pn511 arms already record. One ATSC pilot is read by two receivers of different models
at two sites, so the transmitter's own frequency cancels in their difference, and what is left is the calibration.

## Data

`gt ~/contobs_archive/ch19cv/`, the lead's extract with its README and script. sha256 (first 16 hex):
- `ch19cv-NewHat.csv` `8afd219210763ad0`
- `ch19cv-MadHat.csv` `29b6531f2ff04c3a`

| | NESDR1 | NANO1 |
|---|---|---|
| model | NooElec NESDR SMArt v5 (R820T) | NooElec NESDR Nano 3 (R820T2) |
| site / host | FoB1 / NewHat, U leg, 12 dB whip-side pad | FoB0 / MadHat, CM-3424 out 2 |
| arm | bbgld pn511, 30 s sessions | the same |
| ch19 tune / gain | 500.809440 MHz / 8.7 dB | 500.809440 MHz / 19.7 dB |
| sample-clock scale eps (comb fit at the 30.048 MHz tuner-mode epochs, ep0/ep1) | median **−545.6 ppb** | median **+573.0 ppb** |

**Window:** 2026-10-25 00:50Z (after NewHat's comb re-arm and U-pad change) to ~20:15Z 10-28.

**Gate:** exec_mode LOCKED, zero TP1 strays within ±60 s, epoch_ok on both arms. Gated sessions: NESDR1 4,536 of 10,617
(NewHat's ~3 h stray cycle) and NANO1 6,433 of 6,433. **Same-slot pairs** (start times within 15 s): **2,598**.

## Reduction (`tools/ch19cv_reduce.py`; selftest fires a pilot read through two clocks 1.1 ppm apart)

Per session, `f_corr = (fc_hz + pilot_bb_hz) · (1 − eps)`, with eps the session's own ep0/ep1 mean. The sign convention
is the code's: true rate = fs·(1 − eps). The LO and the baseband share one crystal, so one factor scales both.

**The sign is checked by the data itself:** the two eps values are opposite in sign and ±560 ppb in size. With the
correct sign the receivers converge to within 1.2 Hz of each other; with the wrong sign they would sit 1.1 ppm further
apart.

## Result

| quantity | NESDR1 − NANO1 |
|---|---|
| uncorrected, median per pair | **−557.5 Hz = −1114 ppb** |
| **comb-corrected, mean of 41 clean hourly medians** | **+0.01 ± 1.72 Hz (se) = 0.0 ± 3.4 ppb** |
| comb-corrected, median per pair | +1.51 Hz = +3.0 ppb |
| comb-corrected, sd of hourly medians | 11.0 Hz = **22 ppb** (range −19 to +20 Hz) |
| uncorrected, sd of hourly medians | 9.9 Hz = 20 ppb |

1. **The comb correction removes a 1114 ppb disagreement between two receivers to 0.0 ± 3.4 ppb.** That is the same
   form of result as the WWV +15 ppb external-truth test, but here the reference is a second calibrated receiver on the
   same transmitter, not a caesium carrier.
2. **It does NOT reduce the hour-to-hour scatter of the difference** (22 ppb corrected against 20 ppb uncorrected).
   Individually, the corrected hourly sd is 7.1 Hz (NESDR1) and 7.1 Hz (NANO1), against 12.3 and 3.0 Hz uncorrected.
   So the correction helps NESDR1, whose attic crystal wanders, and adds ~7 Hz (14 ppb) of hour-scale noise to NANO1,
   whose crystal is quiet. The two receivers' corrected wanders are uncorrelated (√2 × 7.1 ≈ 10 ≈ the 11 Hz difference
   sd), so the added noise is per-receiver, not the transmitter. Its source is **open**. Candidates are the ep0/ep1
   comb-fit noise (ep0 − ep1 sd 7.7 / 6.4 ppb per session) and an hour-scale bias in the epoch fits. It is consistent with
   the abstract's "correction adds noise at short τ" for a long-τ instrument.
3. **Both receivers see the pilot at −139 Hz (−278 ppb) from nominal**, NESDR1 −139.74 and NANO1 −138.54 Hz. That is
   common-mode and cancels in common view. It is either the transmitter's own offset or a tune intercept common to two
   R820T boards at the same fc with 28.8 MHz crystals [A]. **Not attributed**; `fc_hz` is the integer readback, not the
   realised PLL tune.

## Conditions that matter, and what this is not

- Two different R820T-family boards, so a deterministic PLL/DDC truncation is expected to be common and cancel. The
  near-zero difference is consistent with that but doesn't prove it [A].
- NewHat contributes only its LOCKED, stray-free hours, so the result covers 41 hours spread over 3.8 days, not a
  continuous run.
- This is a **frequency** result, not timing. It is a receiver-to-receiver consistency, not an external truth; the WWV
  result remains the external-truth test.
- For the paper it adds NESDR1 and NANO1 as units with a comb-corrected frequency result (claim register row S, the
  "four SDRs").
