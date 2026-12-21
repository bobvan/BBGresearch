# FoB1 bring-up checklist — NewHat PoC clock, two SDRs (written 2026-09-26; deployment moved to Thursday 2026-10-01)

One page. Every item is a lesson paid for at FoB0 this week; the parenthetical says which. Confidence
of the state lines: **verified 2026-09-26 evening unless marked**. The site is referred to as **FoB1** only.

## 0 · Done at FoB0 before power-down (lead, 2026-09-26 evening) — and what Caleb found at 03:22Z

⚠ **NewHat's i210 is a DIFFERENT card than the record said** (`clock_name 001b21f04ae4`, reworked 2026-09-26; the
card with all the history, `001b21efd8bf`, is in MadHat). **The watermark is PROVED ON BBG0's LEG ONLY (Caleb, 2026-09-27 morning,
toggle-proved on BBG0, with Bob's DMM on header pin 2) — NESDR1's leg is UNVERIFIED: no valid measurement of it exists yet (see below):** SDP0 emits 1 PPS, 50 % duty, 0–2.1 V into a real ~50 Ω load
(VOH ≥ 2.4 V at −8 mA — an open cable would read higher); PPS on SDP0 OFF +0.5 → ON +25.9 dB (Δ +25.4); PPS on SDP1
Δ +15.3 dB; comb 32 kHz +9.5 dB at 2.048 MS/s and +10.9 at 2.4 MS/s, clean 4/4, both pins DRIVEN. Header cabling, pads,
the watermark combiner, the split, and BBG0's whip combiner pass signal. ⚠ **NESDR1's watermark leg is UNVERIFIED — every NESDR1 measurement of 2026-09-27 before the ADC sweep used `direct=1`, which is a
dead constant above 2 MHz, so all of them are VOID** ("leg shows no comb", "dead stream negative", "NaN PPS" — none says anything
about the leg). Two lessons kept: **tight brackets from a constant input are not evidence** (a dead input gives the tightest
brackets there are), and **a NaN is a refusal, never a negative**; gate every receiver test on the operating point (peak/rms →
live or constant; ADC peak → clip) before scoring. **Read-only evidence first (Survey, 2026-09-28 03:20Z, from run4/5's retained captures): NESDR1 `direct=2` top peaks sit on the
odd-32 kHz grid 92–100 % of the time at 2.5–10 MHz (chance 6.25 %), BBG0 `direct=2` 70–100 % in every run from run1 on — the comb IS
on both HF legs, with one caveat left to Caleb: whether it reaches NESDR1 through its own leg or via the resistive split from BBG0's.**
**Confirm NESDR1's leg at HF — 6.432 MHz on `direct=2`** (odd harmonic 32 kHz × 201, the SAME tune as BBG0's +9.50 dB so the legs
compare directly, and clear of the rails: NESDR1 peak 0.35 at 5 MHz, 0.23 at 7). **NOT at MF: MF is SATURATED on both dongles
on a bare whip** — NESDR1 `direct=2` peak 1.4142 (= both converters railed) at 0.5 and 1.0 MHz, BBG0 1.03–1.15 — and direct
sampling has no gain control, with no pad in the antenna path. ("Live and hot at MF" in an earlier version of this line used
RMS to answer a question the PEAK column had already answered — the peak-vs-RMS row.) ⚠ A clipped front end fails QUIETLY in
the direction that has burned us all day: compression squashes the ON arm toward the OFF arm, so a real comb reads as a small
delta, and clipping is repeatable, so the brackets are tight. Operating-point gate first, always.
**Do not deploy NESDR1 as watermarked until a valid `direct=2` measurement of its leg reads.** **RETRACTS** the 03:33Z "header reads zero in both
directions" — a false negative: every one of those sweeps released the *other* pin to `func=NONE` first, and a NONE pin
LATCHES and reloads the combiner (measured this morning: SDP0 NONE vs DRIVEN moves the comb −3.5 dB). **Never release
the other pin during a test; toggle driven→driven.** The residual gap to the earliest reading is left unexplained.

**STILL OPEN, both specific and smaller than they looked:**
1. **F9T EXTINT sees zero TIM-TM2 while SDP0 demonstrably emits.** 2.1 V at the pin implies ONE ~50 Ω load; a tee into
   two would read ~1.54 V — so the tee/cable to EXTINT is the suspect, not the pin. Meter the EXTINT leg.
2. **SDP3 (the rework) sees nothing from the F9T PPS.** The one place a jumper (SDP0 pin → SDP3 pin, PEROUT on one,
   EXTTS on the other) is still worth doing — for the SDP3 path alone, low priority, not a gate on the watermark.

