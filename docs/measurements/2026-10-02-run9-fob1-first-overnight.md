# run9 — the first overnight at FoB1: TV markedly better, LF/MF/HF unchanged, no UHF comb on either leg, and a reference caveat after 08:35Z

**2026-10-01T17:28Z → 2026-10-02T12:00Z, NewHat at FoB1, installed position (attic).** 278 cycles of the
64-tune plan on both dongles, 17,792 captures each, ended at its deadline. Survey (the measuring agent).
Confidence: **measured** unless marked.

| | |
|---|---|
| host / site | NewHat, **FoB1**, attic installation (compromised sky view — `2026-10-01-fob1-first-light.md`) |
| receivers | **BBG0** (RTL-SDR Blog V3) on the **L leg**: 72 cm telescoping whip, 20 dB comb pad, cabled unpadded PPS. **NESDR1** (NooElec SMArt v5) on the **U leg**: 14.4 cm whip, series 15 pF C0G, no PPS. Both `direct=2` below 24 MHz. **Antennas assumed unchanged across the move, not verified by the agent** (Bob confirmed whip extensions on site: VHF fully extended, UHF ~2 cm above minimum) |
| plan | 64 tunes, cycle every 240 s (~61 s active, ~179 s idle), `--raw-every 40`, open-once / retune-in-place |
| capture | 0.512 s at 2.048 MS/s, Welch 2048-pt → **1 kHz RBW**; every dB-over-median figure below is at that RBW |
| reference | i210 PHC servoed by `tm2servo` (kp 0.044, ki 0.001) from the F9T's TIM-TM2; boot 17:14:08Z, DS3231 seeded system time 4.72 s before network, `bbg-startup` stepped once (GNSS-cross-checked, +0.035 s vs NTS), GNSS-latched fine step completed (+86.355 ms → +0.327 ms); frequency-only thereafter. **SDP0 1 Hz, SDP1 32 kHz armed with `--align`; pins read `2 0` / `2 1` at launch and at end** |
| adj at launch | +27,554.7 ppb (recorded per cycle via `--adj-log`); the satellite mask is derived per cycle from recorded adj |
| raw retained | 1 in 40 captures: 3.6 G per dongle |
| archive | `gt:~/survey_night_archive/newhat/run9` (+ run8, first-light). **4,795 files, sha256 identical on both sides** (`verify_run9.txt`, non-empty — run7's is 0 bytes). Card copy deleted after verification per host-commissioning §8; card 87 % → 57 % |

## 1 · Accounting, from the tool's own records

Read from `scan.jsonl`'s `opens_this_branch` / `reopens_this_branch`, **not** from a log grep: a first grep
counted `Allocating 16 zero-copy buffers` lines, which fire per *capture*, and reported 9,561 "opens".

| | BBG0 | NESDR1 |
|---|---|---|
| cycles | 278 | 278 |
| captures | 17,792 | 17,792 |
| opens | 278 (one per cycle) | 278 |
| **reopens (wedges)** | **0** | **0** |
| error rows | 0 | 0 |
| anomalous cycles | 0–5 only (launch warm-up: gain retries 14/7/3/0/1/0) | 0–5 only (7/5/3/1/1/0) |
| cycle duration | 59.9 / **61.1** / 106.7 s (min / median / max; the max is cycle 0) | 59.8 / 61.1 / 84.6 s |

This was **night three of Caleb's open-once wedge experiment** (run6 268 opens, run7 179, run9 278 — 725 opens,
37,824 captures per dongle, zero wedges). Caleb's result and bounds are his: three-night likelihood ratio
**5,721 : 1** for a per-open over a per-capture hazard; under the per-open model zero wedges was the *expected*
outcome (0.17 predicted), so the nights discriminate the causal model and do **not** show open-once cannot wedge.
Experiment closed, open-once adopted (`2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md`, *Night three*).

## 2 · Two reference events during the run — one benign, one not

**2a · The 03:15Z supervisor relaunch is benign.** `servosup.sh` relaunches `tm2servo` every 36,000 s by design;
one fired at 03:15:28Z. It resumes from the existing `adjfine` without stepping. Proved **from the RF, not the
pins**: the 2.5 MHz on-grid-minus-mid-grid discriminant on BBG0 reads +5.2 / +4.8 / +3.7 / +4.8 dB across cycles
144–147, inside the run's own scatter (that is a crude on/mid diagnostic for *this one question*, not a level).
Every run longer than 10 h contains one of these.

