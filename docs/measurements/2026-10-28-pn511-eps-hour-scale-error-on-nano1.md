# On NANO1, the comb-epoch sample-rate estimate (eps) has a ~14 ppb hour-scale error, moving with adj; on NESDR1 it does not

**Date:** 2026-10-28 · **Measured by:** the lead (from logged data; offline, no bench time) · **Confidence:** measured
(the correlations); derived (the placement cost); assumed (any mechanism)

> ⚠⚠ **SECOND AMENDMENT 2026-10-28 (evening, the lead, from Caleb's ±40 Hz test): the FIRST amendment below is
> WITHDRAWN. The original reading stands: the error is NANO1-specific, and bbgad's `comb_epoch` is exonerated.** BBG2's
> "20.0 ppb, −0.122·adj, r −0.64" came from **ONE epoch**: the segment's first, 10-23 15:05Z, a warm-up point with eps
> 3271.5 against a median of 3182.8 ppb for the rest. **Both estimators see that point.** Reproduced by the lead from
> the same outputs, dropping only that epoch (19 epochs):
>
> | | hourly sd | vs adj | r |
> |---|---|---|---|
> | bbgad `comb_epoch` | 4.6 ppb | +0.023 | +0.37 |
> | contobs live tie | 3.4 ppb | +0.021 | +0.46 |
> | comb_epoch − tie | **2.3 ppb** | +0.002 | +0.06 |
> | NANO1, same hours | 6.7 ppb | **+0.084** | **+0.94** |
>
> So, on identical captures, the frequency fit and the phase tie AGREE. BBG2 shows no significant adj coupling, and
> NANO1's coupling is STRONGER without the outlier hour. Caleb's ±40 Hz search and SNR-weighted slope changed nothing on
> either receiver, which also clears "a feature entering the ±400 Hz window". The title stands; the "Not obviously the
> i210" and "NANO1 board" lines below are again the working reading, with the mechanism still [A].
> **Method lesson:** one start-of-segment epoch drove r −0.64 out of 20 points, and I published a reversal on it within
> the hour. Drop a segment's first epoch from any eps series, and print the per-point series before believing a
> correlation over ~20 points (same family as `selecting-on-a-two-cause-statistic`). Caleb's own first rerun showed the
> same coupling only because it passed the freq-fit eps as the tie's prior; he caught it, and it's a control that
> controls nothing.
> **Open, not attributed:** NANO1's kept ep0s around 20:55–21:04Z 10-28 sit ~35 ppb low (530–558 against ~575),
> bracketing the MadHat contobs restart on BBG2 at 21:00:56Z. BBG2 and NANO1 share the MadHat combiner, and opening a
> dongle on a shared resistive split has moved its neighbour before (`2026-10-22-nesdr2-vs-bbg1-on-one-resistive-split.md`:
> opening NESDR2 dropped BBG1 2.0 dB). ⚠ That precedent is a RESISTIVE split moving a neighbour's LEVEL. NANO1 and BBG2 share a Wilkinson, whose isolation is poor at low frequency (5.7 dB at 100 MHz, worse at 30 MHz), so it suggests a coupling PATH, not a mechanism: eps is a SLOPE across lines, which a level change should not move. A slope effect would need more. Not checked against NANO1's pilot; recorded as open, not chased (it changes no claim).
>
> ~~⚠ **AMENDED 2026-10-28 (same day, the lead, from Caleb's suggested BBG2 control): the error is the ESTIMATOR, not~~ (withdrawn; kept as the record)
> NANO1's board.** The title's "on NESDR1 it does not" and the "NANO1-specific" reading below are WITHDRAWN as
> conclusions; their numbers stand. bbgad's `comb_epoch` was run, unchanged, on BBG2's kept contobs HF epochs: same
> MadHat comb, same host, a different dongle, 10-23 15Z to 10-24 10Z, 20 hours with one epoch of 7–22 s each. Hourly
> sd **20.0 ppb**, against adj **−0.122 ppb/ppb, r −0.64** (bbgad's sign). contobs's phase-slope tie estimator, on the
> SAME captures in the same hours, gives 3.3 ppb and +0.010 (r +0.31). NANO1 in those hours: 6.6 ppb, +0.049 (r +0.76).
> ⚠ Sign conventions differ: contobs `eps_tie_ppm` = −(bbgad eps); the two read −3.18 and +3.18 ppm on BBG2.
> So bbgad's `comb_epoch`, which fits the harmonic slope of line FREQUENCIES, carries an adj-coupled error of order
> 0.1 ppb per ppb of adj, with a **sign that differs by receiver** (+ on NANO1, − on BBG2). That would explain why
> NESDR1 looked clean on one station. contobs's estimator, which fits line PHASES over several chunks, does not. **The
> fix direction is therefore an estimator change (contobs-style), not hardware, and not a Q5 case.** Mechanism inside
> `comb_epoch` still open [A]. A sideband entering `comb_lines`' line-frequency estimates is the obvious candidate,
> since f_m moves −125 Hz per ppm of adj.

Prompted by Caleb's ch19 common-view reduction (`2026-10-28-ch19-pilot-common-view-two-receivers-comb-corrected.md`).
There, the comb correction ADDED hour-scale noise to NANO1's pilot frequency, and NANO1's eps moved opposite to what
the UHF pilot saw. His question: is eps wrong for TIME (sample placement), or only for the tuner LO's frequency?

## Conditions
| | MadHat (FoB0) | NewHat (FoB1) |
|---|---|---|
| receiver | NANO1 (NooElec NESDR Nano), tuner mode, gain 19.7 | NESDR1 (NooElec NESDR SMArt v5), U leg, 12 dB pad, gain 8.7 |
| data | `pn511-obs-v3.csv`, `extint-*.csv` (bbgld logs) | same |
| window | 2026-10-25 00:50Z to 2026-10-28 ~20Z: 92 hours with all three channels | same span; only **14 clean whole hours** (LOCKED ≥ 3500 rows, zero TP1 strays) |
| channels with a station rate | ch19, ch24, ch33 (median 70 sessions/hour each) | **ch33 only** (median 115/hour); ch19/ch24 never reach the 30-field threshold at FoB1 |
| gating | epoch_ok = 1 | epoch_ok = 1, clean hours only |

`station_rate_ppb` is bbgad_pn511's within-segment field period, scaled by the session's eps-corrected sample rate
(`fse = fs·(1 − eps)`), so **station_rate ≈ raw − eps**. Here "raw" is the field rate against the receiver's
uncorrected sample clock. Hourly medians throughout. adj is bbgld's applied PHC frequency (EXTINT column 5).

## Results
**MadHat / NANO1, three independent transmitters:**
- The eps-corrected hourly station rates of ch19, ch24 and ch33 are **correlated with each other at r = +0.97 to
  +1.00**, with a common sd of **13.9 ppb**. Three transmitters' clocks cannot share an hour-scale wander, so this common
  component is on the receiver side.
- The common component is **anticorrelated with eps**: r = −0.93, slope −1.40 (eps hourly sd 9.3 ppb).
- Against adj (hourly sd 110 ppb, range 29,362–29,792 ppb):

  | quantity | slope vs adj (ppb/ppb) | r |
  |---|---|---|
  | eps | +0.052 | +0.62 |
  | common station rate | −0.102 | −0.80 |
  | raw field rate (station rate + eps) | −0.050 | −0.88 |

  The raw field rate is the receiver clock against the stations, which are steady over hours. It moves −0.05·adj,
  plausibly real crystal motion with the shared room temperature. **eps moves +0.05·adj, the opposite sign.**
- After removing the linear adj term, 8.2 ppb of common hourly wander remains.

**NewHat / NESDR1, one transmitter (ch33), 14 clean hours:**
- eps and the raw field rate move **with the same sign** against adj: −0.073 (r −0.81) and −0.061 (r −0.97). The adj
  hourly sd here is 314 ppb, mostly the Pi fan (`pi-fan-cycles-the-nic-crystal`).
- r(eps, station rate) = −0.74, slope −0.39. With a single station, the station's own wander can't be separated from an
  eps error, so this bounds rather than measures NESDR1's eps error.
- This agrees with Caleb's pilot regression: NESDR1's eps tracks its crystal (+0.37 against 0.50 for a perfect eps),
  while NANO1's moves opposite (−0.24).

## What it costs (derived)
bbgld places each ATSC segment using eps times the segment's offset from ep0: about 2.7 s to ch19 and about 7.5 s to
ch33. An hour-scale eps error of ~14 ppb is then **~38 ns at ch19 and ~105 ns at ch33, per site**, uncorrelated between
sites. That is the same order as the 60–69 ns floor in the cv1 common-view replay, which has not been decomposed. This
is a candidate term, NOT yet shown to be in the floor.

## What it is not, and what is open
- **Not the 1 h eps smoother:** Caleb found the session's own (eps_a + eps_b)/2 gives the same hourly scatter.
- **Not obviously the i210's edge sawtooth:** that is a function of adj alone and identical on both hosts, while the
  wrong-sign eps appears on NANO1 and not on NESDR1. So this is **not yet a Q5 abandon-the-i210 case**
  (`docs/design/i210-watermark-compromises.md` Q5); it needs the adj A/B or a second receiver at FoB0 before it could be.
- **Mechanism unknown [A]:** candidates are a board-specific coupling on the NESDR Nano (its tuner reference and
  TCXO arrangement are not in our record), or the comb-epoch fit at 30.048 MHz in tuner mode reacting to
  adj-dependent comb structure on that receiver only.
- **Fix direction, not adopted:** take the placement rate from the UHF field train itself, or from the ep0–ep1 closure
  baseline, instead of the HF comb fit. That is a bbgld change and waits for the mechanism.

## Reproduce
`srate.py` (hourly station rates and eps from `pn511-obs-v3.csv`) and `hadj.py` (hourly mean applied adj from
`extint-*.csv`) were run read-only on each host. Their outputs, the BBG2 control (`bbg2eps.py`, `bbg2ce.py` and outputs), and the hourly LOCKED/stray table are archived on gt
at `~/contobs_archive/ch19cv/eps-test/`.