**The igb-reset hazard stands:** `igb_ptp_reset()` writes `TSAUXC = 0` and `TSSDP = 0` — every PEROUT and EXTTS gone in
hardware — while `/sys/class/ptp/ptp0/pins/*` is DRIVER state and keeps printing `2 0 / 2 1`. Triggers: `ip link set up`,
`ifup`, `dhclient`, NetworkManager, an MTU change, `ethtool -K`, a Tx-timeout reset, resume, probe. **After ANY of them:
re-arm SDP0/SDP1 with `sdpout.py --align` and re-prove from the RF (§3).** Assert in prerun that runtime PM is off on the
i210 (`power/control = on`). (Link-down by itself does NOT reset — SYSTIM runs with the PHY down, measured.)
**⚠ A PHC clock STEP is a separate trigger, and it is SELECTIVE (Survey, 2026-09-28 03:36:27Z, measured):** Caleb's
`clock_settime` step of +1,138,076.346 s killed the ~~**frequency-mode PEROUT**~~ **comb PEROUT (SDP1)** on both dongles' direct captures at
that second — HF 10 MHz raw fold 26.1/25.7 → 0.7 dB (BBG0), 16.8/18.2 → 0.5 (NESDR1), first post-step peaks at chance on every
direct tune — while the ~~**target-time PEROUT**~~ **PPS PEROUT (SDP0) kept pulsing** (the F9T still time-marks it) and sysfs still read SDP1
`2 1`. Not a link event, not an igb reset: the step alone. ~~Mechanism open (Caleb).~~ ⚠ **2026-12-21:** both pins are FREQOUT on stock igb (MEASURED on MadHat), and the mechanism is DERIVED (Caleb): after a FORWARD step Δ a FREQOUT output keeps its target in PHC time and catches up one half-cycle per 8 ns tick, so it emits nothing at its own frequency for about Δ × 8 ns / half-cycle, and its edges keep their PHC-time fraction. The 2026-09-28 step (+1,138,076.346 s) fits on both durations [D]: the comb dark for ~583 s (still dark at its re-arm 322 s later) and the PPS dark for ~18 ms (it "kept pulsing"). Where the PPS edge landed is OPEN (Hardy, Caleb, 2026-12-21): the datasheet's clock-output loop (I210 §7.8.3.3.3) toggles once per target passed, so the output keeps its PHC phase, polarity included. ~~Mod 0.5 s the landing fits if the pre-step reading (343.6 ms by TIM-TM2, Caleb's tm2servo readouts per the FoB1 checklist §2.2, walking later at 17.8 ppm on a free-running PHC) was ~2 min before the step, which no record says; mod 1 s it is half a cycle off (499.9 ms measured, ~0.1 ms predicted); a switch of readout edge is unlikely, since tm2servo as run that morning (5bd3540) read only TIM-TM2's rising-edge fields and skipped messages without a new rising edge. But **09-28 cannot test the landing at all** (Caleb, from the record): the readings follow a 494 ms tm2servo step and two re-arms (03:41:49Z, 03:43:04Z) whose order relative to the reading is not recorded, and 499.9 ms is also where that servo parked at its ±500 ms wrap. Only the non-production i210 test can: arm 1 Hz aligned, timestamp both edges, step forward, see which edge holds PHC x.000. The durations are unaffected: the comb was dark before any of those events~~ ⚠ **CORRECTED 2026-12-21 ~06:40Z (Caleb, from his 09-28 session log, NOTES; the struck bound was given from the docs without it):** the readings (Caleb's, a TIM-TM2 rising-edge decoder) were taken 2–12 s after the step, BEFORE tm2servo's step (03:40:58Z) and the re-arms (03:41:48Z, 03:43:04Z). The PHC ran ~24 ppm slow (edge walk, PHC − REALTIME and tm2servo's slope agree; '17.8 ppm' was µs per TM2 count, corrected on the 09-28 page that day). Mod 0.5 s the landing then fits the datasheet model to ~0.3 ms. Mod 1 s the reported rising edge sat half a cycle off, PHC-locked at x.5. But TIM-TM2's `count` field advanced 11,156–31,225 per message after the step, against 1–2 per message before it and after the re-arm [M]; the record shows that field is not a strict edge count on this firmware, so whether EXTINT saw extra edges is part of the [A] candidate below, and if it did the reported edge may not have been SDP0's: OPEN (reworded 2026-12-21 ~07:00Z, Caleb: the count is the measurement, the extra edges the inference). The non-production i210 test settles it: arm 1 Hz aligned, timestamp both edges, step forward, see which edge holds PHC x.000. The durations are unaffected. [A] **A candidate cause, and a test from kept data** (Hardy, Caleb, 2026-12-21): if the catch-up toggles once per 8 ns tick, SDP1 was not dark for those ~583 s but drove a full-swing square near 60.6 MHz (half-period ~8.25 ns), which, coupled into EXTINT, would explain the count's jumps. On Survey's run5 retained raw from the 28.8 MS/s direct-sampling dongles it aliases to ~3.0–4.9 MHz: a strong line there from 03:36:27Z to ~03:41:3xZ and none after 03:42Z settles the burst form (an absence does not exclude it: the alias moves with the catch-up step's exact period, Caleb). ⚠ **TESTED 2026-12-21 (Survey, from run5's stored PSDs, no hardware): the burst is CONFIRMED [M], and broadband.** The one capture cycle inside the window (03:38:07–03:40:15Z) carries new lines ≥ 10 dB over reference at 45–47 of 64 tunes, 0.3 MHz to 1.975 GHz, identical on both dongles (so in the RF): 4.899 MHz direct-sampled (62.5 MHz aliased) and a tuner-mode family on multiples of 1.5625 MHz displaced −24 ppm, i.e. timed by the PHC's clock; gone at 03:42:08Z. Source SDP1 by elimination [D] (Caleb). NOT the steady once-per-tick square above (lines off the 62.5 MHz grid): waveform and path open. So nothing from 03:36:27 to 03:43:04Z is a control. `docs/measurements/2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md`. **So the order in §2 is STEP FIRST, THEN
ARM, then prove** — an arm before the step is an arm you will lose, and the driver will not tell you. The blocks between the
step and the re-arm are a comb-free ~~antenna-only~~ control set. ⚠ **2026-12-21, [A] (Hardy, Caleb): caveat before any use as a control.** ~~Its first ~5 min may carry SDP1's catch-up square near 60.6 MHz (see the OPEN note above), and~~ ⚠ TESTED 2026-12-21 (Survey): it CARRIED a broadband burst from SDP1 ([M] lines, [D] source; the OPEN note above), so nothing from 03:36:27 to 03:43:04Z is a control; and ~~from 03:41:35Z to the 03:41:49Z re-arm, up to 14 s,~~ for **15–30 s** (corrected 2026-12-21 ~07:00Z, Caleb: released between 03:41:22 and 03:41:35Z, the start and output of one tool call; aligned starts at 03:41:50.5Z (SDP1) and 03:41:52.0Z (SDP0), PHC − REALTIME +36.496 s) both pins were `0 0` (a failed `establish`, Caleb's session log), which is undefined, not off.

| event | SDP0 PPS (~~target-time~~ FREQOUT, 500 ms half-cycle; ⚠ 2026-12-21) | SDP1 comb (frequency, 15.625 µs half-cycle) | EXTTS | sysfs `pins/*` |
|---|---|---|---|---|
| link-down alone | survives | survives | — | truthful |
| any igb reset (`ip link up`, ifup/dhclient/NM, MTU, `ethtool -K`, Tx-timeout, resume) | **gone** | **gone** | **gone** | still says armed |
| PHC clock step (`clock_settime`) | kept pulsing but **edge moved OFF the second** (343.6 → 499.9 ms; §2.2) — re-arm `--align` | **gone** | survived (TM2 kept arriving) | still says armed |
| `func=NONE` release | n/a | latches high/low/high-Z, reloads combiner | — | truthful |

**NEXT ACTION — after Survey's run1 has stopped (12:15Z or its STOP file): `~/term_baseline.sh` on NewHat (Caleb).** BBG0's terminated baseline before it leaves FoB0: Survey's `nightscan.py` UNCHANGED, `--antenna` naming
the 50 Ω load — same rate, samples, Welch 2048-pt Hann at 1 kHz bins, DC mask, edge gate and `median_dbp`, so
`compression(f) = median_dbp(run1, f) − median_dbp(term1, f)` at 2.5/5/7.5/10/12.5 MHz is a subtraction of like from like
(a second implementation of the floor statistic would diverge silently). Same captures are BBG0's birdie sweep (no
antenna → every remaining peak is internal). Raw kept for every tune (`--raw-every 1`): a terminated baseline is the one
receiver measurement exactly reproducible later. Guards, each FIRED deliberately: refuses with no argument; refuses a
claim that does not name a load; refuses while either dongle lock is held (it printed Survey's holders and STOP path
against her live run and touched nothing). Prints the pin state before and after — anything other than `2 0 / 2 1`
means something ran `igb_reset`, and the dump is driver state.


- [x] main's `tools/` (main @ `c5290a8`) deployed to NewHat `~/tools` (rsync, scratch scripts kept); **md5-verified**
  against main for `rtldirect`, `combrun`, `overnight_analyse` (⚠ `codedrift` reports false DRIFT on these: its
  `BRANCHES` tuple still names the retired `caleb`/`survey` branches — follow-up). `~/phcout.py` and `~/extsee.py`
  renamed `.SUPERSEDED` with a README pointing at `sdpout.py` / `sdpin.py`. Includes `rtldirect` (AGC **commanded off** + manual gain unconditionally),
  `sdpout`, `tm2servo` (self-contained — imports no `ubx`; `ubx.py` is a CLI, not a library), `require_signals`,
  `combrun` (anchor fix), `radios.json` with `rtl-NESDR1`.
- [x] `~/.radios.local.json` on NewHat knows `NESDR1` (and `BBG0`, `BBG1`).
- [ ] **The GNSS on NewHat is a u-blox ZED-F9T** (USB `1546:01a9`, `/dev/ttyACM0`), not the X20P. `tm2servo.py`
  and `ubx.py tm2` only READ `UBX-TIM-TM2` — **neither enables it**. On a receiver with TM2 off, tm2servo waits
  forever and presents as "not converged", not as an error (Caleb, 2026-09-27). NewHat's F9T happens to have
  `CFG-MSGOUT-UBX_TIM_TM2_USB = 1` already; **verify with `ubx.py valget`, or set it with `ubx.py tm2on`, before
  starting the servo.** Whether tm2servo should write to its own reference is pending decision #8 (Bob).
- [x] **`ts2phc` disabled and stopped** on NewHat (`systemctl is-enabled ts2phc` → disabled; `pgrep ts2phc` empty).
  Its config declared `pulsewidth 5,000,000` for a PPS that will not be connected at FoB1 — a stale
  declared constant is exactly what bit MadHat's servo twice (09-21, 09-26).

## 1 · RF chain (Bob's topology) — record it as the first capture's conditions

