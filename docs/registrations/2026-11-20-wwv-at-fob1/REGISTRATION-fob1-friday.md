# WWV at FoB1, Friday 2026-11-20: registration (Survey; written 2026-11-20T03:56:12Z by gt's clock, before any capture of this plan exists)

Bob (via the lead, 2026-11-19 evening): repeat Thursday's WWV work at both sites on Friday, to learn how reproducible it
is. FoB0 repeats its windows on the RSPduo. This registers FoB1. The lead runs the captures on NewHat as holder; Survey
wrote the scripts and scores on gt. Thursday's record: NOTES/wwv-fob1-20261119/ (CARRIER ONLY at noon; a two-site
comparison with little power, for want of a frequency scale at FoB1).

RECEIVER AND ANTENNA: as Thursday. NESDR2 on NewHat, attic vertical 1.14 m VHF dipole, 250 kS/s, one open per piece.
NewHat's watermark does NOT reach this feed by design (Bob); FoB1's lights are unknown.

## What is new: a scale for CHANGES, from a GPS-locked television pilot read on the same dongle

In direct sampling the dongle's frequency error is its 28.8 MHz crystal's (plus a constant truncation). In tuner mode, at a
FIXED tune, the same crystal sets both the local oscillator and the sampling clock, so a broadcast carrier's apparent
frequency changes by (crystal change) x (carrier frequency) and by nothing else. Each window therefore alternates:
- D pieces: direct sampling (Q branch), tuned 9.990 MHz, the 10 MHz carrier at +10 kHz;
- P pieces: tuner mode, gain 29.7 dB, tuned 50 kHz below the ATSC 1.0 pilot of RF channel 10 (192.309441 MHz), 6 s.
  Our own record has that pilot steered to GPS (X310 at FoB0, -0.05 ppb); ch9 (186.309441 MHz) is the alternative.
For each D piece the pilot's apparent frequency is interpolated linearly in time between the P pieces either side, and
    corrected carrier = D carrier offset  -  (pilot offset - pilot offset at the window's first P piece) x (10 MHz / pilot frequency).
Everything so corrected is "on the ch10 pilot's scale" (never "on GPS"), and only CHANGES are meaningful: the tuner's
constant offset and the pilot's own offset leave the absolute value unknown.

## Looks first (Thursday night or before 13:00Z), one at a time, read by the lead and by Survey before the next
(a) 35 s direct at 9.990 MHz: shake-down of wwv_fob1_cap2.py (new hardware code). Read: clean, peak, the 10 MHz line.
(b) 13 s tuner at 192.259441 MHz, 29.7 dB: is the ch10 pilot PRESENT (at least 20 dB over the median within +-5 kHz in
    the average of the piece's 1 s periodograms), and is the converter clipping (rail fraction above 1 %: lower the gain
    by one step and repeat once).
(c) the same for ch9 at 186.259441 MHz.
PILOT CHOICE: ch10 if PRESENT; else ch9 if PRESENT; else NO SCALE: the D pieces run alone, exactly as Thursday, and the
sections "minute to minute" and "time of day" below are NOT made.
THERMAL CHECK (the lead's caution): switching mode changes what the board dissipates. In looks (b)/(c), and in every P
piece of the run, the pilot's frequency in the first half is compared with the second half. If the median first-minus-
second difference over a window exceeds 0.2 ppb (0.04 Hz at 192 MHz) the correction is reported WITH that as its
systematic, and if it exceeds 1 ppb the scale is declared unusable for that window.

## Friday's captures (plan files plan_amch10.txt, plan_noonch10.txt; ch9 variants if ch9 is the pilot)
- Morning: six D of 35 s at 13:19:28 to 13:24:28Z (seconds ~28 to 63), each followed by a P at second 10; then 45 D of
  13 s at second 07 of 14:14 to 14:58Z, with a P at second 30 every minute for 15 minutes and every third minute after.
- Noon: the same at 18:11:28 to 18:16:28Z and 18:21 to 19:04Z (44 D).
- 82 and 81 opens. No 15 MHz at FoB1 (above the converter's Nyquist frequency in direct sampling).
- Stops: the first FAILED piece stops every later piece (no retry; a wedge is Bob's call). A HOLD file skips. Guards as
  in the script. A skipped piece is a lost minute and is counted.

## What counts
1. IDENTITY, per window, on the six 35 s D pieces: as Thursday (REGISTRATION-fob1 with AMENDMENT-fob1-1): RECEIVED iff
   Caleb's tone test passes in at least 4 of 6; CARRIER ONLY iff a carrier is PRESENT (threshold knowing the bins searched)
   in at least 4 of 6; else NOT RECEIVED. Expected from Thursday: CARRIER ONLY, the tones lying under the control level.
   The verdict is reported whatever it is; REPRODUCED means the same verdict as Thursday's noon set in both windows.
2. MINUTE TO MINUTE (needs the scale): FoB1's corrected carrier and FoB0's WWV carrier on the comb's scale (Caleb's series,
   used minutes), over the common minutes of each series; first differences between consecutive common minutes. Reported
   per window: n, the correlation, its permutation p, each site's scatter. With at least 20 pairs:
     CO-WANDERS iff r >= +0.5 and p <= 0.01;   DOES NOT iff r < +0.2 AND FoB1's corrected scatter is at most 0.06 Hz
     (so that a co-wander of FoB0's size could have shown);   otherwise NOT DECIDED.
   Also reported: FoB1's scatter before and after the correction. If the correction does not reduce it, that is said.
3. TIME OF DAY (needs the scale in BOTH windows, and the pilot's reading to bridge them: the P pieces of the two windows are
   at the same tune, so the crystal's change between 13:19Z and 19:04Z is read from the pilot directly): D = mean corrected
   carrier over the noon series minus mean over the morning series, at each site.
     TESTABLE iff |D_FoB0| >= 0.08 Hz.  Then: FOLLOWS WWV iff D_FoB1 has the sign of D_FoB0 and |D_FoB1 - D_FoB0| <= 0.06 Hz;
     STAYS PUT iff |D_FoB1| <= 0.03 Hz (what a carrier made by GNSS-referenced hardware nearby would do);  else NOT DECIDED.
   One pair of windows on one day: a single comparison, reported as such.
4. Thursday's comparison is NOT redone with this scale (there were no P pieces on Thursday).
NOT PUBLISHABLE whatever the outcome: any distance, bearing, delay difference or nearness. Scorer: to be hashed and its
hash sent to the lead BEFORE any Friday D or P sample is read (the looks are read with fob1_score.py --look and a pilot
look added to it, also hashed first).
