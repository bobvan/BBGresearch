# The GNSS timing receiver as the UTC anchor: about 2 ns per sample, 13–30 ns by its own estimate, and a per-start bias of tens of ns

**DERIVED** 2026-11-13 by Survey, from measurements already in the record. No new data was taken. This is the owner page
for the "GNSS receiver, 1–25 ns" anchor in the survey paper's chain figure (Figure 6.1) and for the "near 25 ns" in §5.12.
Each number below names the page that measured it and its conditions.

## Why

The chain figure draws GNSS as the fine external anchor, with a bar from 1 ns to 25 ns. Until now that bar rested on one
row of the paper notes ("25 ns, tAcc, F9T outdoors"). The record holds three different kinds of figure for a GNSS timing
receiver, and they should not be mixed.

## The three figures

| quantity | value | conditions | source page |
|---|---|---|---|
| **per-sample noise** of the receiver's timestamp of our edge (TIM-TM2) | **2.19 ns** rms | ZED-X20P at FoB0, i210 PHC edge, from second differences / √6, 2026-09-19 | `2026-09-19-phc-steered-from-tm2.md` |
| the PHC's own tick quantisation in that sample | 2.31 ns rms (8 ns / √12) | same | same |
| **stability between two receivers** at one site | TDEV 0.31 ns at 256 s; sd 4.5 ns | GNSSDO+ minus ZED-X20P, FoB0, n 2,596, 2026-10-11 | `2026-10-11-madhat-x20p-tacc-1us-free-run.md` |
| **the receiver's own accuracy estimate** (`tAcc` / `accEst`) | 13–14 ns (median accEst, F9T, 10-08); 22 ns (X20P, fixed mode, 10-11); 28 ns (F9T, 18 satellites, 09-26); 30 ns (X20P, 09-19) | sky-view antennas, healthy fix | `2026-10-08-f9t-tm2-tow-short-900ms.md`, `2026-10-11-madhat-x20p-tacc-1us-free-run.md`, `2026-09-26-newhat-sdp-header-reads-zero-in-both-directions.md`, `2026-09-19-phc-steered-from-tm2.md` |
| **per-start bias between two receivers** | five starts of the X20P against the GNSSDO+: +56.7, +35.8, +107.4, +76.6, +150.7 ns. **Range 115 ns, sd ≈ 45 ns.** Constant within a start (flat to ~1 ns over 5-min blocks) | FoB0, 2026-10-11; fixed-position mode did not remove it | `2026-10-11-madhat-x20p-tacc-1us-free-run.md` |

## Reading

- **Resolution (the fine end of the bar): about 2 ns per one-second sample.** It averages down: two receivers at one site
  track each other to 0.31 ns TDEV at 256 s. The figure's "1 ns" fine end is this, rounded, and is supported.
- **The receiver's own estimate (the coarse end of the bar): 13–30 ns.** "Near 25 ns" in §5.12 is a fair summary of the
  four readings. It is the receiver's claim, not a measurement against an independent standard. The 09-19 page judged it
  conservative by about 10× as a statement of *noise*.
- **Accuracy between receivers is worse than either figure, and the bar does not show it.** Two receivers at FoB0 differ by
  a constant that changes each time one of them restarts, by tens of nanoseconds, over a 115 ns range in five starts. That
  is larger than the 25 ns coarse end. The mean GNSSDO+ − X20P offset itself (36–151 ns) includes cable and receiver delays
  that were not calibrated, so only its *change* between starts is a finding here.
- **Truth is not available.** Without calibration against a national laboratory, GNSS is our only transfer standard
  (charter v1.0), so none of these is an accuracy against UTC.

## What it means for the paper

- **The chain conclusion does not change.** The chain argument uses GNSS only as an anchor far finer than any broadcast
  link's half-cell above the television pilots. A bias of even 150 ns resolves the AM carrier's 694 ns half-cell and
  everything coarser.
- **It does bear on the finest links.** A 36–151 ns disagreement between receivers exceeds the VHF pilot's 2.6 ns half-cell
  and NOAA's 3.1 ns. So GNSS at this accuracy does not by itself select the integer for those links between two sites.
  §6 already says the chain breaks before the television pilots; this is a second, independent reason.
- **Wording applied 2026-11-13 (Bob's OK):** the bar is drawn 2–30 ns (was 1–25 ns) and labelled "GNSS receiver: 2 ns resolution, 13–30 ns self-estimate";
  §5.12 now says two receivers disagreed by a per-start constant with a 115 ns range.

## Bounds

- **Receivers:** two models (ZED-F9T at FoB1, ZED-X20P at FoB0) plus the GNSSDO+ as the comparison. One site for the
  per-start series, with five starts in one day.
- **Mixed variables:** the `tAcc`/`accEst` readings are single readings or medians on different days, not a distribution.
  `accEst` (TIM-TM2) and `tAcc` (the navigation solution) are different outputs of the receiver and are listed together
  only because they agree in size.
- **Known failure:** on 2026-10-10 the X20P's accEst jumped to about 1 µs for 11 hours while its time stayed right
  (bookkeeping, checked edge by edge against the GNSSDO+). The self-estimate can be wrong in the pessimistic direction.
- **Not measured:** the F9T's per-start bias.
