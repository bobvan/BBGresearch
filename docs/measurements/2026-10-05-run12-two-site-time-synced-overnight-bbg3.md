# run12 — two-site overnight #3, the first time-synced one: BBG3 at FoB0, same 63-tune plan on both hosts, captures within seconds

> ⚠ *FoB0 feed now UNKNOWN — amended 2026-10-08.* Bob, asked directly, can't reconstruct what fed MadHat's dongle on 10-04 (run11, NANO1) or 10-05 (run12 / BBG3 first light). His later statement (relayed by the lead) is that NANO1 on MadHat was on the **VOR dipole or a 50 Ω load** the whole time it was plugged in, and that the single TV antenna fed nothing; his 10-05 statements were "the UHF TV antenna" for BBG3 and then "moved indoors, through a window at a dense tree". These cannot all hold. **What stands is measured:** the levels, ADC peaks and detections on this page. **What is withdrawn as recorded fact:** any statement of which antenna or feed they were taken through — including the "indoors / window / tree" explanation of the ~10 dB weaker UHF, which is now one candidate among several (the dipole would also do it). Read every FoB0 antenna row here as *unknown*.


**2026-10-05 02:40:00Z → 12:00Z (planned).** Survey. **STATUS: RUNNING — this page was written at 05:30Z; accounting and results
are added after the run ends.** Confidence **measured** unless marked. Bob's asks (2026-10-05 ~01:40Z): BBG3's MF/HF performance
(first light: `2026-10-05-bbg3-first-light-mf-hf-through-the-v4-upconverter.md`) and *"a few time-sync'd runs between FoB0 and FoB1."*

## Chains

