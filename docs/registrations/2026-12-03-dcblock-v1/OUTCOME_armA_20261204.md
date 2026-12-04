# Outcome of the DC-block run, ARM A ONLY (blocks failed; Deviation 3), scored against FROZEN_REGISTRATION (d670e0c6...)
# Caleb, 2026-12-04 ~02:3xZ. Analysis analyse_armA.py (d14054d4...), written after Deviation 3 and before reading the data.

Conditions: LonSky's London i210 card, SDP0 1 Hz PPS through 560 ohm and SDP3 32,000 Hz comb through 1 kOhm, V1's
blocks SHORTED (Bob, 02:08Z), tee with a 50 ohm load, 1 m, 10 dB pad, X310 BasicRX A; 12 captures 02:18:49Z onward,
6 at 5.3 MHz and 6 at 10.3 MHz, 0.6 s each with the PHC-second PPS edge at about 0.29 s; all clean. Linearity shown
before (pad 10 -> 20 dB: 9.8 and 10.0 dB). The card's comb runs +18.8 to +18.9 ppm fast in the X310's time (free PHC).
NOT DONE: the A-B comparison (arm B's capacitors failed during the pad handling, 23:52 to 23:55Z); T0 (Bob's meter) owed.
T5, AS REGISTERED (applied in arm A per Deviation 3): the even family's difference between the two halves of each
capture (SDP0 in its two states): +0.06 +- 0.26 dB at 5.3 MHz and +0.16 +- 0.18 dB at 10.3 MHz (6 captures each).
Under 2.0 dB: SHRINKS. September (MadHat, pins into pads, overloaded): +7.1 dB. So at rated pin current on this card,
SDP0's state does NOT move the comb's even family; this supports the reading that September's two-state effect came
from the overloaded drivers. Which half is HIGH is not determined from HF data; the magnitude decides the reading.
T3 (the question): the even family relative to the odd envelope: -35.2 dB at 5.3 MHz and -29.7 dB at 10.3 MHz, the same
in both halves; delta = 1.05 ns and 1.01 ns. The rise between tunes is 5.4 dB against 5.8 for a fixed edge displacement
(a rise/fall-time difference would give 11.5): a fixed displacement of about 1.0 ns. That is about FIVE times the 212 ps
in the calibration paper (MadHat, overloaded, SDP0 LOW) and about five times this card's own overloaded upper-ish
reference (SDP3, about 212 ps on the tinySA). So delta depends strongly on the pin's load configuration: the paper's
number must carry its configuration.
T12 (PPS edge against the comb's edge grid, within each capture): mean +14.8 ns (5.3 MHz) and +1.7 ns (10.3 MHz), scatter
25 to 26 ns per capture (the PPS edge from the notched envelope's peak). For London's coarse time (half a cell, 7.8 us):
more than two orders of magnitude inside. No A-B comparison possible.
T4: odd lines -80.5 and -86.3 dBFS, steady to 0.1 dB; sample peak at most 0.027 of full scale.
