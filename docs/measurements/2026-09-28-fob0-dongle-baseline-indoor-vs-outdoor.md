# Two dongles, two whips, two sites: the FoB0 baseline for the receivers that go to FoB1 — indoors, then outdoors in the deployment configuration

**2026-09-27/28, FoB0.** *Survey. Bench: NewHat (Pi 5, Intel I210-T1 `clock_name 001b21f04ae4`), RTL-SDR Blog V3 **BBG0** and NooElec NESDR SMArt v5 **NESDR1**. Antennas — recorded in every capture as a CLAIM, per Bob's FoB1-checklist topology, not verified by the agent: a 72 cm telescoping whip on BBG0 (λ/4 at 104 MHz) and a 14.4 cm whip on NESDR1 (λ/4 at 519 MHz). Indoors Saturday night (runs 1–2, 04:01–06:51Z 2026-09-27, lab bench, both whips indoors); outdoors Sunday night (runs 4–5, 01:31–11:03Z 2026-09-28, NewHat on a back-yard table under trees, powered + WiFi + VPN only, eth0/eth1 no carrier — its FoB1 network configuration). Requested by Bob: "see what you can hear on the dongles, even if you have no watermark … compare the different dongles, keeping in mind the different whip lengths."*

**What this page is.** The co-located baseline of the two receiver-plus-antenna *pairs* that deploy to FoB1 on Thursday, taken while they were still at FoB0 — the one comparison that cannot be taken retrospectively. It is **reference-free by design**: every number is a level relative to the capture's own band median, an occupancy, or an availability. It is **not** a receiver comparison: the whips differ, so BBG0-vs-NESDR1 at any one band is a *system* statement about a unit+whip pair. Two honest framings are used throughout — **per pair, indoor vs outdoor** (same receiver, same whip, different siting), and **per band, which pair wins**.

**Confidence:** measured, with three conditions every reader needs before the tables: (1) the injected comb turned out to be present in every direct-sampling capture and weakly at VHF/UHF, so every statistic here is recomputed with the comb lines **masked** (§2); (2) MF/LF direct-sampling rows are **saturated upper bounds** on both units (§2); (3) all four runs ended in a dongle wedge, so **neither sunrise is in the record** (§6).

## 1 · The runs

| run | site | UTC | BBG0 | NESDR1 | ended by | notes |
|---|---|---|---|---|---|---|
| run1 | indoors | 2026-09-27 04:01:45 → 06:10 / 06:51 | 33 cycles | 43 cycles | dongle wedge (both) | NESDR1 on `direct=1` for MF/HF — the **unwired** branch (a two-code stream; those rows are void). PHC free-running, `adj = 0`. Process cycled on empty captures until 11:29Z; those records carry no data |
| run2 | indoors | 2026-09-27 11:38 → 12:05 | 7 cycles | 7 cycles | STOP (bench handed to Caleb) | after replug + DVB blacklist + usbfs 1000 |
| run3 | outdoors | 2026-09-27 ~21:17 → ~21:26 (real) | 2 cycles | 2 cycles | STOP (host clock found 13 d 4 h behind; stamped 2026-09-14) | offset recorded; scrap |
| run4 | outdoors | 2026-09-28 01:31:37 → 02:42 | 18 cycles | 18 cycles | STOP (LF/WWVB tune added) | NESDR1 on `direct=2` (Q) from here — the correct branch |
| run5 | outdoors | 2026-09-28 02:42:00 → 05:00 / 11:03:49 | 35 cycles | 124 cycles | dongle wedge (both) | LF/WWVB tune; PHC stepped 03:36:27Z and steered from 03:43:04Z (§5); BBG0 wedged 05:00Z, NESDR1 11:03Z — 41 min before sunrise |

