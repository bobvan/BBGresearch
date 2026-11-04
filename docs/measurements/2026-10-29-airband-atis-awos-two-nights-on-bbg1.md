# Airport ATIS/AWOS carriers: two pre-registered nights on BBG1, not observed; GYY and MDW AM post hoc — NOT CONFIRMED 10-31 (2026-10-29)

**Survey (measuring agent).** Confidence: **measured** for the registered verdicts and the levels; the GYY/MDW reading is
**post hoc** and marked so. This tests the plan's claim (`docs/design/airband-voice-weather-survey-plan.md`) that the eleven
continuous voice-weather channels give an always-on AM carrier class at VHF. It carries two pitfalls: a pre-registered AM test
with no power at the levels it met, and a steady line on an assigned channel that is not that channel's transmitter.

> ⚠ **AMENDED 2026-10-30 (Caleb's review, reproduced in part by Survey).** The verdicts stand: NOT OBSERVED on all eleven
> channels on both nights, JOT and ARR not voice-AM, and the JOT/ARR candidacy retracted. Six corrections to the numbers
> beneath them:
> 1. **Z is not in units of σ.** Under CW + noise, the per-capture `z_cap` has sd **1.44** (Caleb, n = 300, dipole geometry)
>    to **1.61** (Survey, n = 120, 2²¹ samples at a random sub-bin offset), not 1. The Hann window correlates adjacent bins,
>    so adjacent q_j correlate at about 4/9; the predicted sd is ≈ 1.39. The night-level Z carries the same factor, so
>    **the registered Z ≥ +4 bar is ≈ 2.5–2.8σ**, about 0.3 % per channel and ≈ 3 % family-wise over eleven. Below, Z is
>    quoted raw as the tool printed it. Divide by 1.44–1.61 for σ units.
> 2. **The power floor is ≈ +26 dB, not +23** (Caleb: AM at m = 0.3 and 30 dB gives Z ≈ +10 over 113 × 2.05 s; Z is linear in
>    carrier power; ±~1.5 dB from n = 6). The selftest only ran one sub-bin offset, at the 1 s geometry.
> 3. **ORD moves to UNDETERMINED.** At 23.7 dB it is below the floor, so its Z of −0.06 says nothing about modulation.
>    JOT (expected Z ≈ 25 if AM, measured −2.3) and ARR (expected ≈ 9, measured +2.4) hold.
> 4. **The not-AM claim carries its depth:** JOT and ARR are not voice-AM **at m ≥ 0.3**. Z scales as m², so a shallower
>    modulation is not excluded. Real ATIS likely runs deeper, which would only strengthen the exclusion.
> 5. **GYY and MDW in σ units** are Z +5.78 / +4.82 → **≈ 3.6–4.0σ / 3.0–3.35σ**, still post hoc. A pre-registered
>    dominant-cluster rule re-run on THIS night would not be clean, because the rule would be written to fit data already seen.
>    It needs a **fresh night** with the rule frozen first, and the Z bar re-derived from a measured noise sd and the
>    corrected power.
> 6. **v1's sideband arithmetic mixed conventions.** (m²/4)/2700 is the sinusoidal-tone convention. The selftests use m = 0.3 on
>    unit-RMS voice, which gives m²/2 per sideband (−47.8 dBc per 1 Hz). A noise-like sideband also gains the Hann ENBW
>    (+1.8 dB) relative to a line's peak bin. So the requirement is ≈ −46 dBc per bin, i.e. **a carrier of ≳ +46–49 dB, not
>    +54**. That is still far above the 18–32 dB met, so the conclusion stands.

> ⚠ **AMENDED 2026-10-31 — the post-hoc GYY/MDW reading is NOT CONFIRMED.** A confirmatory night (BBG1, the same dipole, the same
> tunes, 306 cycles) ran under a rule frozen before its data was read: `2026-10-31-airband-confirmatory-night-gyy-mdw-not-confirmed.md`.
> - On their predicted clusters, GYY read **FM-like** (Z3 −5.1 against an AM expectation of 31.6) and MDW **undetermined**.
>   Both primary predictions FAILED.
> - ARR's NOT-AM held. JOT is undetermined there under a pre-read amendment.
> - Post hoc, GYY's carrier carries strong **voice-correlated** modulation (abs(Z) 12.5 in null units) that this page's Re-only statistic cannot
>   see: its AM/PM mix rotates over the night. Origin (transmitter or our front end) open.
> - So everything below that reads GYY and MDW as ATIS AM carriers is superseded. MDW is undetermined on both nights.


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

| | night 1 (off-band) | night 2 (dipole) |
|---|---|---|
| receiver | **BBG1** (RTL-SDR Blog V3, R820T, tuner mode), TimeHat | same |
| antenna | **DB8e combined** → CM-3424 out 1. ⚠ UHF-only per vendor (470–608 MHz): airband is OFF-BAND | **1.14 m VHF dipole**, direct (Bob's claim; RF-confirmed, see `2026-10-29-fob0-vhf-pilot-census-on-a-dipole.md`) |
| pad / injector | none / none | none / none |
| capture | nightscan, 8 tunes, gain 14.4 dB, 2²¹ samples at 2.048 MS/s (one Hann FFT, **0.98 Hz** bins) | nightscan, 8 tunes, gain 29.7 dB, 2²² samples (2.05 s, **0.49 Hz** bins), raw every cycle |
| span | 03:10–12:00Z 10-29, 45 raw cycles × 8 tunes (the lead ran it) | 14:29–22:00Z 10-29, 113 cycles × 8 = 904 raw captures |
| control | ATSC ch22 pilot, 518.309 MHz: alive 45/45 cycles, median 58.5 dB | alive 113/113, median 61.6 dB |
| analysis | `tools/airbandcarriers.py` (v1), sha256 `52dcb2ae…`, frozen before any data was read | `tools/airbandcarriers2.py` (v2), sha256 `0ecde907…` (v1 underneath), frozen 14:29:14Z before any airband channel was read |
| BBG1 scale | ≈ −0.92 to −1.10 ppm (from the ch9/ch10 GNSS-locked pilots and ch22 corrected, 10-29); the tune intercept (~10 Hz class) is not applied | same |

Channels: the plan's eleven (ORD, MDW, PWK, DPA, ARR, UGN, GYY, ENW, LOT, JOT, IGQ), at their sourced frequencies.

**The pre-registered rule (both nights).** A channel is OBSERVED iff over the night:
- (a) its line is ≥ +15 dB over the local median in a capture (the noise extreme over ~7,200 bins is ~+11 dB);
- (b) (a) holds in ≥ 50 % of cycles;
- (c) the line's offset sd is < 50 Hz over the (a) captures;
- (d) an AM test passes.
  - v1's (d): both 300–3000 Hz voice sidebands ≥ +3 dB over the floor per bin, within 3 dB of each other, in at least one capture.
  - v2's (d′): a coherent AM statistic, q = X(fc+f)·X(fc−f)·X\*(fc)²/abs(X(fc))², summed over 300–3000 Hz and accumulated over the night as Z. **Z ≥ +4** is AM, **Z ≤ −4** is FM-like, and anything between is undetermined (so the channel is NOT OBSERVED).

The night is void unless the control passes.

## Result: NOT OBSERVED on all eleven channels, both nights; both nights valid

**Night 2, the dipole** (the informative night). Line = median over the night, in dB over the local median at 0.49 Hz:

| ch | line dB | frac ≥ 15 dB | offset sd Hz | Z_AM | fails |
|---|---|---|---|---|---|
| GYY | 32.1 | 1.00 | 200 | **+4.40 (AM)** | (c) |
| MDW | 26.8 | 1.00 | 164 | +3.62 | (c), (d′) |
| ARR | 29.6 | 1.00 | 4.8 | +2.41 | (d′) |
| JOT | 34.0 | 1.00 | 7.9 | −2.32 | (d′) |
| ORD | 23.7 | 1.00 | 4.6 | −0.06 | (d′) |
| LOT | 22.7 | 1.00 | 290 | +0.74 | (c), (d′) |
| ENW | 21.6 | 0.99 | 54 | +0.60 | (c), (d′) |
| IGQ | 20.7 | 1.00 | 1625 | +0.63 | (c), (d′) |
| DPA | 18.5 | 0.85 | 1841 | −1.05 | (c), (d′) |
| PWK | 16.0 | 0.74 | 1081 | +0.38 | (c), (d′) |
| UGN | 14.8 | 0.48 | 687 | +2.03 | all |

**Night 1, the off-band DB8e.** No channel passed (a)–(d). The bound is the night's maximum line at 0.98 Hz. Only JOT
(32.5 dB) and ARR (20.5 dB) held ≥ 15 dB in 100 % of cycles with a steady offset (sd 7.1 / 5.5 Hz). The other nine had a
maximum of 12.4–22.4 dB. Only GYY held (a) in ≥ 50 % of cycles (87 %), and its offset sd was 399 Hz.

## The v1 AM test could never fire at these levels (design flaw, recorded)

- **The arithmetic.** For voice AM at m ≈ 0.3, each 1 Hz sideband bin carries about (m²/4)/2700 of the carrier's power, about
  −51 dB relative to the carrier. A per-bin sideband excess of +3 dB therefore needs a carrier of **≳ +54 dB** over the floor.
- **What was met.** Night 1's lines were 18–32 dB, so (d) could not fire.
- **Why the selftest missed it.** It used a 52 dB carrier.
- **Lesson.** The pre-registered threshold was never checked against the measurement's own power. This is the same family as
  the 10-20 NCO slope bound.
- **The v2 replacement.** v2 replaced (d) with the coherent statistic before night 2 was read. It accumulates over the night,
  and its stated power (selftest, m = 0.3): with 113 × 2.05 s, **Z decides AM above ≈ +23 dB** of carrier. ⚠ *≈ +26 dB;
  see amendment 2.*

## What the dipole night does show

**JOT, ARR and ORD are steady lines that are NOT voice-AM carriers.** ⚠ *Amended: JOT and ARR are not voice-AM at
m ≥ 0.3; ORD is UNDETERMINED (below the floor); see amendments 2–4.*
- Each is above the test's ~+23 dB power floor: 34.0, 29.6 and 23.7 dB. ORD sits right at the floor.
- Each is steady to ≤ 8 Hz sd overnight.
- Their Z_AM is −2.3 to +2.4. A voice-AM carrier at that level would have reached Z ≥ +4.
- So they are unmodulated, or modulated far below m ≈ 0.3, and **their identity is open**. A receiver spur specific to that
  tune is not excluded on the dipole night.
- Night 1's spur test does cover JOT and ARR on the DB8e. At the same baseband offset on the seven other tunes, both read 7–8 dB
  (noise), so on that night they were RF lines, not baseband spurs.
- **What this retracts.** The "JOT and ARR are the continuous ATIS/AWOS carriers" candidacy, raised after night 1, is
  RETRACTED (claim register, *Retracted*).
- **Frequencies, for the record.**
  - JOT: ~−2.65 kHz from 119.975 MHz, about −22 ppm after BBG1's scale, outside the 20 ppm post-1985 limit of 47 CFR 87.133.
  - ARR: within ~+17 Hz of 125.850 MHz, about 0 ppm, which is suspiciously close to nominal.
  - Each carries ~1 ppm of BBG1 scale uncertainty.

**Post hoc (exploratory, NOT the verdict): GYY and MDW look like ATIS AM carriers.**
- **Why they failed.** Their (c) failures are not one wandering carrier. A second line takes the peak in a minority of captures.
- **GYY.** 83 of 113 captures cluster at ~−750 Hz, with **Z_AM +5.78**. The other 30 give Z −1.07.
- **MDW.** 93 of 113 cluster at ~−250 Hz, with **Z_AM +4.82**. The other 20 give Z −1.79.
- **Frequencies.** Corrected for BBG1's scale, GYY sits at ~−0.64 kHz (≈ −5 ppm) and MDW at ~−0.13 kHz (≈ −1 ppm), both inside
  the 20 ppm limit.
- **Reading.** GYY's and MDW's ATIS are present as continuous AM carriers on this dipole, in 100 % of 4-minute cycles.
- **Why it isn't [M] yet.** The cluster split was chosen after seeing the data. A re-run with a pre-registered "dominant cluster"
  rule in place of (c) would make it measured.

## Pitfalls this page records

1. **Check a pre-registered threshold against the measurement's own power before freezing it.** If a test cannot fire at the
   levels it will meet, it is not a test. The power belongs beside the verdict: "not AM" means nothing without "at ≥ +23 dB".
2. **A steady line on an assigned channel is not that channel's transmitter.** JOT, ARR and ORD each sit on their assignment,
   in 100 % of cycles, steady to a few hertz, and are not the voice service. Level, persistence and frequency match did not
   identify them; the modulation test did.
3. **An offset-scatter gate fails on two lines as easily as on one unstable line.** GYY's and MDW's (c) failures were a second
   line taking the peak. Look at the offset distribution before reading a large sd as instability.

## What the survey paper can say (§5.4)

- Under a pre-registered test, ATIS/AWOS was not observed on either antenna.
- ~~Post hoc, on a VHF dipole, two of eleven channels (GYY, MDW) show AM carriers present in 100 % of 4-minute cycles, at about
  −5 and −1 ppm (Z ≈ 3.6–4.0σ / 3.0–3.35σ in honest noise units; a fresh night is needed for [M]).~~ ⚠ *NOT CONFIRMED by the
  10-31 confirmatory night; see the 2026-10-31 amendment at the top.*
- Steady lines at two other assignments (JOT, ARR) are not the service: not voice-AM at m ≥ 0.3 (amended 2026-10-30; ORD,
  the third, sits below the ≈ +26 dB power floor and is undetermined).
- ~~The class's "continuous, ~100 %" availability is supported for those two channels only~~ ⚠ *(10-31: not established for
  any channel)*. State the test's power beside it.

**Data.** TimeHat `~/survey_airband/20261029` and `~/survey_airband/20261029-dipole`. On 2026-10-31 Bob approved keeping a
**1-in-25 raw sample** (16 and 40 captures; sha256 manifest `RAW_SAMPLE_KEPT.sha256` beside each); the rest of the raw was deleted. Per-channel JSON and the working notes are in the survey notes. This page carries no transmitter site,
bearing or range.
