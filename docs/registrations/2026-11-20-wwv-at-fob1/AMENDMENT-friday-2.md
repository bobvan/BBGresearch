# AMENDMENT 2 to REGISTRATION-fob1-friday (Survey, written 2026-11-20T04:01:06Z by gt's clock; after the four looks, before any Friday capture)

WHAT THE LOOKS SHOWED (NESDR2, 03:56 to 03:59Z 2026-11-20; read with fob1 look code and pilot_look.py, both hashed first):
- (a) 10 MHz direct, 35 s: clean, peak 0.561, a line at -1.73 Hz in the dongle's frame, 34 dB over the median. The v2
  capture script works; MemAvailable fell by 18 MB during the piece (the lead's reading).
- (b) RF 10 pilot: PRESENT, 51.6 dB over, peak 0.639, no rail samples.  (c) RF 9: PRESENT, 38.8 dB, peak 0.373.
  (d) RF 26: PRESENT, 34.3 dB, peak 0.161.  PILOT CHOICE by the registered order: RF 10.
- THE THERMAL CHECK FAILS AS REGISTERED: first half minus second half of the pilot piece is +6.8 ppb (RF 10) and +8.5 ppb
  (RF 9), against a 1 ppb limit. Second by second after the open the pilot's apparent frequency falls by 28 ppb in 13 s
  on RF 10 (+18, +14, +10, +7, +4, +2, 0, -2, -4, -5, -7, -8, -9 ppb about its mean), the same shape on RF 9 and RF 26.
  In direct sampling the 10 MHz line falls by 11 ppb in 35 s (+6, +3, +2, +1, -2, -2, -5 ppb in 5 s slices).
  So every open starts a warm-up transient, much larger in tuner mode. [D] This is probably what made Thursday's
  minute-to-minute scatter at FoB1 (0.14 Hz = 14 ppb): a chirp inside each 13 s piece. Not shown.

By the rule as registered the scale would be declared unusable before it is tried. The rule was written blind to the size
and shape of the transient; the looks exist to find such things. It is REPLACED, before any Friday data, by a test of what
the correction actually needs, which is that the transient REPEATS from one open to the next:
1. The pilot is read in a FIXED part of each P piece: from 3.0 s to 6.0 s after the stream's first sample. (The P pieces
   are 6 s; the first 3 s, where the transient is steepest, are not used.)
2. REPEATABILITY TEST, per window, on the 15 consecutive minutes at the start of each series where a P piece follows every
   D piece on a strict one-minute cycle: the first differences of the pilot readings, 1.4826 x MAD.
     USABLE iff that is at most 1.0 ppb (0.19 Hz at the pilot; 0.010 Hz when carried to 10 MHz).
     Otherwise the scale is UNUSABLE for that window: the D pieces are reported alone, as Thursday, and tests 2 and 3 of
     the registration are not made for it.
   The measured figure is reported either way, and carried as the correction's noise.
3. The six identity D pieces are on a different cycle (35 s pieces); their P pieces are reported but NOT used to correct
   anything. Identity needs no scale.
4. TIME OF DAY additionally assumes the transient has the same size in the morning and at noon, though the attic's
   temperature differs. A systematic of 1 ppb (0.010 Hz at 10 MHz) is carried for that, unverified; the verdict limits
   (0.03 and 0.06 Hz) stand.
5. Reported beside every FoB1 frequency from Friday: the chirp inside the D piece, as the difference between its first
   and second halves.
Nothing in the capture script or the plans changes.
