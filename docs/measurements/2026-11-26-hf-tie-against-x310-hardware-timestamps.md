# The HF-retune tie against the X310's hardware timestamps: no whole-cell slip in 1,043 and 818 ties over 110 hours (2026-11-25 to 11-30)

**Caleb, 2026-11-26; extended 2026-11-27.** Registered before any capture; scored as registered. Status: **[M] measured,
one station; a pass with stated limits. FINAL: no slip in 1,043 and 818 ties (FoB0, FoB1) over 110 hours.**

## The question

A receiver without timestamps (an RTL-SDR under `contobs`) takes coarse time at HF epochs, at 30.048 MHz where the PPS
edge is resolvable, and carries the comb cell (15.625 µs) to its UHF stream by counting samples: the *tie*. Nothing the
receiver can check itself detects the loss or gain of a whole cell, and until this night the tie had never been compared
with hardware timestamps (`2026-11-22-watermark-against-x310-hardware-timestamps-direct-feed.md`, *What was not tested*).
**Does the carried count ever slip by a whole cell?**

## What was done

- **Truth (A).** Survey's X310 field-sync run (her registration, `NOTES/fieldsync-x310-20261125/`): X310, WBX RX2 on the
  UHF antenna (DB8e, both halves combined), SXT-D 10 MHz and PPS, time set **once** at 15:57:50Z 11-25; RF 33's ATSC 1.0
  field sync (PN511) in 0.5 s captures at 6.25 MS/s every 30 s, hardware-timestamped; 15:58:10Z 11-25 to 11:58:10Z 11-26.
  2,400 captures of RF 33, 2,361 clean; PPS latch fraction 0.0 and first-sample fraction 0.0 in every capture (the lead).
- **Under test (B, C).** The standing `contobs` and `pn511c` rows for RF 33, untouched: `rtl-BBG2` on MadHat at FoB0 (B) and
  `rtl-BBG0` on NewHat at FoB1 (C). The antennas are not the X310's: BBG2 is on MadHat's own antenna feed and the X310 on the
  DB8e, a constant difference far below a cell; FoB1's is a different site and path. `pn511c` (deployed copy `code-712d5e5`) writes one row per 30 s: `z_ns`, the field
  sync's time in PHC time, folded on the field period and unwrapped within a *chain block* (a run of ties chained by
  sample counting). It is **not** folded on the comb cell, so a slipped cell is visible.
- **Two scorings.** GATED: the standing rows, in which a tie failing the tie-quality gate is dropped and ends its block.
  UNGATED: the lead's offline replay of the archived segments with only that gate disabled (`ttcore.NOGATE`), a failed
  tie kept and its block continued. With the gate on, the replay reproduced a standing segment's 2,638 rows exactly
  (largest difference in z 0.003 ns).
- **Statistic.** D = z − A, with A formed from each capture's first-sample time and per-field arrivals, unwrapped on the
  field period and interpolated to the row's time (never across a hole of more than 90 s). One straight line is removed
  from D (the two reductions fold on field periods differing by 75 ppb: +75.19 ns/s on every scoring). A *tie pair* is
  the rows between two consecutive ties. Within each chain block, each later tie pair is compared with the block's
  first: m = median(D) − Dref; **n = round(m / 15.625 µs)**, r = m − n·cell. A slip event is a change of n between
  consecutive tie pairs.
- **Registered predictions.** T1: n = 0 for every tie pair. T2: every |r| ≤ 1.0 µs, else "unexplained step", not a
  slip. T3: the scorer must find two cells injected into the run's own rows before it scores them. Sufficiency: N ≥ 30
  later tie pairs and 3 h, else inconclusive.

## Result

T3 first: two cells added to one tie of the night's own MadHat rows were found as **one event of +2 cells** (remainder
+11 ns), and nothing else.

| scoring | site, receiver | rows used | chain blocks | later tie pairs N | hours | T1 | T2 |
|---|---|---|---|---|---|---|---|
| gated | FoB0, MadHat `rtl-BBG2` | 1,945 | 16 | **165** | 18.4 | no whole-cell slip | all within 1 µs |
| gated | FoB1, NewHat `rtl-BBG0` | 1,526 | 33 | **108** | 18.3 | no whole-cell slip | all within 1 µs |
| ungated | FoB0, MadHat `rtl-BBG2` | 2,008 | 15 | **172** | 18.7 | no whole-cell slip | all within 1 µs |
| ungated | FoB1, NewHat `rtl-BBG0` | 1,757 | 27 | **136** | 18.3 | no whole-cell slip | all within 1 µs |