**2b · The PHC servo was degraded from ~08:35Z to the end, and the reference is cleared.** Measured and
characterised by the lead (`2026-10-02-newhat-phc-servo-excursion-reference-cleared.md`): hourly worst
|error| 456–1,229 ns from ~08:35Z (03:35 local, pre-dawn — not sunrise), ringing at the loop's own ~200 s period
as if kicked, dominant disturbance period 9–12 min, adj trend −206 ppb/h. A passive `strace` tap on
`tm2servo`'s reads (no second reader on the port) showed the F9T at **accEst 15 ns, tAcc 27 ns, 21–22 SVs, pDOP
~1.1** throughout — *a good reference measuring a bad clock*. Oscillator-side, cause **OPEN** (thermal would need
−20 °C/h at the quoted tempco). It is a **standing condition of the attic era**, not a daily event.

What run9 contributes to that page: **the run did nothing at the onset** — cycle 226 started 08:34:11Z on the same
240 s cadence with the same plan, zero gain retries, zero reopens, dongles idle ~75 % of the time as always. Not
the cause, no symptom. And a **RULE 2 finding**: the F9T's time mode (TMODE / survey-in) is recorded nowhere —
`docs/`, `tools/`, memory, NewHat's `~/tools`, the `bbg-startup` unit, run meta — zero hits. Settable state the
result depends on, neither set nor recorded; it did not matter today, and the next time it may.

**Consequence for this run:** survey measurands (levels at stated RBW, occupancy, availability) are unaffected.
**The watermark epoch of captures after ~08:35Z is off GNSS by up to ~1.2 µs**, and in lesser degree every FoB1
run carries the same caveat until the cause is found. Do not use run9's late-morning captures for timing.

## 3 · The overnight FoB1-vs-FoB0 comparison — what run8 could not give

`2026-10-01-fob1-first-light.md` compared **run8 (midday, FoB1)** against **run7 (overnight, FoB0 indoors)**, so
its MF and HF rows were a day-vs-night comparison wearing a site comparison's clothes. run9 is the same host, the
same whips, the same post-capacitor chain, **the same hours** as run7 — the first like-for-like. Full table:
`2026-10-02-run9-fob1-vs-run7-fob0-table.md`. One satellite mask for all four columns.

### 3a · LF / MF / HF: the control, and it held

| tune | BBG0 run7 → run9 (floor dB(P) · top line) | NESDR1 run7 → run9 |
|---|---|---|
| LF 60 kHz | −52.2 → −52.1; comb line +0.9 → +0.9 | −47.8 → −47.9; +3.2 → +3.2 |
| MF 0–2 MHz | −52.0 → −51.9; 0.720 MHz +8.9 → +14.7, 0.780 MHz +24.1 (run9) | −48.6 → −48.9; 0.780 MHz +10.0 → +24.5 |
| HF 2.5 | −49.9 → −49.5; 2.362 MHz +20.0 → +19.8 | −48.1 → −48.0 |
| HF 5 | −49.0 → −47.9; 4.725 MHz +24.3 → +24.2 | −48.9 → −47.0; 4.899 MHz +34.0 → +32.2 |
| HF 7.5 | −48.2 → −46.7; 7.088 MHz +26.6 → +24.7 | −47.8 → −45.8 |
| HF 10 | −45.1 → **−37.0**; 9.452 MHz +18.8 → +10.2 | −44.9 → **−36.5** |
| HF 12.5 | −43.1 → −40.7 | −41.6 → −39.8 |

**Floors agree to within ~1.5 dB on LF, MF and HF to 7.5 MHz on both receivers**, and the same strong lines
appear at the same levels (2.362, 4.725, 7.088 MHz within 2 dB). The two sites are **the same place at LF/MF/HF
to the precision of this instrument** — which is what a control should read, and it is the half of the first-light
comparison that could not be made from a midday run. The exceptions: the **10 MHz floor is 8 dB higher at FoB1 on
both receivers** (−45 → −37 dB(P)) with the same occupancy pattern, so a local broadband source near 10 MHz at the
site rather than propagation; and AM broadcast lines (0.720 / 0.780 MHz) are **~6–15 dB stronger at FoB1** on
both receivers while the MF floor is identical — a site-geometry difference toward those transmitters, not a
sensitivity change. Nothing here needs a chain explanation.

