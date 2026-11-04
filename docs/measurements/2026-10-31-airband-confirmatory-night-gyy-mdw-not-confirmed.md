# Airband confirmatory night on BBG1's dipole: GYY and MDW AM NOT confirmed; GYY shows voice-correlated PM post hoc (2026-10-31)

**Survey (measuring agent).** Confidence: **measured** for the registered verdicts; everything under *Post hoc* is
**exploratory** and marked so. This night was run to test, under a rule frozen before the data was read, the post-hoc reading of
`2026-10-29-airband-atis-awos-two-nights-on-bbg1.md`: that GYY and MDW are continuous ATIS AM carriers. **That reading is not
confirmed.** A follow-up statistic found something the registered one could not see: GYY's carrier, as received, carries
strong voice-correlated modulation whose phase rotates from AM to PM-dominated over the night. Whether the rotation comes from
the transmitter or our receiver is open.

> ⚠ **UPDATED 2026-11-01:** the post-hoc GYY reading below is now **MEASURED** under a rule frozen before its night, with a
> rotation-invariant statistic (`2026-11-01-airband-v4-gyy-voice-carrier-observed-gain-step.md`; p ≈ 2e−102). A gain step
> there finds most of GYY's PM gain-invariant (≈ 0.4–0.5 of β/m), with a small resolved receiver-sign term. The origin is still
> open. This page's registered verdicts are unchanged.


> ⚠ **CORRECTED 2026-11-04: the channel list was wrong for four of eleven airports, including "GYY".** This page's frequencies came
> from ourairports.com and were never checked against FAA data before the campaign. Checked on 2026-11-04 against AirNav (FAA
> information effective 2026-10-29), see `docs/design/airband-voice-weather-survey-plan.md` §2:
> - GYY's D-ATIS / AWOS-3PT is **134.575**, not 120.625.
> - DPA's ATIS is **132.075**, not 124.800.
> - LOT's D-ATIS / AWOS-3PT is **126.675**, not 118.525.
> - IGQ's AWOS-3PT is **124.925**, not 119.275.
>
> So:
> - **every "GYY" below means the carrier at 120.625 MHz, whose identity is now OPEN**. The measurements of that carrier stand;
>   the name does not.
> - The "DPA", "LOT" and "IGQ" rows test frequencies that are not those services.
> - The other seven channels were right.
> - A post-hoc look at the correct frequencies, on the retained raw samples, is in the survey notes (exploratory). DPA 132.075
>   shows a strong but unsteady line (30.6 dB median, offset sd 622 Hz over 32 captures). It gets a dedicated registered night.

## Conditions