With none slipped in N, the slip rate is under about 3/N per tie at 95 %: **1.7 % (FoB0) and 2.2 % (FoB1)** in the
ungated scoring. The ties the gate would have dropped (16 of 279 and 9 of 113 in MadHat's two segments, 12 of 156 and
10 of 71 in NewHat's, whole segments) did not slip either on this night.

## What it covers, and what it does not

- **Covers:** the count carried from one tie to the next *within an unbroken chain*, on RF 33, at two sites, on one night.
- **Does not cover a chain's absolute cell.** Every chain is anchored by host time (`anchor_src` "none", `cell_claim` 0 in
  every row); the deployed reduction has no validated PPS anchor (the lead, read from `code-712d5e5`). So "no cell lost"
  is measured and "the right cell" is not. The X310 at FoB0 could validate an anchor directly, since the two antennas
  there differ by far less than a cell: future work, needing its own registration.
- **Does not cover a break in the chain.** Other chain-breakers stayed on in both scorings: "end priors differ, pair not
  reported" 43 times on MadHat and 56 on NewHat over the whole segments, a segment roll each day, and one tie worker
  that died at the end of NewHat's first segment. Sample drops reported between ties: 0 and 0.
- **One station, one night,** one receiver model, one tie interval (300 s).
- A and z are on two GNSS receivers (SXT-D and the PHC's X20P); their offset, tens of nanoseconds, is not applied and
  does not matter at the scale of a cell.

## WITHDRAWN the same day: an "unexplained offset" between FoB1's chain blocks

The scorer also printed each block's reference "modulo the cell", and FoB1's blocks fell into two groups several
microseconds apart, which I reported to the lead and to Bob as unexplained and guessed to be a path effect. **It is an
artifact of that printed reduction, not of the path or the receiver.** A block's anchor is arbitrary by whole cells
*and* by whole field periods; I reduced modulo the field period and then modulo the cell, and the two are
incommensurate (24,197,200 ns = 1,548 cells + 9,700 ns; their greatest common divisor is 25 ns). A block whose
arbitrary cell count puts it across a field-period boundary comes out shifted by the field period modulo the cell, and
the two groups differ by that amount to within about 70 ns in both scorings. **Across chain blocks nothing can be read
modulo the cell, in either direction**: FoB0's blocks agreeing to ±160 ns means only that its anchors happened not to
cross. The registered verdicts use within-block quantities only and are unaffected. Lesson: *a quantity defined modulo
two incommensurate periods is not defined; check the lattice before printing a remainder.*

## Deviations and faults, all recorded before the affected difference was formed

- **DEVIATION 1 (loader only).** The delivered X310 rows' `v_s` omits the integer second (Survey's bug, her AMENDMENT-3)
  and the rows carry no time base; the loader was changed twice (`score_tie_v2`, then `v3`) to form the phase from the
  first-sample time and per-field arrivals and to use the run's `utc_base`. The scoring code is byte-identical to the
  registered scorer. The first attempt matched no rows and printed nothing.
- **FoB1's `contobs` was stopped** from 12:57:42Z 11-24 to 16:56:48Z 11-25 (the lead's correction), so arm C starts an
  hour into the run. **MadHat's `contobs` stopped itself** at 10:44:09Z 11-26 (its disk guard), 74 minutes before the
  run's end. Both arms are scored on the rows they have.
- Survey's own outlier rule dropped 10 % of RF 33's X310 captures; my registered rule drops none, and the medians per
  tie pair held.

## Extension: more days (the same rule and scorer; each day by itself, and pooled)

Bob, 11-26: more nights. `EXTENSION_1` and its addendum were filed before any further capture. The X310 captures RF 33
in hourly blocks (53 minutes of each hour) from 14:34Z 11-26 to 11-30, **its time set afresh in each block**; days run
12:00Z to 12:00Z; none is left out for its result; a second-station night (RF 19) is reported separately if arranged.
The X310 series is reduced by Survey's `fs_reduce.py` unchanged (1185c3b0ab44ec11), run by me.