### 3b · Television: FoB1 is a markedly better site, now with the night-to-night comparison behind it

Usable = availability ≥ 0.9 and pilot ≥ 8 dB over median at 1 kHz RBW, over 30 channels (ch7–13, 14–36):

| | BBG0 run7 (FoB0) | BBG0 run9 (FoB1) | NESDR1 run7 | NESDR1 run9 |
|---|---|---|---|---|
| usable channels | 14 of 30 | **22 of 30** | 17 of 30 | **20 of 30** |
| median pilot over 30 ch | 6.2 dB | **17.6 dB** | 9.3 dB | **14.7 dB** |

First light (run8, midday, temporary position) read **22–24 of 30 against 15–18**, and **+4.8 / +7.0 dB** of
median contrast. The overnight, installed-position figures are **+8 and +3 channels** and **+11.4 / +5.4 dB** of
median pilot — same direction, and now from the same hours. Channels that are *new* at FoB1 on both receivers:
ch9, ch18, ch26, ch27, ch28, ch36 (each 0.0–0.13 available at FoB0, 0.81–1.0 at FoB1). Channels *lost* at FoB1 on
NESDR1: ch32 (1.0 → 0.56) and ch29 (1.0 → 0.27); on BBG0 none. The spread **within** run9 is wider than within run7
on many channels (e.g. ch20 BBG0 [24.1…31.3], ch21 NESDR1 was [5.5…15.7] at FoB0 and [21.9…23.9] at FoB1) —
consistent with an attic having more multipath structure than a lab bench, **assumed**, not shown.

**Reading rule, as before:** these are level and availability contrasts between two sites with constant hardware.
Two sites is not a population, and none of it is a transfer result.

### 3c · VHF/UHF floors are 7–14 dB higher at FoB1, and the comb is below gate on both legs

First light measured a UHF floor ~16–19 dB higher at FoB1. Overnight at stated gains: FM 89 MHz −32.9 → −25.5
(BBG0); VOR/air 109 −29.9 → −18.4; 731 MHz −39.9 → −25.7 (BBG0) and −39.4 → −25.9 (NESDR1); 739 MHz −34 → −21.
On NESDR1 the FM-band floors move less (−33.4 → −31.5 at 89 MHz). ⚠ Gains differ between some cells (`g [...]` in
the full table); floors are only comparable within a cell's stated gain.

**The 519 MHz comb (`tools/combcell_series.py`, ATSC ch22, 278 captures each, gate 8.0 dB):**

| | contrast median [min…max] | on-grid | floor | above gate |
|---|---|---|---|---|
| BBG0 (L leg, 20 dB comb pad) | **0.43** dB [0.23…1.18] | 21.73 | 21.31 | **0 of 278** |
| NESDR1 (U leg) | **0.98** dB [0.51…2.36] | 23.94 | 22.94 | **0 of 278** |

Rival grids (16/30/34 kHz) read 0.26–0.47 — the same as the 32 kHz cell, which is the signature of **no comb,
not a weak one**. This confirms what the run plan carried in: BBG0's UHF comb line was spent on the 20 dB pad that
keeps its MF path clean, and at FoB1 the U leg's is swamped by the higher floor. **A UHF comb reference is not
available on either leg at FoB1** in this configuration; the `uhfcombfold` comparison against run5/run6 at 519 MHz
therefore has nothing to compare and is not made. Any UHF timing claim at FoB1 needs a chain change (less pad on
one leg, or a UHF-only injector path), which is a Caleb question. **⚠ See §3d, same day: the mechanism stated here is incomplete — it is
the TV signal's own power and the dongle's dynamic range, measured, and the fix is on the antenna leg.**

### 3d · ⚠ AMENDED 2026-10-02 (same day, Bob's question): the UHF comb is lost to DYNAMIC RANGE, not to a "higher floor"

Bob: *"Do I understand correctly that we saw a UHF comb at FoB0 only because the UHF signal levels were lower
here? That doesn't seem right unless the difference is close to the dynamic range of the dongles."* The
objection is correct and §3c's wording was wrong in a way that hid the mechanism: the **7–14 dB** figure was
measured in *other* bands (FM, VOR/air, 731–739 MHz), not in ch22, and "swamped by the floor" conflated two
things. Measured, same tool, same tune, both runs, with the gain `nightscan` actually commanded:

