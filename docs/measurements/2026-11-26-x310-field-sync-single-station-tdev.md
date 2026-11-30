# ATSC 1.0 field sync on the X310 for 20 hours: it averages down, to 2–5 ns at 16 minutes on two of three stations

**MEASURED** 2026-11-25 15:58Z to 2026-11-26 11:58Z at FoB0. Author: Survey; the lead ran the capture on MadHat. Rule
registered and hashed before any capture, with three amendments, the third filed after a scorer bug was seen
(`docs/registrations/2026-11-25-fieldsync-x310/`). Bob lifted the data freeze for it on 11-25, after review of the survey paper.

## Why

The record held one statement of how the field sync (PN511) averages: "flat TDEV 127–172 ns, does not average down",
from 2026-09-13. That was withdrawn on 11-24: its estimator is unknown and its series is lost
([page](2026-09-13-pn511-two-transmitter-differential.md)). The survey paper was left resting on one evening of common
view between two sites, which carries an unverified cell count. This is a direct measurement with hardware timestamps:
no watermark, no tie, no carried cell.

## Setup

| | |
|---|---|
| receiver | X310, WBX RX2, 15 dB, 6.25 MS/s, on the SXT-D's 10 MHz and PPS; device time set once from the PPS at 15:57:50Z and never again; every PPS latch read before a capture had fraction 0.0 |
| antenna | DB8e, both halves combined, via Channel Master splitter port 1 |
| stations | RF 33, RF 19, RF 24 in rotation, one per capture, each started by a timed command on a 10 s boundary, so each station is sampled every 30 s |
| capture | 0.5 s (about 21 fields), 7,201 captures in 20 h; 6,929 clean. A capture with an overflow is kept, marked, and not used (RF 33: 39, RF 19: 88, RF 24: 145) |
| reduction | correlation with the PN511 reference (`tools/pn511_core.py`), fields at ≥ 8 robust sigma, each arrival interpolated 16× and fitted; one value per capture: the median over its fields of the arrival time modulo the field period |
| statistic | standard TDEV (second differences of m-averages over 6; the form verified against `allantools`), holes kept as holes, after one straight line per station; a reading more than 5 robust sigma from a 21-point running median is dropped and counted |
| raw | `/exp/survey/fieldsync_x310/` (70 GB, bulk tier); rows `docs/registrations/2026-11-25-fieldsync-x310/` |

## Result

| τ | RF 24 | RF 33 | RF 19 |
|---|---|---|---|
| 30 s | 8.6 ns | 16.1 ns | 5.8 ns |
| 60 s | 6.4 | 9.7 | 4.3 |
| 2 min | 4.9 | 7.7 | 3.5 |
| 4 min | 3.7 | 6.3 | 4.2 |
| 8 min | 2.5 | 6.4 | 7.2 |
| 16 min | **2.1** | **5.2** | 12.8 |
| 32 min | 2.1 | 5.2 | 29.0 |
| 64 min | 2.6 | 5.1 | 63.3 |
| readings used (dropped) | 2,243 (12) | 2,124 (237) | 2,307 (6) |
| fitted rate | −10.29 ns/s | +22.69 ns/s | +93.76 ns/s |
| scatter about one line, 20 h | 26 ns | 80 ns | 389 ns |
| scatter within a capture, per field | 1.9 ns | 4.3 ns | 17.2 ns |
| verdict (words fixed in advance) | **averages down** | **averages down; NOT CLEAN** (10 % dropped) | **rises** |

- **The field sync averages down on a GNSS-referenced receiver.** RF 24 goes from 8.6 ns at 30 s to 2.1 ns at 16 min and
  stays there to an hour. RF 33 goes from 16 to about 5 ns.
- **RF 19 turns up after two minutes.** Its arrival wanders by hundreds of nanoseconds over the run, so beyond a few
  minutes the curve is the station's own clock. A single-station TDEV always includes the transmitter.
- **RF 33 is marked not clean by the rule:** 237 of 2,361 readings fell outside the outlier limit. It also wanders slowly,
  about ±120 ns over the 20 hours. Its curve is given as scored; the dropped readings have not been explained.
- **Day and night agree.** First half (15:58Z–01:58Z) against second half (01:58Z–11:58Z), at 16 min: RF 24 2.0 / 2.0 ns,
  RF 33 7.1 / 4.2 ns, RF 19 12.6 / 12.2 ns. No sign of the night-time co-channel carriers in this observable.
- **Per field, the X310 sees 2 to 17 ns of scatter,** where a consumer dongle sees 95–176 ns
  ([2026-09-16](2026-09-16-pn511-on-a-dongle.md)). The dongle captures 2 MHz of a 6 MHz signal; most of its scatter is
  the receiver's.

## Against the common-view figure

Two GNSS-locked sites on dongles with the watermark gave 15–18 ns from 2 to 16 minutes
([2026-10-06](2026-10-06-fob0-fob1-pn511-common-view-overnight.md); `docs/design/oscillator-need-and-the-soop-floor.md`).
This run reads 2 to 8 ns over the same range on two stations. They are different measurements: that one is a difference
between sites through consumer receivers and an HF-epoch tie; this one is one station at one site on a
hardware-timestamped receiver. Both stand. Read together they say the 15–18 ns belongs to the dongle-and-watermark
chain, not to the signal. That reading is derived, not tested.

## Deviations and disclosures

- **A scorer bug, found on the first scoring.** The reducer folded each capture's arrival by the field period after
  dropping the whole seconds of its start time; the hashed scorer then returned rates of 150,000 ns/s. The fix restores
  the whole seconds, as the registration's own definition of arrival time requires. It was filed (amendment 3) after the
  nonsense output was seen and before any correct TDEV of this run was seen; the bad output is kept
  (`RESULT-raw.txt`), and the new scorer carries a test that the old path fails.
- **The start moved from evening to 15:58Z** at Bob's question (no rule depended on the hour), and the run was
  lengthened from 8 to 20 hours. The first-half and second-half split was added before any capture.
- **Reducing as captures arrived** was allowed for fault-finding only; no TDEV was computed before the run ended.
- **Caleb's tie test** uses the same hours and RF 33's series (his registration, his verdict). Not part of this page.

## Bounds

- One site, one antenna, one receiver, 20 hours. Three stations, all among those found GPS-referenced.
- 0.5 s every 30 s: a duty cycle of 1.7 %. Nothing is said below 30 s but the per-field scatter.
- The receiver's own contribution is not separated; the X310's timestamps are taken as the reference.
- `/exp` is not replicated: the rows (in NOTES) are what backs the table; the raw is bulk.

## What this changes

- The survey paper's field-sync statements: "averages down to a floor of 15–18 ns in common view" becomes a statement
  with two instruments, and Figure 1 can carry a single-station field-sync curve.
- The 09-13 reading stays withdrawn; this does not restore it. It replaces it with the opposite finding.
