# run11 — two-site overnight #2: a TV antenna at FoB0, and seven channels with the field sync at BOTH sites

> ⚠ *FoB0 feed now UNKNOWN — amended 2026-10-08.* Bob, asked directly, can't reconstruct what fed MadHat's dongle on 10-04 (run11, NANO1) or 10-05 (run12 / BBG3 first light). His later statement (relayed by the lead) is that NANO1 on MadHat was on the **VOR dipole or a 50 Ω load** the whole time it was plugged in, and that the single TV antenna fed nothing; his 10-05 statements were "the UHF TV antenna" for BBG3 and then "moved indoors, through a window at a dense tree". These cannot all hold. **What stands is measured:** the levels, ADC peaks and detections on this page. **What is withdrawn as recorded fact:** any statement of which antenna or feed they were taken through — including the "indoors / window / tree" explanation of the ~10 dB weaker UHF, which is now one candidate among several (the dipole would also do it). Read every FoB0 antenna row here as *unknown*.


**2026-10-04 01:40:00Z → 12:00Z, both hosts from one UTC boundary.** Survey (measuring agent). Confidence **measured**
unless marked. run10 (`2026-10-03-run10-two-site-overnight.md`) found FoB0's VOR dipole starved the PN511 correlator on
every channel; Bob put the **TV antenna** on MadHat's combiner port at ~01:05Z. This is the result.

## Chains

| | **FoB0 — MadHat** | **FoB1 — NewHat** |
|---|---|---|
| receiver | **NANO1** (RTL-SDR V4 clone, R828D, **tuner-only** — no direct-sampling branch, so no LF/MF/HF rows) | BBG0 (L leg) + NESDR1 (U leg), as run9/run10 |
| antenna | **TV antenna** on the combiner's antenna port (Bob, ~01:05Z), in place of the VOR dipole | 72 cm and 14.4 cm whips, attic; unchanged |
| watermark | 3 dB PPS pad, 13 dB comb pad — *as labelled*; ⚠ **Caleb's pad-swap suspicion (12:1xZ) was a condition on every level here — RETRACTED by measurement the same day (Caleb, 12:15–12:21Z, `2026-10-04-leg-attenuation-by-perout-swap.md`):** swapping the PEROUT roles (comb↔1 Hz between SDP0 and SDP1) at 32 and 16 kHz, 50/162.55/300 MHz on NANO1 moved the delivered comb by B−A = +1.7/+0.8/−4.4/−2.4/−0.9/−3.2 dB (mean −1.4) where labels-right predicts +10 and swapped predicts −10. **The two legs attenuate EQUALLY within ±3 dB**, so the recorded "3 dB PPS / 13 dB comb" is wrong in its *difference* — same pad both legs, or a 13 dB common to both, or a value not on the bench; which one is Bob's eyes, not another capture. **The surviving condition on every FoB0 level is therefore "pad values unverified, legs equal within 3 dB", not "swapped".** The +10 vs +2 parity contrast that started the suspicion reproduces only at 50 MHz with the converter at 0.975 FS — a level artefact | 20 dB comb pad + cabled PPS (BBG0); 15 pF, no PPS (NESDR1) |
| reference | `ts2phc` from the GNSSDO+ PPS on SDP2, adj ≈ +27.89 ppm, logged per cycle; **comb epoch = Caleb's 00:48:40Z re-arm** | `tm2servo`, per-sample CSV; instance relaunched 08:57Z on the 36,000 s schedule (benign); phase −3 to −645 ns overnight (the standing excursion, logged) |
| RF proof before launch | comb **+46.4 dB at 162.475, +43.6 dB at 300 MHz** (gate 8). PPS parity +2.8 / +11.6 dB — ⚠ **relabelled 12:1xZ per Caleb's armed/off pair: NOT RESOLVABLE BY PARITY through the tuner with the antenna connected** (armed +1.1…+4.5 vs null −0.6…+4.8); proven terminated at +20.8/+12.7 (Caleb, 00:48Z). The FoB0 UHF epoch comes from the field sync, not the PPS | cleared by pins and servo; unchanged |
| plan | 57 tuner tunes / 240 s, 2.048 s captures, **raw every 20th cycle + ch22 every cycle** | 63 tunes (no LF), **raw every 40th cycle** (disk) + MF/HF/ch22 keep-tunes every cycle |

**Accounting:** NANO1 **155 cycles / 8,835 captures / 1 open / 0 reopens / 0 errors** (one open for the night — tuner-only,
no branch switch); BBG0 and NESDR1 **155 / 9,765 / 155 / 0 / 0** each; all stopped on the deadline with pins armed.
**Archive:** MadHat → gt, **761/761 sha256-verified**, card deleted 12:09Z, host handed to Caleb. **NewHat: PARTIAL** — metadata,
PSDs, every ch22 raw, and the strong-UHF raws at cycles 0/40/80/120 are on gt; **the full 14 G raw stays on NewHat's card**
because the workstation's `/home` is at ~5.7 G free with the archive at 31 G on disk. **The next overnight has nowhere to
go until an archive destination exists** — a decision for Bob, not a tooling gap.

## First light with the TV antenna, before launch (`firstlight_check` PASS)

**25 of 30 ATSC pilots ≥ 6 dB over median** at 1 kHz RBW (20 of them ≥ 10) where the dipole gave 16 usable. **But at VHF the
comb is the strongest thing in every FM and VOR tune**: the top lines sit on a **64 kHz raster at +22–29 dB**, ADC 0.5–0.65 at
29.7 dB gain — Caleb's level-budget warning (0.88 FS at 50 MHz, terminated) confirmed with the antenna on. ATSC is unaffected;
FM pilot recovery at FoB0 is uncertain (not yet tried).

