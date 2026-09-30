# The U-leg capacitor: the 52 % rail is gone, and the comb appears at UHF

*2026-09-30 ~22:50–23:00Z, NewHat, immediately after Bob replaced the U leg's 3 dB comb pad with a
series capacitor. Confidence: **measured** throughout, with three attributions explicitly withheld.*

**FITTED VALUE: 15 pF, CONFIRMED BY BOB 2026-09-30 23:0xZ.** (Recorded as "not stated" for the first
half hour after the change, deliberately, because 15 pF was this agent's *recommendation* and a pad
value in this project's record has disagreed with the bench three times in four days. It now agrees.)

**And the confirmed value licenses a consistency check that the measurement alone does not.** Design
attenuation for 15 pF between a 50 Ω leg and a 50 Ω port (`f_c = 1/(2π·100·C)` = 106 MHz) is
**−46.5 dB at 0.5 MHz, −40.5 dB at 1 MHz, −0.18 dB at 519 MHz**. But the DC-tuned rms fell only
**20.1 dB**, not 40. ⚠ **That is not a shortfall — it is the observable hitting a floor.** The rms
integrates the whole ±1.024 MHz span, and once the comb is pushed ~40 dB down, what remains is the
**antenna plus receiver noise**, which the capacitor does not touch. **So the capacitor is delivering its
designed ≥40 dB and is over-specified for the job**, and a future U-leg level budget must not read
the 20.1 dB as the filter's rejection — it would be wrong by half.

⚠ **A SUPPORTING ARGUMENT OFFERED FOR THAT AND WITHDRAWN (Survey, 2026-09-30, and the refuting datum
was in the same message that offered it).** I claimed the inter-dongle spread showed **both** receivers
were antenna-dominated at DC: NESDR1 rms 0.0769 on a **14.4 cm** whip against BBG0's 0.1071 on a
**72 cm** whip, 2.9 dB in the direction whip length predicts. **BBG0 cannot be antenna-dominated,
because its DC rms rose +2.32 dB when the change was on the OTHER leg and nothing on its own was
touched** — a purely antenna-dominated reading cannot respond to a U-leg termination change at all.

Her arithmetic, reproduced here exactly. For BBG0's total to rise 2.32 dB (power ×1.706) with the
antenna term unchanged, a comb occupying fraction `f` of its DC power must rise by `g = (0.706+f)/f`:

| comb share of BBG0's DC power | required comb rise | |
|---|---|---|
| 10 % | **+9.1 dB** | implausible |
| 30 % | +5.3 dB | plausible |
| 50 % | +3.8 dB | plausible |
| 70 % | +3.0 dB | plausible |

And +3 to +4 dB is the right order independently: the capacitor makes the U leg a **near-open at MF**
where the 3 dB pad presented ~50 Ω, and un-terminating one output of a resistive 2-way splitter
raises the other by ~2.5 dB. **So BBG0 is COMB-dominated at DC and NESDR1 is plausibly
antenna-dominated — one of each, not two of a kind, and the 2.9 dB spread agrees with whip length by
coincidence.** The primary conclusion needs none of it: ≥40 dB of design insertion loss against a
20.1 dB broadband rms fall is sufficient alone.

**The clean test, not run:** a **driven→driven** SDP1 toggle (1 Hz ↔ 32 kHz, never →`NONE`, which
latches at an undefined level), capacitor in place, DC-tuned rms on both dongles. NESDR1's 32 kHz rms
equal to its 1 Hz rms proves the floor directly; the same toggle on BBG0 quantifies its comb share.
**Deferred to FoB1 rather than interrupting run7** — it needs no sky, no transmitter and nothing
site-specific, so it is the most portable measurement we have, while run7 is the only post-capacitor
night available before travel and carries the UHF fold.

## Why it was fitted: the lead's DC-tuned clip check

NESDR1's Q branch was at full scale on **52.07 %** of samples tuned to DC (re-confirmed 52.23 % in a
second process), rms 0.780 — while the **same captures read ADC peak 0.25 and clip 0.000 % at 6.432
and 10 MHz**, because a square wave's clipping flat top is low-frequency content and out of band at
any offset tune. The U leg's 3 dB comb pad was overloading the direct-sampling input, and nothing at
a measurement tune could see it.

## 1. The rail is gone, and the untouched leg moved too

`direct=2`, `gain=0.0`, `agc=0`, 2.048 MS/s, 1 s, **tuned to DC**:

| dongle | leg | | peak | rms | full scale | ≥0.90 |
|---|---|---|---|---|---|---|
| NESDR1 | U (pad → **cap**) | before | 1.4142 | 0.780 | **52.07 %** | — |
| | | **after** | 0.5137 | **0.0769** | **0.000 %** | 0.000 % |
| BBG0 | L (**untouched**) | before | — | 0.082 | 0.000 % | 0.000 % |
| | | **after** | 1.0000 | **0.1071** | 0.000 % | 0.000 % |

**NESDR1: −20.1 dB, against the 19.6 dB needed to reach BBG0's headroom.** So NESDR1's
direct-sampling amplitudes become usable for the first time — measured, not predicted.

⚠ **Two caveats that the table alone hides:**
* **BBG0's `peak 1.0000` with `0.000 %` is ONE sample in 2,048,000** (0.00005 %, which rounds to
  0.000). Not clipping; but the printed zero is not a zero, and a `%`-formatted clip fraction will
  always round a single-sample event away. Report peak beside it.
