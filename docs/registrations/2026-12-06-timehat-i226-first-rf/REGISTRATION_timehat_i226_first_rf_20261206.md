# Registered before any RF read on TimeHat's i226 (Caleb, 2026-12-06, about 12:2xZ). Predictions are PePPAR-Fix's
# (peppar-fix-8f, relayed by Hardy 12:1xZ, written before any measurement); the criteria are mine.
STATE as reported, not proven from RF: i226 (clock_name 54494d45006b), SDP0 = PEROUT 1 Hz armed by sdpout's rule
(start = PHC second + 500 ms), SDP3 = PEROUT 32,000 Hz, PHC free-running at adj exactly 0; pins read 2 0 / 0 0 / 0 0 /
2 1 at 12:08:05Z. Source for the one-line V1 board (comb 1 kOhm + one 15 pF, PPS 560 ohm + 33 pF; jumpers to be OUT).
WHAT A DONGLE CAN AND CANNOT SAY: no timestamps, so nothing about where an edge falls in the PHC second (their defect
"fires half a period from what was requested" is NOT testable here); only presence, shape, and position relative to the
comb's edges.
READS: one RTL dongle through the board's line (chain recorded from Bob), 2.048 MS/s, tuner mode at 30.5 MHz and one
VHF or UHF tune; fold_parity.py --eps scan + fold_assign.py; pps_slot.py with a ONE-SECOND fold (64,000 slots),
validated on constructed data 12:2xZ: no PPS: largest +1.1 dB, next +1.0; a 50 % square: TWO slots 32,000 apart
(+6.7, +4.7); a narrow pulse: ONE slot (+5.4), next +1.0.
R1 COMB PRESENT: the fold's dominant line 20 dB or more over the fold floor at 30.5 MHz, at a fitted rate within
+-40 ppm. If not: no claim about the i226; the chain is checked first.
R2 PPS SHAPE (their prediction: NARROW pulse = their patch is live; 50 % square = the patch was lost in the rebuild):
   SQUARE if two slots 32,000 +- 2 apart both stand 3 dB or more over the median with everything else under 2 dB;
   NARROW if exactly one slot stands so (two edges closer than about 30 us apart fall in one or two ADJACENT slots);
   NOT RESOLVED otherwise. I do not predict which.
R3 SIDEBANDS (their prediction: if igc dithers like igb, sidebands at multiples of 8 kHz at adj 0; clean harmonics would
   mean a finer grid): report the fitted f_m and the ladder's structure as found. At adj exactly 0 this CANNOT separate
   "8 ns tick" from "the adj = 0 special case"; a second read at a nonzero adj is needed and is theirs to allow.
   For reference only, the i210 at adj 0 through a like tap: f_m 7,999.5 Hz, even position -20.4 dB at 30.5 MHz.
