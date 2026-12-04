# DEVIATION 1 to FROZEN_REGISTRATION_dcblock_ab_20261203.md (d670e0c6...), filed 2026-12-03 23:5xZ BEFORE any capture

The registration fixed --x310-pre 0.3 --x310-span 0.6, i.e. a window centered on the X310's (GNSS) second. LonSky's PHC
is free-running and was never set to GNSS time, so its second (where SDP0's PPS edge falls) sits at an ARBITRARY point in
the GNSS second: Hardy's EXTTS of the lab PPS at 23:26Z (e.g. 1796340007.327560425 PHC time) puts the PHC's second about
0.67 s after the GNSS second, drifting 19 us/s. A window centered on the GNSS second would miss the edge.
CHANGE: the first capture (the RF verification) uses --x310-pre 0.5 --x310-span 1.0 so it holds a whole second wherever
the edge is; from it the edge's place in the GNSS second is read, and every later capture places a 0.6 s window with the
edge 0.3 s from its start (pre chosen so; span 0.6 as registered). Over the run the edge drifts by tens of ms, well
inside that margin; the pre value used is recorded per block. The measurands (T12 within one capture, T3/T5 by SDP0's
state within one capture, T4) are UNCHANGED, and so are the predictions and readings.
(The lead's note of 23:5xZ, that T1/T2 against the X310's timestamps cannot be compared across arms with this PHC, is
already how the frozen registration reads: T12 is within-capture.)
