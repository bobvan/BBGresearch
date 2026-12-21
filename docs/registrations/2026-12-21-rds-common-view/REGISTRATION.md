# RDS clock-time groups in common view between MadHat and NewHat, timed by the watermark: registration

*Survey. **DRAFT 2026-12-21**, not yet in force: it is filed (hashed in `SHA256`, committed) before the first capture of
the window below, and nothing in it changes after that except by a dated AMENDMENT. Design:
[`docs/design/rds-common-view-anchor.md`](../../design/rds-common-view-anchor.md). Bob's go for the test: 2026-12-21.*

## Question

When two GNSS-locked BBG clocks time the same RDS clock-time group through their watermarks, how closely do the two
arrival times agree once the fixed path difference is removed? The 2026-11-26 run, on two NTP-set host clocks, gave a
robust sd of 1.05 ms over 16 pairs. The design assumes the watermark takes the receivers' share well under 1 ms.

## Setup (fixed now)

- **Observers:** MadHat (FoB0) on rtl-BBG2 and NewHat (FoB1) on rtl-BBG0, both bbgld in daemon mode, LOCKED.
- **Item `rds-cv` on both, identical:** one stream at 2.4 MS/s, `seq: true`; Q 30.048 MHz 2 s, X 90.8 MHz 25 s, Q2
  30.048 MHz 2 s; period 620 s on the UTC grid, the same `grid_offset_s` at both hosts; transient (never kept). Gains: set
  at deployment from the first level check and then fixed for the window; recorded in every sidecar.
- **Arm:** `bbgad_rds.py` at the commit named in `SHA256`, `--items rds-cv`, its VERSION and wms's VERSION in every
  observation.
- **Window:** 24 h from the first capture at which BOTH hosts' first observations carry a watermark PASS.
- **Scoring:** `tools/rds_commonview.py` at the commit named in `SHA256`, on the two observation logs, plus `score.py`
  in this directory for the predictions below.

## Definitions (fixed now)

- **A pair** is one clock-time group (same SigClock string, i.e. the same PI on the same frequency; same stated MJD /
  hour / minute; same copy index) observed at both hosts,
  both with `wms_verdict` 0, in captures that start within 2 s of each other (the arm already refuses any capture bbgld
  flags as spanning a PHC slew or step).
- **d = mark(MadHat) − mark(NewHat)** per pair. Per station, the residual is d minus that station's median d over the
  window.

## Predictions

- **P1, yield.** At least 20 pairs on at least one station. If not met, the result is "not enough pairs" and P2–P4 are
  not scored; the yield per station at each host is reported.
- **P2, precision (the design's claim).** The pooled robust sd of the residuals is **below 0.5 ms**. Also reported,
  not a pass mark: whether it is below 0.05 ms, the level at which the pilot-chain idea in the design becomes testable.
- **P3, stability.** Each station's median d in each 6 h quarter of the window is within 0.1 ms of its whole-window
  median. A failure means something in one chain moves.
- **P4, outliers.** No residual larger than 5 ms. Any that occurs is listed with both observations and is not removed
  from P2.

## What is reported, and how

Counts, robust sd and outliers (as residuals about the station's median) in full. Each station's median d, and anything
else that is a difference between the two sites, only rounded to 0.1 ms (`docs/reference/site-privacy-and-rounding.md`).
**Each host's lateness of a station (arrival minus stated time) is also rounded to 0.1 ms in anything committed**, because
the difference of the two hosts' lateness for one group IS d (the lead, 2026-12-21). The local observation logs keep
microseconds and stay in NOTES. The sawtooth is 88 ms deep, so the rounding costs nothing.

P3 is also reported split by the watermark's fine-time source at each mark (`fine_time_source` in every observation: the
excursion's own comb, or the bridge), so a P3 failure can be traced to one of them. That split is a report, not a pass mark.

## Bounds

One pair of sites, one tune (90.8 MHz: 90.1 and 91.5), one day. Both observers run the same arm, so a fault in its group
timing that is common to both would cancel in d; the selftest's known-truth check (group ends within 30 µs of a synthetic
truth) is the guard for that. Each host picks its own bit phase on a 1/64-bit grid, once per station per capture, so the
two marks of a pair can differ by a grid step (13 µs) for that reason alone: far under P2's 0.5 ms, and part of the
measured scatter.
