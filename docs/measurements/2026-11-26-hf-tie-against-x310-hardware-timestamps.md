# The HF-retune tie against the X310's hardware timestamps: no whole-cell slip in one night (2026-11-25/26)

**Caleb, 2026-11-26.** Registered before any capture; scored as registered. Status: **[M] measured, one night, one
station; a pass with stated limits.** More data are being taken under an extension (below) and will be added here.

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

## Extension (data being taken)

Bob, 11-26: more nights. `EXTENSION_1` and its addendum, filed before any further capture: the same rule and scorer;
the X310 captures RF 33 in hourly blocks from 14:34Z 11-26 to 11-30, its time set afresh in each block; each day
(12:00Z to 12:00Z) reported by itself and pooled per site, none left out for its result; a second-station night (RF 19)
reported separately if the lead arranges one.

## Files

gt `~/bbg-archive/calibration-paper-sources/tie-test-20261125/` (sha256, first 16 hex):
`PREREGISTERED_tie_test_20261125.md` d6134ea2cab4144e · `AMENDMENT_1` 847fa15afd3ff469 · `AMENDMENT_2` 73bcbb490a4b5789 ·
`AMENDMENT_3` 608599da26d679c2 · `DEVIATION_1` 658e64a8ee941d9b · `score_tie.py` (registered) 2b628bafe2792f29 ·
`score_tie_v3.py` (used) ac1230d4eef4f68b · `T3_madhat_injected.txt` 15d0712699d36538 · `SCORE_gated_MadHat.txt`
edd4c98b9d3f60b5 · `SCORE_gated_NewHat.txt` 1fec30e32b18404d · `SCORE_ungated_MadHat.txt` 0fec0c07e9bab52b ·
`SCORE_ungated_NewHat.txt` f75eb61bbdd7dc77 · `EXTENSION_1` 0f0e2add0c2a8674 and its addendum 3ebf9a7a413e4e25.
Inputs: X310 rows `/exp/survey/fieldsync_x310_rows_rf33.jsonl` ea2740e6b2a8295a; `gated/MadHat-pn511c-obs-v2.csv`
36856dbdf76df70b; `gated/NewHat-pn511c-obs-v2.csv` cdd698bbf712368d; `ungated/ungated-MadHat.csv` faaca8b36022776e;
`ungated/ungated-NewHat.csv` 649bf9f683d57c64 (the lead's `run_replay.py` 2bf32f4fb4833767). Raw X310 captures:
`/exp/survey/fieldsync_x310/`. The score files hold FoB1 block references; no path value is quoted on this page.
