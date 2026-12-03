# Outcome, scored against PREDICTION_mini_testleg_comb_20261203.md (fd67b4a2...), Caleb 2026-12-03 03:11Z

Captures 03:09:32-03:09:48Z, gains 5/5/5, 6 MS/s, converter peak 0.015 / 0.042 / 0.009 of full scale, nothing at the rails.
combverify scores (dB), after resampling to 2.4 MS/s:
  30.5 MHz:  8 +26.6  12.5 +15.5  16 +27.5  25 +17.9  32 +27.5  50 +18.0  64 +27.0  100 +17.8
  91.0 MHz:  8  +8.7  12.5  +4.6  16 +11.3  25  +5.0  32 +11.7  50  +5.6  64  +9.7  100  +8.2
  587  MHz:  8  +1.9  12.5  +1.0  16  +1.8  25  +1.7  32  +1.7  50  +1.4  64  +1.9  100  +2.0

AS REGISTERED: P1 FAILS at all three tunes (best minus the best of 8, 12.5, 25, 50, 100 kHz: +0.9, +2.9, 0.0 dB).
P2 FAILS at 30.5 MHz (32 kHz +27.5 against 64 kHz +27.0: a tie, not a 64 kHz win) and at 91 MHz (32 kHz wins).

POST HOC, labeled, and it is an error in my registration: 8 kHz is a submultiple of 32 kHz (one quarter) and scores
partially by construction, exactly as 16 kHz does; it should not have been listed as a rival. With 8 kHz excluded:
30.5 MHz passes by +9.5 dB (32 kHz against 50 kHz); 91 MHz fails (+3.5 dB against 100 kHz, which scores high there:
the strong FM station's structure is the likely cause, unproven); 587 MHz shows nothing at any spacing (all within
1.0 dB): the comb is not seen there at all.
So: the comb is in the Mini's captures at 30.5 MHz; marginal at 91 MHz; absent at 587 MHz. Whether 587 MHz is the
receiver or the test leg's level at that tune is not known: no other receiver was read on this leg at 587 MHz tonight.

Added after scoring (the lead's note, 03:2xZ): the 30.5 MHz "tie" between 32 and 64 kHz is what the comb SHOULD do at
HF. At n of about 950 the even family is far down (34 dB by the i210's 212 ps), so the lines are 64 kHz apart and both
grids land on them (the line spacing is twice the PEROUT frequency at HF). P2 was a registration that did not
anticipate the physics; it is not evidence against the receiver.
