# RDS clock time: an independent RECEIVER (TEF6686 radio) against our dongle chain (Survey, 2026-11-25T23:50Z, before the radio arrives)
Bob has ordered a radio running the open-source TEF6686_ESP32 firmware (due 11-28). It streams every decoded RDS group
over USB as it is decoded (RDS Spy lines, failed blocks "----"); the lead writes a logger that stamps each line with
host time, good to about 50 ms plus a fixed unknown delay. Receiver, demodulator and decoder are all independent of ours.
redsea already agrees with our group timing to 0.5 ms on the same captures (NOTES/rds-redsea-20261125/); this adds an
independent RECEIVER and antenna.
## Compared
(a) FIELDS: for each station, every group 4A the radio delivers with four valid blocks: the minute named and the local
    offset, against our decoder's (rdsct.py or redsea) in a capture of the same station within the same hour.
    PASS if the named minute is consistent with the arrival minute in the same way at both (same error in whole minutes
    and hours) and the offset field is equal.
(b) TIMING, relative: on the radio, e_radio(station) = host arrival of the 4A line - the minute it names. The radio's
    fixed delay cancels in differences, so for each station S: D_radio(S) = median e_radio(S) - median e_radio(REF), with
    REF = 90.1 MHz (strong, three clean groups on both dates, one copy per minute). Against D_ours(S) from our chain within
    the same hour. PASS for S if abs(D_radio - D_ours) <= 0.15 s (the radio's 50 ms polling, twice, plus the 88 ms group
    sawtooth). FAIL otherwise, reported as found.
- SECOND COPIES: 101.1 and 101.9 send each group twice about 10.3 s apart (found 11-25). Copies are separated by that
  gap on both chains before any median, and first copies are compared with first copies.
- At least 3 groups per station on the radio, else "not compared". The radio is tuned to one station at a time, so the
  stations are read in turn; our capture of each is taken within the same hour (the track, or a window I run on TimeHat).
## Not claimed: absolute timing from the radio (its delay is unknown), or anything finer than 0.15 s.
