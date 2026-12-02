# FROZEN before any look at the board's output: the predictions for arm B (Caleb, 2026-12-02)

Frozen now because a first look on a spectrum analyzer comes before the A-B-A on the test leg. Only what PREDICTS arm B
is frozen here. The receivers, pads and usability thresholds (U1 to U4) of DRAFT_REGISTRATION_clockmatrix_comb.md freeze
later, when the output's connector, standard and level are known; nothing in this file may be changed by them.
Properties only: how the board makes its output is not described.

## Predictions
- P1 (B1, 31,250 Hz, an even division with 50 % duty): delta near zero. The even harmonics are at least 30 dB under the
  odd ones at every tune.
- P2 (B2, 32,000 Hz, an odd division): one edge is displaced from the half-period point by delta = 1.0 ns (the lead's
  derivation from PePPAR-Fix's properties; the i210's delta is 0.212 ns). By even/odd = |tan(pi delta f)|, the even
  family relative to the odd is: -30.1 dB at 10 MHz; -10.7 dB at 90 MHz; -5.9 dB at 150 MHz; 0.0 dB at 250 MHz;
  +5.9 dB at 350 MHz; +24.5 dB at 519 MHz, the odd family nulling at 500 MHz. Families are by ABSOLUTE harmonic number
  of the comb frequency.
- P3 (both): the edges sit on a grid that the comb's period is a whole number of, so there is NO sideband ladder: no
  discrete line within 16 kHz of a comb line stronger than 30 dB under that line, at any tune from 90 to 350 MHz. (The
  i210's ladder there is within a few dB of its lines.)
- NOT EXPECTED, stated so it can be recognised: delta = 0 at 32,000 Hz (P2 fails with the evens absent), which would
  mean the output uses both edges of its source.

## The first look: a tinySA Ultra, what it can decide and what it cannot
- Decides P2 and P3 at 90, 150, 250 and 350 MHz: span a few hundred kHz around a comb line at each, RBW 1 kHz or
  less, a DC block and at least 20 dB of pad until the output's standard is known. A split is READ only where the WEAKER
  family clears the analyzer's floor by 10 dB; elsewhere it is reported as a bound.
- P2 PASSES the look if the measured split is within 3 dB of the table at every tune where it can be read, and at
  least two of the four can be read. Otherwise P2 has failed the look, and the delta that fits is reported.
- Cannot decide: 10 MHz (the weak family 30 dB down is expected under the floor) and 519 MHz (a 32 kHz square's lines
  near the floor through a safe pad). Those wait for a receiver, in the A-B-A.
- P1 at the look: evens not seen is reported with its bound in dB; evens seen within 30 dB of the odds is a failure.
- Control, taken first: the same spans with the source end on a 50 ohm load (the analyzer's own spurs), and one span on
  a source known to be clean if one is at hand, so that a line the analyzer makes is not charged to the board.
- A look is a look: it settles P1 to P3 where it can and nothing about USABLE, which needs the receivers.