Per capture: 0.512 s at 2.048 MS/s, fresh device open per tune, Welch 2048-pt Hann → **1 kHz RBW** (every dB-over-median figure below is at that RBW and cannot be compared with figures at another), DC ±3 kHz and the outer 10 % of the span gated, tuner gain 29.7 dB stepped down in-tune on clip and recorded per capture; ATSC tunes 0.5 MHz above the pilot. Raw uint8 IQ retained for all tunes on 1-in-10 cycles and every cycle for LF/MF/WWV/ch22 (`/home/bob/survey_night/run*/` on NewHat, ~10 GB). Tool `tools/nightscan.py`; reduction `tools/nightreduce.py`; per-capture PSDs stored, so every figure here is re-derivable without the raw.

## 2 · Three conditions that shape every number

**The comb is in the captures.** NewHat's SDP1 comb was believed absent (six paths read zero, 2026-09-27 03:3xZ). It was not: the recorded top-10 peaks of every direct-sampling capture sit on the 32 kHz PEROUT grid at 70–100 % (chance 6.25 %) on both dongles (`tools/combcheck_peaks.py`), and a 32 kHz fold on the raw with the per-cell median across periods finds it at 175 MHz (23.3 dB against 1.2–1.5 on 30/34 kHz rival grids), 89 MHz (10.4) and, weakly, 519 MHz (5.6 dB BBG0 / 8.0 NESDR1) — `tools/uhfcombfold.py`. The six-paths-read-zero reading was a `func=NONE`-latch false negative (Caleb, retracted); Bob's ruling — "your comb detection gives many false negatives" — is what the raw says. **Consequently every statistic on this page is computed with ±2 kHz around every 32 kHz multiple and ±1.5 kHz around the ±8 kHz sawtooth PM satellites masked** (~22 % of each span). The mask covers both parities because lines at even multiples (1.024, 1.088 MHz) appeared at +43 dB, ~6 dB under the odd ones, in the first (odd-only) pass. **Caleb measured the even family on run5 BBG0 with identical treatment of both parities: even − odd = −6.96 dB at n = 32 (clipped MF), −6.01 at n = 312 and −6.93 at n = 390 (unclipped, peak 0.13–0.20) — flat in n over a 12× span.** A timing (duty) asymmetry grows with n (`|tan(π·n·ε_duty)|`, predicting −64 to −42 dB here) and cannot do that; a frequency-independent amplitude/shape asymmetry can, and the record already has it: SDP0's output stage is a fixed-kink nonlinearity in the comb path that *makes* an even family flat in n (CLAUDE.md edge-asymmetry row). Not clipping (same gap at zero clip), not duty. Consequence: the two effects cross over just above a 13 dB pad and **NewHat's comb pad is 10 dB**, so any δ read from an even/odd ratio on this chain is contaminated until the pad goes to 13 dB. (The 5 MHz row is floor-limited — odd lines only 9 dB up — and excluded from that conclusion.) A masked bin in a comb-free capture costs bandwidth and biases nothing. **What the mask covers and what it does not** (checked against Caleb's and the lead's sideband findings, 2026-09-28): the ~±800 Hz receiver-side sideband on every MF/HF line (−10 dBc) lies inside the ±2 kHz line window, and its copy on the ±8 kHz sawtooth satellites (±8.8 kHz) inside the ±1.5 kHz satellite window, so neither survives as a spurious carrier in the direct rows; at 1 kHz bins the windows are 5 and 3 bins wide. **Known residual:** at VHF the sawtooth family sits +8 kHz off-grid with power split between orders 8 kHz apart, so an order at k·32 kHz ± 16 kHz is *not* masked; at 175 MHz the whole family folds to 23 dB and individual lines sit near the floor, so the residual can inflate `occ6` in the ch7–13 rows slightly and cannot touch the pilot figures (a ±5 kHz window at a frequency that is not on any 8 kHz sub-grid — `pilot_in_comb_mask` is recorded per capture). ⚠ **Found by that check on the first reduction:** every ATSC pilot sits 5.44 or 21.44 kHz above a 32 kHz multiple, so the +8 kHz sawtooth satellite lies 2.56 kHz from it — inside the ±5 kHz pilot window — and an *unmasked* window search reported a comb satellite as the "pilot" in **149 of 2,739 BBG0 and 612 of 5,726 NESDR1 captures**, all on weak channels, inflating their contrast and availability by a few dB / tens of percent. The search now applies the mask (0 of 8,465 inside it); every pilot figure on this page is from the masked search, and `tools/nightreduce.py` carries the reason in a comment.