| | |
|---|---|
| receiver | **BBG1** (RTL-SDR Blog V3, R820T, tuner mode), TimeHat |
| antenna | **1.14 m VHF dipole**, direct (Bob's claim; same as 10-29), no pad, no injector |
| capture | nightscan, the same 8 tunes as 10-29 (7 airband + ATSC ch22 control), **gain 29.7 dB**, 2²² samples at 2.048 MS/s (**0.49 Hz** bins), **period 120 s**, raw every cycle |
| span | 02:46–13:00Z 10-31, **306 cycles × 8 = 2,448 captures**, all 8/8; ended at its deadline |
| operating point | ADC peak 0.12–0.35, clip 0; ADC rms −34 to −33 dBFS on GYY's tune |
| control | ATSC ch22 pilot alive in 306/306 cycles, median 61.7 dB |
| BBG1 scale | ≈ −1 ppm (ch9/ch10/ch22-corrected, 10-29); not applied, since offsets are only compared within BBG1 |

**Pre-registration.** `tools/airbandcarriers3.py` (v3), sha256 `ecc9f47d5eda39a620a3c059b3782454e4d8ed94b7d2dfacfc3754c5c0076acc`.
- It imports v1 `52dcb2ae…` and v2 `0ecde907…`, unchanged.
- It was frozen at **02:58:13Z**, 12 minutes into the capture. Before that, only the operating point and the ch22 control had been
  looked at.
- Its hash went to the lead and Caleb before any airband channel was read.
- The design follows Caleb's review of v2 and his pre-freeze critique.
- One pre-read amendment was registered at 02:59:01Z (below).
- Every hash was re-verified before the analysis ran.
- Captures were streamed from TimeHat into memory; nothing raw was written on the analysis host.

**The v3 rule, per channel over the night:**
- (a) a capture's line is ≥ +15 dB over the local median.
- (b) (a) holds in ≥ 50 % of captures.
- **Dominant cluster:**
  - The centre is the (a)-offset with the most (a)-offsets within ±50 Hz of it.
  - Members are the captures within ±50 Hz of the centre.
  - The cluster is dominant iff it holds ≥ 60 % of the (a) captures.
  - W = 50 Hz was set on the 10-29 night as training data: GYY's line drifts, member sd 13 Hz, so ±25 Hz held only 52 %.
- (c) member offset sd < 50 Hz.
- **Z3 and the null:** Z3 = Z / S. Z is v2's coherent statistic, Re of q = X(fc+f)X(fc−f)X\*(fc)²/abs(X(fc))², accumulated over the members. S is the sd of the same statistic built from **mismatched** sidebands, X(fc+f)X(fc−f−J), with J ∈ {8, 13, 21, 34} bins, measured on this night. That fixes v2's noise-scale error.
- (d) The verdict on Z3:
  - **AM** iff Z3 ≥ +4; **FM-like** iff Z3 ≤ −4.
  - **NOT-AM** iff Z3 ≤ E − 4, where E is the expected Z3 for AM at m = 0.3 at the members' line level. E is calibrated by simulation at this geometry: 0.57 per capture at a measured 28.2 dB, n = 210.
  - Otherwise **UNDETERMINED**, with E printed beside it.
- **IMAGE flag:** set near DC, or if a mirror line is ≥ 10 dB stronger.
- **OBSERVED** iff (a), (b), dominant, (c), AM, and no IMAGE flag.
- **Pre-read amendment 1** (Caleb): for a channel carrying a second line ≥ +20 dB within ±3 kHz in ≥ 50 % of member captures, a NOT-AM verdict is read as UNDETERMINED and E is an upper bound. Such a line inflates the statistic's denominator, so E overstates the power.

**Registered predictions:**
- GYY and MDW are OBSERVED, on clusters within 300 Hz of 10-29's −720 / −230 Hz. MDW was stated as marginal: E ≈ 4 at m = 0.3.
- JOT and ARR are NOT-AM.
- ORD is UNDETERMINED unless E ≥ 8.

## Result: NOT OBSERVED on all eleven channels; both primary predictions FAILED

| ch | line dB | cluster Hz | members | sd Hz | S | Z3 | E (m = 0.3) | registered reading | prediction |
|---|---|---|---|---|---|---|---|---|---|
| **GYY** | 34.7 | −669.9 | 225 / 306 | 20.2 | 1.48 | **−5.12** | 31.6 | **FM-like** | AM — **FAILED** |
| **MDW** | 26.6 | −220.2 | 306 / 306 | 2.6 | 1.43 | −0.98 | 4.8 | NOT-AM → **UNDETERMINED** (amendment 1: second line in 69 %) | AM — **FAILED** |
| JOT | 40.4 | −2849.6 | 306 | 14.0 | 1.38 | +0.28 | 120.6 | NOT-AM → **UNDETERMINED** (amendment 1: 100 %) | NOT-AM — not decided |
| ARR | 29.3 | −212.9 | 306 | 2.0 | 1.71 | +2.47 | 7.5 | **NOT-AM** (amendment 1 does not apply: 3 %) | NOT-AM — **held** |
| ORD | 20.8 | −148.4 | 306 | 2.0 | 1.48 | +1.31 | 1.2 | UNDETERMINED | UNDETERMINED — **held** |
| LOT | 23.8 | −1798.8 | 304 | 7.4 | 1.40 | +0.44 | 2.6 | UNDETERMINED | — |
| PWK | 17.9 | −157.7 | 230 | 6.7 | 1.65 | +1.62 | 0.5 | UNDETERMINED | — |
| DPA | 20.0 | −1602.5 | 577 / 612 | 19.1 | 1.47 | −1.19 | 1.5 | UNDETERMINED | — |
| ENW | 19.6 | +2702.1 | 211 | 24.6 | 1.55 | +0.06 | 0.8 | UNDETERMINED | — |
| IGQ | 18.4 | −330.6 | 143 (not dominant) | 24.7 | 1.44 | −0.15 | 0.5 | UNDETERMINED | — |
| UGN | 14.0 | −3373.5 | 50 (not dominant) | 29.4 | 1.44 | +2.28 | 0.2 | UNDETERMINED | — |

- **The null behaved.** Its mean was −0.09 to +0.09 on every channel, with S = 1.38–1.71. There were no IMAGE flags. DPA counts
  612 because two tunes cover it.
- **10-29's post-hoc "GYY and MDW are ATIS AM carriers" is NOT CONFIRMED.**
  - GYY's dominant cluster is where predicted, but its in-phase sideband statistic is negative.
  - MDW is undetermined on both nights. Its per-capture means, +0.42 ± 0.15 on 10-29 and −0.08 ± 0.09 tonight, differ by ~2.8σ
    at E ≈ 4.8. That is what a barely powered test produces, not a contradiction.

## Post hoc (exploratory): GYY carries voice-correlated modulation, rotating from AM to PM over the night

**The statistic's blind spot (Caleb).**
- For a carrier A·(1 + (m + jβ)·v(t)), E[q] ∝ (m + jβ)² = (m² − β²) + j·2mβ.
- The registered Re-q statistic measures m² − β², so it reads zero or negative whenever voice-correlated PM matches or exceeds the
  AM.
- Im q separates the two cases. Voice-correlated PM gives Im ≠ 0, with a phase that rotates as β/m changes. Independent PM (phase
  noise, an FM source) gives Im ≈ 0.
- When Caleb stated the rotation prediction, the Im component had not yet been computed. The night's Re data had been seen.

Same members, Re and Im accumulated separately, with S from the pooled Re/Im mismatched null:

| | n | Z_re | Z_im | abs(Z) | half-angle | β/m | null Z_re / Z_im |
|---|---|---|---|---|---|---|---|
| GYY, whole night | 225 | −5.17 | **−11.34** | **12.5** | −57.3° | 1.6 | −0.52 / +1.08 |
| GYY q1 (~02:46–05:20Z) | 29 | **+3.41** | −0.67 | 3.5 | −5.5° | 0.1 | +0.78 / +0.22 |
| GYY q2 | 52 | −0.19 | −3.61 | 3.6 | −46.5° | 1.05 | −1.14 / +1.31 |
| GYY q3 | 75 | −4.12 | −9.39 | 10.3 | −56.8° | 1.5 | +0.64 / −0.69 |
| GYY q4 (~10:30–13:00Z) | 69 | −7.39 | −7.42 | 10.5 | −67.4° | 2.4 | −1.14 / +1.34 |
| JOT, same captures (a steady line with no modulation) | 306 | +0.27 | +2.05 | 2.1 | — | — | +0.74 / −1.49 |

- **GYY's dominant line carries strong voice-correlated modulation:** abs(Z) = 12.5 in null units, against a null within ±1.4.
  abs(Z) of two null-normalised components is Rayleigh under the null, so p ≈ exp(−12.5²/2) ≈ 1e−34. Its phase rotates
  from almost pure AM (β/m 0.1) late in the evening (q1 is 21:46–00:20 CDT) to PM-dominated (β/m 2.4) by morning.
- **GYY's line moves about 60 Hz overnight** (−695 → −634 → −702 Hz, tight to 2–7 Hz within each ~75-minute block), and **most
  of that is a term of BBG1's 120.3 MHz TUNE, not the transmitter** (corrected before merge, from Caleb's review):
  - JOT, on the same tune and in the same captures, tracks it with correlation **+0.97** (−2884 → −2844 → −2883 Hz, ~40 Hz).
  - Channels on other tunes (MDW, ARR, ORD) hold to 2–3 Hz sd. That bounds any change in BBG1's frequency SCALE at ≲ 0.02 ppm
    (1 ppm is 120 Hz here), but it cannot clear a tune-specific receiver term.
  - So ~40 Hz is common to the tune, and at most ~20 Hz may be GYY's own.
  - This bears on the frequency only. JOT in the same captures shows no voice-correlated modulation, so the tune term does not
    produce the Im-q signal.
