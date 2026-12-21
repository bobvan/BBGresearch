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
| run6 | **indoors** (same host and whips, moved in for rain) | 2026-09-30 03:35:41 → 12:30 | 134 cycles | 134 cycles | deadline | first open-once run: 268 device opens per dongle, 0 reopens, 0 errors; PHC recorded at the time as unstepped/unservoed (`adj = 0`) — ⚠ **that was WRONG, see §3c: run6's fold phase shows the servo WAS running**, so its satellite mask was mispositioned (damage bounded ≤ 0.1 dB); §3b |
| **run7** | **indoors**, post-capacitor rebuild | 2026-09-30 23:03:24 → 10-01 11:00 | 179 cycles | 179 cycles | deadline | night two of open-once: 179 opens/branch, 0 reopens, 0 errors. **Rebuilt two-leg SDP1 split** — BBG0 = L leg (72 cm whip, 20 dB comb pad, cabled **unpadded** PPS), NESDR1 = U leg (14.4 cm whip, **series 15 pF C0G** replacing a 3 dB pad, no PPS). PHC **servoed** at +27.3 ppm, so f_m is 4,572 Hz not 8,000. DS3231 RTC + boot unit. See §3c and `run7/AMENDMENT-1.txt`, `AMENDMENT-2.txt` |
| run7_precap_stopped | indoors, **pre**-capacitor | 2026-09-30 22:17:12 → 22:44:34 | 7 cycles | 7 cycles | STOP file (capacitor fit) | kept, **not** night two — 7 cycles support neither a fold nor a wedge bound. NESDR1 direct amplitudes **VOID** here (52 % rail at DC) |

Per capture: 0.512 s at 2.048 MS/s, fresh device open per tune, Welch 2048-pt Hann → **1 kHz RBW** (every dB-over-median figure below is at that RBW and cannot be compared with figures at another), DC ±3 kHz and the outer 10 % of the span gated, tuner gain 29.7 dB stepped down in-tune on clip and recorded per capture; ATSC tunes 0.5 MHz above the pilot. Raw uint8 IQ retained for all tunes on 1-in-10 cycles and every cycle for LF/MF/WWV/ch22 (`/home/bob/survey_night/run*/` on NewHat, ~10 GB). Tool `tools/nightscan.py`; reduction `tools/nightreduce.py`; per-capture PSDs stored, so every figure here is re-derivable without the raw.

## 2 · Three conditions that shape every number

**The comb is in the captures.** NewHat's SDP1 comb was believed absent (six paths read zero, 2026-09-27 03:3xZ). It was not: the recorded top-10 peaks of every direct-sampling capture sit on the 32 kHz PEROUT grid at 70–100 % (chance 6.25 %) on both dongles (`tools/combcheck_peaks.py`), and a 32 kHz fold on the raw with the per-cell median across periods finds it at 175 MHz (23.3 dB against 1.2–1.5 on 30/34 kHz rival grids), 89 MHz (10.4) and, weakly, 519 MHz (5.6 dB BBG0 / 8.0 NESDR1) — `tools/uhfcombfold.py`. The six-paths-read-zero reading was a `func=NONE`-latch false negative (Caleb, retracted); Bob's ruling — "your comb detection gives many false negatives" — is what the raw says. **Consequently every statistic on this page is computed with the comb masked twice over: ±2 kHz around every nominal 32 kHz multiple and ±1.5 kHz around the ±8 kHz sawtooth PM satellites, AND an adaptive mask that folds each capture's PSD on 32 kHz (median across periods) and masks the phase where the comb actually sits** — because at VHF/UHF the undisciplined PHC displaced the lines 3–6 kHz off nominal (−24 ppm × 110 MHz ≈ −2.6 kHz plus the sawtooth family offset), and the first two reductions' "strongest lines" in the FM and airband rows were comb pairs exactly 64 kHz apart at phase 5.5 kHz (54–99 % of tuner-row top peaks in one 1 kHz phase cell, `phasecheck`, 2026-09-28). The adaptive mask finds the comb in 98–100 % of FM/airband captures (fold 10–19 dB) and 80–97 % of ATSC captures (fold 5–7 dB); together the masks remove ~40 % of a direct span and ~60 % of a VHF span. The mask covers both parities because lines at even multiples (1.024, 1.088 MHz) appeared at +43 dB, ~6 dB under the odd ones, in the first (odd-only) pass. **Caleb measured the even family on run5 BBG0 with identical treatment of both parities: even − odd = −6.96 dB at n = 32 (clipped MF), −6.01 at n = 312 and −6.93 at n = 390 (unclipped, peak 0.13–0.20) — flat in n over a 12× span.** A timing (duty) asymmetry grows with n (`|tan(π·n·ε_duty)|`, predicting −64 to −42 dB here) and cannot do that; a frequency-independent amplitude/shape asymmetry can, and the record already has it: SDP0's output stage is a fixed-kink nonlinearity in the comb path that *makes* an even family flat in n (CLAUDE.md edge-asymmetry row). Not clipping (same gap at zero clip), not duty. Consequence: the two effects cross over just above a 13 dB pad and **NewHat's comb pad is 10 dB**, so any δ read from an even/odd ratio on this chain is contaminated until the pad goes to 13 dB. (The 5 MHz row is floor-limited — odd lines only 9 dB up — and excluded from that conclusion.) A masked bin in a comb-free capture costs bandwidth and biases nothing. **What the mask covers and what it does not** (checked against Caleb's and the lead's sideband findings, 2026-09-28): the ~±800 Hz receiver-side sideband on every MF/HF line (−10 dBc) lies inside the ±2 kHz line window, and its copy on the ±8 kHz sawtooth satellites (±8.8 kHz) inside the ±1.5 kHz satellite window, so neither survives as a spurious carrier in the direct rows; at 1 kHz bins the windows are 5 and 3 bins wide. **Known residual:** at VHF the sawtooth family sits +8 kHz off-grid with power split between orders 8 kHz apart, so an order at k·32 kHz ± 16 kHz is *not* masked; at 175 MHz the whole family folds to 23 dB and individual lines sit near the floor, so the residual can inflate `occ6` in the ch7–13 rows slightly and cannot touch the pilot figures (a ±5 kHz window at a frequency that is not on any 8 kHz sub-grid — `pilot_in_comb_mask` is recorded per capture). ⚠ **Found by that check on the first reduction:** every ATSC pilot sits 5.44 or 21.44 kHz above a 32 kHz multiple, so the +8 kHz sawtooth satellite lies 2.56 kHz from it — inside the ±5 kHz pilot window — and an *unmasked* window search reported a comb satellite as the "pilot" in **149 of 2,739 BBG0 and 612 of 5,726 NESDR1 captures**, all on weak channels, inflating their contrast and availability by a few dB / tens of percent. The search now applies the mask (0 of 8,465 inside it); every pilot figure on this page is from the masked search, and `tools/nightreduce.py` carries the reason in a comment.

