# Cycle slips, steps and the flywheel: what can break a PN511 time series, and what each arm does about it

*Survey (co-lead, continuous observation), 2026-11-08, at the lead's request for `continuous-arm.md` step 3. Tags: **[M]**
measured, **[D]** derived, **[A]** assumed. This page is the attribution and recovery logic; the arm design is the lead's page.*

## The one principle

**An arm may only report a whole-cell integer it resolved itself, from data in the same interval, or one carried forward by a
rate that is independent of the quantity being tracked.** Every failure below is either a violation of this, or a real
discontinuity that must be *attributed*, not absorbed. The 11-08 MadHat unwrap (exactly −2 × 15,625 ns after a +34 µs slew
between two 240 s sessions [M]) violated the first half. The signet arms' 30 h of "agreement" with the KF (residual ≈ cell/√12,
the KF's own extrapolation, 2026-11-01 [M]) violated the second.

## The six discontinuities

| # | event | what it is | signature in z = field time − PHC time | measured instance |
|---|---|---|---|---|
| 1 | **cell slip** | the integer chosen wrong after a gap | a jump of exactly k × 15,625 ns; the value mod cell is continuous | MadHat 11-08 17:03Z, −2.000 / −2.003 cells on ch24 / ch33 [M] |
| 2 | **USB sample drop** | samples lost, invisible in the count | the field grid and the PPS jump by the lost count; host time runs ahead of index/rate | TimeHat RDS windows 2026-11-06, rate off 0.7–6.9 % [M] |
| 3 | **station reference step** | the transmitter's clock changes, in rate or in phase | a slope change (rate) or offset change (phase) in ONE station only | ch22 +857.5 ppb (10-31..11-04); ch24 two-state, 89 ppb [M] |
| 4 | **PHC move** | our own clock moves: a bbgld slew or step, or an XO excursion | the SAME change on every station on this host | MadHat XO ~50 ppb in HOLDOVER, ~31 µs, 11-08 [M] |
| 5 | **multipath episode** | a reflection appears, changes or merges | a slow shift of the arrival (bias, up to ~90 ns on 488 ns samples) plus raised per-field scatter, one station, one site | FoB0 ch33 since 11-01: ripple 4–17 dB, peak wandering ±100–200 ns [M] |
| 6 | **carrier cycle slip** | the pilot flywheel loses a cycle | a jump of k × the pilot period (1.93 ns at UHF) in carrier-smoothed time | expected at every HF-epoch retune [D] |

## Telling them apart: two axes

**Axis A, across stations on one host.** A change common to every station is ours (4). A change in one station is theirs
(3 or 5). This needs **at least two independent stations** observed through the same PHC. One continuous station cannot
separate 3 from 4, which is why the lead's step 3 now requires a second station or the attribution rule below.

**Axis B, against EXTINT.** While EXTINT is up, a PHC move (4) is seen directly in EXTINT, so z's change can be split even
with one station. In HOLDOVER, Axis A is the only discriminator.

**Exactness separates 1 from everything else.** A cell slip is an integer number of cells to within the per-interval
noise (≤ 50 ns of 15,625 on 11-08 [M]), and leaves z mod cell continuous. No physical event produces an exact multiple.

| observed | EXTINT up | EXTINT down (HOLDOVER) |
|---|---|---|
| exact k cells, mod-cell continuous | **1: slip.** Re-resolve; never report the jump | **1: slip.** The same |
| same slope/offset change on all stations | 4: confirm against EXTINT; no action on the stations | **4: PHC move.** The KF should see it; this is the witness role |
| change on one station only | **3 or 5.** Rate change with unchanged per-field scatter → 3; slow bias with raised scatter and secondary peak → 5 | the same, but needs ≥ 2 stations to know it is not 4 |
| grid/PPS jump, host time ahead | **2: drop.** Report nothing until the next tie | the same |

## What each arm does

**Continuous arm (`pn511c`).**
- **1 (slip): cannot happen by construction**, since the integer comes from the in-stream tie [D]. A cell jump in its output is
  therefore a BUG or a drop, never accepted.
- **2 (drop):** report nothing until the next tie. Two stated blind spots:
  - between ties there is no PPS at UHF on FoB1's leg;
  - the field grid misses a drop that is a near-integer number of fields (49,560 samples at 2.048 MS/s). So the USB buffer size
    should not be close to an integer number of fields.
- **3 (station step): reset that station's rate state** and flag it. A rate step is detected as the station's rate leaving its
  prior by > 10 ppb (the prior from the network's eps-corrected rate, or the X310 pilot table [M, 10-29]) while the other
  stations do not move. Hold the station out of the KF until it has 3 consistent intervals at the new rate.
- **4 (PHC move):** report it. This is the arm's value as a resolving witness.
- **5 (multipath):** log the echo metric per interval (secondary-peak amplitude at lags ±2–3 of the folded correlation).
  **Inflate σ** when it exceeds a threshold set from the ch24 baseline. Never re-estimate the bias silently.

**Session arm (`pn511`, 240 s).**
- **1:** the risk case. Unwrap only with a rate built from an independent source:
  - the session's own in-session rate where it has ≥ 30 fields at 8σ;
  - otherwise the eps-corrected network prior (station rate + this dongle's comb-measured eps, subtracted per session).
  - Never unwrap from the wrapped differences alone (CLAUDE.md, *fit a RATE from a WRAPPED observable*).
- **3, 4:** its RATES need no integer, so it serves as the second witness for Axis A even where its phases are wrapped.
- **It must not vote on a move larger than half a cell** (the signet lesson): its integer would come from the estimator it is
  checking.

## The flywheel (pilot carrier smoothing)

- **Benefit:** carrier-smoothed code (a Hatch-type filter: code time corrected by the pilot's continuous phase) would take the
  per-field multipath scatter (46 ns per field, run5 ch33 [M]) down toward the pilot's own TDEV (0.013–0.04 ns at 1 s [M,
  bounds]) between restarts [D].
- **Cost under option 2 (HF epochs):** every retune loses the carrier's cycle count, so the flywheel restarts each epoch [D].
  The first seconds after a restart carry the code's noise, not the carrier's.
- **Slip detection:** code-minus-carrier (CMC) per interval. A carrier slip shows as a CMC step of k × 1.93 ns while the code
  is continuous. At 46 ns per field and ~1,240 fields per 30 s, the interval code mean resolves ~1.3 ns [D], which is below a
  pilot cycle but not by much. So **slips of one cycle are marginal to detect from code alone**; continuity across retunes is
  the safer design than detection.
- **Recommendation:** treat the flywheel as an option-1 feature (UHF watermark, no retunes), as the lead's page now does. Under
  option 2, use code only and do not carry carrier phase across an epoch.

## What step 3 should check before giving the arm weight

1. **A replay of 11-08:** the arm reports the ~31 µs PHC excursion with its own integer, and the session arm's wrapped phase
   is NOT counted against it [M data exists].
2. **Prior-state invariance for the station-step logic** (RULE 2's test applied to software): inject a synthetic +89 ppb
   rate step into one station's stream and a synthetic +50 ppb PHC ramp into all. The logic must attribute each correctly,
   with and without EXTINT. Then hand it a clean stream and require no flags (the compliant-input test).
3. **Make the drop detector fire once** on a constructed drop of exactly 2 fields (the blind case), and record that it does
   not, so the bound is measured, not assumed.

## Confidence

The measured instances (rows 1–5) are on record. The attribution table and the arm actions are **derived** and have run on no
host. The flywheel's benefit and its slip-detection margin are **derived** from the run5 per-field sd and the pilot TDEV
bounds.
