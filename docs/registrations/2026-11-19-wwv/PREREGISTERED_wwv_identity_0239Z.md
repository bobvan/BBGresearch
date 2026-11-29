# Pre-registered identity test for WWV at 10 MHz: two captures either side of 02:40:00Z, 2026-11-19 (Caleb)
Written BEFORE the captures; this file's and the scoring script's sha256 are sent to the lead before capture A starts.
The files PREREGISTERED_wwv_identity_0031Z.md and ..._0035Z.md are earlier registrations whose captures took NO data.

SCHEDULE (NIST, "WWV and WWVH Digital Time Code and Broadcast Format", page dated 2024-09-03, tone table, fetched
2026-11-19): WWV 600 Hz in minute 39, WWV 500 Hz in minute 40; WWVH 500 Hz in minute 39, WWVH 600 Hz in minute 40.
NOT from that page (my memory of NIST SP 432, unverified): the tone occupies seconds 0 to 45; seconds 45 to 60 have none.

CAPTURES: RSPduo Tuner 1 on the test leg (no antenna of its own), IFGR 40, 2.0 MS/s, tune 10.3007 MHz, tool
~/wmcap-fd0ebd3 (memory guard).  A: 35 s launched 02:39:22Z (expected to hold seconds ~25 to ~60 of minute 39).
B: 35 s launched as soon as A has exited (expected to hold seconds ~5 to ~40 of minute 40).
LAB STATE (the lead, 02:33Z): GNSSDO+ and amplifier off, Geppetto chain off, X310 unreferenced, generator 1 mVpp.
SCORING: score_wwv_identity.py, written before the captures, sha256 sent with this file's.

DEFINITIONS.  Frequencies on the comb's scale.  L = the component within 0.02 Hz of exactly 10 MHz.  D = the strongest
other component within 0.5 Hz, its offset read per 2.5 s piece.  Pair level at T = power in 2 Hz at D + T and at D - T
per 2.5 s piece.  PRESENT = both sides at least 5 dB above the median of that measure over the pieces scheduled OFF
(capture A, seconds 47.5 to 60).  ABSENT = both sides within 3 dB of that median.

PREDICTIONS IF D IS WWV (all testable ones must hold to PASS):
 P1  capture A, pieces wholly before second 45.0:  600 Hz pair PRESENT;  500 Hz pair not PRESENT.
 P2  capture A, pieces wholly after second 47.5:   500 and 600 Hz pairs ABSENT.
 P3  capture B, pieces wholly before second 45.0:  500 Hz pair PRESENT;  600 Hz pair not PRESENT.
 P4  capture A: the 600 Hz pair's last PRESENT piece and first ABSENT piece are adjacent or one apart, around second 45.
 P5  not scored by this script (pair centring needs a finer analysis); reported separately if done.
NOT TESTABLE, reported as such and NOT as a pass: if D is not at least 10 dB above the floor in the 2.5 s pieces
(WWV not received now), or if a capture misses its window.
FAIL: any testable prediction false.  A FAIL is reported as a FAIL.
RECORDED, NOT SCORED: +-100 Hz; any one-sided line near +-600 Hz (WWVH sends 500 Hz in minute 39, 600 Hz in minute 40).
