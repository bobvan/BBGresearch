# The HF-retune tie against hardware timestamps: registration (Caleb, written 2026-11-25, before any capture of the run)

Rides on Survey's X310 field-sync run (her registration: ~/git/BBGresearch-survey/NOTES/fieldsync-x310-20261125/REGISTRATION.md).
This is MY test and its verdict is mine; Survey supplies the X310 arrival series and stays out of the verdict. The scorer
will be written and hashed before any X310 capture or contobs row from the run's hours is read by me.

## Question
On a receiver without timestamps running as in the field (contobs on BBG2 at MadHat: a stream at RF 33 with coarse time
taken at HF epochs at 30.048 MHz and carried by counting samples, the "tie"), does the timestamp ever lose or gain a whole
comb cell (15.625 us)? No check now in use can detect that. Hardware timestamps on the X310 can.

## Data
- A: X310 (WBX RX2, SXT-D reference, time set once), RF 33 field-sync (PN511) arrival per capture, every 30 s, from Survey.
- B: contobs's standing rows for RF 33 on rtl-BBG2 over the same hours, AS CONTOBS REPORTS THEM, cell and all, including rows
  its own gates flag (flagged rows are kept and marked, not dropped), with the tie (HF epoch) each row hangs from.
- C (second arm, same rule, reported separately): contobs's rows for RF 33 on BBG0 at FoB1. The constant between sites is a
  path quantity and is never printed; only its steps are scored.
- The PHC-against-SXT-D offset per second (bbgld's SDP2 log) is tens of nanoseconds and is NOT needed for this test; it is
  kept for a later nanosecond-level comparison, which is not registered here.

## Statistic
- Both arrival series are reduced modulo the FIELD period (about 24.2 ms) using ONE station rate fitted to the X310 series
  over the run. They are NOT reduced modulo the comb cell: a slipped cell is exactly what that would hide.
- D = B minus A, with A interpolated linearly to B's times (RF 33 is GPS-referenced; 30 s of its rate is under 0.1 us).
- D0 = the median of D over the first 30 minutes of clean rows. A SEGMENT is the set of rows hanging from one tie.
- For each segment: m = median(D) - D0; n = round(m / 15.625 us); r = m - n * 15.625 us.

## Predictions and decision words (fixed now)
- T1: every segment has n = 0. Verdict words: "no whole-cell slip in N ties" if so; otherwise "K of N ties slipped", with
  the list of n. A slip is a slip whether or not contobs's own gates flagged the row; both counts are reported.
- T2: every segment has |r| <= 1.0 us (the dongle's field-sync timing is about 0.1 to 0.2 us per capture; the antennas
  differ by a constant). A segment with |r| > 1.0 us is NOT a cell slip and is reported as "unexplained step".
- T3 (the detector works): the scorer must report n = +2 when the 11-08 two-cell event's rows, or a copy of this run's
  rows with two cells added to one segment, are fed to it. Run on the synthetic copy BEFORE the real rows are scored.
- Sufficiency: at least 3 h and at least 30 ties with clean rows on both sides, else "inconclusive".
- A pass bounds the slip rate only: with N ties and none slipped, under about 3 / N per tie at 95 %. One night, one
  station, one receiver, one site (two with arm C). It says nothing about other tunes or other receivers.

## What would make the run unusable for this test (to be said BEFORE reading D)
The X310's time found off by a whole second or re-set during the run; contobs restarted so that no tie spans the window;
fewer than 30 ties.
