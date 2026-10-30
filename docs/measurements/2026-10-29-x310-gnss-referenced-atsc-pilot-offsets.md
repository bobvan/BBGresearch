# GNSS-referenced ATSC pilot offsets, UHF ch14–36, on the X310 (2026-10-29)

**Survey (measuring agent); the lead ran the captures under the usrp lock.** Confidence: **measured** unless marked. This is
the survey paper's *frequency trueness* row for the UHF ATSC pilot class, and the X310 truth behind the R820T tune-intercept
result in `2026-10-28-ch19-pilot-common-view-two-receivers-comb-corrected.md`.

## Conditions

| | |
|---|---|
| receiver | Ettus X310, WBX-120 daughterboard slot A, antenna port RX2 |
| feed | DB8e combined (DB4e1 re-aimed ~23:00Z 10-21) → Channel Master CM-3424 out 1 → RG-6, 4–5 m → RX2; no pad, no notch, nothing else on the X310 |
| reference | GNSSDO+ (SXT-D) 10 MHz and PPS; `clock_source` external, READ BACK; ref_locked 5/5; PPS-latched time ticking at 1 s |
| capture | 10 MS/s, fixed gain 15 dB (the WBX compresses above ~20 dB on this feed, 10-17), 2 s per channel; ADC peak 0.004–0.14 FS; 23/23 channels clean (ch28 and ch34 needed one retry each for a single overflow) |
| tune | the channel centre, edge + 3 MHz (two-tune check also at edge + 1 MHz, below) |
| times | full set 22:27Z 10-29; two-tune check 22:51Z 10-29, before the 02:18Z 10-30 change of the X310's reference path to a distribution amplifier |
| tool | `x310_pilot_cap.py` (MadHat `~/survey_x310`) |

**Method.**
- In RAM, each capture's pilot (channel edge + 309,440.559 Hz) is mixed to DC by the **realised** tune and averaged to 200 kS/s.
- The offset from nominal is the FFT peak (Hann, 0.5 Hz bins, parabolic interpolation), refined by a phase-slope fit over 40
  segments of the 2 s record.
- Pilot lines sit +37 to +62 dB over the local median at 0.5 Hz.
- Statistical precision is millihertz; the systematic floor is set by the X310 tune, checked below.

## Result: pilot offset from nominal

| ch | Hz | ppb | | ch | Hz | ppb |
|---|---|---|---|---|---|---|
| 14 | +16.84 | +35.8 | | 26 | +7.26 | +13.4 |
| 15 | +47.05 | +98.8 | | 27 | +26.96 | +49.2 |
| 16 | −9.95 | −20.6 | | 28 | +66.38 | +119.7 |
| 17 | −222.87 | −456.4 | | 29 | −40.34 | −72.0 |
| 18 | +11.73 | +23.7 | | 30 | −62.87 | −111.0 |
| 19 | −46.75 | −93.4 | | 31 | −109.92 | −192.1 |
| 20 | +29.73 | +58.7 | | 32 | −1.44 | −2.5 |
| 21 | −20.28 | −39.6 | | 33 | −12.63 | −21.6 |
| 22 | **−601.97** | **−1161.4** | | 34 | +2.08 | +3.5 |
| 23 | +3.31 | +6.3 | | 35 | −61.46 | −103.1 |
| 24 | −41.59 | −78.4 | | 36 | −65.07 | −108.0 |
| 25 | −237.60 | −443.0 | | | | |

**Spread:** 1.4 to 602 Hz, i.e. 2.5 to 1161 ppb. ch22, ch17 and ch25 are the outliers.

**GPS-locked exciters:** none can be claimed from this table. ch32, ch34 and ch23 sit within 1.4–3.3 Hz (3–6 ppb); a
"GPS-locked" (< 0.1 ppb) claim would need the X310's tune floor characterised at the 0.05 Hz level, which this run does not do.

## Checks

**Agreement with earlier, independent methods (ch22).** −601.97 Hz, against:
- −588.23 ± 4 Hz on the X310 (2026-09);
- −595.55 ± 2.99 Hz from a dongle read against the injected comb (2026-09-26, `2026-09-26-ch22-pilot-vs-comb-on-a-dongle.md`).
A 6–14 Hz change over a month is plausible transmitter drift [A].

**No tune-specific X310 residual (two-tune check, 22:51Z).**

| ch | fc = edge + 1 MHz | fc = edge + 3 MHz | full set (22:27Z) |
|---|---|---|---|
| 19 | −46.72 Hz | −46.69 Hz | −46.75 Hz |
| 24 | −41.36 Hz | −41.33 Hz | −41.59 Hz |

- Tune-invariant to 0.03 Hz across a 2 MHz LO move.
- Repeatable to ≤ 0.26 Hz over ~24 min (22:27Z to 22:51Z, the same evening).
- UHD reports the realised tune equal to the request at both tunes, i.e. the DSP absorbs the frac-N remainder; this
  invariance shows it does so at the 0.03 Hz level.

**ch14 and ch15 are real carriers on this receiver, not X310 intermod [D].**
- Every third-order product (2a − b, a + b − c) of the measured pilot offsets misses them by ≥ 8.8 Hz (ch14) and ≥ 1.5 Hz (ch15).
- A true product lands within millihertz at this precision. ~1.5 Hz near-misses are the base rate for ~130 candidates over ±600 Hz.
- Their identities are unknown; a TSID decode is impossible at their data SNR.
- Unrelated to the 10-22 BBG1 "ch14", which was that receiver's own overload (retracted the same day).

## What this changes

- **ch19's −139 Hz** common to two R820T dongles (comb-corrected, 10-28/29) is **−47 Hz transmitter + ≈ −92 Hz instrumental**.
  Survey's earlier [D] attribution of "≥ ~100 Hz to the transmitter", from code-derived intercepts, is **retracted**. With
  this X310 truth, Caleb measured the R820T tune intercept at −93 / −20 / −20 Hz at ch19 / ch24 / ch33, common to both boards
  to ~2 Hz and not monotone in frequency. The intercept must be measured per tune; it cannot be predicted from the driver
  arithmetic.
- **ch22 is not a nominal-frequency reference.** Its pilot is ≈ −1.16 ppm off. Any receiver crystal offset derived by
  assuming ch22 nominal is biased by that amount, and the dependent pages were amended 2026-10-29/30.
- **Paper (survey):** this is the UHF pilot class's *frequency trueness* row: offsets of 2.5–1161 ppb from nominal, at one
  epoch, against GNSS.

## Caveats

- One epoch per channel (two for ch19/ch24). Pilots move by tens of Hz over weeks (ch22: 6–14 Hz in a month), so this is a
  snapshot, not a stability.
- Single site (FoB0), single antenna (the DB8e).
- The X310 tune floor below 0.03 Hz is not characterised.
- Data: gt `~/survey_x310/x310p_20261029/` and `~/survey_x310/x310p_2tune/` (narrowband 200 kS/s records, 0.1 s full-rate
  slices, JSON sidecars).
