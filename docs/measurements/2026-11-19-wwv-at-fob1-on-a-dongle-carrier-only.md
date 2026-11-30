# WWV at FoB1 on a dongle and a VHF dipole: a 10 MHz carrier in every capture, not identified; and a way to give a dongle a frequency scale

**MEASURED** 2026-11-19 and 2026-11-20 at FoB1. Author: Survey; the lead ran the captures on NewHat. Bob asked whether WWV
could be measured at two sites at once. Rules were registered before each day's captures and amended before the data they
govern were read (`docs/registrations/2026-11-19-wwv-at-fob1/`, `docs/registrations/2026-11-20-wwv-at-fob1/`, with hashes, scorers and result notes). FoB0's
side of both days is Caleb's ([11-19](2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md),
[11-20](2026-11-20-wwv-second-day-with-a-dongle-beside-the-rspduo.md)). Not used in the survey paper (Bob, 11-20: the
paper reports what a reasonable antenna receives).

## Setup

| | |
|---|---|
| receiver | NESDR2 (NooElec NESDR SMArt v5), direct sampling on the Q branch (verified live at 10 MHz with the antenna as stimulus), 250 kS/s tuned 9.990 MHz, one open per capture |
| antenna | the attic vertical 1.14 m VHF dipole: far from resonance at 10 MHz |
| reference | NONE in the capture. NewHat's watermark is not coupled into this feed (Bob); comb lines 309 to 315 were absent at 10 MHz (1.8 to 2.3 dB against 10 needed). So no frequency scale and no second |
| captures | 11-19: one look, five 35 s pieces at 18:11 to 18:16Z, 45 pieces of 13 s at 18:19 to 19:03Z. 11-20: the same in two windows (13:19 and 14:14Z; 18:11 and 18:21Z), each 10 MHz piece followed by a 6 s tuner-mode piece on the RF 10 pilot |
| lights at FoB1 | unknown |

One 35 s piece in each identity set was skipped by the capture script's memory guard. The lead's sampler showed the cause:
NewHat has 2 GB, and bbgld's PN511 decoder takes 500 to 660 MB about every five minutes.

## Results

**1. A carrier at 10 MHz in every capture; never identified.** Present in 15 of 15 identity pieces and 133 of 134 series
pieces, 23 to 37 dB over the median. Caleb's tone rule failed in all 15 identity pieces: verdict CARRIER ONLY in all three
windows. The tone test could not have passed: its control level was −79 to −80 dBFS and the carrier −68 to −76 dBFS, while
WWV's tones sit about 14 dB under its carrier (FoB0), which puts them 3 to 11 dB under the control here. A bare 10 MHz
carrier is not WWV.

**2. More than one carrier.** A resolved look at the 35 s pieces (registered for the 11-20 noon set, post hoc for the
morning) finds a second component in 10 of 10: 0.9 to 1.45 Hz above the strongest line in the morning, and two or three
within 0.12 to 0.49 Hz of it at noon, 3 to 20 dB down. FoB0 shows a component about 1.3 Hz above WWV's carrier in the
morning too (Caleb, on the comb's scale), so this is off-air and not local to either site.

**3. A frequency scale for a dongle without a watermark.** In direct sampling the dongle's frequency error is its
28.8 MHz crystal's. The same crystal was read on the same dongle in tuner mode from the RF 10 pilot (192.309441 MHz,
steered to GPS; 52 to 54 dB over the floor at FoB1), at 0.19 Hz per ppb, and applied to the 10 MHz pieces.
- **Every open starts a warm-up transient.** The pilot's apparent frequency falls by 28 ppb in the 13 s after an open in
  tuner mode, and the 10 MHz line by 11 ppb in 35 s in direct sampling. The pilot is therefore read in a fixed part of
  each piece (3.0 to 6.0 s).
- **On a strict one-minute cycle the transient repeats.** One pilot reading is good to 0.39 ppb (morning) and 0.34 ppb
  (noon), measured on second differences. The morning set FAILED the test first registered (first differences, 2.33 ppb
  against 1.0), because the dongle was still settling over the first ten minutes of the cycle; the test was amended
  for noon only, and the morning's verdict stands as scored.
- **So the dongle's clock is not what moves the 10 MHz line.** The strongest-line pick scatters by 0.14 to 0.17 Hz from
  minute to minute; the crystal allows 0.004 Hz and the chirp inside a piece 0.012 Hz. (On 11-19 I attributed that scatter
  to the crystal; that was wrong.) The pick hops among the several carriers.

**4. Two-site comparison: not decided.** Minute-to-minute changes of FoB1's strongest line against FoB0's WWV carrier:
r = −0.04 over 24 pairs on 11-19 (no scale), −0.08 over 22 pairs on 11-20 at noon (pilot-scaled). With the pick hopping,
the test has little power.

**5. Morning to noon (POST HOC).** On the RF 10 pilot's scale FoB1's strongest line changed by −0.31 Hz between the
morning and noon series of 11-20 (−0.26 on medians; the pilot removed a 34 ppb change of the crystal). FoB0's WWV carrier
changed by −0.20 Hz on the comb's scale. By the registered limits that is neither "follows" nor "stays put". It is ten
times what a carrier made by GNSS-referenced equipment at the site could move on that scale, and has the sign and about
the size of WWV's change.

## Bounds

- Reception only, in the dongle's own frame except where the pilot's scale is named, and then only for changes: the
  tuner's constant offset and the pilot's own offset leave the absolute value unknown.
- The pilot-scale method assumes the warm-up transient has the same size morning and noon; the attic's temperature
  differs. A systematic of 1 ppb (0.010 Hz at 10 MHz) was carried for it, unverified.
- 15 MHz was not tried: it is above the 14.4 MHz Nyquist limit of a converter sampling at 28.8 MS/s.

## What would decide it

NewHat's watermark coupled into a feed that hears 10 MHz (a scale and a second for each component), or an antenna about
15 dB better at 10 MHz (the tones). One long open per window, with the mode switched on the open device, would remove the
warm-up transient.
