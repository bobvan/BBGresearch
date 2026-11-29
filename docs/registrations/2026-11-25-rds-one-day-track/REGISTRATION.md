# RDS clock time: a one-day track of the seven stations (Survey, 2026-11-25T16:55Z, before the first capture)
Bob, 11-25: the errors moving by seconds between two dates "sounds a little fishy"; many unstable clocks is unlikely and
our observation errors could be a more likely explanation. Can we run longer and look for offsets shifting independently
or together? This is that test at FoB0. (A simultaneous FoB1 capture is being arranged separately.)

## Capture
TimeHat, rtl-BBG1 under radiolock, vertical VHF dipole, 2.4 MS/s, rdscap.py 6d4469a9 unchanged. Four windows in rotation,
130 s each (two minute edges): 91.0 MHz at 3.7 dB (stations 90.1, 91.5), 95.0 (94.3), 101.0 (101.1, 101.9), 105.0
(104.3, 104.7) at 19.7 dB. To /dev/shm, pulled to gt /exp/survey/rds_track/, verified by sha256, deleted from the host.
One reading of each station about every 10 minutes, for about 24 h. Decode: rdsct.py 7c546fe2 unchanged, limited to the
seven stations (--stations). Raw kept for 1 cycle in 20, the rest deleted after its decode succeeds.
A window is used only if it passes the 11-06 timing gate (rate within 10 ppm, latency spread <= 50 ms) and has no clipping.

## What is computed, per station, from e(t) = (end of the CT group at our antenna) - (the UTC minute it names)
- A straight-line fit: the drift rate in ppm with its uncertainty, and the residual scatter.
- STEPS: a change between consecutive readings larger than 0.15 s (five times our per-reading uncertainty of about
  30 ms) that persists in the next reading.
- Class, fixed now: "CONSTANT" if no step and abs(rate) under 3 times its uncertainty; "DRIFTS" if no step and the rate is
  at least 3 times its uncertainty; "STEPS" if any step (count, sizes, times); a station can be "drifts with steps".
## Ours or theirs, fixed now
- COMMON MODE: a step or a rate shared by ALL stations in the same readings is OURS (the host clock or the capture), and
  is reported as such, not as station behaviour. The mean over stations of each reading's change is the test; the host's
  timesyncd offset and jitter are recorded per window.
- Consistency with the two epochs: does each station's measured rate, extrapolated over the 19 days, reproduce the change
  seen between 11-06 and 11-25 (within a factor 2 and the same sign)? Reported per station as yes / no / not decidable.
## Not claimed
The mechanism inside a station (encoder clock, audio or data delay, operator resets): only what e(t) shows. One site.