### Day 1 (14:34Z 11-26 to 12:27Z 11-27): reported both ways

22 blocks, 2,332 captures of RF 33, 2,302 clean, every first sample on its commanded second. From 22:47:42Z to
03:00:07Z another dongle on each host ran at a 30 s cadence for Survey (the lead's notices); the tie test's dongles ran
through it.

**As registered (`score_tie_v3.py`):** every scoring, on both hosts, reports one event of "+106 cells" with a remainder of
about −5.4 µs, and 11 to 16 tie pairs over T2's 1 µs. By T2 that is not a cell slip but an **unexplained step of about
1,650.9 µs**. This output is kept (`day1/SCORE_*.txt`).

**The cause, found post hoc: a fault in my loader.** The step is in the X310 series alone, between its captures of
00:27:00Z and 00:34:30Z 11-27, identical on both hosts; z has no step there. Each block sets the device's time as seconds
since that block's UTC midnight, so the blocks after midnight carry a base 86,400 s later, and my loader folded the
device second on the field period without the base. 86,400 s modulo 24,197,200 ns is **1,650,800 ns**; the observed
step is **1,650,880 ns**: agreement to 0.08 µs (the lead checked the arithmetic with a tool). The first night could not
show this: it set one base for 20 hours, and re-scored with the fix its verdicts are identical.

**Corrected (`score_tie_v4.py`, one line: fold the absolute second; `load_b` and `score()` unchanged; a change made after
seeing the data, `DEVIATION_2`):**

| scoring | site, receiver | rows used | chain blocks | later tie pairs N | hours | T1 | T2 |
|---|---|---|---|---|---|---|---|
| gated | FoB0, MadHat `rtl-BBG2` | 2,085 | 16 | **196** | 21.9 | no whole-cell slip | all within 1 µs |
| gated | FoB1, NewHat `rtl-BBG0` | 1,877 | 29 | **160** | 21.9 | no whole-cell slip | all within 1 µs |
| ungated | FoB0, MadHat `rtl-BBG2` | 2,157 | 15 | **205** | 21.9 | no whole-cell slip | all within 1 µs |
| ungated | FoB1, NewHat `rtl-BBG0` | 1,956 | 25 | **172** | 21.9 | no whole-cell slip | all within 1 µs |

Chain-breakers (the lead, whole segments): gate-failed ties kept in the ungated replay 15 of 279 and 0 of 19 (MadHat),
11 of 111 and 16 of 251 (NewHat); "end priors differ" 28 and 73; **two reported USB sample drops on NewHat** (about 2.2 s
at 17:05:36Z 11-26 and 3.1 s at 11:00:33Z 11-27), each detected by `contobs` and each breaking the chain as designed, the
first reported drops in this test. Decided and filed before scoring (`day1/NOTE_before_scoring_day1.md`): nothing is
compared across them, because a block's anchor is arbitrary by cells and by field periods.

### Days 2 to 4: scored as registered (`score_tie_v4.py`, fixed before their data were read)

Each day: T3 first (two cells injected into one tie of that day's MadHat rows, found as one event of +2), then the four
scorings. T2: all remainders within 1 µs in every one.

| day (12:00Z to 12:00Z) | X310 blocks, captures (clean) | FoB0 gated / ungated N | FoB1 gated / ungated N | T1 |
|---|---|---|---|---|
| 2: 11-27 to 11-28 | 23; 2,438 (2,360) | 203 / **214** | 147 / **165** | no whole-cell slip |
| 3: 11-28 to 11-29 | 24; 2,544 (2,492) | 219 / **231** | 172 / **191** | no whole-cell slip |
| 4: 11-29 to 11:27Z 11-30 | 23; 2,438 (2,423) | 218 / **221** | 146 / **154** | no whole-cell slip |

Conditions during the extension, each recorded in `NOTE_extension_conditions.md` before the affected data were read, and
none used to leave an hour out: Survey's and Hardy's RSPduo captures on the Hi-Z port (the RSPduo shares MadHat's
resistive network) on three nights; a ferrite rod and a radiating PPS wire at the bench; TimeHat's forgotten SDP0 switched
off; antenna moves at TimeHat and on the X310's BasicRX; and **the X310's own time stepping by whole reference cycles**
(+300 ns from 00:53Z 11-28 and −900 ns from 17:10:30Z 11-28, the second as Bob tightened a loose reference connector at
the X310). The captures flagged by the capture script's PPS-latch rule after each step (67 and 35) were left out, as
decided before reading; the 16:34Z block's later captures show nothing over T2's limit. **A third reported USB sample
drop on NewHat** early on 11-30 (the lead, from the replay log), detected by `contobs` and breaking the chain as designed.
The runner was stopped after the block starting 10:34Z 11-30 (announced the day before).

### Final, pooled (a night and four days, 15:58Z 11-25 to 11:27Z 11-30)

| site | night 1 | day 1 | day 2 | day 3 | day 4 | pooled N | hours | slipped | bound, about 3/N |
|---|---|---|---|---|---|---|---|---|---|
| FoB0, MadHat `rtl-BBG2`, ungated | 172 | 205 | 214 | 231 | 221 | **1,043** | 110 | 0 | 0.29 % per tie |
| FoB1, NewHat `rtl-BBG0`, ungated | 136 | 172 | 165 | 191 | 154 | **818** | 110 | 0 | 0.37 % per tie |
| FoB0, gated | 165 | 196 | 203 | 219 | 218 | 1,001 | | 0 | |
| FoB1, gated | 108 | 160 | 147 | 172 | 146 | 733 | | 0 | |

The ties were not that many in a row: chains broke dozens of times each day ("end priors differ", segment rolls, three
sample drops on NewHat), and nothing is scored across a break. Counting check at a day boundary: days 1 and 2 scored as
one run give 420 for FoB0 against 205 + 214 = 419, so no tie is counted twice. T3's injection was made in MadHat's rows
only, on night 1 and on each day.

Lesson, the second of its kind on this page: *fold absolute time, never a counter whose origin can move*; and a scorer's
selftest that never crosses the boundary cannot find it.

## Files

gt `~/bbg-archive/calibration-paper-sources/tie-test-20261125/` (sha256, first 16 hex):
`PREREGISTERED_tie_test_20261125.md` d6134ea2cab4144e · `AMENDMENT_1` 847fa15afd3ff469 · `AMENDMENT_2` 73bcbb490a4b5789 ·
`AMENDMENT_3` 608599da26d679c2 · `DEVIATION_1` 658e64a8ee941d9b · `score_tie.py` (registered) 2b628bafe2792f29 ·
`score_tie_v3.py` (used) ac1230d4eef4f68b · `T3_madhat_injected.txt` 15d0712699d36538 · `SCORE_gated_MadHat.txt`
edd4c98b9d3f60b5 · `SCORE_gated_NewHat.txt` 1fec30e32b18404d · `SCORE_ungated_MadHat.txt` 0fec0c07e9bab52b ·
`SCORE_ungated_NewHat.txt` f75eb61bbdd7dc77 · `EXTENSION_1` 0f0e2add0c2a8674 and its addendum 3ebf9a7a413e4e25.
Inputs: X310 rows `/exp/survey/fieldsync_x310_rows_rf33.jsonl` ea2740e6b2a8295a; `gated/MadHat-pn511c-obs-v2.csv`
36856dbdf76df70b; `gated/NewHat-pn511c-obs-v2.csv` cdd698bbf712368d; `ungated/ungated-MadHat.csv` faaca8b36022776e;
`ungated/ungated-NewHat.csv` 649bf9f683d57c64 (the lead's `run_replay.py` 2bf32f4fb4833767). Days 2 to 4 (`day2/` to `day4/`): X310 rows d31c7f99c497f133, eb8628e57a5893d4, 3cbbffe388cb5d10; gated and ungated inputs and the SCORE files' hashes are in the lead's delivery messages and `SHA256` listings beside the files. Day 1 (`day1/`): `DEVIATION_2` 7f921b96a71c07a6 · `score_tie_v4.py` d3a4f132174f4c4c · X310 rows `x310_rows_day1.jsonl` 4a2a9d095203030e · gated 0418d697496db548, 4e897f7f9d22406a · ungated 6dd52aacf98e260a, 5a44b090930aff96 · v3 outputs in `SHA256SUMS_v3_outputs.txt` · v4 outputs a38958281235167f, 90a912a952399c13, a5f681dda717a662, 3cea54cda063fcaa. Raw X310 captures:
`/exp/survey/fieldsync_x310/`. The score files hold FoB1 block references; no path value is quoted on this page.