**Network at FoB1 = NewHat's configuration NOW (outdoors at FoB0, 2026-09-27): power + WiFi + tailscale only; eth0 and eth1
carrier 0.** Anything run now is a dress rehearsal on the real path. WiFi read 45 % at 5 GHz outdoors vs 100 % indoors — the
thing most likely to degrade at FoB1. GNSS outdoors: 21–22 SV, tAcc 25–26 ns (better than the lab bench's 17 SV / 31 ns).
**"The bench" is retired as a unit of contention (Bob):** contend for a RADIO (by serial), a HOST, an ANTENNA or a REFERENCE,
named individually; `radiolock` is a per-host flock, so `comb` on NewHat and `comb` on MadHat are different locks over
different hardware.

```
  SDP0 1 Hz PPS  --[3 dB pad]--+                          +--> resistive combiner + WHIP A (72 cm)   --> BBG0   (Q branch, direct=2)
                               +--> resistive combiner --> resistive 2-way split
  SDP1 32 kHz comb --[10 dB]---+      (= watermark)       +--> resistive combiner + WHIP B (14.4 cm) --> NESDR1 (Q branch, direct=2)
  SDP0 also --tee--> F9T EXTINT         F9T PPS out --> SDP2 (EXTTS logged only, optional cross-check)
```
- Each SDR has its **own antenna**: removes the antenna-side impedance coupling that confounded FoB0's
  shared split (bound 3.17 dB at UHF). The watermark split still couples the two weakly — **declare the
  other SDR's branch state with every capture** (a condition, not a schedule).
- Resistive everywhere (a Wilkinson would not pass MF/low HF). Each leg costs 6 dB. **NewHat's comb pad is 10 dB**
  (Bob at the bench, 2026-09-27 — NOT the 13 dB MadHat commonly uses; an earlier version of this line said 13). **The
  comb pad is the field lever.** ⚠ Prediction kept beside its result: this line predicted "comb at UHF ~+19 → ~+13 dB
  detection — fine"; **measured 2026-09-27: NOTHING at UHF on either dongle** (NESDR1 Δ −2.1/−1.7 dB, BBG0 +0.9/+0.1,
  driven→driven, with a +42 dB ATSC pilot proving the antenna). Wrong pad and wrong outcome — **and rolloff does NOT explain it** (Caleb, fd2e756): pre-registered +8..+16 dB at
  low FM if 1/n rolloff, refutation at +3; **measured +0.49 dB at 88.032 MHz.** Six tuner-path nulls, both dongles, 88/90/519 MHz
  (BBG0 +0.5/+0.7/+0.9, NESDR1 −1.5/+0.2/−2.1), every capture alive, every antenna proven by a +42 dB pilot in the same
  capture; direct sampling on the same chain reads +8.6 dB at 6.432 MHz and +6.0 at 992 kHz. **The confound is built into the
  receiver** — direct sampling works below ~14 MHz, the tuner above ~24 MHz, so every detection is one path and every null
  the other — and it is broken only by the RECORD: these two dongles read the comb THROUGH THE TUNER at 521 MHz at +19 dB
  on MadHat 2026-09-26. **Status of this block, settled 2026-09-28 (Caleb, after one reversal):** the twelve-cell `direct=1` sweep that read zero is
  the `func=NONE` artefact and is struck. The **six driven→driven TUNER-path nulls at 88.032 / 90.080 / 519.209 MHz STAND**
  (SDP0 driven 1 Hz throughout, SDP1 toggled 32 kHz ↔ 1 Hz, never released) — **but they were measured in the PRE-TORQUE chain,
  which no longer exists.** Timeline on NewHat: comb PRESENT at HF 04:01Z–12:05Z 09-27 (Survey, on-grid) → Bob reassembles NewHat for
  transport ~20:xxZ → comb ABSENT at HF ~21:20Z (+2.74 dB, six driven arms, spread 0.70 dB; no survey capture overlaps
  12:05Z–01:31Z) → **Bob torques every SMA connector** → comb PRESENT from run3 (…–01:31Z 09-28) onward, 92–100 % on-grid.
  A transition in BOTH directions across two known mechanical events is the strongest evidence in the file for a marginal
  connector: **the reseat IS credited** (an earlier line here said "not credited" — withdrawn). So the VHF/UHF null is a valid
  measurement of a superseded chain state: *measured 2026-09-27 pre-torque; chain has since changed; RE-MEASURE REQUIRED* —
  neither confirmed nor withdrawn, and not carried forward as a current property.
  ⚠ **Bob's reading, 2026-09-28, for the record: flaky connections are NOT the dependent variable here. His best guess is
  that our comb detection produces MANY FALSE NEGATIVES** — i.e. the ~21:20Z "absent" was the detector, not the chain, and the
  connector inference above is post-hoc attribution to an uncontrolled mechanical event that nobody tested directly (no one
  moved a connector and watched the comb come and go). It fits this week's record: every "no comb" so far that was later
  resolved was resolved AGAINST the detector or its configuration (09-20 unarmed pins; 09-22 `direct=1`; 09-26 NESDR1 "I
  branch"; 09-27 the twelve `func=NONE` cells), never by finding a bad cable. **Standing consequence until settled:** a
  negative from one detector is NOT an absence. Every "absent" reading must (a) RETAIN ITS RAW, (b) be run through a second,
  independent detector on the SAME capture (Survey's on-grid median test and `require_signals`/`combverify` have never yet been
  compared on one capture — they disagreed across time, never on shared data), and (c) be bracketed by a positive control at
  the same tune, level and gain that the detector is SEEN to fire on. Fixing the detectors is part of working through this.
  **MADE MEASURABLE 2026-09-28 ~05Z (Survey), from RETAINED RAW, no bench time:** a 32 kHz fold with per-cell MEDIAN across
  periods (a lone pilot cannot move it) and rival grids for the spread tell, on NewHat's own run1/run5 captures. run1 (indoors,
  ts2phc-disciplined) BBG0 — scores on the 32 k / 16 k / 30 k / 34 k / 64 k grids: **ATSC ch7 174.8 MHz 23.3 / 14.7 / 1.2 / 1.5 /
  25.2 dB** (unmistakable); **FM 89 MHz 10.4 / 4.1 / 1.1 / 1.3 / 15.1**; **ATSC ch22 518.8 MHz 5.6 (min 4.2 over 24 captures) /
  2.4 / 0.4 / 0.5 / 9.0**, ~25 of 53 periods carrying a bin > 8 dB over the band median at the winning phase; **NESDR1 same tune
  8.0 / 4.1 / 1.1 / 1.0 / 11.5**; run5 outdoors BBG0 ch22 4.6 / 2.4 / 0.8 / 0.9 / 5.5; positive control HF 10 MHz 24.4 / 21.1 /
  2.0 / 2.0 / 29.7. Structured spread on every row (32 k and 64 k win, 30 k/34 k at the floor) — a real comb, not a carrier. **So
  the comb IS PRESENT at 89, 175 and — weakly, ~18 dB below its 175 MHz score — 519 MHz on NewHat, on BOTH dongles, and
  "absent at VHF/UHF" was a detector false negative.** Bob's ruling, confirmed on data we already had. Script `/tmp/uhfcombfold.py`
  on NewHat (→ `tools/`, Survey). The lines' actual UHF displacement (undisciplined PHC tonight → ~+11 kHz at 519 MHz, the
  sawtooth-sideband mechanism) is a fit away in the same raw — and is the likely reason a nominal-grid detector reads nothing
  there. The "RE-MEASURE REQUIRED" above is therefore answered; what remains for the bench toggle is the LEVEL question (why
  ~18 dB weaker at 519 than 175), not presence. **This rule fired on its first application.** **And the fingerprint detector Bob asked for exists (2026-09-28):** the PHC's 8 ns
  edge sawtooth puts PM satellites at ±M·f_m around every comb line (f_m = 8000.0 Hz at adj = 0; −125 Hz/ppm), found in run1's
  raw at 10 MHz (±8000.0 Hz, −22 dBc, both dongles), 175 MHz (M=1/M=2 split) and predicted-buried at 519 MHz — line-relative,
  not USB spurs, not a fold artefact; it read adj = 0 from the RF with no log. `tools/sawtooth_ladder.py`;
  `docs/measurements/2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md`. ⚠ run1 was FREE-RUNNING (SDP2 `0 0`), not
  ts2phc-disciplined as labelled; run1 and run5 are comparable. **Method line (Bob chose the band):** when the hypothesis is "the signal is too small", change the EXPONENT
  (frequency), not the SCALE (level) — a pad step tests whether you can overcome it, not whether it is the cause.
