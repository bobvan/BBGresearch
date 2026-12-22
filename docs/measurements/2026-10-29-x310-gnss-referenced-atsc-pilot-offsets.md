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

## Second and third epochs (2026-10-31): replication, and night-time co-channel DX

**Conditions.** The same script and settings (WBX slot A RX2 ← CM-3424 out 1 ← DB8e combined, 15 dB, 10 MS/s, 2 s, tune
edge + 3 MHz); the lead captured both under the usrp lock.
- **Night epoch,** ~03:06Z 10-31: 22/23 clean. ch17 overflowed three times and was re-taken clean at 03:18Z.
- **Day epoch,** 17:07Z 10-31: 23/23 clean.
- **Reference path:** **differs from 10-29.** Since 02:18Z 10-30 the X310's 10 MHz and PPS come through the BG7TBL
  distribution amp; the lead's pull test proved it passes through.
- **Readiness:** at 03:11Z the readiness check saw the latched PPS step by 1.00000003 s and 1.00000006 s and refused. It
  passed before both captures, and clock_source external / ref_locked read back true on every channel. Caleb's per-shot test
  in that minute (`2026-10-30-x310-basicrx-pps-delay-leg1.md`, *Leg 2 repeated…*, 10-31) found that no wander affected the
  captures, within its sensitivity [M].
- **Reduction:** rewritten from this page's method. It reproduces all 23 of the 10-29 offsets to ≤ 0.5 mHz (median 0.2 mHz).

**Replication [M].**
- **19 of 23** channels' pilots replicate night vs 10-29 to **≤ 0.43 Hz (≤ 0.78 ppb)**, median abs difference 0.095 Hz.
  ch19 reads −46.60 (−46.75), ch22 −602.25 (−601.97).
- The common-mode median is +0.003 Hz, so there is no reference shift through the amp at this level.

**The four that "moved" are mostly a second co-channel carrier taking the peak, not the station.** Each line was refined at the
same offset on all three epochs (dB over the local median at 0.5 Hz):

| ch | line | 10-29 eve | 10-31 night | 10-31 day | reading |
|---|---|---|---|---|---|
| 29 | pilot −40.3 | −40.343 Hz, 59.0 | −40.564, 56.1 | −40.555, 58.3 | pilot replicates (0.22 Hz) |
| 29 | second −3.5 | −3.462, 34.4 | −3.533, **59.1** | −3.938, 38.7 | strong at night only |
| 36 | pilot −65.1 | −65.066, 53.6 | −64.854, 43.8 | −65.924, 54.7 | pilot WEAKER at night (see below); ~1 Hz wander |
| 36 | second +25.5 | +25.496, 38.0 | +25.499, **50.1** | +25.460, 38.5 | strong at night only |
| 30 | pilot −63 | −62.873, 59.3 | −64.914, 59.1 | −65.768, 59.9 | **drifts ~ −1 Hz/day (~2 ppb/day)** |
| 30 | +86 | +85.770, 54.0 | +85.960, 54.2 | +85.933, 54.4 | steady in level and frequency: likely local |
| 15 | −6.0 | (16.3, noise) | −5.898, **49.8** | −9.104, 26.0 | strong at night only |
| 14 | −46.5 | (8.0, noise) | −46.619, **48.0** | −47.286, 23.3 | strong at night only; the 10-29 +16.8 Hz line is gone |

**A registered test of the DX hypothesis.**
- **The prediction:** registered at 03:36Z, before the day epoch was captured. If the four second lines are distant co-channel
  stations on night-time propagation, they should fall ≥ 10 dB by day while the pilots and the +86 Hz line stay within 3 dB.