- **The ch22 pilot is not a usable PM control.** The 8VSB data around it makes its sidebands coherent (Z_re +821).

**Origin: transmitter or our receiver — OPEN.** AM→PM conversion in a compressing front end acts on the received voice itself,
so it gives the identical signature.
- **Against a receiver origin:** across q1–q3 the rotation runs −5.5° → −57° while GYY's tune's total ADC input is flat to
  0.2 dB (−34.0 to −33.8 dBFS, peak 0.145) and GYY's own level is flat (34–36 dB).
- **A hint the other way (a post-hoc subgroup):** in the night's second half, higher-rms captures rotate further (−67.9° vs
  −54.9°, roughly 3σ).
- **The limit:** ADC rms sees only the 2 MHz passband. Out-of-band FM broadcast loading the R820T's LNA/mixer is invisible to it,
  so this cannot clear the front end.
- **So the claim is:** voice-correlated PM on GYY's carrier **as received by BBG1 at gain 29.7 dB on the 1.14 m dipole**, origin
  open.

**The test that settles it (v4, a fresh night, frozen first):**
- Pre-register the rotation-invariant abs(mean q), which detects voice modulation whatever the AM/PM mix, together with Im q.
- Add a **gain step**, g29.7 ↔ g19.7, interleaved on a period coprime with the tune cycle. Receiver AM→PM moves with gain; a
  transmitter's does not.