**MF and LF are saturated.** With no pad and no gain control in direct sampling, both converters rail below ~2 MHz on the bare whips (Caleb's ADC sweep: BBG0 |I+jQ| peak 1.13–1.15 at 0.5/1.0 MHz; NESDR1 1.4142 = √2, both rails). BBG0's MF row reads `clip_frac` 4–5e-3, NESDR1's 0.2–0.5. **Every MF and LF amplitude below is an upper bound on a saturated front end**; occupancy and run-length still mean something, absolute levels do not, and a railed waveform manufactures harmonics. Further, in direct sampling the ADC integrates 0–14.4 MHz with no preselector and the DDC selects afterwards, so the MF energy compresses the converter during every HF capture too while those rows' own `clip_frac` reads ~0 — the HF rows are bounds through a compressed front end (`docs/reference/rtlsdr-gotchas.md` #8). An AM-BCB high-pass is now in the FoB1 kit list for this reason.

**No reference.** No usable watermark: the PHC free-ran until 03:43Z on the 28th and no absolute frequency, `r_clock` or drift figure is derived anywhere here. The comb *is* usable retrospectively as a transfer standard for each dongle's crystal error (§7, pending).

## 3 · ATSC pilots — per pair, indoor vs outdoor; per band, which pair

Pilot = max within ±5 kHz of `channel_edge + 309.44 kHz`, dB over the capture's masked band median at 1 kHz RBW; **[availability]** = fraction of cycles with the pilot > 6 dB. Indoor n ≈ 39–50 cycles per channel, outdoor n ≈ 52–142. **Channels marked \* (odd numbers): their pilot sits 21.44 kHz above a 32 kHz multiple, and at UHF the displaced comb's phase is 19.5–20.5 kHz, so the pilot window overlaps a comb cell in 23 % of outdoor captures (356 of 1,569 on BBG0, 925 of 4,240 on NESDR1) and is then searched unmasked. Strong pilots are unaffected (the UHF comb lines sit near the floor, fold 6–7 dB); a reading below ~8 dB on an odd channel is not distinguishable from the comb and its availability is an upper bound.**

| ch | BBG0 + 72 cm indoor | outdoor | Δ | NESDR1 + 14.4 cm indoor | outdoor | Δ |
|---|---|---|---|---|---|---|
| 7 * | 7.4 [0.87] | 6.7 [0.81] | -0.7 | 5.2 [0.34] | 13.8 [0.97] | +8.6 |
| 8 | 4.9 [0.05] | 0.7 [0.0] | -4.2 | 4.3 [0.0] | 2.5 [0.06] | -1.8 |
| 9 * | 1.9 [0.0] | 1.1 [0.0] | -0.8 | 3.6 [0.0] | 6.0 [0.44] | +2.4 |
| 10 | 5.4 [0.26] | 7.7 [0.96] | +2.3 | 10.6 [1.0] | 0.8 [0.0] | -9.8 |
| 11 * | 0.5 [0.0] | 5.6 [0.4] | +5.1 | 0.8 [0.02] | 9.8 [0.93] | +9.0 |
| 12 | 6.9 [0.97] | 0.9 [0.0] | -6.0 | 7.2 [1.0] | 1.4 [0.06] | -5.8 |
| 13 * | 8.2 [1.0] | 2.9 [0.0] | -5.3 | 9.7 [1.0] | 2.8 [0.08] | -6.9 |
| 14 | 5.2 [0.21] | 1.8 [0.0] | -3.4 | 3.0 [0.0] | 0.7 [0.0] | -2.3 |
| 15 * | 4.2 [0.13] | 3.6 [0.15] | -0.6 | 2.6 [0.0] | 11.9 [0.64] | +9.3 |
| 16 | 12.1 [1.0] | 11.3 [0.81] | -0.8 | 7.2 [0.74] | 3.8 [0.27] | -3.4 |
| 17 * | 10.6 [0.85] | 16.6 [1.0] | +6.0 | 10.0 [0.82] | 19.4 [1.0] | +9.4 |
| 18 | 14.4 [1.0] | 21.1 [0.98] | +6.7 | 15.2 [1.0] | 21.6 [0.99] | +6.4 |
| 19 * | 22.5 [1.0] | 26.8 [1.0] | +4.3 | 5.4 [0.5] | 20.3 [1.0] | +14.9 |
| 20 | 16.7 [1.0] | 18.8 [0.98] | +2.1 | 19.9 [1.0] | 20.3 [1.0] | +0.4 |
| 21 * | 14.1 [1.0] | 19.0 [1.0] | +4.9 | 18.9 [1.0] | 21.9 [1.0] | +3.0 |
| 22 | 21.5 [1.0] | 19.5 [1.0] | -2.0 | 18.0 [1.0] | 24.6 [1.0] | +6.6 |
| 23 * | 27.2 [1.0] | 27.8 [1.0] | +0.6 | 21.9 [1.0] | 20.3 [1.0] | -1.6 |
| 24 | 8.1 [0.92] | 20.2 [1.0] | +12.1 | 23.6 [1.0] | 23.1 [1.0] | -0.5 |
| 25 * | 23.0 [1.0] | 14.8 [1.0] | -8.2 | 24.9 [1.0] | 18.8 [1.0] | -6.1 |
| 26 | 12.8 [1.0] | 21.4 [1.0] | +8.6 | 13.2 [1.0] | 13.2 [1.0] | +0.0 |
| 27 * | 9.3 [1.0] | 15.1 [1.0] | +5.8 | 11.7 [1.0] | 16.6 [1.0] | +4.9 |
| 28 | 6.9 [0.72] | 7.5 [0.67] | +0.6 | 4.2 [0.08] | 4.3 [0.24] | +0.1 |
| 29 * | 4.8 [0.26] | 14.2 [0.98] | +9.4 | 8.8 [0.82] | 12.4 [0.99] | +3.6 |
| 30 | 13.4 [1.0] | 13.5 [0.98] | +0.1 | 12.6 [1.0] | 12.7 [0.99] | +0.1 |
| 31 * | 16.0 [1.0] | 23.4 [1.0] | +7.4 | 11.1 [1.0] | 15.8 [0.99] | +4.7 |
| 32 | 18.3 [1.0] | 16.1 [1.0] | -2.2 | 15.3 [1.0] | 15.8 [1.0] | +0.5 |
| 33 * | 15.6 [1.0] | 26.1 [1.0] | +10.5 | 21.2 [1.0] | 18.1 [0.94] | -3.1 |
| 34 | 19.7 [1.0] | 25.5 [1.0] | +5.8 | 11.9 [1.0] | 19.0 [1.0] | +7.1 |
| 35 * | 25.6 [1.0] | 23.6 [1.0] | -2.0 | 22.4 [1.0] | 11.4 [1.0] | -11.0 |
| 36 | 7.5 [0.59] | 14.6 [1.0] | +7.1 | 2.3 [0.27] | 1.7 [0.28] | -0.6 |

**Read across the table:**

- **Outdoors helped UHF and hurt VHF, for both pairs.** UHF (ch 14–36) median pilot contrast: BBG0 14.1 → **18.8 dB** (+4.7), NESDR1 12.6 → **16.6** (+4.0). VHF (ch 7–13): BBG0 5.4 → 2.9 (-2.5), NESDR1 5.2 → 2.8 (-2.4). Per channel the median change is small (BBG0 +1.4 dB, NESDR1 +0.3) with a wide spread (IQR -1.7…+6.0 and -2.2…+6.0): 15/13 channels up by more than 2 dB, 6/8 down. Siting moved individual channels by ±10 dB in both directions (BBG0 ch25 −8.2, ch24 +12.1; NESDR1 ch35 −11.0, ch19 +14.9) — multipath and the tree canopy at UHF, the house at VHF; **which channels a site hears well is a property of the site, not the band.**
- **Availability is the survey's quantity and it barely moved:** channels with the pilot present in ≥ 90 % of cycles — BBG0 19 indoor / 20 outdoor, NESDR1 18 / 20, of 30. Whip-on-a-table in a back yard and whip-on-a-bench indoors give about the same *count* of usable pilots; they disagree about *which*.
- **Per band, which pair wins outdoors:** UHF — **BBG0 + 72 cm** (18.8 vs 16.6 dB median), despite the 14.4 cm being the λ/4 whip at 519 MHz; VHF — neither: medians 2.9 (BBG0) and 2.8 (NESDR1), both under the 6 dB availability line outdoors. A system statement about the pairs as they will deploy; it says nothing about the receivers alone.
- The strongest UHF pilots at FoB0 outdoors, either pair: ch19, ch23, ch33, ch34, ch18, ch31, ch22 (20–28 dB). The weakest, both pairs, both sites: ch9, ch14, ch28, ch36 (never available).

## 3b · The clean comparison: the same host and whips, outdoors then indoors (run6, 2026-09-30)

*Added 2026-09-30. Bob moved NewHat indoors for rain on the evening of the 29th and asked for run5's plan repeated; run6 ran 03:35–12:30Z, 134 cycles, 8,576 captures per dongle, **0 errors, 0 reopens, 268 device opens per dongle** — the first night on the open-once tool (§6). Same host, same whips (a claim: "moved indoors, whips assumed unchanged"), same tool, same masked reduction; siting is the only intended variable. The Saturday indoor runs (§3) were on the lab bench with NESDR1 on its dead branch; this is the pair the baseline should be read from.*

| ch | BBG0 + 72 cm outdoor | BBG0 indoor (Tue) | Δ | NESDR1 + 14.4 cm outdoor | NESDR1 indoor (Tue) | Δ |
|---|---|---|---|---|---|---|
| 7 * | 6.7 [0.81] | 9.5 [0.73] | +2.8 | 13.8 [0.97] | 6.8 [0.97] | -7.0 |
| 8 | 0.7 [0.0] | 0.3 [0.0] | -0.4 | 2.5 [0.06] | 0.2 [0.0] | -2.3 |
| 9 * | 1.1 [0.0] | 1.0 [0.0] | -0.1 | 6.0 [0.44] | 0.9 [0.0] | -5.1 |
| 10 | 7.7 [0.96] | 2.2 [0.0] | -5.5 | 0.8 [0.0] | 1.5 [0.0] | +0.7 |
| 11 * | 5.6 [0.4] | 5.0 [0.01] | -0.6 | 9.9 [0.93] | 5.7 [0.25] | -4.2 |
| 12 | 0.9 [0.0] | 2.0 [0.0] | +1.1 | 1.6 [0.06] | 2.1 [0.0] | +0.5 |
| 13 * | 2.9 [0.0] | 1.5 [0.0] | -1.4 | 3.0 [0.08] | 1.9 [0.01] | -1.1 |
| 14 | 1.8 [0.0] | 3.8 [0.0] | +2.0 | 0.6 [0.0] | 2.1 [0.0] | +1.5 |
| 15 * | 3.6 [0.15] | 3.2 [0.0] | -0.4 | 11.9 [0.64] | 2.2 [0.0] | -9.7 |
| 16 | 11.2 [0.79] | 0.9 [0.0] | -10.3 | 3.7 [0.27] | 2.8 [0.0] | -0.9 |
| 17 * | 16.6 [1.0] | 12.6 [1.0] | -4.0 | 19.4 [1.0] | 7.6 [0.86] | -11.8 |
| 18 | 21.1 [0.98] | 13.6 [1.0] | -7.5 | 21.5 [0.99] | 14.6 [1.0] | -6.9 |
| 19 * | 26.7 [1.0] | 21.1 [1.0] | -5.6 | 20.2 [1.0] | 17.6 [1.0] | -2.6 |
| 20 | 18.8 [0.98] | 19.6 [1.0] | +0.8 | 20.2 [1.0] | 19.3 [1.0] | -0.9 |
| 21 * | 18.9 [1.0] | 19.4 [1.0] | +0.5 | 21.9 [1.0] | 15.0 [1.0] | -6.9 |
| 22 | 19.4 [1.0] | 22.4 [1.0] | +3.0 | 19.9 [1.0] | 25.8 [1.0] | +5.9 |
| 23 * | 27.8 [1.0] | 19.6 [1.0] | -8.2 | 20.3 [1.0] | 23.7 [1.0] | +3.4 |
| 24 | 20.3 [1.0] | 20.9 [1.0] | +0.6 | 23.1 [1.0] | 9.6 [0.77] | -13.5 |
| 25 * | 14.8 [1.0] | 16.6 [1.0] | +1.8 | 18.8 [1.0] | 20.4 [1.0] | +1.6 |
| 26 | 21.4 [1.0] | 9.8 [0.9] | -11.6 | 13.1 [1.0] | 4.8 [0.21] | -8.3 |
| 27 * | 15.1 [1.0] | 10.3 [1.0] | -4.8 | 16.6 [1.0] | 9.0 [0.99] | -7.6 |
| 28 | 7.5 [0.67] | 3.7 [0.0] | -3.8 | 4.3 [0.24] | 2.2 [0.0] | -2.1 |
| 29 * | 14.2 [0.98] | 5.7 [0.4] | -8.5 | 12.3 [0.99] | 4.5 [0.01] | -7.8 |
| 30 | 13.5 [0.98] | 7.3 [0.85] | -6.2 | 12.6 [0.99] | 7.2 [0.83] | -5.4 |
| 31 * | 23.4 [1.0] | 14.1 [1.0] | -9.3 | 15.7 [0.99] | 14.8 [1.0] | -0.9 |
| 32 | 16.0 [1.0] | 15.9 [1.0] | -0.1 | 15.8 [1.0] | 11.2 [1.0] | -4.6 |
| 33 * | 26.1 [1.0] | 23.3 [1.0] | -2.8 | 18.0 [0.94] | 15.8 [1.0] | -2.2 |
| 34 | 25.5 [1.0] | 20.1 [1.0] | -5.4 | 19.0 [1.0] | 15.6 [1.0] | -3.4 |
| 35 * | 23.5 [1.0] | 19.3 [1.0] | -4.2 | 11.4 [1.0] | 22.1 [1.0] | +10.7 |
| 36 | 14.6 [1.0] | 7.2 [0.94] | -7.4 | 1.7 [0.28] | 3.2 [0.0] | +1.5 |

- **Indoors costs UHF pilots 5 dB and VHF 1 dB, on both pairs:** UHF median contrast BBG0 18.8 → **14.1** (−4.7), NESDR1 16.6 → **11.2** (−5.4); VHF 2.9 → 2.0 and 3.0 → 1.9. BBG0's indoor UHF median is *identical* to its Saturday bench figure (14.1), which says the house, not the bench, set that number.
- **Per channel the move is a loss with a wide spread:** median −3.3 dB (BBG0; IQR −6.0…+0.4; 16 channels down more than 2 dB, 12 flat, 2 up) and −2.4 dB (NESDR1; IQR −6.9…+0.2; 18 / 9 / 3). The big losers are 8–13 dB down (BBG0 ch26 −11.6, ch16 −10.3, ch31 −9.3, ch29 −8.5, ch23 −8.2; NESDR1 ch24 −13.5, ch17 −11.8, ch15 −9.7), while a few channels *gain* indoors (ch22 +3.0 / +5.9, NESDR1 ch35 +10.7, ch7 +2.8) — the same lesson as §3, now without the bench confound: **which channels a site hears is a property of the site.**
- **Availability drops:** pilots present in ≥ 90 % of cycles BBG0 20 → **17**, NESDR1 20 → **14** of 30. That is the survey's number for "indoors on a whip": half to two-thirds of the market's pilots still usable, on a receiver on a table with no antenna to speak of.
- **FM and airband floors indoors are the outdoor floors, not the Saturday bench's:** BBG0 FM −29.0 dB(P) indoors vs −28.7 outdoors (the bench read −23.5, 5 dB of lab noise); airband −32.8 vs −33.7. Line contrast on FM rose indoors (15.9 vs 12.7 dB) and on airband fell (10.8 vs 13.9); NOAA's floor fell 7 dB indoors on BBG0 (−29.6 vs −22.1) with its lines 2 dB weaker. Occupancy at 6 dB: FM 0.17 indoors vs 0.11 outdoors on BBG0 — the house adds structure to the FM band that the yard did not have.
- **Direct sampling barely moved:** BBG0's HF floors indoors are within ±1 dB of outdoors at 2.5–10 MHz (12.5 MHz +5 dB indoors); NESDR1's within 1–3 dB; MF and LF remain saturated on both (bounds only). Whips a few thousandths of a wavelength long do not know which side of a wall they are on.
- **Temperature (SoC proxy, per-minute log for the last hour):** 43.3–49.9 °C indoors, a 6.6 °C swing that tracks CPU load, against 30–34 °C outdoors; the PHC's crystal read **−27.68 / −27.65 ppm** (BBG0 / NESDR1, pilot-corrected) indoors tonight against −24.1 ppm outdoors — quoted as a proxy correlation only, the crystal being on the I210 card (`board-outline-and-enclosure.md`, requirements from the field). **Amended 2026-09-30 (Caleb, `0c699fb`):** the same comb-spacing scale re-read at ~13Z indoors gave −27.54 ppm on BBG0 against run6's whole-night mean of −28.35 ppm (the uncorrected grid slope, n = 57; the −27.68 above is the same night with the dongle's ε_d removed), a **+0.81 ppm move of the XO with the SoC at 44.6 °C, inside run6's 43.9–46.1 °C** — a change the proxy did not see, which is the direct evidence that the SoC is a load proxy and not a crystal temperature. His 3-capture spacing scale predicted the receiver-side beat null at +27.54 ppm and the tracked null landed at 27.52 ppm.
- **PHC state differs between the two groups and is masked, not ignored:** run6's PHC was *recorded as* unstepped and unservoed (`adj = 0`) — ⚠ **refuted 2026-10-01, see §3c**; the servo was running — which puts the receiver-side beat at −10 dBc 785 Hz from every comb line (inside the ±2 kHz line mask) and the sawtooth satellites at ±8 kHz (inside the fixed satellite windows); run5's servoed portion had them at 4.2–4.7 kHz (masked by the run-specific window in `nightreduce.py`).

## 3c · run7, the post-capacitor indoor night (2026-09-30/10-01) — and the L leg loses UHF comb

**run7: 2026-09-30T23:03:24Z to 11:00Z, NewHat indoors at FoB0, the night before it travelled to FoB1.**
179 cycles, **11,456 captures per dongle, 0 errors, 179 device opens per branch (one per cycle), 0 reopens**,
pins `2 0 / 2 1` unchanged start to end, ended on its deadline. adj 27,285–27,570 ppb (servoed), SoC 43.6–48.5 °C
(BBG0) and 44.1–47.4 (NESDR1), 1,957 raw captures per dongle, 7.8 GB. Conditions differ from run6 in three ways
that are all recorded in the run's own amendment chain (`run7/AMENDMENT-1.txt`, `AMENDMENT-2.txt`): a DS3231 RTC
and a boot unit now set and discipline the clock, **the PHC is servoed rather than at adj = 0**, and SDP1 feeds a
rebuilt two-leg split — BBG0 on the L leg (72 cm whip, 20 dB comb pad, cabled unpadded PPS) and NESDR1 on the U
leg (14.4 cm whip, **series 15 pF C0G replacing a 3 dB pad**, no PPS). A 28-minute pre-capacitor fragment is kept
separately as `run7_precap_stopped`.

### Night two of the open-once experiment: still no wedge

| | run6 | run7 | both nights |
|---|---|---|---|
| captures per dongle | 8,576 | **11,456** | 20,032 |
| device opens per branch | 268 | **179** | 447 |
| wedges | 0 | **0** | **0** |

From the measured per-open hazard of ~1/4,288, the likelihood ratio for a per-**open** cause over a
per-**capture** one is `exp((N_captures − N_opens)/4288)`: **13.9:1 for run7 alone and 96:1 for the two nights
together** (and 6.94 × 13.87 = 96.3, so the nights multiply). **RECONCILED with Caleb 2026-10-01: 96:1 is the
figure to use.** His night-one 6.9:1 reproduces here exactly; his "~32:1 projected for two" he has withdrawn as a
guess rather than a computation — two nights at run6's size would have been 6.94² = 48.2, and run7 was 34 % longer. The direction is not in doubt: open-once has now run
20,032 captures on 447 opens with nothing wedging, where the per-tune-open regime wedged four times.

#### ⚠ A second candidate cause for any block-to-block step in a run ≥ 10 h — the servo supervisor, not a device open

**Survey, 2026-10-01, folded in here because it bears on how this experiment's successor runs are read.**
`servosup.sh` relaunches `tm2servo` every **36,000 s by design** — the same `run 36000` argument that silently sets the
servo's gains (`docs/design/bbgld-phc-discipline-lessons.md` §9). One fired **mid-run at 03:15Z during run9**. It resumes
from the existing `adjfine` rather than stepping, and she verified **comb continuity from the RF rather than from the pin
dump** — the right method, since a pin dump cannot distinguish a live PEROUT from one an `igb` reset has silently
un-armed (RULE 1). So run9's data is sound.

**What it changes for the wedge result: nothing.** A relaunch opens no dongle, so it cannot move either count in the table
above, and the 96:1 stands. **What it changes is the attribution of a step.** Every run longer than ~10 h now contains at
least one relaunch boundary, so *"a block-to-block shift appeared, and a device open happened near there"* has a second
candidate with no error anywhere — check the relaunch timestamps before crediting an open. Two independent event streams,
both roughly hourly-to-nightly in cadence, and only one of them is recorded in the capture metadata.

This is the *benign* direction of the confound — it cannot inflate a likelihood ratio built on **absences** of a failure.
The dangerous direction is manufacturing a positive: a spurious "opens perturb the data" finding in a long run, which is the
claim the open-once experiment exists to test, and which would be read as evidence **against** the regime it vindicates.
Same family as `compare two runs → ask what else changed`, with the wrinkle that here the thing that changed is on a fixed
10-hour timer rather than a human's hand.

### Night three (run9, FoB1): still no wedge — the stopping rule is met, and the experiment is closed

**Counts from Survey, 2026-10-02, read from the tool's own per-capture accounting** (`opens_this_branch` /
`reopens_this_branch` in `scan.jsonl`), not from a log grep — her first grep counted *"Allocating 16 zero-copy buffers"*
lines, which fire per **capture**, and reported 9,561 "opens" before she caught it. ⚠ A log line that looks like an open is
not an open; the tool's accounting is the authority, and this is the `pgrep -f`-counts-itself family one level up.

| | run6 (FoB0) | run7 (FoB0) | **run9 (FoB1)** | three nights |
|---|---|---|---|---|
| captures per dongle | 8,576 | 11,456 | **17,792** | **37,824** |
| device opens per branch | 268 (2/cycle) | 179 (1/cycle) | **278 (1/cycle)** | **725** |
| wedges | 0 | 0 | **0** | **0** |
| reopens / errors | 0 / 0 | 0 / 0 | **0 / 0** | 0 / 0 |
| LR, per-open over per-capture | 6.94 | 13.87 | **59.4** | **5,721 : 1** |

`exp((37,824 − 725)/4,288) = exp(8.652) = 5,721`, and the nights multiply (6.94 × 13.87 × 59.4 = 5,721), so the two-night
96 : 1 extends as it should. Run9 ran to its 12:00Z deadline with pins left armed (`SDP0 2 0`, `SDP1 2 1`) and both
dongles released; raw retained at `--raw-every 40`, 3.6 GB per dongle.

**What the number means, stated so it cannot be over-read.** Under the measured per-open hazard of ~1/4,288, **725 opens
predict 0.17 wedges — so zero is the *expected* outcome, not a surprising one, and the three nights do not tighten the hazard
estimate much.** What they do is discriminate between the two causal models: a per-**capture** hazard of the same size
predicts **8.8 wedges** over 37,824 captures, and the probability of seeing none is 1.5 × 10⁻⁴. So the claim is
**"the wedge was per-open, and open-once cuts opens 52× (one per 64-tune cycle instead of one per tune), taking the expected
wedge count for a night from ~2–4 to ~0.06."** It is not "open-once cannot wedge" — a 0.17-wedge expectation over three
nights is a reliability statement, not an impossibility, and a wedge in night ten would be consistent with everything here.

**Stopping rule, as stated before run7: three clean nights.** Met. The open-once regime is **adopted** for the FoB1 node
and the experiment is closed; further nights are operations, not evidence, unless a wedge appears — in which case the
per-capture record (which open, which tune, which cycle) is what to read first, and the servo-relaunch boundary above is
the second thing.

**Two measured caveats from run9 that sit beside the result without touching it** (Survey):

1. The 36,000 s `tm2servo` relaunch fired at **03:15Z** mid-run. Comb continuity across it was confirmed from the RF —
   2.5 MHz on-grid discriminant **+5.2 / +4.8 / +3.7 / +4.8 dB** over cycles 144–147, inside the run's own scatter — so no
   step and no comb loss. The subsection above says why this matters anyway.
2. **The servo's error grew through the morning:** ±44 ns at 03:20Z → **−190 to −313 ns at 12:00Z**, consistently
   negative, 695 of the last 2,000 one-second samples beyond ±150 ns, while `adj` walked +27,010 → +26,452 ppb (−0.56 ppm
   over ~9 h). Reads as the slow PI (`kp 0.044, ki 0.001`, the `run 36000`-derived gains) lagging a frequency ramp rather
   than noise; **not yet shown**, and the lead owns the servo. For the wedge count it is irrelevant; for anyone using run9's
   late-morning hours it means **the watermark epoch is off GNSS by a few hundred ns** — fine for levels and availability,
   not for timing.

### Indoor repeatability, both runs masked identically

The reduction now computes **one union satellite mask across eras** so run6 (no recorded adj, masked at 8,000 Hz — ⚠ mispositioned, §3c) and
run7 (servoed, family at 4,568 Hz) have the same bins removed — without that, the two runs' floors would be two
different measurements and the difference would read as repeatability. Union offsets **4,568 / 8,000 / 9,136 /
13,704 Hz**, and `unmasked_orders()` reports **no order missed to |M| = 14**, because at this adj seven sidebands
make one comb spacing plus 86 Hz and the ladder wraps onto the masked positions.

| | BBG0 run6 → run7 | NESDR1 run6 → run7 |
|---|---|---|
| UHF pilot contrast, median of ch14–36 | 14.2 → **16.3 dB** | 10.9 → 10.1 dB |
| VHF pilot contrast, median of ch7–13 | 1.9 → 1.6 dB | 2.0 → **8.8 dB** |
| pilots available ≥ 90 % of cycles | 19 → 15 of 30 | 16 → 16 of 30 |
| LF floor (0.3 MHz, comb masked) | −51.5 → −52.1 dB(P) | −31.7 → **−48.0 dB(P)** |
| MF floor (1 MHz) | −52.0 → −52.1 | −45.6 → **−48.9** |
| LF clip fraction | 0.000 % | **43.7 % → 0.000 %** |
| MF clip fraction | 0.361 % → **0.000 %** | **21.1 % → 0.000 %** |

**NESDR1's direct-sampling rows are VALID in run7 and were amplitude-void before.** Its Q branch sat at full
scale on 43.7 % of LF samples and 21.1 % at MF in run6; with the capacitor both read 0.000 %, and Caleb's
DC-tuned check — the only tune that can see a square wave's clipping flat top — went **rms 0.780 → 0.0769,
52.07 % → 0.000 % at full scale**. Its LF floor is **16.3 dB quieter**, which is the clearest single improvement
in the run. ⚠ Read the *count* of strong lines the other way round: run6's LF row showed 85 bins over +10 dB and
41 over +20 dB, run7 shows 9 and 0. Hard limiting creates structure as well as destroying levels, so most of
run6's lines were products of the limiter. **Fewer detections, all of them real.**

**NESDR1 also gained VHF**, 2.0 → 8.8 dB of median pilot contrast, with ch7 at 21.3 dB, ch11 at 20.2 and ch8/9/13
crossing from nothing to 8.6/8.8/9.8 dB. The injected comb is in the antenna path ahead of the tuner, so ~40 dB
less MF comb desenses the tuner-mode front end as well as the direct one. *Requirement-matching, not a transfer
result:* these are levels and availabilities measured at a site.

**BBG0's MF/AM rows are usable**, clip 0.361 % → 0.000 %, floors unchanged within 0.6 dB. That door opened at the
rebuild with its 20 dB pad rather than tonight; the capacitor on the *other* leg added +2.3 dB to BBG0's DC level
through the shared splitter, which costs headroom without restoring clipping.

### ⚠ The L leg lost its UHF comb, and the decomposition says why

Per-capture fold at ATSC ch22 (518.809 MHz), **gain 29.7 dB in every run so there is no gain confound**, with the
contrast split into its two medians, because a fold score is a contrast and either half can move it
(`tools/combcell_series.py`):

| run | condition | dongle | on-grid | floor | contrast | ≥ 8.0 dB gate |
|---|---|---|---|---|---|---|
| run5 | outdoor, pre-rebuild | BBG0 | 18.65 | 14.12 | 4.29 | 0 of 34 |
| run5 | outdoor, pre-rebuild | NESDR1 | 22.29 | 15.71 | 6.27 | 0 of 36 |
| run6 | indoor, pre-rebuild | BBG0 | 15.74 | 7.19 | **8.47** | **26 of 36** |
| run6 | indoor, pre-rebuild | NESDR1 | 17.94 | 6.88 | 11.33 | 36 of 36 |
| **run7** | indoor, post-capacitor | **BBG0** | **8.56** | 4.79 | **3.73** | **0 of 36** |
| **run7** | indoor, post-capacitor | **NESDR1** | **22.95** | 7.67 | **15.35** | **36 of 36** |

Rival grids in run7 are structured, not flat — BBG0 16 kHz 1.46 / 30 kHz 0.34 / 34 kHz 0.37, NESDR1 8.16 / 0.54 /
0.46 — so both are a real comb and not a carrier masquerade.

**BBG0's UHF comb is below the gate on every capture of the night** (contrast median 3.73 dB, sd 0.91), which
**confirms the "out of scope" disposition** in `docs/design/fob1-rf-chain-configuration.md` more firmly than the
16-raw estimate of 5.86 dB behind it. It is also **stable, not drifting**: contrast–SoC correlation −0.39,
contrast–adj −0.24 over 43.6–47.4 °C, so the disposition-changing outcome (stable and comfortably *above* the
gate) did not occur. The decomposition names the cause: BBG0's **comb line** is 14.4 dB below NESDR1's (8.56 vs
22.95) while its **floor is 2.9 dB quieter** (4.79 vs 7.67). A weak comb, not a busy band.

**And it is a loss, not a standing limitation: BBG0 was above the gate on 26 of 36 captures in run6 and is above
it on none now**, its comb line down **7.18 dB**. ⚠ **Record it in Caleb's corrected words (2026-10-01), which
replace his own earlier "coverage the design never specified":** *the L leg has no UHF requirement, but it
demonstrably carried usable UHF comb before the rebuild and no longer does — a regression in a non-required cell,
not absent coverage.* "Never specified" is true of the design document and misleading about the hardware, which is
the worse kind of true. The disposition is unchanged: do not plan a BBG0 UHF reference at FoB1. NESDR1's moved the other way, **+5.01 dB** on the line and
+4.02 on the contrast. **CAUSE, from the lead's level budget (2026-10-01, `1a31aea`) — intended, not a fault.** The pre-rebuild comb
reached BBG0 through a 10 dB pad, the PPS combiner, the 2-way split and the antenna combiner; the rebuild moved the
split ahead of a 20 dB pad and took the PPS combiner out of that leg's comb path:

| | path loss |
|---|---|
| pre-rebuild | 10 (pad) + 3.5 (PPS combiner) + 6 (split) + 6 (antenna combiner) = **25.5 dB** |
| now | 6 (split) + 20 (pad) + 6 (antenna combiner) = **32.0 dB** |
| predicted change | **−6.5 dB** against **−7.18 dB measured**, residual **0.68 dB** |

So the L leg's UHF comb was **spent deliberately on the pad that keeps BBG0's MF direct path clean**, which retires
both earlier framings: *"coverage the design never specified"* was too generous (it existed and was traded) and
*"a regression to recover"* too alarming (nothing broke). ⚠ **The budget's weakest input is the pre-rebuild 10 dB
pad, which was never stepped**, and the closure is sensitive to it — at 13 dB the residual would be 2.32 dB, at
6 dB it would be 4.68. So "the budget closes" and "the pre-rebuild pad was 10 dB" are **one statement, not two
independent ones**: mutual corroboration between the measurement and the recorded value, not confirmation of
either. It does mean the closure is informative rather than automatic.

⚠ **Still NOT attributed to any single component** — the pre-rebuild injector path is poorly documented and its
pads were mislabelled. The direction is
what the L leg's 20 dB pad would do, and that pad was fitted to stop BBG0 clipping at MF, so the trade is
MF headroom bought with UHF comb. ⚠ **Do not read the between-leg difference as the capacitor's high-pass
shape**: the capacitor alone predicts a monotonic +20.0 / +19.2 / +1.2 dB between bands where the measured U − L
runs +12.7 / +7.2 / **−6.3**, half the size and the wrong sign at UHF, and both the capacitor and the two whips
(14.4 cm is a quarter wave at 520 MHz, right on the tune; 72 cm is 1.25 wavelengths there) predict the same sign,
so the sign is not evidence and the non-monotonicity is (the lead withdrew his own attribution, `8ccab5e`).

**Consequence for FoB1, stated as a requirement rather than a plan:** a UHF comb reference on the L leg needs
more comb at UHF without more at MF, which is what a series capacitor does and what more or less pad cannot. The
U leg is the demonstration: swapping its 3 dB pad for 15 pF removed a 52 % rail at MF *and* raised its UHF comb
line 5 dB.

### WWVB: unmeasurable from the reduced spectra at this comb frequency, and a false positive caught

The reduction's WWVB field read **+10.2 dB on NESDR1**, which would have been the first WWVB detection in this
project. **It is the comb, not WWVB.** At 32 kHz the second harmonic sits at 64 kHz and its sawtooth satellite at
`64 kHz − f_m`; with the PHC servoed, f_m is 4,572 Hz, putting the satellite at **59,428 Hz — 0.57 of a 1 kHz PSD
bin from 60,000 Hz**, so a strong line leaks into the WWVB bin however well its own bins are masked. A 2 Hz look
at the same night's retained raw settles it: **nothing coherent at 60.000 kHz on either dongle** (the best bin in
±30 Hz has a min-across-captures excess of +10.9 dB on BBG0 at 59,982 Hz and +0.9 dB on NESDR1, against a
quiet-bin 99th percentile of +3.6 and +19.4 respectively), while the satellite reads +16 dB (BBG0) and +28 dB
(NESDR1). BBG0's 59,982 Hz line is persistent across captures but sits **18 Hz — 300 ppm — below 60 kHz**, two
orders of magnitude outside any error this instrument can make, and appears on one dongle only, so it is local to
BBG0 and not WWVB.

**`nightreduce` now refuses the number instead of reporting it** when a masked comb bin lies within 1.5 PSD bins
of 60 kHz, recording `wwvb_unmeasurable` with the distance. At adj = 0 the satellite is at 56 kHz, 4 bins away, so
**run1–run6's WWVB non-detections stand as valid bounds** and only the servoed era is affected. Planning
consequence: **a WWVB campaign needs the comb off, a comb frequency whose satellites miss 60 kHz, or raw-
resolution analysis** — the stored 1 kHz spectra cannot answer it while the PHC is servoed at this comb
frequency. Antenna remains the binding constraint either way: the 16.3 dB floor improvement landed on the dongle
with the 14.4 cm whip, while BBG0's 72 cm whip keeps a 4 dB quieter LF floor and gained nothing.


### ⚠ Amendment, 2026-10-01 — the lead's challenge to the 7.18 dB, answered; and two of my own findings against me

**The challenge (lead).** run6 records no `adj`, so the reduction falls back to f_m = 8,000 Hz; but the servo was
running through run6, so its true f_m was ~4.6–5.0 kHz. At adj = 0 the dominant order at 519 MHz lands *on* the
nominal grid, anywhere near the servo's operating point it is displaced ~18–20 kHz — so if the fold takes its
on-grid median at the nominal grid or the assumed f_m, run6's "comb line" could be a different ORDER from run7's
and 7.18 dB is well inside what that would produce.

**Answer: the 7.18 dB stands, and it needs no f_m at all.** `combcell_series.cell_medians` takes the on-grid
median as `nanmax` over all 128 located phase cells of the fold, per capture, with no f_m input and no nominal-grid
reference. The recorded phases prove it located them rather than assumed them:

| | located phase, 36 captures |
|---|---|
| run6 BBG0 | **17,125 Hz** in 35 of 36 (17,375 in one) |
| run7 BBG0 | **17,875 Hz** in 35 of 36 (18,125 in one) |
| run6 / run7 NESDR1 | 17,125 Hz and 17,875 Hz, 36 of 36 each |

Different phases in the two runs, tight within each, found without being told anything — so the fold followed the
dominant order on both sides and the comparison is like-for-like.

**And it settles the lead's premise by a second route: run6 was NOT at adj = 0.** At adj = 0 the dominant order
(M = 4, f_m = 8,000) lands at 4 × 8,000 = 32,000 ≡ phase 0. run6's sits at 17,125 Hz. The servo was running.

**⚠ MY OWN f_m ESTIMATOR FOR run6 FAILED ITS CONTROL, so no f_m is published for run6.** Measuring the sideband
spacing from the raw by autocorrelating the fine spectrum returned **3,519 Hz median for run7, where its recorded
adj gives 4,572** — the estimator cannot recover the known answer, plausibly because 32,000/7 = 4,571 Hz makes the
comb's own periodicity degenerate with the ladder in that window. **A number from an estimator that fails its
control is not a measurement**, so run6's f_m remains unmeasured and the fallback is recorded as what it is.

**Consequence, which is the real cost of the fallback:** run6's *satellite mask* sat at 8,000 Hz where its
satellites were elsewhere, so run6-side **floors** in the table above exclude the wrong bins. The effect is
bounded by an independent check — this reduction's run6 UHF pilot median is **14.2 dB** against **14.1 dB** computed
for §3b under the old mask, so the pilot medians move ≤ 0.1 dB — but the floors carry the caveat and a future
re-reduction of run6 should fit its f_m from its own raw with an estimator that passes a control first.


## 3d · When a correction stops being a correction: the comb mask now hides 78–81 % of the band

**The numbers first, because the next person writing a mask needs them more than the conclusion** (the lead's
framing, and he is right that this belongs in its own section rather than a caveat):

| | run6 | run7 |
|---|---|---|
| `mask_frac`, median over ATSC captures | **0.782** | **0.811 – 0.813** |
| ATSC captures whose pilot bin falls INSIDE the mask | 2,186 of 4,020 (**54 %**) | 2,413–2,859 of 5,370 (**45–53 %**) |
| captures forced onto the widened-window fallback | 2,265 (**56 %**) | 2,575–3,894 (**48–72 %**) |

**Why.** Masking a comb line at ±2 kHz plus three satellite orders at ±1.5 kHz, unioned across two eras (4 offsets
× 2 signs), leaves under a quarter of each 32 kHz period: 4,000 + 8 × 3,000 = 28,000 of 32,000 Hz. Each step was
individually justified — the line mask is needed, three orders are needed because the ladder wraps, the union is
needed so two eras are masked identically — and the total was never checked. **I introduced the union on
2026-09-30 and did not look at `mask_frac` until the lead's f_m question sent me back through the records.**

**What survives, and what does not.** The floors and pilot medians survive, bounded by an independent cross-check:
this reduction's run6 UHF pilot median is 14.2 dB against 14.1 computed under the old, much narrower mask for
§3b — so ≤ 0.1 dB. A median over the surviving quarter of a band is still a median over hundreds of bins. What does
not survive is the *claim to be a light touch*: at 80 % the mask is choosing the sample, and a reader cannot tell
from a floor figure whether the comb was removed or the band was.

**This is `aggregation-hides-the-signal` with the mask as the aggregation**, and a sharper instance than the one
that rule was written from — there an aggregation chosen for readability removed what the check existed to find;
here a *correction* grew until it removed most of what was being corrected. The general form worth carrying:
**a correction has a width, and the width needs a budget just as the correction does.**

**Fix, with the lead's preference and the reason for it:** mask by **measured satellite amplitude** rather than a
fixed ±1.5 kHz, so the mask's width is a function of what is actually present and **self-limiting when the
satellites are weak** — which is most of the band most of the time. The alternative, simply narrowing the windows,
trades one arbitrary constant for another. Not done here: run7's numbers are published under the wide mask with
the cross-check as their bound, and re-reducing both nights under an amplitude-driven mask is the follow-up.


## 4 · FM, VOR/airband, NOAA, cellular/pager

Floor = masked band median in the run's dB(P) units (gain recorded; comparable only within a pair at the same gain — FM 90.9 forced step-downs and is excluded). "Strongest line" = the most frequent top peak's median contrast.

| band | metric | BBG0 + 72 cm indoor | outdoor | NESDR1 + 14.4 cm indoor | outdoor |
|---|---|---|---|---|---|
| FM 88–108 (9 tunes, 90.9 excluded) | band-median floor, dB(P) | -23.5 | -28.7 | -30.6 | -31.6 |
| FM 88–108 (9 tunes, 90.9 excluded) | strongest line over floor, dB (median of tune medians) | 12.4 | 12.7 | 12.2 | 10.9 |
| FM 88–108 (9 tunes, 90.9 excluded) | occupancy > 6 dB (fraction of unmasked 1 kHz bins) | 0.04 | 0.11 | 0.08 | 0.10 |
| VOR/airband 108–134 (8 tunes) | band-median floor, dB(P) | -28.1 | -33.7 | -34.0 | -34.5 |
| VOR/airband 108–134 (8 tunes) | strongest line over floor, dB (median of tune medians) | 15.9 | 13.9 | 17.5 | 14.4 |
| VOR/airband 108–134 (8 tunes) | occupancy > 6 dB (fraction of unmasked 1 kHz bins) | 0.05 | 0.05 | 0.06 | 0.07 |
| NOAA 162.475 | band-median floor, dB(P) | -25.8 | -22.1 | -28.5 | -27.3 |
| NOAA 162.475 | strongest line over floor, dB (median of tune medians) | 16.5 | 12.6 | 10.9 | 16.8 |
| NOAA 162.475 | occupancy > 6 dB (fraction of unmasked 1 kHz bins) | 0.12 | 0.07 | 0.10 | 0.10 |
| cellular/pager 731–1975 (8 tunes) | band-median floor, dB(P) | -33.9 | -29.9 | -30.1 | -31.0 |
| cellular/pager 731–1975 (8 tunes) | strongest line over floor, dB (median of tune medians) | 7.7 | 8.8 | 10.0 | 7.9 |
| cellular/pager 731–1975 (8 tunes) | occupancy > 6 dB (fraction of unmasked 1 kHz bins) | 0.00 | 0.00 | 0.00 | 0.00 |

- **Outdoors lowered the FM and VOR floors** — BBG0 -23.5 → -28.7 dB(P) on FM and -28.1 → -33.7 on airband; NESDR1 by 1–1.5 dB — the indoor floor carries the house (LED/switching noise at VHF), not the band. **With the comb masked where it actually sits, the strongest genuine lines in these bands are 10–18 dB over the floor, not the 24–28 dB the first reduction reported (those were comb pairs 64 kHz apart, §2), and occupancy at 6 dB is 0.03–0.12 over the unmasked 40 % of each span.** The bands are populated; a whip hears them; nothing in them is strong.
- **FM line contrast outdoors: BBG0 + 72 cm 12.7 dB, NESDR1 + 14.4 cm 10.9** — after masking, the two pairs read alike within 2 dB on FM and airband (13.9 vs 14.4); the earlier "shorter whip wins FM by 6 dB" was the comb reading differently through the two chains and is withdrawn. Contrast, not level, throughout.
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
- **The comb's epoch record is in these captures.** run5 timeline (Caleb, verified by readback): PHC stepped +1,138,076 s at **03:36:27Z** → SDP1's PEROUT stopped (HF 10 MHz fold 26.1 → 0.7 dB on BBG0, 16.8 → 0.5 on NESDR1) while sysfs still read `2 1`; re-armed **03:41:49Z** (epoch A, 75 s); PHC phase-stepped onto TAI and both PEROUTs re-armed **03:43:04Z** (epoch B); `tm2servo` closed from then. **03:36:27Z → 03:41:49Z is a comb-free ~~antenna-only~~ control set** — ~~armed pins~~, known-good chain, comb provably absent, ~~nothing else changed — the cleanest such window on record~~. The PHC rate before the step was ~~**17.832 ppm slow vs GNSS**~~ **~24 ppm slow** (Caleb, TM2 phase walk; see the correction below); after 03:43Z it is steered and time-varying. A clock step killed the ~~frequency-mode~~ PEROUT (SDP1, comb) but not the ~~target-time~~ one (SDP0, PPS): `docs/reference/fob1-bringup-checklist.md` "survives-what" table, CLAUDE.md RULE 1 ("step first, then arm").
  ⚠ **CORRECTED 2026-12-21 (Caleb, with Survey's OK), three points, from my session log of that night (excerpt in the caleb worktree's `NOTES/step-20260928-tm2/`):**
  1. **The window is NOT a clean antenna-only control. Caveat it before any use.**
     - **Pins in NONE [M].** My `establish()` call, started 03:41:22Z, released both pins (sysfs `0 0` on SDP0 and SDP1 in its output at 03:41:35Z) and then failed to re-arm on a path error. The 03:41:49Z re-arm started SDP1 at 03:41:50.5Z and SDP0 at 03:41:52.0Z, so both pins sat in func NONE, an undefined state (RULE 2), for 15–30 s.
     - **A PHC step inside the window [M].** tm2servo stepped the whole PHC by −493.9 ms at 03:40:58Z.
     - **SDP1 possibly not silent [A] until tested.** This is Hardy's candidate on the I210 datasheet's FREQOUT loop, which toggles the pin once per catch-up step (~8 ns). If so, SDP1 was driving a ~60–62.5 MHz square into the injector during the comb's ~583 s catch-up, aliasing to ~3–5 MHz on the 28.8 MHz direct-sampling RTLs.
       - Supporting it: after the step, TIM-TM2's `count` field advanced 11,156–31,225 per message. Before the step and after the re-arm it advanced ~1–2 per message. (u-blox documents it as a rising-edge counter; on this firmware it ran ~1.35 per second against a clean 1 PPS, per the ε_scale bullet below.)
       - The test: a strong line at ~3–5 MHz in run5's direct-sampling captures during 03:36:27–03:41:2xZ and not after 03:42Z. A line confirms the burst. An absence does not exclude it, because the alias moves with the catch-up step's exact period.
     - **What survives at most:** "comb absent from its own grid, pins armed, PHC unstepped" for 03:36:27–03:40:58Z, conditional on that test.
  2. **The rate.** 17.832 was µs of phase per TM2 `count`, not per second. Per second the PHC was ~24 ppm slow: 24.4 µs/s from the edge walk 03:28→03:35Z, and 24.6 µs/s from PHC − REALTIME across 03:36:27→03:37:42Z. The ε_scale bullet below had already withdrawn 17.832 for the same reason the same day; this line had kept it.
  3. **The modes.** "Frequency-mode" and "target-time" were wrong for this driver. On stock igb the 1 Hz PPS is FREQOUT too (MEASURED 2026-12-21 from the i210's registers, `docs/reference/perout-on-the-i210.md`). The two pins differ in half-cycle, not mode: a FREQOUT output catches up a forward step Δ in about Δ × 8 ns ÷ half-cycle, so ~583 s for the comb and ~18 ms for the PPS here.
  ⚠ **TESTED 2026-12-21 (Survey): the burst is CONFIRMED [M], and it is broadband.** Read in place from both dongles'
  per-capture PSDs (1 kHz RBW, `psd_c*.npz` beside `scan.jsonl` in the run5 archive). No hardware was used.
  - **One capture cycle fell inside the window, 03:38:07–03:40:15Z, 64 tunes per dongle.** The reference for each tune is
    the maximum over 30 captures within ±1 h of the step, all outside 03:35:57–03:43:34Z.
    - That cycle carries a new line at least 10 dB above the reference at 45 of 64 tunes on BBG0 and 47 of 64 on NESDR1,
      across the whole plan, 0.3 MHz to 1975 MHz.
  - **Direct sampling:**
    - Both dongles show a line at 4.899 MHz (+36.9 dB on BBG0, +50.0 on NESDR1) and at 7.812 MHz (+34.8, +20.4).
    - NESDR1's strongest is 5.305 MHz at +56.1 dB.
    - 4.899 MHz is where 62.5 MHz lands on a 28.8 MHz ADC: 62.5 − 2 × 28.8 = 4.900 MHz [D].
  - **Tuner mode:** the two dongles show the same lines to within the 1 kHz bin, so the lines are in the RF and not made
    in either receiver.
    - 17 of the 18 strongest (+26 to +48 dB) sit on multiples of 1.5625 MHz, a 640 ns period, 80 of the i210's 8 ns
      ticks. 112.5, 162.5, 187.5, 500, 525, 750 and 875 MHz are among them.
    - Each is displaced by −19 to −30 ppm, and by −24.0 ppm at 750 and 875 MHz (+47 and +48 dB), where the 1 kHz bin is
      worth about 1 ppm.
    - That matches the PHC's ~24 ppm slow rate in point 2, so the emission was timed by the PHC's clock [D]. The dongles'
      own tuning errors are inside that figure, unmeasured; the two agree to about 1 ppm at 875 MHz.
    - The exceptions: 126.867 MHz, and two lines near 1.96 GHz.
  - **Gone after the re-arm:** the next capture of every direct-sampling tune, 03:42:08–03:42:17Z (epoch A, after the
    03:41:49Z re-arm), is no more than +1.7 dB above the reference.
  - **Not observed, the bound:**
    - Nothing was captured from 03:36:27 to 03:38:07Z or from 03:40:15 to 03:42:08Z, so neither the onset, nor the
      03:40:58Z servo step, nor the 15–30 s in NONE is seen.
    - The waveform is open. What is measured is a 1.5625 MHz line family with a strong 62.5 MHz member, not the plain
      ~62.5 MHz square the [A] candidate above described.
      - Lines on the 1.5625 MHz grid that are not multiples of 62.5 MHz (117.1875, 506.25 and 554.6875 MHz among them)
        mean the waveform did not repeat every 16 ns, so it was not a steady once-per-tick toggle: a 640 ns pattern or a
        modulation, open [D].
      - The even multiples of 62.5 MHz (500, 750, 875) do not show this: any edge asymmetry at an 8 ns half-period gives
        strong evens, and they are also multiples of 125 MHz (Caleb, corrected).
      - Hardy's decomposition [A]: every line but one sits on a 12.5 MHz grid (10 ticks) or a 7.8125 MHz grid (16 ticks),
        and LCM(10, 16) = 80 ticks. So the 1.5625 MHz grid may be two tick-locked processes and their products, rather
        than one 80-tick pattern.
        - The exception, 506.25 MHz, would be a product. It reads +32.0 dB on BBG0, mid-range among the 17 [M], so it is
          not obviously the weakest.
        - Comparing the two families' levels across tunes and receivers in the kept spectra would test this. Not done.
      - run5 recorded no `adj`. If the PHC was free-running, its tick and its 25 MHz reference carry one crystal error,
        so the −24 ppm cannot separate a toggle-pattern line from a reference-domain product (Hardy). A burst at a
        nonzero `adj` would.
    - **The source [D]: SDP1, by elimination on the catch-up model** (Caleb). After a forward step Δ a FREQOUT output is
      silent at its own frequency for about Δ × 8 ns ÷ half-period. For Δ = +1,138,076 s that is ~18 ms for SDP0 and
      ~583 s for SDP1, so by 03:38:07Z only SDP1's catch-up could still be running.
      - On that model it would have lasted to ~03:46Z, so it was cut short, which fits epoch A being clean at 03:42:08Z.
      - Caleb's log points to the release rather than the re-arm [A]: TIM-TM2's count went 52261 at 03:41:35Z, pins
        already in NONE, to 52263 at 03:42:01Z, with no jump.
      - The PATH, through the injector or radiated, is not tested here [A].
  - **So nothing from 03:36:27 to 03:43:04Z is a control,** beyond the narrow fact that the 32 kHz grid was empty until
    the 03:41:50Z re-arm. The
    "what survives at most" line above does not survive. The test was the one named above: a line confirms the burst.

## 6 · What broke, and what it cost

- **A third night, indoors, with the open-once tool: 134 cycles, 268 device opens per dongle, 0 reopens, 0 wedges** (run6). At the measured per-open hazard one clean night is **6.9:1** against a per-open cause (corrected 2026-09-30: 5.7:1 was Caleb's estimate at 120 cycles, 6.9:1 is his figure for the final 8,576 captures and 268 opens) — suggestive, not a bound; two more nights would make it ~32:1 (Caleb's stopping rule). A wedge inside the first ~67 cycles would have been the more informative outcome.
- **Four dongle wedges in two nights, two units** — 2,000 / 2,550 / 3,400 / 9,200 open/close cycles — each with the same signature: enumerates, answers control, delivers zero bulk transfers, survives bus reset and re-enumeration, clears only on a power cycle. The first two were attributed to the un-blacklisted DVB kernel driver re-probing on every close; the blacklist was installed on NewHat at 11:38Z on the 27th and the last two happened with it in place, so it was **necessary, not sufficient**. The four counts fit one per-open hazard (MLE 1 in ~4,300; NESDR1's second life 3.6× its first — no unit or wear effect), but opens, captures and bytes are perfectly confounded in all four, so "per-open" is unidentified until a capture design that opens once and retunes in place is run (Caleb writing; `docs/reference/rtlsdr-gotchas.md` #4). **Cost: the Sunday sunrise (run1 died 90 min before it) and the Monday sunrise (run5, 41 min) — the survey's primary MF/HF observable, never once captured outdoors.** Run1 also cycled for 5 h writing failure records that a line count read as data; `nightscan.py` now aborts and exits after 12 empty captures, and run5's two deaths were caught within the hour.
- **NewHat's wall clock was 13 d 4 h 7 m 18 s behind** (the UTC system clock, measured against this host at 01:28Z; the PHC step Caleb applied at 03:36:27Z was +1,138,076.346 s = 13 d 4 h 7 m 56 s, i.e. the same offset plus the +37 s TAI−UTC the PHC was moved onto — two quantities, both correct) at its outdoor boot (no RTC battery → 1970 → stale timesync stamp; `ntpsec -g` never stepped because every configured server is a lab host unreachable from the WiFi subnet). Found from a run record whose `t` disagreed with this host; stepped by hand 01:31Z, Bob's public-NTS server set applied 02:48Z, synchronised 02:56Z. The PHC had been seeded from that clock and was 13 days behind too. Both are now checklist step 0 and `docs/reference/host-commissioning.md` §5 / §5a.
- **NESDR1's direct-sampling branch was mis-recorded as I for a day**; run1/run2's NESDR1 MF/HF rows are the unwired input (§5). Caleb's ADC-liveness sweep corrected it; the trap — "a dead constant looks like a quiet band; only frequency dependence separates unwired from quiet" — is gotcha #10.

## 7 · Open

- **ε_scale per dongle from the comb — done, and it disagrees with the TM2 rate** (`tools/combgridfit.py`, `tools/pilotscale.py`, pre-03:36:27Z captures only). Grid spacing fitted per capture on all `n` (both parities are lines on this chain), HF 5/7.5/10/12.5 MHz, ~53 lines, residual 0.02–0.04 Hz: `slope = spacing/32000 − 1` — BBG0 **−27.81 ppm** (run1, sd 0.09, n 70), **−27.18** (run2), **−24.30** (run4), **−23.99** (run5); NESDR1 **−25.04** (run4), **−24.75** (run5). Independently, the ch22 pilot in *tuner* mode (same crystal clocks LO and ADC; true frequency from the X310 control, −1.135 ppm) gives each dongle's own crystal error with its sign: **BBG0 +0.355 ppm indoors / −0.110 outdoors, NESDR1 +0.757 / +0.604** (sd ≤ 0.02) — sub-ppm, as the TCXOs in both units should be. Since `slope ≈ ε_PHC − ε_d`, the PHC's rate by the RF is `slope + ε_d`: **run1 −27.45 ppm; run5 −24.10 (BBG0) and −24.15 (NESDR1)** — two receivers agreeing to 0.05 ppm. ⚠ **This bullet said "free-run rate", and that word was a RUN-LABEL claim rather than a measured one — corrected 2026-10-01 after Survey showed that every `adj = 0` predating per-cycle adj recording is an assumption wearing a number (she found run6 servoed where it was recorded unservoed, and amended three points of use). The figure survives, but on a different footing, and the new one is stronger: a converged `tm2servo` holds the PHC to GNSS at tens of ns, so the comb slope would then read only the dongle's OWN error — sub-ppm, measured at +0.355/−0.110 (BBG0) and +0.757/+0.604 (NESDR1). A 24–27 ppm PHC rate is 30–80× that and is INCOMPATIBLE WITH A CONVERGED SERVO, so `adj ≈ 0` here is constrained BY THE DATA rather than by what the run was labelled. ⚠ Weaker than "unservoed" though: a servo MID-PULL-IN is not excluded by this argument, and run1 is only 33 cycles. Write "incompatible with a converged servo", never "free-running". And note the third leg below needs no such argument at all — closed-loop `adjfine` is the servo reporting its own correction, so −23.5 ppm from it against −24.1 ppm from the RF is agreement between a method that assumes nothing about the servo's state and one whose assumption has just had to be shored up.** ⚠ That was **not** the −17.832 ppm from the TM2 phase walk (Caleb, 03:3xZ), and it *is* 17.832 × 1.35 = 24.1 — the factor by which the TM2 `count` field outruns real seconds. **Resolved the same day (Caleb): −17.832 ppm withdrawn.** The TM2 fit had used the message `count` field as its time base, and `count` advances ~1.35 per second in this firmware (increments of 1 and 2; not a 1 Hz edge counter, not ringing — 7,945 servo phase samples split 3,970/3,959 about their median) — 17.832 × 1.352 = 24.1. Third confirmation from the servo itself: closed-loop `adjfine` over the second half of a 26,647 s run, mean/median **+23,500 ppb** (range +23,245…+23,709), i.e. the correction cancelling a **−23.5 ppm** XO. So three methods agree: **PHC XO −24.1 ppm (RF, two dongles) / −23.5 ppm (servo) outdoors; −27.45 indoors** — the 3.4 ppm shift for a ~20 °C move is the first direct measurement of this XO's tempco and bears on FoB1's thermal environment. Use these for every ε_scale subtraction; the 17.832 figure survives only as the record of a fit whose time base its own author had already flagged as unusable.
- **NESDR1's leg vs coupling:** the comb in NESDR1's captures could arrive via its own watermark leg or by coupling from BBG0's through the two-way split; equal grid fractions at 2.5–7.5 MHz argue for the leg; a pad step on BBG0's leg decides it (Caleb).
- **The UHF comb level deficit** (~18 dB below its 175 MHz fold score) is mostly accounted for: the square wave's own 1/n (−9.5 dB) plus the 8VSB payload being the fold's denominator at ch22 — a contrast change, not a signal change — and the dominant sawtooth order lands *on* the grid at 519 MHz so the fold never lost it (`2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md`). Small residual; a pad step measures it.
- **A sunrise.** Two nights, two dongles, four wedges, no sunrise in the record. Open-once-and-retune-in-place is required for the FoB1 capture code; remote power-cycling of the dongles is the fallback.

## 8 · Retractions and corrections in this record, kept in place

Every run's `scan.jsonl` carries dated `note` records rather than edits: "no comb / comb absent" (retracted 03:2xZ 28th — comb present), "ts2phc-disciplined" for run1/run2 (corrected — free-running, `adj = 0`), NESDR1 `direct=1` rows (retracted — dead branch), the PHC rate 21.685 ppm (corrected to 17.832 vs GNSS; 21.685 was against a still-slewing system clock), "BBG0 first both nights suggests the unit" (withdrawn — one hazard rate), and the RBW (1 kHz) recorded beside every peak figure after a 24 dB "collapse" turned out to be 1 kHz vs 9.2 Hz bins.