- **Level, line-fall half: PASSED 4/4.** The four second lines fell 11.6–24.7 dB by day.
- **Level, hold half: 2/3 — ch36 FAILED.** ch29's pilot and ch30's +86 Hz line held within 3 dB. ch36's pilot read 10.9 dB
  lower at night, which the registered criterion counts as a failure. Separating the two parts (Caleb's question): ch36's
  local median rose only 2.6 dB at night, while the **pilot's absolute power fell ~7–9 dB** (27.0 → 19.8 → 28.6 dB, same gain
  and script). ch29's pilot (26.6 / 25.1 / 25.3) and ch30's +86 line (24.9 / 29.2 / 29.2) show no night dip. So the pilot
  itself weakened at night, possibly co-channel interference with the DX carrier ~90 Hz away (not tested). The DX reading
  for the second lines survives; the scoring says which half held.
- **A frequency sub-prediction FAILED 3/4.** It said the second lines would hold ≤ 0.3 Hz where still detectable; they shifted
  0.41, 0.67 and 3.2 Hz at daytime levels of 23–39 dB. A low-SNR ±10 Hz search catching a neighbour is possible but was not
  tested.
- **So [M]:** at FoB0 on the DB8e, at least four UHF slots (ch14, ch15, ch29, ch36) carry a co-channel carrier that is strong
  at night, up to 59 dB, and weak by day.
- **[A]:** these are distant stations. Their identities and stability are not established.
- **Consequence:** a pilot tracker that follows the strongest line in the window switches stations at dusk. Hold each station
  by frequency, and expect night-time co-channel interference on the UHF pilot class.

## Overnight series (2026-11-01): the DX hypothesis is only PARTLY supported

**Conditions.**
- Captures: the same script and settings; the lead ran nine slots, 03:07Z to 15:07Z 11-01, each 23/23 clean.
- Registration: a prediction registered at 02:20:27Z, before the first slot, scores the **seven pre-dawn slots** (03:07–12:07Z;
  local sunrise ≈ 12:22Z). The two dawn slots, 13:37 and 15:07Z, are unregistered.
- Method: as for the day test, each line refined at its offset (±10 Hz search); level in dB over the local median at 0.5 Hz;
  absolute power for the hold checks.

| prediction | result | verdict |
|---|---|---|
| DX line ≥ 40 dB in ≥ 5 of 7 slots | ch36 7/7; ch14 4/7; ch29 3/7; ch15 0/7 | ch36 PASS, ch15 FAIL, ch14 and ch29 neither |
| DX line ≥ its day level + 6 dB | ch36 7/7; ch14 7/7; ch29 2/7; ch15 0/7 | split |
| locals within 3 dB of their day absolute power in ≥ 6 of 7 | ch30 +86 Hz: 7/7; ch29 pilot: 5/7 | ch30 PASS; ch29 FAIL (in two slots the ±10 Hz search caught a line at −31 Hz, not the pilot) |
| ch36's pilot anti-correlated with its DX line | Spearman ρ −0.11 | sign passes, but ρ ≈ 0 is NO evidence for the co-channel mechanism |
| frequency: ch30's pilot moves < 1 Hz; DX lines hold ≤ 0.5 Hz where ≥ 40 dB | ch30 0.27 Hz; DX lines 0.03–0.07 Hz | PASS |

**Readings.**
- ch36's second line behaves as a night-time line: 47.5–58.0 dB all night, and down to 40.0 dB by 15:07Z. ch14's stays above its
  day level all night.
- ch29's is not a clean night line: 31–51 dB through the night and 46–48 dB at dawn.
- ch15's, at 49.8 dB on the 10-31 night, sat at 18–28 dB all of this night.
- So **[M]**: second co-channel carriers are real on these four slots, and their level varies by tens of dB **from hour to hour
  and night to night**. "Strong at night, weak by day" holds for ch36, partly for ch14, and not as a rule.
- **[A], PARTLY supported:** these are distant stations.
- **[M] At high SNR the second carriers are frequency-stable to ≤ 0.07 Hz over 9 h.** That replaces the 10-31 low-SNR 0.4–3.2 Hz
  sub-prediction failure as a characterisation of the carriers themselves.
