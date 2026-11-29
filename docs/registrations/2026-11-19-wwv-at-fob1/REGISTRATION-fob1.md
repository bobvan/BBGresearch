# WWV at FoB1 on a dongle: registration (Survey; written 2026-11-19T15:08:46Z by gt's clock, before any FoB1 HF capture exists)

Bob's question (via the lead, 2026-11-19): can we get simultaneous WWV measurements at two sites? The lead runs the
captures on NewHat as holder; Survey wrote the scripts (hashes below) and scores on gt.

RECEIVER AND ANTENNA: NESDR2 (NooElec NESDR SMArt v5) in direct sampling, on NewHat, on the attic vertical 1.14 m VHF dipole
(far from resonance at 10 MHz). No gain control. The wired branch is UNVERIFIED for this unit. FoB1's lights: unknown.
Captures: 250 kS/s, tuned 9.990 MHz, unsigned 8-bit I/Q to RAM. Nothing is armed; NewHat's watermark is whatever it is.

STEPS (each decides the next):
0. Branch check: tools/adcsweep.py on NESDR2 alone, both branches, with --control none (the default control is a dongle
   held by another job). LIVE branch = the one with more distinct ADC codes at 10 MHz; if both read 2 codes or fewer at
   10 MHz the attempt STOPS: "NESDR2 shows no live direct-sampling branch on this antenna" (a null, not a verdict on the
   board: the method needs a stimulus).
1. One 35 s look on the live branch. Read for three things only: ADC peak (STOP if at or above 0.99 on either rail in more
   than 1 % of samples: "saturated"); NewHat's comb lines 311 (9.952 MHz) and 313 (10.016 MHz), each PRESENT if at least
   10 dB over the median of the spectrum within +-2 kHz at 1 Hz resolution (they are searched within +-300 Hz of nominal,
   a dongle's crystal being a few ppm); and the strongest line within +-100 Hz of 10 MHz.
2. Matched pieces: six of 35 s from second ~28 at 18:11 to 18:16Z, then 13 s pieces from second ~7 of each minute
   18:19 to 19:03Z (Caleb's FoB0 series is seconds ~9.5 to 18.6). Step 2 runs whatever step 1 shows, unless a STOP.

SCALE: the frequency scale and offset of a capture come from comb lines 309, 311, 313 and 315 that are PRESENT (at least
two needed). With fewer than two, frequencies are reported in the dongle's own frame and said so.

WHAT COUNTS, per 35 s piece, about the strongest line within +-2 Hz of 10 MHz on the comb's scale (or within +-100 Hz of
10 MHz in the dongle's frame if there is no scale):
- TONE TEST, Caleb's v2 rule as he froze it (PREREGISTERED_wwv_identity_v2.md): 2.5 s pieces; a tone is PRESENT in a piece
  if both its sidebands are at least 5 dB over the control level (the median at +-550 and +-650 Hz); PASS iff the scheduled
  tone (600 Hz in odd minutes, 500 Hz in even minutes, per his schedule table; none in his listed no-tone minutes) is
  PRESENT in at least 70 % of the on-pieces (seconds 2.5 to 45) AND any pair is PRESENT in at most 10 % of the off-pieces
  (seconds 47.5 to 60). A piece that holds fewer than 4 on-pieces or 2 off-pieces is "not testable".
- CARRIER: a line at least 10 dB over the median within +-50 Hz, at 1/35 Hz resolution.
VERDICTS for the noon set:
- RECEIVED AT FoB1: the tone test PASSES in at least 4 of the 6 pieces.
- CARRIER ONLY: not RECEIVED, and CARRIER holds in at least 4 of 6. Reported as "a carrier at 10 MHz, not identified",
  never as WWV. (NewHat has its own 10 MHz-coherent hardware; a carrier alone proves nothing.)
- NOT RECEIVED: neither; reported with the bound, the level in dB relative to the floor that a carrier would have needed.
TWO-SITE COMPARISON (only if both sites have a carrier line in at least 20 common minutes of the 18:19 to 19:03Z series):
each site's carrier offset from 10 MHz per minute on its own comb scale; reported as the correlation of the two series, the
number of minutes, and the sd of their difference. If FoB1 has no scale, the comparison is made on first differences
(minute to minute changes), which a constant frame error does not touch, and said so.
TICKS at FoB1: scored by REGISTRATION-tick (NOTES/wwv-20261119, with Amendments 1 to 4) only if RECEIVED; otherwise not
attempted. A tick arrival DIFFERENCE between the sites is never reported in public text.
NOT PUBLISHABLE whatever the outcome: any distance, bearing, delay difference or nearness. Publishable: frequencies,
levels, verdicts.