## Detection overlap

| | FoB0 NANO1 (TV antenna) | FoB1 BBG0 | FoB1 NESDR1 |
|---|---|---|---|
| ATSC usable (avail ≥ 0.9, pilot ≥ 8 dB) | **21 of 30** (dipole: 16) | 21 | 24 |

**Usable at both sites: 20 channels** (run10: 15) — 7, 10, 11, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36.

## The result: the field sync at both sites

`pn511_block` (the validated matched filter) on the coincident full-raw cycles 0/40/80/120; median best σ, fraction of
fields over 8σ, median jitter:

| RF | FoB0 NANO1 | FoB1 BBG0 | FoB1 NESDR1 | both sites |
|---|---|---|---|---|
| 19 | 15.1σ, 100 %, 182 ns | 15.6σ, 100 %, 182 ns | 16.7σ, 100 %, 184 ns | **YES** |
| 20 | 6.7σ, 0 % | 16.3σ, 100 %, 181 ns | 15.2σ, 100 %, 181 ns | no (FoB0) |
| 22 | 10.1σ, 19 %, 162 ns | 16.7σ, 100 %, 181 ns | 16.7σ, 100 %, 171 ns | no — FoB0 marginal |
| 23 | 14.1σ, 100 %, 177 ns | 14.5σ, 100 %, 180 ns | 15.9σ, 100 %, 184 ns | **YES** |
| 24 | 16.6σ, 100 %, 178 ns | 16.9σ, 100 %, 186 ns | 16.8σ, 100 %, 178 ns | **YES** |
| 25 | 14.7σ, 100 %, 187 ns | 16.5σ, 100 %, 178 ns | 16.5σ, 100 %, 178 ns | **YES** |
| 33 | 14.6σ, 100 %, 178 ns | 12.8σ, 100 %, 182 ns | 16.8σ, 100 %, 178 ns | **YES** |
| 34 | 15.4σ, 100 %, 178 ns | 15.0σ, 100 %, 178 ns | 16.6σ, 100 %, 179 ns | **YES** |
| 35 | 15.9σ, 100 %, 184 ns | 13.3σ, 97 %, 178 ns | 16.0σ, 100 %, 182 ns | **YES** |

**Seven channels — 19, 23, 24, 25, 33, 34, 35 — carry the PN511 field sync at both sites on every field, 13–17σ, 171–187 ns
jitter, on all three dongles.** Last night the same site had 0–1 of 85 on every channel: **the antenna was the whole
difference**. Two exceptions worth recording: **ch22** (WLS, 1 MW, Willis mast A) is *marginal at FoB0* (10σ, 10–48 of 85) while
strong at FoB1 — its pilot reads 18 dB where ch24's reads 24 and its ADC peak 0.13–0.15 against 0.19–0.29, so it is simply
weaker at FoB0 on this antenna (pattern or mast), not a method effect; and **ch20** fails at FoB0 (6.7σ) despite an 18.9 dB
pilot — a correlator-vs-pilot discrepancy worth a look. At VHF-high, **ch7 has no field sync at FoB0** (7.1–7.5σ, 0/85,
ADC 0.4–0.5) and **ch10 is marginal** (10.4σ, 22–40/85) despite 21–23 dB pilots — the band where the comb's 64 kHz raster sits
in-channel at +22–29 dB, i.e. the comb loading showing up in the correlator (consistent, not isolated as the cause).

**All seven common channels are on the two downtown structures** (Willis masts A/B, Hancock west), so for a known-position pair
of clocks their geometry is nearly identical: the differential across them is a **consistency test**, with the first,
geometry-free form being that **same-mast pairs (e.g. ch24 vs ch25, both Willis mast B) must give a double difference of
zero within the jitter**. WYIN (RF 17), the off-tower full-power, was usable at both sites by pilot but is not yet tested for
PN511. The differential computation — per-field arrivals against each site's epoch (FoB1 host-time class at UHF, FoB0 comb-
or field-sync-referenced), double differences across channels within a cycle — is **the next block, not in this page**.

## Carried in

- FoB1's watermark epoch wanders up to ~0.6 µs tonight (CSV logged; subtract per second before any timing use).
- Captures are not simultaneous across hosts (run10's 19–77 s drift; `grid_utc` is `bbgld`'s fix, not installed yet).
- Every FoB0 *level* on NANO1 carries the condition **"pad values unverified; the two watermark legs attenuate equally within ±3 dB"** (Caleb's PEROUT-swap test, 12:15–12:21Z). *Amended 2026-10-04 ~12:30Z: this bullet first said "carries the pad-swap condition until the pads are stepped"; the swap hypothesis was retracted by measurement the same day — see the Chains table.*

## Next

1. **The two-site PN511 double-difference on the seven channels**, same-mast pairs first (must be 0), then the mast-A/mast-B
   and Willis/Hancock pairs against `chicago-transmitter-sites.md`.
   *Done the same day:* `2026-10-04-two-site-field-sync-on-host-time-epochs.md` — on host-time epochs the field integer chains
   but the fine term is floored at ~0.5 ms; nothing geometric is testable until the bbgld stream epoch exists.
2. **An archive destination** — the workstation cannot take another night.
3. **Read the pads at FoB0** (Bob's eyes) — the swap test says the legs are equal within 3 dB, so the recorded 3/13 dB difference is wrong and the actual values are what the VHF comb-loading numbers (+22–29 dB raster, 0.88 FS) are conditioned on. *Was "pad step test — settles the label question"; superseded by Caleb's PEROUT-swap measurement the same day.*
4. FM 19 kHz pilots at FoB0 on the TV antenna, from NANO1's FM raws (comb-loaded; outcome unknown).
