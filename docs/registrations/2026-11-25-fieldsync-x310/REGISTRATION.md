# Field sync averaging on the X310, hardware timestamps: registration (Survey, written 2026-11-25T12:40Z, before any capture)

Bob lifted the data freeze for this on 2026-11-25. Purpose: replace the withdrawn 09-13 reading ("flat TDEV 127-172 ns, does
not average down") with a measurement whose estimator and data are kept, and remove the paper's dependence on one evening
of common view (10-11), which carries an unverified cell count.

## Question
How does the arrival time of one station's ATSC 1.0 field sync (PN511), timed by hardware timestamps against the
GNSS-disciplined reference, average with tau from 30 s to about 1 h?

## Capture (run by the lead on MadHat; I do not touch the host)
- X310, WBX RX2 on the UHF antenna as wired at 01:03Z 11-23 (record which antenna), external 10 MHz and PPS (SXT-D chain),
  time set by set_time_next_pps once at the start and NOT again during the run (stale-latch and step lessons).
- Three stations in rotation: RF 33, RF 19, RF 24 (the common-view three; RF 33 is also the contobs station at both sites).
  One station per capture. Each capture: 6.25 MS/s (200 MHz / 32), sc16, 0.5 s, centred on the channel centre, fixed gain
  chosen once from a headroom check (ADC peak under 0.5 on the strongest), started by a TIMED command on a whole 10 s
  boundary of device time: RF 33 at :00/:30, RF 19 at :10/:40, RF 24 at :20/:50. So each station is sampled every 30 s.
- Per capture a sidecar: commanded start time, the rx metadata time_spec of the first sample, rate and frequency as read
  back, gain, ref_locked, overflow/late/error flags, sample count, host time, antenna/port. A capture with any flag, a
  short count, or first-sample time differing from the commanded time is kept and marked not clean.
- Raw to /dev/shm on MadHat, pulled to gt /exp/survey/fieldsync_x310/ and removed from the host after the pull is
  verified by size (the lead's choice of mechanism; SD card untouched). Duration: at least 3 h, target 8 h overnight.
- Stop conditions (the lead's judgement): MemAvailable low, link trouble, contobs disturbed.

## Reduction (on gt, tools/pn511_core.py reference and correlation; scorer to be hashed before any capture is read)
- Per capture: correlate with the PN511 reference at 6.25 MS/s; fields detected at >= 8 robust sigma; each field's arrival
  by parabolic interpolation of the correlation magnitude; arrival time = first-sample time_spec + index / rate.
- One value per capture: the median over its detected fields of (arrival mod the field period), the field period being the
  nominal 24.2 ms scaled by ONE station rate fitted over the whole run (a straight line through the capture values; the
  fit is for folding only). A capture needs >= 10 detected fields of ~20, else it is missing.
- Series per station at tau0 = 30 s; missing captures are holes (not interpolated).
- STATISTIC: standard TDEV (second differences of m-averages over 6: tools/soopphase.tdev, the form verified against
  allantools) at m = 1, 2, 4, 8, 16, 32, 64, 128; a point needs >= 10 terms or is reported as a bound. Also the plain
  robust scatter of the series after removing a straight line (to compare with 09-13's 201 ns) and its lag-1
  autocorrelation.
- Outliers: a capture value more than 5 robust sigma from a 21-point running median is dropped and counted; if more than
  5 % are dropped the station's result is reported as not clean.

## What will be reported, whatever it is
- TDEV against tau for each station, with terms; whether it falls, is flat or rises between 30 s and the longest tau.
- Decision words, fixed now: "averages down" if TDEV at 16 min is under half of TDEV at 30 s; "flat" if within a factor
  1.5 either way; otherwise "rises". No noise type will be named from the slope alone.
- The paper's field-sync statement is then set by this result. If it disagrees with the common-view floor (15-18 ns from
  2 to 16 min), both are reported and the difference is not explained away.

## Secondary, POST HOC by declaration (for Caleb's tie question, not for the survey paper's numbers)
- RF 33 on the X310 against the standing contobs rows for RF 33 on BBG2 (MadHat, same site) over the same hours: the
  difference of the two arrival series modulo the 15.625 us comb cell, and its steps. This is watermark timestamping
  against hardware timestamps for a UHF field sync. The antennas differ (constant offset expected); the PHC and the SXT-D
  are different GNSS receivers (constant offset plus the PHC's wander). Design to be agreed with Caleb before reading.

## Known limits, stated now
- One site, one antenna, one night. Transmitter plus path plus receiver; a single-station TDEV includes the station's own
  clock (RF 33, 19 and 24 are the stations found GPS-referenced).
- 0.5 s every 30 s is a duty cycle of 1.7 %: nothing is said below 30 s except the within-capture scatter.
