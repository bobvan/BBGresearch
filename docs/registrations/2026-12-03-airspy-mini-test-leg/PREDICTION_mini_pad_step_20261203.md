# Written before the pad step (Caleb, 2026-12-03 03:36Z): MadHat's comb pad 13 dB -> 3 dB for about 15 minutes

Bob removes the 10 dB pad from the comb's 13 dB (10 + 2 + 1, ahead of the watermark combiner, so ahead of split W):
every receiver on both legs sees it. The Airspy Mini on the test leg, gains 5/5/5, 6 MS/s, 1 s at 30.5, 91 and 587 MHz:
BEFORE (taken after this file is hashed), AFTER (pad out), and RESTORED (30.5 MHz, pad back).
Analysis: pad_step_analysis.py (hashed beside this file): comb line level at 30.5 MHz as the median over about 80 odd
harmonics of the maximum within +-1 kHz of each; detection by combverify with the rule "SEEN = best is 32 or 64 kHz AND
it beats each of 12.5, 25, 50 and 100 kHz by 6 dB" (8 and 16 kHz are submultiples, not rivals: the registration error
of 03:09Z corrected BEFORE this look).

S1 LINEARITY (must hold, or the UHF reading is void): at 30.5 MHz the line median rises 10 dB +-1.5 dB from BEFORE to
AFTER and returns within 1.5 dB of BEFORE when RESTORED. Less than 8.5 dB of rise = something limits (receiver or chain).
The converter's own peak is read in every capture; any sample at the rails voids that capture.
S2 AT 587 MHz: BEFORE: not seen (as at 03:09Z). AFTER: I EXPECT SEEN, without a number behind it: BBG2 sees this comb at
ch33 on MadHat's leg at 13 dB, and the test leg's port is about 6 dB further down; 10 dB more should cross the Mini's
threshold if the Mini hears UHF combs at all. Readings:
  - not seen BEFORE, SEEN AFTER: the comb was below this receiver's detection at 13 dB on this leg: a LEVEL, not a
    blindness of the receiver.
  - not seen AFTER either: the leg carries very little comb at 587 MHz, or the Mini misses it: still not separated.
  - seen BEFORE: the 03:09Z result does not reproduce; reported as such.
91 MHz: reported by the same rule; the FM station near 90.9 MHz may decide it; no prediction.
The line-median figure at 587 MHz is NOT a line level: above HF the received lines are displaced from the n x 32,000 Hz
grid (the sideband displacement), so a +-1 kHz window reads noise there. Only detection is scored at 587 MHz.