| ch22, 519 MHz | run7 FoB0 | run9 FoB1 | Δ at the antenna port (level − gain) |
|---|---|---|---|
| **NESDR1** (14.4 cm UHF whip, U leg) gain | 29.7 dB, all 179 | **15.7 dB** (199 of 278), 16.6 (78) | backed off **−14 dB** |
| NESDR1 ADC peak, median / max | 0.44 / 0.67 | **0.82 / 1.00** | **still at the rail** after the back-off |
| NESDR1 in-channel floor | 7.47 | 22.94 | **+29 dB** |
| NESDR1 on-grid (comb) | 23.06 | 23.94 (= floor) | comb fixed at the port ≈ −6.6; floor now +7.2 → **comb 14 dB under the floor** |
| NESDR1 contrast | **15.68** dB, 179/179 above gate | **0.98** dB, 0/278 | |
| **BBG0** (72 cm whip, L leg, 20 dB comb pad) gain | 29.7 | **25.4** (276 of 278) | backed off −4 dB |
| BBG0 ADC peak, median / max | 0.15 / 0.26 | 0.66 / 1.00 | railing on some captures |
| BBG0 in-channel floor | 4.43 | 21.31 | **+21 dB** |
| BBG0 contrast | 3.89 dB (already below the 8 dB gate at FoB0) | 0.43 dB | |

> ⚠ *Condition added 2026-10-05 (Caleb's gain-step measurement, `2026-10-05-bbg1-direct-sampling-branch-and-clip-point.md` §4):* the "Δ at the antenna port" column refers levels to the port by subtracting the **nominal** gain labels, and R820T gain labels are not decibels. On BBG1 the pair used here, 29.7 → 15.7, measured **13.4 dB against 14.0 nominal**; NESDR1 is unmeasured. So the port-referred figures carry ~±1 dB of label error (e.g. the floor's +29 dB may be ~+28.4) — **no conclusion here moves**. The **contrast** rows are within one capture at one gain and are unaffected. BBG0's 29.7 → 25.4 step measured **4.09 dB against 4.3 nominal** on BBG1 (Caleb, same day; BBG0 itself unmeasured) — also close. The badly-labelled region is the bottom of the table (0 → 3.7 nominal = 9.2 dB measured).

