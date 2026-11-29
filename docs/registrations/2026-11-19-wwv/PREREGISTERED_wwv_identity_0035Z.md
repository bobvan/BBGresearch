# Pre-registered identity test for WWV at 10 MHz: capture 00:35:40 to 00:36:40Z, 2026-11-19 (Caleb)
Written BEFORE the capture. File time and sha256 sent to the lead before the capture starts.

SOURCE OF THE SCHEDULE (primary, fetched tonight): NIST, "WWV and WWVH Digital Time Code and Broadcast Format",
https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv/wwv-and-wwvh-digital-time-code
(page dated 2024-09-03), tone table:  WWV 600 Hz in minute 35, WWV 500 Hz in minute 36;  WWVH 500 Hz in minute 35,
WWVH 600 Hz in minute 36.  Seconds pulses 5 ms of 1000 Hz (WWV) / 1200 Hz (WWVH), none on seconds 29 and 59; tones and
BCD code at 50 % modulation; BCD on a 100 Hz subcarrier.
NOT FROM THAT PAGE (my memory of NIST SP 432, unverified tonight): the audio tone occupies seconds 0 to 45 of its minute
and seconds 45 to 60 carry no tone.

RECEIVER: RSPduo Tuner 1 on the test leg (no antenna of its own), IFGR 40, 2.0 MS/s, tune 10.3007 MHz, 60 s.
LAB STATE: Geppetto chain off; GNSSDO+ and its amplifier off; X310 unreferenced; generator 1 mVpp on the tee.

DEFINITIONS.  Frequencies on the comb's scale (lines 311, 313).  L = the component within 0.02 Hz of exactly 10 MHz.
D = the other component within 0.5 Hz of 10 MHz (the one that drifts), its offset f_D read per 2.5 s piece.  "Pair at T"
= power in 2 Hz at f_D + T and at f_D - T, each in 2.5 s pieces.  "Present" = BOTH sides at least 5 dB above the median of
that same measure over the pieces scheduled OFF.  "Absent" = both sides within 3 dB of that median.

PREDICTIONS IF D IS WWV (all must hold to PASS):
 P1  minute 35, seconds 40 to 45 (two 2.5 s pieces):  pair at 600 Hz PRESENT;  pair at 500 Hz not present as a symmetric pair about f_D.
 P2  minute 35, seconds 45 to 60:  pairs at 500 and 600 Hz ABSENT.
 P3  minute 36, seconds 0 to 40:   pair at 500 Hz PRESENT;  pair at 600 Hz not present as a symmetric pair about f_D.
 P4  the 600 Hz pair ends, and the 500 Hz pair begins, within one 2.5 s piece of second 45.0 and of second 60.0.
 P5  the pairs are centred on f_D: (upper + lower)/2 within 0.03 Hz of f_D, and NOT within 0.03 Hz of L when f_D and L
     differ by more than 0.06 Hz.  (If they differ by less, P5 is "not testable" and is reported so.)
FAIL: any of P1 to P4 false; or P5 false when testable.  A FAIL is reported as a FAIL.
RECORDED, NOT SCORED: WWVH's tones would be 500 Hz in minute 35 and 600 Hz in minute 36 about ITS OWN carrier; any
one-sided line near -600 or +600 Hz; the 100 Hz and 1000 Hz lines; the level of D through the capture.

NOTE, written 00:33Z before this capture: the 00:31Z attempt under the first file produced NO DATA (the 100 s capture
exceeded the capture tool's reply timeout: "NOT CLEAN no reply", nothing saved). It was neither scored nor seen. This
file is the same rule moved to the next boundary with the same expected tones, with a 60 s capture, the length that
worked at 00:21Z.  P1 now rests on only 5 s of the 600 Hz tone; if the capture starts after second 45.0, P1 is
"not testable" and the result is reported as P2 to P5 only, NOT as a pass of the full rule.