- ch30's pilot reads −66.08 to −66.35 Hz overnight, after −65.77 at 17:07Z 10-31 and −62.87 on 10-29. It is still drifting,
  more slowly.
- ch36's 10-31 pilot dip remains unexplained (ρ ≈ 0 against its DX line).

## ch22 now: −304.9 ppb, after a +857.5 ppb step in its frequency (2026-11-04)

> ⚠ **AMENDED 2026-12-22 (Survey): "now" no longer holds. ch22 has stepped back to about −1194 ppb against GNSS [D]**:
> −1107 ± 16 ppb against the mean of ch19 and ch24, in 20 captures on TimeHat's Airspy Mini 2E794CD7 [M, one receiver]. The
> step-back date is unknown, between 11-04 and 12-22.
> `2026-12-22-timehat-station-census-baseline-fob0.md`, *The pilots' frequencies*. This section is kept as the 11-04 record.

**Where ch22 stands.** On 2026-11-04 15:40Z ch22's pilot (WLS-TV) reads **−158.02 Hz, −304.9 ppb from nominal**.
- **That is a change from every earlier observation in this record.** It read −589 Hz on 09-01 (the Carrier Audit) and
  −601.97 to −602.47 Hz (about −1161 ppb) on 10-29 and 10-31. So its frequency **stepped +444.46 Hz = +857.5 ppb** at some time
  between 10-31 17:07Z and 11-04 15:40Z, after two months at −1.13 to −1.16 ppm, drifting slowly (−1134 ppb on 09-01, −1149 on 09-26, −1161 on 10-29/31).
- **The step is the station's.** The other 20 pilots in the same capture moved a median of −0.13 Hz, and ch22's pilot level is
  unchanged at 62 dB over its local median. This looks like a transmitter re-reference event: a new or re-locked frequency
  standard at the exciter (inference; the cause is not observed).
- **ch22's PN511 field rate stepped with it.**
  - Fitting field times in each epoch's 0.1 s full-rate slice (4–5 field syncs), it moved from about −1162 to −303 ppb:
    **+859 ppb against the pilot's +857.5**.
  - So pilot and field share one reference ACROSS a re-reference event, a stronger test of that finding than agreement at one
    epoch.
  - This was registered before computing (FAIL decisively not met). The per-epoch PASS tolerance was narrowly missed in 3 of 16
    cells: the 10 ppb floor had been sized for 2 s captures and was inherited unchanged by 0.1 s slices. So the tracking is
    MEASURED and per-cell agreement at the 10 ppb level is not. Detail in the survey notes (ch22 step test).
- **For anyone using ch22 as a reference:** its −1.13 to −1.16 ppm was steady enough over two months to look like a property of
  the station, and it was not. A SigClock can step by ~1 ppm without warning, so a correction carried across a gap must be
  re-checked, which is exactly the case bbgnd's step detection exists for.

**Conditions of the 11-04 epoch.** The same script and settings as the 10-31 day epoch (the lead captured, 23/23 clean). It was
taken just after Bob re-mounted the DB8e about 18 inches higher at roughly the same orientation. Pilot levels moved −9.7 to +10.1 dB
per channel, mixed in sign: Willis-group median +1.5 dB, suburban median −0.5 dB, and no station lost.

## Caveats

- ~~One epoch per channel (two for ch19/ch24).~~ ⚠ *Three epochs from 2026-10-31 (section above).* Pilots move by tens of
  Hz over weeks (ch22: 6–14 Hz in a month), so a pair of epochs is a replication, not a stability.
- Single site (FoB0), single antenna (the DB8e).
- The X310 tune floor below 0.03 Hz is not characterised.
- Data: gt `~/survey_x310/x310p_20261029/`, `x310p_2tune/`, `x310p_20261031rep*/`, `x310p_20261031day/` and the nine
  `x310p_20261101_HHMM/` slots (narrowband 200 kS/s records, 0.1 s full-rate
  slices, JSON sidecars).