- **PRE-DEPARTURE ACTIONS for the VHF/UHF question, in order (Caleb's queue when the dongles free ~12:30Z):** (1) ~~re-run the
  toggle~~ **presence is settled from raw (above); instead run `require_signals`/`combverify` on the SAME run1 ch7/ch22 blocks the
  fold scored, so the false-negative mechanism is named** (nominal grid vs displaced grid? threshold? notch?) and fixed before FoB1; (2) only if still null, **step
  the comb pad 10 → 0 dB at 88.032 MHz** (both pins driven throughout) — pre-registered: +0.5 → ≥ +8 dB if level-limited; under
  +3 dB means no pad fixes it; (3) NESDR1 leg-vs-coupling by stepping BBG0's pad (never unplugging — keep the split loaded).
  ⚠ Every SMA on the watermark branch is now torqued; **if a connector is opened again before departure, re-prove the comb at
  HF AND VHF/UHF afterwards** — this chain has already flipped twice on mechanical events alone.
- ⚠ **AS FITTED, the watermark is verified ONLY in BBG0's direct-sampling band (MF/HF). At VHF/UHF neither dongle sees the
  comb.** NESDR1's direct-sampling path is stuck above ~1 MHz and its only working path is the tuner, where the comb is
  absent — ~~**there is no band in which NESDR1's watermark can be verified as fitted.**~~
  ⚠ **SUPERSEDED 2026-09-30 by the RULE 1 RF proof (§9): NESDR1's comb IS verified, on `direct=2` at
  10 MHz (+29.92 dB) and 6.432 MHz (+37.02 dB)** — higher than BBG0's, as the 3 dB vs 20 dB pad
  split predicts. So the watermark is verifiable on BOTH dongles at HF. What remains true is that
  **VHF/UHF is still unverified on either leg** and that **NESDR1's direct-sampling AMPLITUDES are
  void** — the U leg's 3 dB comb pad rails its Q branch at 52 % of full scale (§9). Detection
  survives hard limiting; levels do not. "Do not deploy NESDR1 as
  watermarked" now has a measured reason. Both dongles are watermarked at HF only (MF saturates on the bare whips; NESDR1 pending its `direct=2` leg test at 6.432 MHz) until the branch is fixed; any
  VHF/UHF comb-referenced work at FoB1 is gated on (1)–(2) above.
- ⚠ **A pad value in the record is UNVERIFIED BY DEFAULT** — three bench-vs-record disagreements in four days (09-24:
  7-vs-13 state desync; 09-26: 30+2 fitted where 1+2 believed; 09-27: 13 recorded, 10 fitted). Not "check it when it
  matters": treat it as a claim until stepped. Every ABSOLUTE comb level budget quoted for NewHat before this line was
  3 dB low; delta-vs-delta at a fixed pad is unaffected.
- Whips are telescoping: **write the length into the conditions** every time one is touched.
  72 cm ≈ λ/4 at 104 MHz (FM pilot, VOR; HF direct sampling on BBG0's proven Q branch);
  14.4 cm = λ/4 at ch22's 519 MHz (both dongles measured equivalent at UHF at controlled gain).
- Pads are **claims**: step one and demand ~10 dB per 10 dB before trusting any level through it
  (FoB0 found 30+2 dB fitted where 1+2 was believed).

## 2 · PHC discipline — EXTINT servo, no ts2phc

### 2.1a · `bbg-startup` IS THE BOOT UNIT NOW — the node disciplines itself, unattended (2026-09-30)

**Installed and ENABLED on NewHat.** This is what makes the node come up disciplined after a power
cut at FoB1 with nobody there, and it replaces every hand-run sequence below. Proven end to end from
power-on on the 2026-09-30 21:46Z cold boot:

```
21:46:04  power on
21:46:08  rtc-ds1307 1-0068: setting system clock to 2026-09-30T21:46:08 UTC
21:46:21  Started bbg-startup.service                     (MainPID 973)
21:47:23  gate ok=True  +14.6 ms, bounded +/-67 ms, 5 agreeing peers   [62 s]
21:47:24  DECISION: STEP -- GNSS UTC agrees to +0.021 s
21:47:25  PHC stepped +36.999934 s  ->  PEROUTs armed --align
21:47:47  fine-step +9.862 ms -> +0.324 ms   (from TM2, PPS-latched)
21:47:47  handed to servosup.sh
```

**HOW TO CHECK IT, one command:** `systemctl status bbg-startup`. `active` means this host is
disciplined; `failed` means it is NOT and said so. Its **MainPID IS the flock'd servo supervisor**
(the script `execv`s into `flock -n .servosup.lock servosup.sh`), so:

* `systemctl stop bbg-startup` **STOPS THE SERVO**. The unit owns the PHC discipline.
* ⚠ **`systemctl restart` RE-RUNS A PHC STEP**, and the charter allows exactly one, at startup.
  Never restart it inside a measurement campaign.
* `flock -n` makes a restart-while-running **fail loudly** rather than put two servos on one PHC —
  four were observed on one clock on 2026-09-30, each applying its own correction.
* `Restart=no` is deliberate: `servosup.sh` retries `tm2servo` itself and gives up after 3 failures
  under 120 s, and that give-up must stay visible as a **failed unit** rather than be papered over.
* It is ordered `After=sys-subsystem-net-devices-eth1.device` because **`/dev/ptp0` does not exist
  until igb binds eth1** (verified: `/dev/ptp0` appears at 15:44:42.10, eth1 active the same second).
* ⚠ **There is deliberately NO `ConditionPathExists=/dev/ptp0`**: a failed Condition makes systemd
  **SKIP** the unit, and a skipped unit is SILENT — indistinguishable from a host that booted fine
  but happens to be undisciplined. A crash showing `failed` is the state someone notices.

**What the fine-step is, because the name in the code was wrong until 2026-09-30:** it removes the
**NTS error the coarse step inherited**, not a path delay. The coarse step sets PHC = REALTIME + 37,
and REALTIME is ntpsec's estimate — tens of ms on WAN NTS. TM2 then measures the PHC against the
GNSS PPS and sees exactly that. Bob's catch: *"maybe double digit ns, but nothing larger should be
uncorrected"* — and the measured SDP0 pulse-path delay is **+19 ± 20 ns** (10 ms of coax is ~2000 km).
**So this step is what makes the PHC GNSS-accurate rather than NTS-accurate, ms to sub-µs**; for a
20 ns product it is the step that makes the number reachable. Its magnitude differs every boot with
whatever offset ntpsec carries. Confirmed after it: TM2 phase settled to **+38 ns**, with the ~1 ms
in `PHC − REALTIME` being REALTIME's own NTS residual, not the PHC's.

Files: `tools/node/bbg-startup.py`, `bbg-startup.service`, `servosup.sh`, `ntsgate.py`,
`coldboot_check.sh` (read-only post-boot report).


0. **WALL CLOCK FIRST — verify system time against a REACHABLE NTP source before anything below** (Survey, measured 2026-09-28
   01:28–01:31Z, NewHat outdoors in the FoB1 network configuration; ⚠ **the no-RTC premise below is SUPERSEDED as of
   2026-09-30 — a DS3231 is now fitted and PROVEN, see the DONE item in §2.1 — but the failure mode
   is kept because it is what an RTC-less node still does**): the Pi had no RTC battery; at boot `rpi-rtc` set 1970,
   systemd advanced only to the last saved timesync stamp (**13 days stale**), and `ntpsec -g` never stepped because **every
   server in `/etc/ntpsec/ntp.conf` is a lab host on the wired subnet, unreachable from the WiFi subnet** (`ntpq -pn`: all
   `.INIT.`, reach 0) while `pool.ntp.org` answers. Stepped by hand at 01:31Z; ntpd still has no reachable server, so the clock
   free-runs. **FIXED 2026-09-28 02:48Z on Bob's instruction (Survey):** his homelab public-NTS server set appended to `/etc/ntpsec/ntp.conf`
   (time.cloudflare.com, system76, cifelli ×2, txryan, wiktel ×2, each `nts`; lab servers left in place; backup `ntp.conf.bak-20260928`);
   45 s later all seven NTS peers reach 1 at stratum 1–3, `ntpq -c nts` 7/7 good, certificates valid.

   ⚠⚠ **DO NOT GATE ON `timedatectl` — MEASURED 2026-09-30, IT LEFT THIS NODE UNDISCIPLINED.**
   `System clock synchronized` reports the inverse of the kernel's `STA_UNSYNC` bit, and the kernel
   clears that only when ntpd reports a small `maxerror`. On NewHat's WAN-NTS-only peer set
   (~55 ms jitter) `maxerror` starts at ntp's 16 s `MAXDISPERSE` ceiling and comes down slowly:
   read directly, `adjtimex status = 0x0041` — **`STA_PLL` SET (ntpd IS steering) while
   `STA_UNSYNC` is STILL SET** — with ntpd's own state reading `leap=00`, `clock_sync`, offset
   −4.7 ms. It clears at **~556 s of ntpd uptime**, so a 600 s wait beginning ~13 s after ntpd
   starts is **a coin flip, and on the 2026-09-30 21:37Z cold boot it LOST**: the gate ran its full
   600 s, `DECISION: REFUSE`, unit `failed`, pins NONE, PHC 15.9 days stale. (An earlier version of
   this warning said the flag "can never clear" — RETRACTED, it is marginal, and **marginal is the
   worse bug**: an unreachable gate fails identically every boot and the first lab test catches it,
   while a marginal one passes in the lab, passes on warm restarts, and fails only sometimes, only
   in the field.)

   **GATE ON PEER AGREEMENT INSTEAD — `tools/node/ntsgate.py`**, which asks the question this step
   actually needs answered ("is my clock's GROSS error bounded, so may I authorise ONE step?"):
   ≥4 reachable NTS peers agreeing within a generous window, **median**-based so one falseticker
   cannot drag it, and high-delay peers trimmed on **UNCERTAINTY rather than on their opinion** (a
   peer's offset is good only to ~±delay/2, so a long path is *uncertain*, not *wrong*). It
   resolved in **62 s from unit start / 79 s from power-on** on the 21:46Z cold boot against the
   same peers. ⚠ A PASS means *"I have a trustworthy estimate of how wrong my clock is"*, **NOT**
   *"my clock is right"* — the GNSS cross-check in `bbg-startup`'s `decide()` is what refuses.
   Formulation from the homelab's ntp agent.

   **VERIFY BEFORE §2.2 — and note this block was SELF-CONTRADICTORY until 2026-09-30**, because the
   warning above was added while this list still told you to wait on the very flag it rejects. What
   to require, in order:
   (1) **`python3 tools/node/ntsgate.py` → `ok=True`** — this is THE gate: ≥4 reachable NTS peers
       agreeing, with the clock's error and its bound printed. **62-79 s from power-on, measured.**
   (2) `ntpq -pn` shows `reach > 0` on the NTS peers and ideally a `*` system peer; `ntpq -c 'rv 0 leap'`
       reading `leap=00` is ntpd's own "I have time" and is a good corroborator — it flipped 11 → 00
       exactly as the quorum formed.
   (3) `date -u` agrees with the GNSS (`ubx.py pvt`) to seconds. **This is the one that actually
       catches a wrong second**, and it is what `bbg-startup`'s `decide()` enforces.
   ⚠ **`timedatectl` → `System clock synchronized: yes` is worth LOGGING and must NOT be waited on.**
   It read `no` through the entire successful 21:46Z cold boot, including at handoff, and reached
   `yes` only ~556 s after ntpd started. Recording it beside the verdict is useful; blocking on it
   is what left this node undisciplined with pins NONE and the PHC 15.9 days stale. Full record, Bob's list and the North-American
   NTS candidates: `docs/reference/host-commissioning.md` §5a. **Why it gates §2.2:** the PHC's one allowed initial step comes FROM system time — on a
   13-day-stale clock that step is 13 days wrong and the servo then "converges" from there. Full row with commands:
   `docs/reference/host-commissioning.md` (WALL CLOCK). ⚠ Every timestamp read off NewHat between its outdoor boot (~21:20Z
   2026-09-27 real) and 01:31Z is on the wrong clock: add +13 d 4 h 7 m 18 s.
1. **Arm SDP0 with `sdpout.py … --align`** (an unaligned PEROUT on the i210 starts late or never). Never `phcout.py`.
2. **Initial acquisition may need ONE step** (Bob, 2026-09-26, softening "never step"): with ts2phc gone the
   PHC starts wherever it is, and a frequency-only servo cannot slew across seconds. ⚠ **"Wherever it is" can be 13 DAYS
   (measured 2026-09-28 03:03Z): `igb_ptp_reset()` seeds SYSTIM from `CLOCK_REALTIME`, so a stale wall clock at boot puts the
   PHC 13 d out, and fixing the wall clock afterwards does NOT fix the PHC — nothing re-reads it.** Read `phc_ctl /dev/ptp0 get`
   against REALTIME BEFORE and AFTER the step; the difference must be **+37 s exactly** (TAI−UTC) — anything else is the
   wrong-second trap. ⚠ Files NewHat wrote while its clock was 13 d stale carry Sep-14 mtimes (run3's first file: 09-14 21:23Z =
   09-28 01:31Z + 13 d 4 h 7 m 55 s, matching to 18 s); anything sorting or windowing NewHat files by mtime across the step
   mis-orders them. **AND require the RATE, not just the offset** (Caleb, 2026-09-28): read PHC − REALTIME twice ≥ 200 s apart
   and fit a slope — NewHat's PHC free-runs **~24.1 ppm slow vs GNSS, 2.1 s/day** (three methods agree — comb-grid slope + ch22 pilot on two
   receivers −24.10/−24.15, and the closed-loop servo's adjfine +23.5 ppm; the earlier 17.83 was a TM2 fit using the message
   `count` field as a time base, withdrawn 53de33d; the earlier −21.69 was against a still-slewing system clock); a +37 s check passes instantly on a
   clock about to walk off, so the offset check alone certifies a node that fails in transit (the wrong-second trap one level
   up). **A bare step is not the fix — the step and the SERVO bring-up are one action:** step once, start `tm2servo`, arm, prove
   the comb from the RF (§3) — **in that order: the step kills the frequency-mode PEROUT (table in §0).** **DONE — the step
   (Caleb, on Bob's direct instruction: "wiring fixed, EXTINT sees SDP0's PPS, set up NewHat to tune the PHC frequency that way, step to
   get close if needed"): 2026-09-28 03:36:27Z (REALTIME 1790566587), +1,138,076.346 s; post-step PHC − REALTIME +36.999905 s;
   TIM-TM2 arriving, accEst 14–17 ns; logged into run5's records with pre/post readings.** The servo input is the F9T timestamping
   the PHC's OWN SDP0 pulse via EXTINT (TM2), the `field-phc-is-the-gpsdo` design; ts2phc stays off; Caleb runs tm2servo, one
   runner only. ⚠ **"SDP0 survived" means it kept pulsing, NOT that its edge is on the second:** a ~~target-time~~ PEROUT (FREQOUT on stock igb, ⚠ corrected 2026-12-21) armed
   before a step of x.346 s keeps its OLD alignment unless the driver re-targets it, so its edge may now sit +0.346 s (or
   −0.654 s) from the true second while TM2 happily time-marks it. **Read TM2's fractional second: it must be .000 to within the
   arm's precision; if not, re-arm SDP0 with `sdpout.py --align` before trusting the PPS as a second marker** (the comb-to-PPS
   offset is re-measured anyway, but a PPS off-second is the wrong-second trap in a new coat). **ANSWERED from Caleb's own TM2
   readouts (via Survey, 2026-09-28 ~05:30Z): pre-step the SDP0 edge sat at 343.638 ms into the UTC second (walking later at
   ~~17.8 ppm~~ ~24 µs/s, i.e. ~24 ppm: the 17.8 was µs per TM2 count, corrected on the 09-28 page that day and here 2026-12-21); post-step at 499.84 → 499.97 ms.** Neither the old placement nor a clean re-target ((343.6 − 346) mod 1000 ≈ 997.6)
   — so the driver did something else, and **the PPS is ~0.5 s off the second: it MUST be re-armed with `--align` before it is a
   second marker**, and a servo step routine that refuses above 400 ms meets a half-second ambiguity here first. (The dongle
   captures cannot see this — untimestamped IQ, capture start unknown to whole seconds; TM2 is the only instrument for it.) **Never step the PHC while anyone is RETAINING RAW that contains the comb** — the binding test is
   retained raw, not who holds the comb lock and not whose derived figures use it: a lock and a result both miss raw that
   outlives the campaign, and the discontinuity is unrecoverable from it afterwards. Log the exact second to whoever holds raw.
   ⚠ **The servo's INPUT is unverified** as of 2026-09-28 03Z: no EXTTS armed (SDP2/SDP3 `0 0`), and whether the F9T's PPS
   physically reaches SDP3 was never settled — the earlier probe had EXTINT and PPS OUT connected together (an output driving
   an output), so that measurement is void. Verify the pulse at SDP3 (`sdpin.py`) before trusting anything the servo says. Get system time from
   chrony/NTP when connectivity is up, step the PHC once to within slew range, **then** hand over to the servo.
   **Boot-time clock, two items from the homelab ntp agent (host-commissioning §5a):** keep the public NTS set AND pin one
   plain NTP source **by IP with `iburst`** that is reachable from FoB1's network, so the boot step has something to step to;
   ✅ **DONE 2026-09-30 (Bob fitted it; Caleb brought it up and proved it).** A **DS3231 on I²C is now
   `rtc0`** and the Pi 5's internal `rpi-rtc` is disabled with `dtparam=rtc=off` so boot, `hwclock`
   and systemd all use the DS3231. Needed, in this order, because doing `rtc=off` first would have
   left the host with NO RTC: uncomment `dtparam=i2c_arm=on`; add **`i2c-dev` to `/etc/modules`**
   (the dtparam creates the kernel adapter but `/dev/i2c-N` needs that module and it does not
   survive a reboot); install `i2c-tools`; add `dtoverlay=i2c-rtc,ds3231`; **prove 0x68 reads `UU`**
   (claimed by `rtc-ds1307`) — ⚠ **`68` rather than `UU` means the chip answers but NO DRIVER HAS
   CLAIMED IT, which looks healthy and does nothing**; only then `dtparam=rtc=off`. First read
   returns `EINVAL`, which is correct for a chip whose oscillator-stop flag is still set —
   `hwclock -w` clears it.
   **PROVEN ACROSS THREE GENUINE POWER-OFFS** (>1 min, >4 min, several min): correct date from
   `rtc-ds1307` in `dmesg` each time, and **OSF (status reg 0x0F bit 7) = 0** each time, which is
   the hardware's own statement that the oscillator never stopped — only possible on VBAT.
   ⚠ **A WARM REBOOT PROVES NOTHING HERE**: it never removes power from an RTC, so a batteryless
   one passes it perfectly (correct date, `hwclock` agreeing, time surviving `systemctl reboot`).
   An earlier claim on this page that the RTC had closed the stale-seed problem was retracted for
   exactly that reason — both boots behind it were warm and the DS3231 was not even enabled.
   Read OSF with `tools/node/rtc_osf.py` (stdlib only; no `i2c-tools`, no `hwclock` needed, and it
   reads a driver-claimed chip via `I2C_SLAVE_FORCE`). ⚠ **Clear OSF BEFORE a cold test**: it is a
   LATCH, so on a chip never cleared since fitting it reads 1 from that day forward and a
   post-cycle read cannot tell "the cell just failed" from "set for six weeks".
   ⚠ **The DS3231 does NOT fix the PHC seed, and cannot**: `igb` adds the PHC at **4.61 s** and
   `rtc-ds1307` sets the clock at **5.02 s**, so the PHC inherits pre-RTC time and reads ~15.9 days
   stale until something steps it. That is `bbg-startup`'s job (§2.1a), not the RTC's — the Pi 5
   onboard RTC binds at 0.43 s and *would* have beaten igb, which is the one axis on which it is
   better for a PTP host.
   Superseded guidance, kept for other nodes — DS3231 on i2c (`dtparam=i2c_arm=on`, `dtoverlay=i2c-rtc,ds3231`,
   LIR2032 or charge path removed), or the Pi 5 onboard RTC + ML2020 on J5 if that is what is to hand; verify with
   `hwclock -r` after a power cycle. **DEFERRED (Bob): the `-g` / `tinker panic` boot policy** — leave `-g` as is for the trip;
   the trade-off is recorded in host-commissioning §5a item 6 for when the boot sequence gets its own pass; and **fit an RTC** — a DS3231 (TCXO) for an outdoor node, the Pi 5 onboard RTC + ML2020 indoors — so the
   pre-sync minutes are sane and file mtimes stay near-monotonic. The RTC bounds the gap; the reachable server closes it.
   Frequency-only after that. (A future `bbgld` must be prepared to step the PHC when it holds a solid
   reference and finds the PHC too far to slew.)
3. **Start `tm2servo.py` (root)** off `UBX-TIM-TM2` from the F9T (TM2 output verified enabled first — see §0);
   kp 0.704 / ki 0.256 gave 5.2 ns at FoB0 with the X20P; the F9T is untested with it.
   - **Validity = `accEst`, never the TM2 flags** — the X20P asserts UTC/valid on a dead fix; assume the F9T does too.
   - **On loss: `hold_freq()` freezes the INTEGRAL, never the output.**
   - TM2 has **no `qErr`**: filter the quantisation, don't subtract it.
4. **Health is the servo's own recent log output, not `systemctl`** — and `ps` is the only thing that says
   which servo is live. Check both before quoting any PHC-referenced number.
5. **Declared constants on the EXTINT path need a verification, not a value:** PEROUT polarity/width as
   the F9T sees it, cable delay, the F9T EXTINT config. Same lesson as the pads.
6. Optional cross-check: F9T PPS → SDP2 with EXTTS **logged** (`sdpin.py`; TSSDP is sticky → `sdprelease.py`).
   An independent phase read of the servo — the offset is an observable, not an assumption.

## 3 · RULE 1 — arm the pins, then PROVE it from the RF

- `require_signals.py::require_comb_pps` (or `combverify.py`, **carriers notched first**, median score).
  An unarmed comb fits noise at ~28–30 kHz and does not error; an armed-but-disconnected one scores a
  strong carrier as a comb.
- Log `cat /sys/class/ptp/ptp0/pins/*` beside every run. Expect `SDP0: 2 0 · SDP1: 2 1` — **a claim about the
  driver, not the copper** (both read that at 03:33Z while the header emitted nothing).

## 4 · Receivers

⚠ **BBG0 WEDGED AGAIN 2026-09-28 ~05:00Z on NewHat, WITH the DVB blacklist installed** (Survey: lsmod 0 dvb/rtl modules,
usbfs 1000, 30 °C, throttled 0x0) — the same zero-bulk-transfer signature, after ~3,400 open/close cycles since the 21:20Z replug.
nightscan's liveness rule aborted cleanly (`rtl-BBG0` FREE since 05:00Z); a USB unbind/bind of BBG0 alone at 05:05Z did NOT
recover it; **only a power cycle ever has — BBG0 is out until Bob's hands.** NESDR1 continues alone in run5. So the blacklist was
necessary, not sufficient; residual suspects are the per-tune open/close cycling itself, or the BBG0 unit (it died first both
nights). **FoB1 design item, KNOWN UNPROVEN:** a capture loop that opens each dongle ONCE per run and retunes in place
(`rtldirect` lacks it; librtlsdr supports it) removes ~3,000 opens a night whatever the mechanism — write it before the trip if
there is time, and either way **pack the ability to power-cycle the dongles remotely** (a switched USB hub or a smart plug on the
Pi), because a wedged dongle at FoB1 is otherwise a lost night. Survey is amending `rtlsdr-gotchas` #4 and the commissioning row.
**And NESDR1 followed at 11:03:49Z 09-28** (run5 over; ~9,200 opens since the 21:20Z replug; fourth wedge, same signature). So as
of 11:03Z **BOTH NewHat dongles are wedged and need VBUS power-cycled before any capture**; both locks FREE; pins `2 0 / 2 1`
unchanged; tm2servo running. Four wedges in two nights on two different units make the per-tune open/close loop the leading
suspect over any one dongle — **for FoB1 treat open-once-and-retune-in-place as required, not optional, and remote VBUS
cycling as the fallback.** Neither sunrise made it into the record (runs died 90 and 41 min short).
**CLOSED 2026-09-30 (Survey, run6):** `nightscan` with one handle per branch per cycle, retuning in place, ran a full night
indoors on both dongles — 134 cycles, 8,576 captures each, **268 device opens per dongle instead of ~8,000, 0 errors, 0 wedges.**
The per-tune open/close loop was the cause; open-once-and-retune-in-place is the fix and is proven on hardware. Remote VBUS
cycling stays on the packing list as insurance, not as the plan.

- `rtldirect` now commands **AGC off + manual tuner gain unconditionally** (incl. direct sampling).
  Record `agc_mode_commanded` and gain in every block — there is no readback.
- **Branches are per board, and both these units are Q (`direct=2`)** — measured 2026-09-27 by an ADC-liveness sweep
  (`tools/adcsweep.py`: distinct ADC codes per tune, no comb, no antenna, no free parameters): NESDR1 `direct=2` live at
  every tune (higher RMS than BBG0 at MF — but BOTH units are SATURATED below ~2 MHz on a bare whip, so compare at HF);
  `direct=1` a dead constant above 2 MHz. **RETRACTS** this checklist's earlier
  "NESDR1 = I" (the 09-26 reading scored a dead-constant stream with a comb discriminant under uncontrolled AGC). **A dead
  constant is exactly what an unwired pin looks like** — BBG0's known-unwired I branch reads 1 code / 0.71 LSB / peak
  0.0055 at every tune, bit-identical to what was called a fault; only frequency dependence separates them. **Method: when a
  chain has several suspects, measure the part that needs no other part to be working** — counting ADC codes settled in
  three minutes what a day of grid/median estimators aimed at a doubtful signal confused.
- Gain baseline 20.7 dB at UHF (both units read it back). Run the **clip check tuned to DC** for any
  direct-sampling capture — a clip at the measurement tune is blind to low-frequency overload.
- Direct sampling has **no gain control**: the pad is the only lever.
- **Pack an AM broadcast-band reject filter (high-pass, ~1.8 MHz cut-on) for any direct-sampling HF on BBG0**
  (Survey, measured at FoB0 2026-09-27 04Z): BBG0 on the 72 cm whip, `direct=2`, **clips on MF broadcast** —
  clip_frac 4.2e-3 at the 1.0 MHz tune — and because the RTL2832 ADC integrates 0–14.4 MHz with **no preselector**
  on the V3's HF bypass, every HF capture on that dongle is taken through a compressed front end **while its own
  clip_frac reads ~0** at the HF tune. FoB1's MF environment is unknown; the filter is cheaper in the kit than
  discovered there. NESDR1 (14.4 cm, `direct=1`) showed no such clip — antenna-limited at MF, not immune.

## 5 · The comb as a reference — what FoB0 learned on 2026-09-26

- **Naive nearest-harmonic indexing is ~14 kHz wrong at UHF, always.** The received line is the M-th
  sideband of the PEROUT's sub-tick sawtooth (M ≈ n·32000·8 ns). Use the order from n and
  `f_m` from each block's own fold (or from the servo's applied adj — record adj beside every block).
- **Fit health is a GATE, not a diagnostic:** use a block only if validated lines ≥ 60, |r−1| ≤ 0.5 ppm,
  sawtooth found, `f_m` within 60 Hz of the run median. During a servo transient the comb is present,
  fits, and is WRONG, and nothing errors.
- The servo's ppb wander appears in the naive estimator × ~500 Hz/ppm at UHF: "the grid drifted" is the
  wrong reading, "the correction moved" is the right one.
- `r_clock` (the slope) is valid under every reading; only the intercept needs the sawtooth treatment.

## 6 · Retain, record, publish

- **Retain raw** (1-in-N at least; every block if disk allows; floor derived from block size, not declared).
- Every block carries: tune, rate, gain, `agc_mode_commanded`, branch, pins, servo adj, whip lengths,
  the other SDR's state, pad values (as claimed, or as stepped).
- **Site label only.** FoB1's location — coordinates, address, ranges/bearings to any public
  transmitter, travel descriptions — never goes into anything committed.

## 7 · Known unproven at departure

- PPS recovery on a dongle (never achieved; the −6 dB split does not change that in kind).
- NESDR1 MF/HF sensitivity vs BBG0 with gain controlled (the AGC-off A/B has not run).
- Origin of the period-2 subharmonic on the PEROUT edge (~0.27 ns); tick is 8 ns on both hosts.
- The 18:30–18:49Z MadHat servo event's physical cause (PPS pulse at SDP2 changed; tee suspected).

## 8 · Last step — first light at the new site

After the install, run the mid-day acceptance procedure in `host-commissioning.md` §8 *First light at a new site*
(`tools/firstlight.sh` + `tools/firstlight_check.py`, PASS/FAIL per criterion; its selftest fires every guard). That page is the
last step of this checklist, not a substitute for it. **Before leaving FoB0:** pull `~/survey_night` (13 GB) off NewHat's card
and verify checksums before deleting; `tools/codedrift.py newhat`; and **name who at FoB1 can cycle USB power** — the wedge is
fixed (§4) but a remote site with no hands still needs a fallback.

## 9 · RULE 1 — PROVEN from the RF 2026-09-30, before travel (and one physical item it found)

`docs/measurements/2026-09-30-newhat-rule1-rf-proof-before-travel.md`. Detect-only, no pin written, tools md5-matched to
`main`: **comb AND PPS present on BOTH legs, 8 of 8** (BBG0 comb +23.2/+32.6 dB, NESDR1 +29.9/+37.0 dB at 10 and 6.432 MHz,
against an 8.0 dB gate; PPS parity split +14.4 to +35.1 dB against +1.1 disarmed). So `bbg-startup`'s boot arming is real in
the RF, not just in the pin dump, and SDP0 is emitting and reaching both converters.

⚠ **DO BEFORE DEPARTURE — THE CONCRETE PART: REPLACE THE U LEG'S 3 dB PAD WITH A SERIES 15 pF
C0G CAPACITOR.** "High-pass it" is not actionable at a bench at midnight, so here is the value and
why. A series C between the 50 Ω splitter leg and the 50 Ω combiner port gives
`f_c = 1/(2π·100·C)`; attenuation is `20·log10(100/|100 − j/ωC|)`:

| C (C0G) | f_c | 0.5 MHz | 1 MHz | 10 MHz | 519 MHz |
|---|---|---|---|---|---|
| 10 pF | 159 MHz | −50.1 dB | −44.0 dB | −24.1 dB | **−0.39 dB** |
| **15 pF** | **106 MHz** | **−46.5 dB** | **−40.5 dB** | **−20.6 dB** | **−0.18 dB** |
| 22 pF | 72 MHz | −43.2 dB | −37.2 dB | −17.3 dB | −0.08 dB |

Any of the three works — use what is in the drawer; 15 pF is the middle. **C0G/NP0, not X7R**, whose
capacitance is voltage- and temperature-dependent and would make the corner move with the weather at
an outdoor site.

**Net against the 3 dB pad it replaces: −37.5 dB at MF, +2.8 dB at UHF.** Both directions are the
ones wanted, which is why this single part fixes two problems at once:
* **The clip.** NESDR1 needs **19.6 dB** to reach BBG0's headroom (rms 0.780 vs 0.082); 15 pF
  delivers 40.5 dB at 1 MHz and 46.5 dB at 0.5 MHz. Decisive, with margin.
* **UHF.** The U leg's whole purpose is UHF and it gains 2.8 dB — the *only* passive change tonight
  that improves UHF rather than trading it away.

⚠ **Do NOT fit one on the L leg.** BBG0 reads rms 0.082 with 0.000 % clip at DC and *needs* its MF
comb for the MF/HF calibration work. The clip is a U-leg problem only.

⚠ **AND DO NOT SWAP THE RESISTIVE SPLITTER FOR A WILKINSON — decided 2026-09-30, `5922dd1`.** Loss
is not the objection (S21 is a measured −2.6 dB at 10 MHz, and a Wilkinson cannot become *lossy*
below band; it degenerates toward a tee). The objections are: (a) the only END-TO-END comb test of
these parts on this bench **never delivered the insertion-loss advantage at any of 8 frequencies**
and read 12.8 and 14.2 dB WORSE at 500.5 and 700.5 MHz — inside the design band, unexplained by the
single-divider sweep; (b) the page's un-refuted warning that a quarter-wave structure adds an
**unmeasured group-delay term to the comb path**, and band group delay (30–65 ns over 8.75 MHz,
repeatable to 1–3 ns) is a published measurand; (c) it risks the WORKING L leg to improve an
already-broken U leg. An SMA tee is also out: 25 Ω moves the characterised nonlinear driver to an
uncharacterised operating point and its zero isolation couples the two receivers' chains.

**After fitting: re-prove the comb at HF AND VHF/UHF** (every SMA on this branch is torqued, and the
chain has flipped twice on mechanical events alone), re-run the **DC-tuned** clip check on BOTH
dongles, and tell Survey the moment it changes — she will treat run7 as two segments rather than
pretend it is homogeneous.

*Superseded phrasing:* pad the U leg's comb, or high-pass it. The DC-tuned
clip check found **NESDR1's Q branch at full scale 52 % of the time** on the U leg's 3 dB comb pad (rms 0.78 against BBG0's
0.082 on the L leg's 20 dB pad), while the *same* dongle reports clip 0.000 % at 6.432 and 10 MHz — the blindness the
DC-tuned rule exists for. Until it is padded, **every NESDR1 direct-sampling amplitude is void** (presence survives hard
limiting; levels, ratios and sidebands do not), which includes the LF/MF/HF rows of any survey run. The alternative, if the U
leg is UHF-only by design, is to stop capturing direct-sampling rows on NESDR1 and record that as the design.

**PPS path ANSWERED by Bob the same evening:** BBG0's leg carries the comb plus a **cabled, UNPADDED** PPS; NESDR1's leg is
comb-only by design, so its parity split was coupling through the shared splitter. ⚠ Two things follow: the PPS carries **no
pad where the old chain had 3 dB**, so every pre-rebuild PPS level figure understates this chain by ~3 dB on the L leg
(`injector-level-budget` needs the correction or a re-measurement); and the unpadded PPS did **not** overload BBG0 at DC
(rms 0.082, 0.000 % clip), which is worth knowing but is not yet explained.

Still open at departure: the comb at **VHF/UHF** on the U leg (untested; ~15 min with the bench up) and the **pad values as
levels** (stepping only).

## 10 · RF chain configuration for travel — DECIDED, ship as built (2026-10-01)

`docs/design/fob1-rf-chain-configuration.md`. Measured from run7's post-capacitor raw, no bench time: **comb present on BOTH
legs at MF, HF, VHF and UHF** (rival grids 0.4–1.4 dB everywhere, so all eight are real combs) — BBG0/L 42.0 / 16.7 / 10.8 /
5.9 dB and NESDR1/U 37.6 / 25.0 / 26.2 / 15.1 dB on the 32 kHz fold. **Do not touch the pads.** The capacitor fixed the
overload and kept the U leg's MF comb (37.6 dB), and the U − L column rises −4.4 → +15.5 dB from MF to VHF, which is
CONSISTENT with the high-pass but ⚠ not attributable to it (the cap alone predicts a monotonic rise; U − L falls 6.3 dB at
UHF where NESDR1's whip is λ/4, so the antenna is also in it — the cap's effect rests on the clip check instead). ⚠ **BBG0's UHF comb is marginal (5.86 dB, under the 8.0 gate, 22/53 periods)** — acceptable because UHF is
NESDR1's job, but **no FoB1 plan may depend on a BBG0 UHF reference**; the fix is a capacitor in the L leg, not less pad
(7 dB more comb would rail BBG0's MF, which reads ADC peak 1.21 at DC today). ✅ **Capacitor CONFIRMED 15 pF C0G by Bob** (~23:0xZ, Caleb's 3a37025): f_c = 106.1 MHz, design loss −40.5 dB at 1 MHz and
−0.18 dB at 519 MHz, which is the U − L shape we measured. ⚠ BBG0's UHF cell, full night: **3.73 dB median, 0 of 36 above the gate, stable** (a weak comb, not a busy band — its line is
14.4 dB below NESDR1's while its floor is 2.9 dB quieter). Recorded **OUT OF SCOPE, not passing** — and the run6→run7 loss of **7.18 dB is established**
(Survey's located-phase evidence) **and explained**: the L leg's comb pad went **10 → 20 dB** in the rebuild while the PPS
combiner left the comb's path, predicting −6.5 dB against −7.18 measured. So the UHF comb was SPENT on the pad that keeps
BBG0's MF path clean, not lost to a fault — and a capacitor in the L leg would recover it without giving the MF protection back. Either way the travel decision is unchanged. ⚠ BBG0's UHF cell is recorded **OUT OF SCOPE, not passing** — the L
leg never had a UHF requirement — and **`COMB_MIN_DB` stays at 8.0**: the gate flagged a marginal cell, which is it working.
**Nothing further before travel.**

## 11 · WiFi at FoB1 — ⚠ THE PROFILE HAS NEVER CONNECTED (2026-10-01)

NewHat runs NetworkManager (not `dhcpcd`/legacy `wpa_supplicant`) with **two** WPA-PSK profiles, **both `autoconnect=yes`**:
the FoB0 profile at priority **0** and the FoB1 profile at priority **−10**, so FoB0 wins whenever both are in range and the
FoB1 profile is used only where FoB0's is absent — which is the behaviour wanted. ⚠ **SSIDs and PSKs are NOT recorded in this
repo**: one names Bob's family and the other a third party's household, and either locates a residence — the publishing
policy's personal-details and position rows. They are in `NOTES/` and on the host. (Verified 2026-10-01: neither SSID nor
profile name appears anywhere in the tree **or in any commit in history**.)

⚠ **BLOCKING-ISH, and cheap to clear before departure: the FoB1 profile's NetworkManager timestamp is 0 — it has NEVER
SUCCESSFULLY CONNECTED.** The FoB0 profile last connected 2026-09-30T22:51Z, so the radio and the stack are fine; what is
untested is that one profile's SSID spelling, PSK, band and security settings. **A wrong character in a PSK is indistinguishable
from a dead node at a site with no hands**, and it is the single cheapest pre-departure test available: bring the FoB1
network into range (phone hotspot with that exact SSID and PSK, or test on arrival while still holding the host), confirm
`nmcli -f GENERAL.STATE dev show wlan0` reaches 100 and the timestamp becomes non-zero. `tailscaled` is `enabled`, so remote
access follows automatically once WiFi associates — which makes WiFi the single point of failure for the whole deployment.
