# Is the RDS bit clock locked to the 19 kHz pilot, and does the pilot carry common view at the pilot cycle? Registration

*Survey, filed 2026-12-21 before the first capture of the window and before any pilot-against-bit measurement of any real
station (none has been made: the 26 h track was analysed only for clock-time lateness). Bob's go, 2026-12-21 (~03:35Z): "test
the RDS relationship to pilot cycle timing while I'm out. Ok to use both sites." Design context:
[`docs/design/rds-common-view-anchor.md`](../../design/rds-common-view-anchor.md), "An idea, not tested". Code: `bbgad_rds.py`
`pilot_chain` / `chain_summary` at the commit named in `SHA256` (selftest: a synthetic locked station gives a rate of +0.013
ppm against pilot/16, Psi within 0.005 cycles of its constructed value with 0.042 cycles sd per 0.5 s block, and the pilot's
phase within 12 ns of the synthetic truth).*

## Why it matters

IEC 62106 derives the RDS data clock as 57 kHz / 48 with the 57 kHz subcarrier locked to three times the stereo pilot. If
stations do this on air, a bit is exactly 16 pilot cycles at a fixed pilot phase, and one FM station carries a whole
ambiguity resolution chain inside a dongle's bandwidth: the clock-time group (labelled, once a minute), its bits (842 µs),
the pilot cycle (52.6 µs) and the pilot's phase. Bob's aim behind it: a good time anchor indoors on a cheap dongle.

## Data (fixed now)

1. **The kept 26 h track** (TimeHat, rtl-BBG1, 2.4 MS/s u8, 130 s captures, 2026-11-25/26, `/exp/survey/rds_track`, read in
   place): single site, so P1 and P2 only.
2. **Tonight's captures, both sites:** item `rds-pilot` on MadHat (FoB0) rtl-BBG2 and NewHat (FoB1) rtl-BBG0, bbgld daemon
   mode, one u8 stream at 2.4 MS/s: Q0 30.048 MHz 2 s / X 90.8 MHz 5 s / Q1 30.048 MHz 2 s / X 101.4 MHz 5 s / Q2 30.048 MHz
   2 s, period 310 s on the UTC grid at the same offset on both hosts, from deployment (~05:10Z) to 11:30Z. Transient raws
   copied to `/exp/survey/rds_pilot_20261221/` and verified against the sidecar's hash.

## Definitions (fixed now)

- **A station at a site** is a US-grid channel inside an X with at least 100 checkword-valid RDS groups in each of at least
  3 captures (at least 3 X segments, on the track). Everything below is per station per site unless said otherwise.
- **Blocks:** 0.5 s, centred every 0.5 s across each decoded X (tonight: at whole and half PHC seconds where wms PASSES).
  Per block, from `pilot_chain`: the pilot's phase psi_p, the bit line's phase psi_b, **Psi = frac(psi_p − 16 psi_b)** (the
  pilot's phase at a bit boundary, cycles), and rot57.
- **Per segment:** the bit clock's rate against pilot/16 (`chain_summary`, ppm) and Psi's circular mean.
- **Psi_night:** the circular sd, across segments, of the per-segment Psi means (one site's whole data set).

## Predictions

- **P1, lock.** Each station is classed **LOCKED** if Psi_night < 0.1 cycles and the median per-segment rate is within
  ±2 ppm of zero; **UNLOCKED** if Psi_night > 0.3 cycles; otherwise **UNDETERMINED**. Prediction [A, from the standard]:
  at least half of the stations are LOCKED, at each data set. An unlocked encoder 1 ppm off the pilot moves Psi by 0.019
  cycles a second, so a few minutes between captures make Psi uniform: the test is sharp.
- **P2, the phase is a property of the emission.** For a LOCKED station, Psi's per-segment means stay within 0.1 cycles of
  Psi_night's mean through the whole data set (no step). Reported, not a pass mark: whether Psi clusters near a multiple of
  1/3 cycle (a 57 kHz divider phase), and rot57's sd across segments (the subcarrier's own lock).
- **P3, Psi at the two sites (tonight only).** For a station LOCKED at both sites, the two Psi_night means differ by less
  than 0.05 cycles (2.6 µs). Psi does not contain the propagation delay (pilot and bits travel together), so a difference is
  the two receivers' chains.
- **P4, common view at the pilot (tonight only).** At each PHC block centre where both sites have the block and both wms
  records PASS: Δp = the difference of the two sites' pilot phases, wrapped to ±0.5 cycle, in time (/ f_pilot). The pooled
  robust sd of Δp about each station's median is **below 200 ns**; reported, not a pass mark, whether it is below 20 ns.
- **P5, the chain's integer (tonight only).** Δb = the difference of the two sites' bit-line phases at the same centres,
  wrapped to ±0.5 bit, in time. **N = round((Δb − Δp) × f_pilot)** is the same integer in every block of every capture for
  each station LOCKED at both sites. This is the claim that the RDS bits identify the pilot cycle at both sites.

## What is reported, and how

Counts, classes, rates, Psi values (they exclude the propagation delay), sds and pass/fail in full. **Δp's and Δb's medians and
N itself are between-site differences that include the propagation delay: they stay in NOTES.** In committed text only
"N constant: yes / no, number of distinct values", and medians rounded to 0.1 ms
(`docs/reference/site-privacy-and-rounding.md`).

## Bounds

One night, two receivers, two tunes, the stations those tunes hold at each site. 5 s segments resolve a rate to about 1 ppm
per segment. The bit line is decision-free but biased by the pulse shape by a constant, which is common to every station and
both sites (same code), so it moves Psi's value, not its constancy.