| | **FoB0 — MadHat** | **FoB1 — NewHat** |
|---|---|---|
| receiver | **BBG3** (RTL-SDR Blog V4, HF via the board's upconverter; `direct=0` for every tune) — the only RTL on the bus | BBG0 (L leg) + NESDR1 (U leg), as run9–11, not re-verified tonight |
| antenna / watermark | **UHF TV antenna, moved INDOORS with a shorter feed, aimed through a window at a dense tree (Bob, told 2026-10-05 ~22Z)** — not run11's feed — on the usual watermark generator, **13 dB SDP1 comb / 3 dB SDP0 PPS pads per Bob, not stepped**; comb proven at first light (+36 dB at 162.475; HF raster +24–32 dB); **PPS not resolvable by parity through the tuner** | 72 cm and 14.4 cm whips, attic; 20 dB comb pad + cabled PPS (BBG0), 15 pF no PPS (NESDR1) |
| reference | **PHC HELD at +27,892 ppb, `ts2phc` STOPPED since 22:43Z 10-04** (Caleb: SDP2 EXTTS had been timestamping PEROUT edges from 16:32Z; a stray edge on the GNSSDO+ PPS line into SDP2 is being chased). Comb *frequency* fixed (f_m ≈ 4,514 Hz); **comb-vs-GPS timing on MadHat is VOID for this run**; adj recorded as the held value every cycle | `tm2servo` live, per-sample CSV via `~/tm2servo-conv.log`; instance relaunched ~04:57Z on its 36,000 s schedule (benign) |
| plan | **identical on both hosts: 63 tunes in the same order** — MF 1 MHz; HF 2.5/5/7.5/10/12.5; FM; VOR/air; NOAA 162.475; 30 ATSC; cell/pager — 2.048 s captures, period 240 s, gain 29.7 dB start; **MF, HF 5, HF 10 and ATSC ch22 raw every cycle**; full raw every 20th cycle (MadHat) / 40th (NewHat). MadHat's plan is NewHat's `plan(2, hf)` expressed as `--tunes` with `direct→0` and explicit kinds (`nightscan` 5f2d0a8) | |
| USB on MadHat (01:55Z) | BBG3, CH340 (Caleb's function generator), STM VCP (tinySA); Arduino/TICC and the X20P off since 11:32Z 10-04 (Caleb's notice) | u-blox, BBG0, NESDR1 |

## The time-sync finding: two lag mechanisms in `nightscan`, both fixed mid-run

Launched from one UTC boundary (02:40:00Z) on both hosts, the plan alone did **not** give simultaneity:

| cycle | BBG0 − BBG3 (same tune) | NESDR1 − BBG3 | what it is |
|---|---|---|---|
| 0 | −0.6 … **+130** s | +2.5 … +81 s | NewHat's **gain search** on cycle 0 (step-downs on the strong FM/UHF tunes, each a recapture) |
| 2 / 10 / 20 | **+68 / +68 / +63** s, range ~4 s within a cycle | **+20 / +21 / +15** s | the overrun **locked in**: the old scheduler set `t_next = now + period` at each cycle *start*, so a late cycle never re-aligned |
| MadHat vs its own grid | — | — | the old sleep-poll loop also **drifted ~0.5 s/cycle late** (MadHat −18 s at cycle 35; ~70 s by 12Z if left) |

**Fix** (`nightscan` 203786e): cycle start anchored to the launch grid, `t_next = t0 + period·(⌊(now − t0)/period⌋ + 1)`, so an
overrun shortens the next wait instead of persisting. Deployed and relaunched mid-run on MadHat's 02:40 grid:

| host | run12 (old scheduler) | cut | run12b (grid-anchored) |
|---|---|---|---|
| NewHat BBG0/NESDR1 | cycles 0–32 (cycle 32 partial), ended 04:51:36Z "STOP file" | STOP 04:50:48Z | from **05:00:00Z** (= 02:40 + 35·240 s) |
| MadHat BBG3 | cycles 0–37, ended 05:07:20Z "STOP file" | STOP 05:07:10Z | from **05:16:00Z** (= 02:40 + 39·240 s) |

**Measured after both relaunches** (05:24Z, same-label nearest-in-time pairs, MadHat run12b cycles 0–1): **BBG0 − BBG3 median
+1.4 s (−0.5 … +6.9 s); NESDR1 − BBG3 median +4.8 s (+3.2 … +7.0 s)** — *within seconds*, as designed, down from +62–68 s.
The residual is NewHat's per-tune overhead on a two-dongle host (its tunes run a few percent slower through the cycle). Pins
unchanged through every stop and relaunch (2 0 / 2 1 both hosts). Both cuts cost one partial cycle of data per dongle.

## Disk: rolling archive instead of a smaller plan

MadHat's card had 9.6 G free against a projected ~9.4 G for BBG3's night (keep-tunes ≈ 5.2 G + full-raw cycles ≈ 4.2 G) and a
2 G abort floor, with 3.9 G of `peppar-fix`, 1.2 G of pilot data and 1.1 G of the lead's AM log not mine to remove. Rather than
thin the plan, a **rolling archive** pulls BBG3 raws older than 15 min to the workstation every 30 min and removes them from the
card after transfer (first move 03:19:49Z, 86 files; free space held at 10 G since). ⚠ Those moves rely on rsync's transfer
check, not an independent sha256 against the card, so the end-of-run integrity check is **every raw exactly 8,388,608 bytes and
every `raw` path in `scan.jsonl` resolving to a file in the merged archive**. The workstation itself went 5.4 → 24 G free on
2026-10-05 by thinning runs ≤ 10 to a 1-in-10 raw sample (1-in-5 for run10; run11 intact; 15,593 files; manifest kept) — Bob's
instruction, *"I won't be sad when it's gone"*. NewHat's full run11 raw (1712 files) was archived and verified byte-identical first.

## Health (so far)

04:44Z: 31 cycles on every dongle, 0 errors, 0 reopens, pins unchanged, SoC 48–50 °C; FoB1 servo phase −445 … +427 ns.

## ⚠ NewHat's watermark is INVALID from 07:35Z to the end of the run (found by the lead, 2026-10-05 21:37Z)

At **07:34:57Z** one NewHat UBX-TIM-TM2 sample read **+100,000,012 ns** (accEst 15); `tm2servo` chased it and the PHC ran milliseconds off, swinging up to ~100 ppm, until **14:48Z** (the lead's notice). Run12b's own record shows it: the per-cycle applied adj on BBG0 jumps from +26.22 ppm at 07:31Z to **−77.0 ppm at 07:35Z**, and **32 of 105 cycles** read more than 2 ppm off nominal between 07:35Z and 11:59Z, extreme **4,525 ppm** — so the recorded adj was honest and the run continued without any gate looking at it. **Consequence:** every NewHat quantity derived from the comb or the PPS — harmonic-fit slope/r_clock, comb epoch, f_m, the PPS — is void after 07:35Z. **Unaffected:** anything referenced to the dongles' own clocks or to host time — ATSC pilot frequencies and levels, PN511 field-sync arrivals on host time, FM pilots, MF/HF carrier levels. So the run12b two-site window usable for **watermark** work is **05:16–07:35Z (~2.3 h, ~34 synced cycles)**; for dongle-clock and host-time work it is the full 05:16–12:00Z. Not caused by anything of Survey's: `nightscan` never opens the PHC or the pins, and no Survey process touched NewHat's SDPs on 10-05.

## PN511 on BBG3: never detected (measured 2026-10-05 ~18Z, archived raws)

The validated `pn511_core` reference and scorer over every BBG3 ATSC raw from run12+run12b (ch19/20/23/24/25/33/34/35 at all full-raw cycles, ch22 every 10th keep; 8–15 captures per channel, gain 29.7 dB, 2.048 s): **best 6.2–8.2σ median (one 10.0σ on ch23), fields over 8σ median 0 % on eight channels, 1 % on ch23 — no field sync on any channel.** Control, same code, same night: FoB1's **BBG0 11.9–17.1σ, 96–100 % of fields** on all nine; and NANO1 at FoB0 in run11 gave 14–17σ. **BBG3's UHF ADC peak is 0.03–0.07** against NANO1's 0.13–0.29 on the same channels — 6–12 dB less signal into the converter. Not separated: *antenna/feed* (Bob's "UHF TV antenna" for BBG3 vs run11's "TV antenna" for NANO1 — same or different is not recorded) vs *BBG3's front end*. The lead independently saw the same null with live R1 captures (best 6.0–8.1σ, 8-VSB plateau only +0.4–2.5 dB). **Consequence: on this feed BBG3 is not a PN511 receiver; NANO1 is.** Settles with one A/B (NANO1 back on that feed, or BBG3 on a 50 Ω load vs antenna at ch24).

**Resolved 2026-10-05 ~22Z (Bob):** the feed changed. Between run11 and run12 Bob **moved the TV antenna indoors** with a **shorter feedline**, pointing **through a window at a fairly dense tree** — so BBG3 (and NANO1 since 21:15Z) see a different, weaker path than run11's NANO1. The lead measured the size: NANO1's ATSC ADC peak is 0.29 at 40.2 dB gain today against run11's 0.13–0.29 at 29.7 dB — **~10 dB less signal**, comb unchanged. So the BBG3 null is **the feed, not BBG3's front end**, and the run12 FoB0 UHF levels are *indoor-through-window-and-foliage* levels, not comparable with run10/run11's FoB0. Candidate loss terms, *assumed, not measured*: foliage at UHF (several dB, more when wet) and the window itself — a **low-E coated pane can cost 20–30 dB** at UHF, more than the tree.

## To add after 12:00Z

Accounting per run/dongle · merged archive + integrity check · BBG3 MF/HF over the night (comb raster levels vs time, AM carriers,
WWV if any on a UHF antenna) · ATSC pilots on BBG3 (the first-light checker saw none, by the custom-kind trap, fixed) · the first
time-synced two-site field-sync and pilot differentials (E(τ) framing, host-time epochs: see `2026-10-04-two-site-field-sync-on-host-time-epochs.md`).