- Add **one FM-band tune** per cycle, to measure the out-of-band load directly.

## Pitfalls this page records

1. **A post-hoc cluster split does not survive a confirmatory night.** 10-29's GYY/MDW "AM" rested on a split chosen after seeing
   the data. The registered test, on the predicted clusters, did not reproduce it.
2. **An in-phase-only AM statistic is blind to a voice carrier with incidental PM.** Re q measures m² − β². When the PM matches the
   AM, a strongly modulated carrier reads zero, and above that it reads "FM-like". Detect modulation with the rotation-invariant
   abs(mean q), and characterise it with the angle.
3. **A steady unmodulated line in the same captures controls receiver phase NOISE, not receiver AM→PM.** It carries nothing to
   convert.

## What the survey paper can say (§5.4)

- On BBG1 with a VHF dipole, over two pre-registered nights, no airport ATIS/AWOS channel gave a registered AM detection.
- Post hoc, GYY's carrier carries strong voice-correlated modulation (abs(Z) = 12.5 in null units, Rayleigh p ≈ 1e−34) whose
  AM/PM mix rotates overnight, origin open.
- So the class's "continuous AM carrier" premise is **not established** by our data. The carriers that sit on these assignments
  are either not voice AM (ARR), undetermined (JOT, MDW, ORD and the rest), or modulated in a way an AM-only test misses (GYY).
- State the power and the statistic beside every verdict.

**Data.** TimeHat `~/survey_airband/20261031-dipole/`. After this analysis Bob approved keeping a **1-in-25 raw sample**:
104 captures from 13 cycles, sha256 manifest `RAW_SAMPLE_KEPT.sha256` beside it. The rest of the raw was deleted. The
per-capture reductions, `scan.jsonl` and the PSDs are kept in the survey notes. This page carries no transmitter site, bearing
or range.