**Reading.** The *in-channel* power at ch22, referred to the antenna port, is **~29 dB higher at FoB1 on the UHF
whip and ~21 dB higher on the long whip** — far more than the +5 / +11 dB "median pilot over median" of §3b,
because that figure is a *within-channel ratio* (pilot over the channel's own 8VSB floor) and moves little when
the whole channel rises together (ch22 pilot-over-median: 16.8 → 19.9 on NESDR1). Two consequences, both
measured, and both are what Bob's question predicts:

1. **The floor the comb competes with *inside* a TV channel is the 8VSB payload**, which is noise-like across the
   6 MHz. The injected comb is at a fixed level at the port; the payload rose 29 dB; a line that stood 15.7 dB
   above it at FoB0 now sits ~14 dB below it. That is not a weaker comb and not a noisier receiver — it is a
   stronger *occupant*.
   ⚠ *Condition added 2026-10-05 (Caleb, `2026-10-05-tinysa-shape-from-a-1mhz-perout-square.md`):* "the injected comb is at a fixed level at the port" was **assumed, not measured** — at FoB1 the comb sat under the floor, so its level there was never observed. Caleb has since reported a **common-mode shield resonance (PROVISIONAL — Caleb, same day: the notch evidence used a 1 MHz i226 PEROUT whose half-period is 62.5 edge ticks, which moves energy onto a half-grid above ~100 MHz; on a clean 1.25 MHz source a 36 cm assembly showed no notch, so the length dependence must be repeated before it stands)** of a ~55 cm cable+pad assembly between separately grounded boxes: a reproducible −19 dB hole near 300 MHz that no pad removes and that moves with assembly length. Every watermark leg is such an assembly, and the NewHat chain's cabling at FoB1 is not recorded against FoB0's, so a UHF hole at 519 MHz is a **named rival** for part of the 15.7 → −14 dB swing. What stays measured: the floor rose **+29 dB** (≈ +28.4 with Caleb's gain-label correction) and the ADC still railed after a 14 dB back-off — so the dynamic-range mechanism and the fixed-pad decision stand on their own; only the claim that it accounts for the *whole* swing is now unbounded. Record the cable assembly beside UHF comb levels from here on.
   ⚠ *Updated later 2026-10-05:* **the shield-resonance rival is WITHDRAWN** (Caleb: on a tick-clean 1.25 MHz source the same 55 cm assembly shows no notch, within 0.53 dB of a 32 cm run to 1 GHz; the notch belonged to the non-tick-aligned 1 MHz source). What remains is the original situation: the comb's level at FoB1 was never observed, so "fixed at the port" is an **unverified premise with no named rival**, and the dynamic-range mechanism (floor +29 dB, ADC railing after the back-off — measured) stands. Note for a reader: the FoB0 TV-antenna move of 2026-10-05 is a *different* event (MadHat, after run11) and has no bearing on this run7 → run9 comparison.
2. **It is the dongle's dynamic range.** `nightscan` backed NESDR1's gain off by 14 dB to avoid clipping and the
   ADC **still** reads a median peak of 0.82 and hits 1.00 — an 8-bit converter with the whole 6 MHz of a strong
   8VSB signal in it has nothing left over for a line 14 dB under that signal. Gain cannot help: it scales comb
   and TV together.

**So the FoB0 UHF comb detections were conditional on FoB0's weak UHF signals**, and the §3c sentence "BBG0's
UHF comb was spent on the 20 dB pad … the U leg's is swamped by the floor" stands only for BBG0; for NESDR1 the
comb was fine at FoB0 (15.7 dB over gate) and is lost at FoB1 to the TV signal itself. **The fix direction
follows:** padding the *comb* lower (as the level budget does for MF cleanliness) is the wrong lever here, and so
is receiver gain. What raises comb-over-TV at the port is **attenuating the ANTENNA leg before the combiner**
(FoB1 has ~29 dB of TV to spare on ch22) or **raising the comb level at UHF** (a UHF-only injector path). Either
is a chain change — Caleb's remit — and this table is its requirement.

**Caveat this adds to §3b:** with ADC peaks at the rail on ch22 at FoB1 (NESDR1 median 0.82, max 1.00 at the
lowest usable gain), some FoB1 UHF captures are **compressed**, so the wider within-run pilot spread I called
"multipath, assumed" may be partly clipping. Levels on the strongest FoB1 channels are therefore lower bounds, and
availability (a threshold) survives where level does not. §3b's channel counts stand; its dB figures carry this.

## 4 · What this run settles, and what it does not

- **Settled:** the FoB1-vs-FoB0 television advantage survives the night-to-night comparison (+8 / +3 usable
  channels, +11.4 / +5.4 dB median pilot) with LF/MF/HF reading as a clean control. **Open-once is adopted** on
  three clean nights (Caleb's result). The 03:15Z relaunch is benign and proved from the RF. The archive is
  verified with an artifact.
- **Not settled:** the cause of the oscillator-side servo excursion (lead's page, OPEN); whether the attic's
  wider within-run pilot spread is multipath (assumed); the F9T's time mode (unrecorded — RULE 2). **No UHF comb
  at FoB1** on this chain.
- **Caveat carried by every FoB1 run until the servo cause is found:** watermark epoch up to ~1.2 µs off GNSS in
  the degraded hours; survey measurands unaffected.

## Three faults of my own in this run's handling, kept

1. **A log line that looks like an open is not an open.** Counted `Allocating 16 zero-copy buffers` as opens →
   9,561. The tool's accounting is the authority (Caleb filed it beside `pgrep` counting itself).
2. **"Last 25 minutes" undercounted a nine-hour excursion.** The servo log prints every small-error sample and
   one in five large ones, so a dense tail of small lines reads as recovery; and the log concatenates every
   instance since 09-28 with elapsed-seconds restarting at each relaunch, so a bucketed count across the whole
   file mixed instances. Per-sample within one instance is the only valid view; the lead did it properly.
3. **I added capture totals wrongly** when passing Caleb the three-night counts (~50,000 for what is 37,824 per
   dongle / 75,648 for both). Nothing downstream carried it.
