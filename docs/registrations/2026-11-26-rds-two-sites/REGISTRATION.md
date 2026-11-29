# RDS clock time at FoB1, simultaneous with FoB0: registration (Survey, 2026-11-25T17:07Z, the day before)
Bob, 11-25: "Can we run at FoB1 to eliminate the site?" The same clock-time groups read at two sites at once, through
different antennas, dongles, hosts and host clocks, and at FoB1 through a different decoder front end.

## Capture
- FoB1 (the lead runs it): NewHat, NESDR2 on the attic vertical VHF dipole, 240 kS/s, ONE station per capture, 130 s,
  one open per capture, fob1_rds_cap.sh on a UTC timetable: slot i of 180 s from 12:30:00Z 11-26 takes station
  S[i mod 7], S = 90.1, 91.5, 94.3, 101.1, 101.9, 104.3, 104.7 MHz. One fixed gain, 19.7 dB. Host time: chrony on the
  PHC; chronyc tracking recorded at start, end and per capture. Planned to 14:30Z (40 slots, 5 or 6 per station).
  The first pass of seven is ALSO the level check: whether each station is received in that attic is not known.
- FoB0 (I run it): TimeHat, rtl-BBG1, the wide 2.4 MS/s window that holds the slot's station (91.0 at 3.7 dB; 95.0, 101.0,
  105.0 at 19.7 dB), same timetable, same 130 s, started at slot start + 5 s. The one-day track is paused for the window.
## Decode
FoB0: rdsct.py 7c546fe2 as always. FoB1: rdsct_narrow.py, which keeps rdsct.py's pilot, bit, group and clock-time code
and replaces only the front end. TESTED before any FoB1 capture, on today's TimeHat windows decimated to 240 kS/s:
101.1 gives +1117.5 and +1109.4 ms, 104.3 gives +21601761.0, ...753.1, ...745.1 ms: identical to the wide decoder's values
to 0.1 ms. (101.9, a weak station at 30 % group yield, lost its one clock-time group in the test file's re-quantisation
to 8 bits; 430 of 445 groups in common. A real capture is not re-quantised.)
## What is compared, fixed now
- A PAIR is one clock-time group (same station, same named minute) decoded at both sites.
- For each pair: d = e(FoB1) - e(FoB0). The two sites' path delays differ by well under a millisecond, and the host
  clocks by milliseconds, so if both chains are right, d is a few tens of ms at most.
- "SAME AT BOTH SITES" for a station if every pair has abs(d) <= 0.1 s. "DIFFERENT" if any pair has abs(d) > 0.1 s
  (then one of our chains is wrong, and that is the finding). A station with no pair is "not compared" (not received at
  FoB1, or no group decoded in common), with the group yield at each site stated.
- The median d over all pairs is reported as the host-clock and chain difference between the sites (ours, not theirs).
## Bounds
Two hours, one morning. Same decoder core at both sites: this removes site, antenna, receiver, host and host clock, and
the front end, but NOT a fault in the shared bit and group code. That needs a decoder we did not write.