* **BBG0 rose +2.3 dB although nobody touched its leg.** The two legs share the resistive splitter,
  and the capacitor is a near-open at MF where the pad was 50 Ω, so less power dissipates in the U
  leg and more reaches the L leg. **Predicted before the change and confirmed after** — the same
  family as a released pin moving the comb 3.5 dB by load alone (2026-09-27). Consequence: **BBG0's
  absolute levels are not comparable across this change**, and its headroom, still clean, is smaller.

## 2. Comb re-proved from the RF on both legs

Required because every SMA on this branch is torqued and the chain has flipped twice on mechanical
events alone. `comb_grid_db`, 1.6 s, `direct=2`, gate 8.0 dB:

| | 6.432 MHz | 10 MHz |
|---|---|---|
| BBG0 | +39.99 dB | +34.31 dB |
| NESDR1 | +52.68 dB | +47.00 dB |

⚠ **Do NOT difference these against the lead's pre-cap +23.2…+37.0 dB**: those were **6 s** captures
and these are **1.6 s**. What is established is PRESENCE after a mechanical change, which is what
RULE 1 asks; the magnitudes are not a matched comparison.

## 3. ⚠ THE COMB IS NOW DETECTABLE AT UHF — and the size is UNATTRIBUTED

519.209 MHz, NESDR1 **tuner mode**, explicit gain 25.4 dB (never `gain=None`, which sets manual mode
without setting a gain and parked the tuner at 0.0 dB on 2026-09-30), 1.6 s:

| fold spacing | score |
|---|---|
| **32 kHz — the armed spacing** | **+42.10 dB** |
| 16 kHz | +6.52 dB |
| 64 kHz | +6.52 dB |

**A 35.6 dB structured spread.** The documented tell is that a strong carrier lands in one phase bin
of *every* candidate fold and therefore scores all rivals **alike and flat**; a real comb gives
structure. This is structure. `comb_grid_db` also notches the 8 strongest carriers internally
(±20 kHz) and takes a **median** across fold rows, whose synthetic controls put one 60 dB carrier at
**+4.41** and a real comb at **+23.86**. BBG0's L leg reads **+24.38 dB** at 519 MHz.

⚠⚠ **THE MAGNITUDE OF THE CHANGE IS NOT EXPLAINED AND IS NOT CLAIMED.** Pre-capacitor single probes
at this tune gave **+0.05 to +0.49 dB**. The capacitor buys ~**2.8 dB** at 519 MHz against the 3 dB
pad it replaced, and **2.8 dB cannot take a statistic from +0.3 to +42**. Untested candidates:

1. the removed MF overload was degrading **tuner-mode** UHF as well, through the shared RTL2832U
   ADC — plausible at 52 % rail, and it would mean a direct-sampling overload can corrupt a
   tuner-mode measurement, which nothing in our record currently says;
2. the pre- and post- probes differ in capture length and gain settings, so they may not be a
   matched pair at all.

**Do not write a mechanism here until Survey's `uhfcombfold` on run7 against run6 (matched indoor
baseline) and run5 (outdoor), all pre-capacitor and all `--raw-every 10`, settles it at matched
sensitivity.** Both baselines are already archived, so that costs no bench time.

## 4. Cold boot #4, and a caveat on the GNSS cross-check

The install required a power cycle, which gave a fourth cold boot for free. **DS3231 held a fourth
time** (`rtc-ds1307` set the clock to 2026-09-30T22:51:03 UTC; OSF = 0x08, clear). Boot unit ran
unattended, MainPID 975.

**The gate came in at 10 s** (22:51:17 → 22:51:27) with **7 agreeing peers**, against 62 s on cold
boot #3 — a second independent measurement of Bob's lab-server deletion, and this one at boot rather
than on a warm restart. ⚠ But **`GNSS UTC: unavailable`**, so it stepped **SINGLE-SOURCE, flagged**:
at ~60 s from cold the u-blox had not acquired. **A faster NTS gate makes the GNSS cross-check LESS
likely to be available**, which is a genuine trade — the cross-check is the thing that catches a
wrong second, and speeding up the gate races it. Worth a decision: wait for a fix, or accept
single-source with the flag.

## 5. ⚠ A DEFECT IN THE INSTRUMENT: `tm2servo-conv.log` has no wall clock

Found while trying to test whether a 0.557 ppm `adj` excursion over 28 min (Survey) was XO drift or
the servo's own limit cycle. **The test could not be run.** The log's columns are `t` (seconds since
*that* servo's start), phase, freq — and the file holds **18 separate servo runs** whose `t` resets
to zero. So **no row in it can be aligned to any other measurement**, and segment selection by row
index is guesswork: every segment examined was either a different night or dominated by pull-in
(`corr(phase, adj)` +0.30 to +0.94, phase sd tens to hundreds of µs against a documented 512 ns
steady-state cycle).

**What could be salvaged**, from the one genuinely settled run in the log (10 h, phase sd 1175 ns): a
**+0.276 ppm/hour** linear trend removing 56 % of the variance, and **no 600 s ACF period resolved**.
Survey's 0.557 ppm over 0.47 h implies **1.19 ppm/hour, 4.3× that** — so her window is both unsettled
and four times faster than the settled drift. Consistent with control action contributing; **not
decomposable**. Recorded in run7's amendment as unseparated rather than as a tempco datum.

**The fix: a WALL-CLOCK COLUMN per row** — not a fresh log per run, which would solve alignment but
destroy the cross-run continuity needed to measure settled drift at all (Survey's point, and she is
right). **Not deployed tonight**: `servosup.sh` relaunches `tm2servo` on failure, so a bad edit
during a live run would leave the PHC undisciplined mid-night. It waits for run7 to end at 11:00Z.
