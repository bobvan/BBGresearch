# RDS clock time: our decoder against redsea, an independent one (Survey, 2026-11-25T23:14Z, before redsea has seen any of our data)
Bob, 11-25: could our DECODING be flaky, so that the stations' clocks seem to move when they do not? His doubt is the
TIMING of the group's arrival. redsea (windytan/redsea b16943e, built on gt today; none of our code) is run on our own
captures. No new capture.
## Method
- For each station: FM-demodulate from the kept 2.4 MS/s window with OUR front end (rdsct.station_mpx: mix, decimate by
  10, discriminator) to MPX at 240 kS/s, written as 16-bit PCM. This step is ours and is shared by both decoders.
- redsea reads that MPX (-r 240000, --time-from-start, --show-raw). Its RDS demodulation, bit clock, block
  synchronisation, error handling and group decoding are its own.
- For each clock-time group (4A) redsea reports: the time from the start of the file to the group's FIRST bit, and the
  decoded date and time. Group end = that + 104 bits at the station's bit rate (pilot/16 as we measured the pilot).
  Arrival in UTC from the same sample-time line our decoder uses (the capture's host-time record).
## Compared, per clock-time group found by BOTH decoders
- FIELDS: the minute named (date, hour, minute) and the local offset must be identical.
- TIMING: delta = (redsea's group-end time) - (ours). redsea's internal delay is unknown but fixed, so ONE constant is
  removed: the median of delta over all groups. PASS if every group's delta is within 5 ms of that median (5 ms is about
  six bits; our own within-capture repeatability is under 1 ms). A larger scatter, or a constant that differs between
  stations or between 11-06 and 11-25 by more than 5 ms, is a FAIL and is reported as the finding.
- Groups found by only one decoder are listed (count each way); they do not fail the test.
## Captures
11-25: 90.1, 91.5 (91.0 window at 3.7 dB), 94.3, 101.1, 101.9, 104.3, 104.7. 11-06: 101.1, 101.9 (run2 101.0), 90.1, 91.5
(run1_recap 91.0). Our values: the out*.json files already written on those dates (not recomputed).
## What a PASS means, and does not
It means our placing of the group inside the capture agrees with independent code to milliseconds, on both dates, so
the seconds-scale offsets and their changes are not made by our RDS decoding. It does not test the FM front end we
share, nor the capture time line (checked separately: nrsc5, 3 ms across the two dates).