**MF and LF are saturated.** With no pad and no gain control in direct sampling, both converters rail below ~2 MHz on the bare whips (Caleb's ADC sweep: BBG0 |I+jQ| peak 1.13–1.15 at 0.5/1.0 MHz; NESDR1 1.4142 = √2, both rails). BBG0's MF row reads `clip_frac` 4–5e-3, NESDR1's 0.2–0.5. **Every MF and LF amplitude below is an upper bound on a saturated front end**; occupancy and run-length still mean something, absolute levels do not, and a railed waveform manufactures harmonics. Further, in direct sampling the ADC integrates 0–14.4 MHz with no preselector and the DDC selects afterwards, so the MF energy compresses the converter during every HF capture too while those rows' own `clip_frac` reads ~0 — the HF rows are bounds through a compressed front end (`docs/reference/rtlsdr-gotchas.md` #8). An AM-BCB high-pass is now in the FoB1 kit list for this reason.

**No reference.** No usable watermark: the PHC free-ran until 03:43Z on the 28th and no absolute frequency, `r_clock` or drift figure is derived anywhere here. The comb *is* usable retrospectively as a transfer standard for each dongle's crystal error (§7, pending).

## 3 · ATSC pilots — per pair, indoor vs outdoor; per band, which pair

Pilot = max within ±5 kHz of `channel_edge + 309.44 kHz`, dB over the capture's masked band median at 1 kHz RBW; **[availability]** = fraction of cycles with the pilot > 6 dB. Indoor n ≈ 39–50 cycles per channel, outdoor n ≈ 52–142.

| ch | BBG0 + 72 cm indoor | outdoor | Δ | NESDR1 + 14.4 cm indoor | outdoor | Δ |
|---|---|---|---|---|---|---|
| 7 | 16.8 [1.0] | 6.6 [0.75] | -10.2 | 16.2 [1.0] | 13.6 [0.99] | -2.6 |
| 8 | 6.4 [0.77] | 0.5 [0.0] | -5.9 | 6.2 [0.66] | 2.2 [0.01] | -4.0 |
| 9 | 3.2 [0.03] | 0.7 [0.0] | -2.5 | 5.5 [0.04] | 2.5 [0.0] | -3.0 |
| 10 | 4.9 [0.15] | 7.5 [0.94] | +2.6 | 9.9 [1.0] | 1.0 [0.0] | -8.9 |
| 11 | 13.7 [1.0] | 8.1 [0.98] | -5.6 | 13.8 [1.0] | 12.4 [0.99] | -1.4 |
| 12 | 6.3 [0.67] | 0.5 [0.0] | -5.8 | 6.7 [0.88] | 1.6 [0.02] | -5.1 |
| 13 | 10.0 [1.0] | 4.0 [0.0] | -6.0 | 11.0 [1.0] | 5.0 [0.25] | -6.0 |
| 14 | 5.0 [0.18] | 1.6 [0.0] | -3.4 | 3.7 [0.0] | 1.0 [0.0] | -2.7 |
| 15 | 3.8 [0.05] | 2.6 [0.0] | -1.2 | 2.7 [0.0] | 5.4 [0.35] | +2.7 |
| 16 | 11.6 [1.0] | 10.9 [0.79] | -0.7 | 6.8 [0.6] | 3.8 [0.27] | -3.0 |
| 17 | 10.4 [0.87] | 16.5 [1.0] | +6.1 | 10.9 [1.0] | 19.3 [1.0] | +8.4 |
| 18 | 14.2 [1.0] | 20.9 [0.98] | +6.7 | 14.9 [1.0] | 21.4 [0.99] | +6.5 |
| 19 | 22.5 [1.0] | 26.7 [1.0] | +4.2 | 5.2 [0.5] | 20.3 [1.0] | +15.1 |
| 20 | 16.6 [1.0] | 18.6 [0.98] | +2.0 | 19.7 [1.0] | 20.1 [1.0] | +0.4 |
| 21 | 14.0 [1.0] | 18.7 [1.0] | +4.7 | 18.7 [1.0] | 21.6 [1.0] | +2.9 |
| 22 | 21.4 [1.0] | 19.5 [1.0] | -1.9 | 17.6 [1.0] | 24.5 [1.0] | +6.9 |
| 23 | 27.1 [1.0] | 27.6 [1.0] | +0.5 | 21.8 [1.0] | 20.3 [1.0] | -1.5 |
| 24 | 8.1 [0.92] | 19.9 [1.0] | +11.8 | 23.4 [1.0] | 22.8 [1.0] | -0.6 |
| 25 | 23.0 [1.0] | 14.4 [1.0] | -8.6 | 24.8 [1.0] | 18.8 [1.0] | -6.0 |
| 26 | 12.8 [1.0] | 21.1 [1.0] | +8.3 | 13.0 [1.0] | 13.0 [1.0] | +0.0 |
| 27 | 9.2 [1.0] | 14.3 [1.0] | +5.1 | 11.5 [1.0] | 16.1 [1.0] | +4.6 |
| 28 | 6.8 [0.69] | 7.5 [0.69] | +0.7 | 4.1 [0.08] | 4.0 [0.23] | -0.1 |
| 29 | 7.9 [1.0] | 13.9 [0.98] | +6.0 | 9.3 [1.0] | 12.0 [0.99] | +2.7 |
| 30 | 13.3 [1.0] | 13.1 [0.98] | -0.2 | 12.5 [1.0] | 12.7 [0.99] | +0.2 |
| 31 | 15.9 [1.0] | 23.3 [1.0] | +7.4 | 10.8 [1.0] | 15.8 [0.99] | +5.0 |
| 32 | 18.2 [1.0] | 15.9 [1.0] | -2.3 | 15.0 [1.0] | 15.5 [1.0] | +0.5 |
| 33 | 15.6 [1.0] | 26.0 [1.0] | +10.4 | 21.1 [1.0] | 18.3 [0.95] | -2.8 |
| 34 | 19.6 [1.0] | 25.4 [1.0] | +5.8 | 11.7 [1.0] | 19.0 [1.0] | +7.3 |
| 35 | 25.5 [1.0] | 23.4 [1.0] | -2.1 | 22.3 [1.0] | 11.4 [1.0] | -10.9 |
| 36 | 7.4 [0.59] | 14.6 [1.0] | +7.2 | 2.2 [0.27] | 1.6 [0.28] | -0.6 |

**Read across the table:**

- **Outdoors helped UHF and hurt VHF, for both pairs.** UHF (ch 14–36) median pilot contrast: BBG0 14.0 → **18.6 dB** (+4.6), NESDR1 12.5 → **16.1** (+3.6). VHF (ch 7–13): BBG0 6.4 → 4.0 (−2.4), NESDR1 9.9 → 2.5 (−7.4). Per channel the median change is small (BBG0 +0.6 dB, NESDR1 −0.3) with a wide spread (IQR −2.5…+6.0 and −3.0…+2.9): 13/10 channels up by more than 2 dB, 10/11 down. Siting moved individual channels by ±10 dB in both directions (BBG0 ch7 −10.2, ch24 +11.8; NESDR1 ch35 −10.9, ch19 +15.1) — multipath and the tree canopy at UHF, the house at VHF; **which channels a site hears well is a property of the site, not the band.**
- **Availability is the survey's quantity and it barely moved:** channels with the pilot present in ≥ 90 % of cycles — BBG0 21 indoor / 21 outdoor, NESDR1 21 / 20, of 30. Whip-on-a-table in a back yard and whip-on-a-bench indoors give the same *count* of usable pilots; they disagree about *which*.
- **Per band, which pair wins outdoors:** UHF — **BBG0 + 72 cm** (18.6 vs 16.1 dB median), despite the 14.4 cm being the λ/4 whip at 519 MHz; VHF — neither: medians 4.0 (BBG0) and 2.5 (NESDR1), both under the 6 dB availability line outdoors. A system statement about the pairs as they will deploy; it says nothing about the receivers alone.
- The strongest UHF pilots at FoB0 outdoors, either pair: ch19, ch23, ch33, ch34, ch18, ch31, ch22 (20–28 dB). The weakest, both pairs, both sites: ch9, ch14, ch28, ch36 (never available).

## 4 · FM, VOR/airband, NOAA, cellular/pager

Floor = masked band median in the run's dB(P) units (gain recorded; comparable only within a pair at the same gain — FM 90.9 forced step-downs and is excluded). "Strongest line" = the most frequent top peak's median contrast.

| band | metric | BBG0 + 72 cm indoor | outdoor | NESDR1 + 14.4 cm indoor | outdoor |
|---|---|---|---|---|---|
| FM 88–108 (9 tunes, 90.9 excluded) | band-median floor, dB(P) | -22.9 | -27.7 | -28.7 | -31.2 |
| FM 88–108 (9 tunes, 90.9 excluded) | strongest line over floor, dB (median of tune medians) | 14.2 | 18.2 | 21.1 | 24.1 |
| FM 88–108 (9 tunes, 90.9 excluded) | occupancy > 6 dB (fraction of unmasked 1 kHz bins) | 0.10 | 0.14 | 0.15 | 0.17 |
| VOR/airband 108–134 (8 tunes) | band-median floor, dB(P) | -27.6 | -33.0 | -32.8 | -34.2 |
| VOR/airband 108–134 (8 tunes) | strongest line over floor, dB (median of tune medians) | 20.9 | 25.2 | 24.7 | 26.4 |
| VOR/airband 108–134 (8 tunes) | occupancy > 6 dB (fraction of unmasked 1 kHz bins) | 0.11 | 0.14 | 0.17 | 0.16 |
| NOAA 162.475 | band-median floor, dB(P) | -24.9 | -21.9 | -27.4 | -26.6 |
| NOAA 162.475 | strongest line over floor, dB (median of tune medians) | 15.7 | 12.5 | 16.2 | 17.4 |
| NOAA 162.475 | occupancy > 6 dB (fraction of unmasked 1 kHz bins) | 0.16 | 0.10 | 0.14 | 0.15 |
| cellular/pager 731–1975 (8 tunes) | band-median floor, dB(P) | -33.9 | -29.9 | -30.1 | -31.0 |
| cellular/pager 731–1975 (8 tunes) | strongest line over floor, dB (median of tune medians) | 7.5 | 8.8 | 10.0 | 7.9 |
| cellular/pager 731–1975 (8 tunes) | occupancy > 6 dB (fraction of unmasked 1 kHz bins) | 0.00 | 0.00 | 0.00 | 0.00 |

- **Outdoors lowered the FM and VOR floors 3–5 dB on BBG0 and 1.5–2.5 dB on NESDR1 and raised line contrast by the same** — the indoor floor carries the house (LED/switching noise at VHF), not the band. Occupancy at 6 dB over median is 0.10–0.20 across FM and airband for both pairs, both sites: the bands are full, and a whip hears them.
- **FM line contrast outdoors: NESDR1 + 14.4 cm 24.1 dB vs BBG0 + 72 cm 18.2** — the *shorter* whip wins on the band where the longer one is resonant. Contrast, not level: the 72 cm whip lifts the floor (more band power, more intermodulation in a 29.7 dB front end) as much as the lines. The pairs are different instruments here; this is what "name the whip inside the claim" is for.
- **NOAA 162.475** is the one row where outdoors did not help (BBG0 floor −25.1 → −21.9, contrast 19 → 13 dB): trees at 162 MHz, or the whip on the table seeing a different local source. Both pairs still show the weather-station lines at +13–17 dB median contrast outdoors.
- Cellular downlinks (731–885 MHz) show as raised floors with no lines (LTE is noise-like at 1 kHz RBW) — the floors rose 1–5 dB outdoors on most tunes (NESDR1's 875 and 1955 MHz fell). Pager 929–930 MHz: lines at +9–25 dB, intermittent. 1955/1975 MHz sit at the tuner's edge; on BBG0 their floors are 10–20 dB below the other cellular tunes.

## 5 · Direct sampling: LF, MF, HF — and the epoch record inside them

| tune (direct sampling, Q branch) | BBG0 + 72 cm indoor | BBG0 + 72 cm outdoor | NESDR1 + 14.4 cm outdoor | NESDR1 − BBG0 outdoor |
|---|---|---|---|---|
| LF/WWVB | — | floor -51.9 dB(P), clip 1e-06 | floor -39.3 dB(P), clip 4e-01 ⚠ saturated | +12.6 dB |
| MF 0-2 MHz | floor -52.0 dB(P), clip 4e-03 ⚠ saturated | floor -51.2 dB(P), clip 5e-03 ⚠ saturated | floor -45.4 dB(P), clip 2e-01 ⚠ saturated | +5.8 dB |
| HF 2.5 MHz | floor -49.5 dB(P), clip 0e+00 | floor -47.7 dB(P), clip 0e+00 | floor -43.7 dB(P), clip 0e+00 | +4.0 dB |
| HF 5 MHz | floor -48.2 dB(P), clip 0e+00 | floor -47.6 dB(P), clip 0e+00 | floor -42.1 dB(P), clip 0e+00 | +5.5 dB |
| HF 7.5 MHz | floor -47.0 dB(P), clip 0e+00 | floor -50.2 dB(P), clip 0e+00 | floor -45.4 dB(P), clip 0e+00 | +4.8 dB |
| HF 10 MHz | floor -45.8 dB(P), clip 0e+00 | floor -46.4 dB(P), clip 0e+00 | floor -40.8 dB(P), clip 0e+00 | +5.6 dB |
| HF 12.5 MHz | floor -44.6 dB(P), clip 0e+00 | floor -46.7 dB(P), clip 0e+00 | floor -40.4 dB(P), clip 0e+00 | +6.3 dB |

- **NESDR1's Q branch reads 4–6 dB higher band medians than BBG0 at every HF tune outdoors on a whip five times shorter.** A *higher* floor on a 5× shorter whip cannot be antenna-collected noise, so it is NESDR1's own noise contribution (Caleb) — a system floor observation, not a sensitivity figure, and it bears on the vendor's SNR claim neither way. Caleb's rail-free line comparison from the ADC sweep (+1.0 to +4.3 dB at 7–14 MHz) is the receiver statement.
- Indoor NESDR1 MF/HF rows are omitted: run1/run2 ran its unwired I branch — 98.7 % of samples at ADC code 127, 1.3 % at 128 — and any line seen there is a ~1 LSB leak hard-limited to one bit (frequencies usable, amplitudes meaningless). NESDR1's own direct-branch record was corrected from I to Q on the 27th (`tools/radios.json`).
- **WWVB (60 kHz): not detected on either pair.** BBG0: the ±2 kHz window at 1 kHz RBW sat at −0.9…+0.8 dB over the median in all 35 outdoor LF captures; at 2 Hz RBW on the raw, the strongest bin within ±10 Hz of 60.000 kHz was +8.5 to +13.6 dB over its neighbourhood — a maximum over ~11 bins whose noise-only expectation is ~+7.5, wandering ±10 Hz where a real carrier would hold ±2, with the real-signal image at −60 kHz uncorrelated. NESDR1's LF captures are railed (`clip_frac` 0.4–0.5). A λ/7000 whip on a converter compressed by the MF band is not an LF antenna; the LF loopstick is. The 08–11Z (pre-dawn) captures exist only for NESDR1 (saturated), so the best WWVB hours were not observed on BBG0.
- **The comb's epoch record is in these captures.** run5 timeline (Caleb, verified by readback): PHC stepped +1,138,076 s at **03:36:27Z** → SDP1's PEROUT stopped (HF 10 MHz fold 26.1 → 0.7 dB on BBG0, 16.8 → 0.5 on NESDR1) while sysfs still read `2 1`; re-armed **03:41:49Z** (epoch A, 75 s); PHC phase-stepped onto TAI and both PEROUTs re-armed **03:43:04Z** (epoch B); `tm2servo` closed from then. **03:36:27Z → 03:41:49Z is a comb-free antenna-only control set** — armed pins, known-good chain, comb provably absent, nothing else changed — the cleanest such window on record. The PHC rate before the step was **17.832 ppm slow vs GNSS** (Caleb, TM2 phase walk); after 03:43Z it is steered and time-varying. A clock step killed the frequency-mode PEROUT but not the target-time one: `docs/reference/fob1-bringup-checklist.md` "survives-what" table, CLAUDE.md RULE 1 ("step first, then arm").

## 6 · What broke, and what it cost

- **Four dongle wedges in two nights, two units** — 2,000 / 2,550 / 3,400 / 9,200 open/close cycles — each with the same signature: enumerates, answers control, delivers zero bulk transfers, survives bus reset and re-enumeration, clears only on a power cycle. The first two were attributed to the un-blacklisted DVB kernel driver re-probing on every close; the blacklist was installed on NewHat at 11:38Z on the 27th and the last two happened with it in place, so it was **necessary, not sufficient**. The four counts fit one per-open hazard (MLE 1 in ~4,300; NESDR1's second life 3.6× its first — no unit or wear effect), but opens, captures and bytes are perfectly confounded in all four, so "per-open" is unidentified until a capture design that opens once and retunes in place is run (Caleb writing; `docs/reference/rtlsdr-gotchas.md` #4). **Cost: the Sunday sunrise (run1 died 90 min before it) and the Monday sunrise (run5, 41 min) — the survey's primary MF/HF observable, never once captured outdoors.** Run1 also cycled for 5 h writing failure records that a line count read as data; `nightscan.py` now aborts and exits after 12 empty captures, and run5's two deaths were caught within the hour.
- **NewHat's wall clock was 13 d 4 h 7 m 18 s behind** (the UTC system clock, measured against this host at 01:28Z; the PHC step Caleb applied at 03:36:27Z was +1,138,076.346 s = 13 d 4 h 7 m 56 s, i.e. the same offset plus the +37 s TAI−UTC the PHC was moved onto — two quantities, both correct) at its outdoor boot (no RTC battery → 1970 → stale timesync stamp; `ntpsec -g` never stepped because every configured server is a lab host unreachable from the WiFi subnet). Found from a run record whose `t` disagreed with this host; stepped by hand 01:31Z, Bob's public-NTS server set applied 02:48Z, synchronised 02:56Z. The PHC had been seeded from that clock and was 13 days behind too. Both are now checklist step 0 and `docs/reference/host-commissioning.md` §5 / §5a.
- **NESDR1's direct-sampling branch was mis-recorded as I for a day**; run1/run2's NESDR1 MF/HF rows are the unwired input (§5). Caleb's ADC-liveness sweep corrected it; the trap — "a dead constant looks like a quiet band; only frequency dependence separates unwired from quiet" — is gotcha #10.

## 7 · Open

- **ε_scale per dongle from the comb — done, and it disagrees with the TM2 rate** (`tools/combgridfit.py`, `tools/pilotscale.py`, pre-03:36:27Z captures only). Grid spacing fitted per capture on all `n` (both parities are lines on this chain), HF 5/7.5/10/12.5 MHz, ~53 lines, residual 0.02–0.04 Hz: `slope = spacing/32000 − 1` — BBG0 **−27.81 ppm** (run1, sd 0.09, n 70), **−27.18** (run2), **−24.30** (run4), **−23.99** (run5); NESDR1 **−25.04** (run4), **−24.75** (run5). Independently, the ch22 pilot in *tuner* mode (same crystal clocks LO and ADC; true frequency from the X310 control, −1.135 ppm) gives each dongle's own crystal error with its sign: **BBG0 +0.355 ppm indoors / −0.110 outdoors, NESDR1 +0.757 / +0.604** (sd ≤ 0.02) — sub-ppm, as the TCXOs in both units should be. Since `slope ≈ ε_PHC − ε_d`, the PHC's free-run rate by the RF is `slope + ε_d`: **run1 −27.45 ppm; run5 −24.10 (BBG0) and −24.15 (NESDR1)** — two receivers agreeing to 0.05 ppm. ⚠ That was **not** the −17.832 ppm from the TM2 phase walk (Caleb, 03:3xZ), and it *is* 17.832 × 1.35 = 24.1 — the factor by which the TM2 `count` field outruns real seconds. **Resolved the same day (Caleb): −17.832 ppm withdrawn.** The TM2 fit had used the message `count` field as its time base, and `count` advances ~1.35 per second in this firmware (increments of 1 and 2; not a 1 Hz edge counter, not ringing — 7,945 servo phase samples split 3,970/3,959 about their median) — 17.832 × 1.352 = 24.1. Third confirmation from the servo itself: closed-loop `adjfine` over the second half of a 26,647 s run, mean/median **+23,500 ppb** (range +23,245…+23,709), i.e. the correction cancelling a **−23.5 ppm** XO. So three methods agree: **PHC XO −24.1 ppm (RF, two dongles) / −23.5 ppm (servo) outdoors; −27.45 indoors** — the 3.4 ppm shift for a ~20 °C move is the first direct measurement of this XO's tempco and bears on FoB1's thermal environment. Use these for every ε_scale subtraction; the 17.832 figure survives only as the record of a fit whose time base its own author had already flagged as unusable.
- **NESDR1's leg vs coupling:** the comb in NESDR1's captures could arrive via its own watermark leg or by coupling from BBG0's through the two-way split; equal grid fractions at 2.5–7.5 MHz argue for the leg; a pad step on BBG0's leg decides it (Caleb).
- **The UHF comb level deficit** (~18 dB below its 175 MHz fold score) is mostly accounted for: the square wave's own 1/n (−9.5 dB) plus the 8VSB payload being the fold's denominator at ch22 — a contrast change, not a signal change — and the dominant sawtooth order lands *on* the grid at 519 MHz so the fold never lost it (`2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md`). Small residual; a pad step measures it.
- **A sunrise.** Two nights, two dongles, four wedges, no sunrise in the record. Open-once-and-retune-in-place is required for the FoB1 capture code; remote power-cycling of the dongles is the fallback.

## 8 · Retractions and corrections in this record, kept in place

Every run's `scan.jsonl` carries dated `note` records rather than edits: "no comb / comb absent" (retracted 03:2xZ 28th — comb present), "ts2phc-disciplined" for run1/run2 (corrected — free-running, `adj = 0`), NESDR1 `direct=1` rows (retracted — dead branch), the PHC rate 21.685 ppm (corrected to 17.832 vs GNSS; 21.685 was against a still-slewing system clock), "BBG0 first both nights suggests the unit" (withdrawn — one hazard rate), and the RBW (1 kHz) recorded beside every peak figure after a 24 dB "collapse" turned out to be 1 kHz vs 9.2 Hz bins.
