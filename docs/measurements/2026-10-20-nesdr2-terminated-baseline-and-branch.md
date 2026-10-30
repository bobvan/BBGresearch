# NESDR2 (second NESDR SMArt v5): terminated baseline, and the direct-sampling branch is Q

*Caleb, 2026-10-20, TimeHat (FoB0), USB bus 1 port 1. Bob plugged it in on a 50 Ω load (stated), then
fed it the noise source through 30 + 10 + 6 dB (stated). Confidence: measured, conditions below.*

## The receiver

Bob's second NooElec NESDR SMArt v5, the same model as NESDR1. It is the candidate for FoB1's second UHF leg
(`docs/design/fob1-visit-plan-2026-10.md`), characterized at FoB0 first.
- **Serial:** the factory EEPROM serial was **19224654**, unique already, unlike the shared `00000001` the record
  expected. It was rewritten to **NESDR2** at 12:44Z. The original EEPROM is dumped to TimeHat
  `~/bbg/eeprom/nesdr-19224654-orig.bin`.
- **Enumeration:** after a replug it enumerated as `NESDR2` at 12:59Z.
- **Tuner:** librtlsdr reports a Rafael Micro R820T. It prints `[R82XX] PLL not locked!` on each open, which is
  normal for this tuner.
- **Registry:** `rtl-NESDR2`.

## 1. Terminated baseline, tuner mode (12:59–13:00Z)

`tools/birdies.py --serial NESDR2 --mode tuner --gain G --tunes 100e6 162.55e6 519e6`. Settings: 2.4 MS/s,
2²¹ samples, 3 reps, gate +19.2 dB over the window median. Records:
TimeHat `~/birdies/rtl-NESDR2-tuner-g{0,29.7,49.6}-2026-10-20T125*Z.json`.

| gain dB | ADC peak | floor at 100 / 162.55 / 519 MHz (dB) | what the floor is |
|---|---|---|---|
| 0 | 0.0166 | −114.18 / −114.20 / −114.19 | the 8-bit converter |
| 29.7 | 0.023–0.028 | −112.94 / −112.36 / −112.75 | still the converter |
| 49.6 | 0.058–0.112 | −106.06 / −101.83 / −102.77 | the front end |

This is the same shape as NANO1, BBG3 and NESDR1: a terminated RTL dongle's floor is quantization until the top of
the gain table.

### Lines, sorted by attribution

| line (MHz) | +dB over floor, g0 / 29.7 / 49.6 | reads as |
|---|---|---|
| **518.400** | — / — / +58.2 | 18 × 28.8 MHz, the crystal. Seen on every R820T board so far |
| **100.800** | — / +35.7 / +48.1 | 7 × 14.4 MHz, the crystal's half-harmonic |
| **519.9998** | +18.4 (sub-gate) / +50.0 / +59.3 | ~~**not this dongle's crystal and not off-air: a third clock**~~ ⚠ *corrected 2026-10-29: an external line at 520.000 MHz to within ~+7 Hz, not a third clock; see* ***Which clock, corrected***. (see *Which clock*, below). The 520.00 line NANO1 and BBG3 showed on MadHat; now on a second host and board |
| **161.960** | +41.3 / +37.7 / +27.2 | **most likely internal** (see *Which clock*): the same frequency to one 1.14 Hz bin across 77 min, with a load and then the noise source on the connector. Seen on NANO1/BBG3 on MadHat too |
| **518.3086** | — / +28.9 / +37.1 | 0.82 kHz below the ch22 pilot (518.309441). With a load on, leakage of the real pilot is the first suspect, as on NANO1. The offset would be the dongle's crystal at ≈ −1.6 ppm. Not used as a ppm measurement, because the line's identity is the question |
| 519.9977 | — / +27.2 / +36.7 | a companion 2.33 kHz below the 520.00 line, the same clock |
| rasters at 49.6 only | 12 to 31 lines, modal 5–13 kHz | unattributed; no two-host control yet |

### Which clock: the offset test (Survey's, 2026-10-20)

*Corrected the same day:* an earlier version of this page called 520.00 and 161.96 "environmental". That word reads as
off-air, and with a load on, neither line is antenna-borne. A line seen through a load is either internal (a dongle
synthesizer or clock product) or local radiated pickup into the dongle or its USB lead.

**The test.** A product of NESDR2's own crystal reads at its NOMINAL frequency in NESDR2's spectrum, because the scale
error cancels. Only the tune's additive residual remains. An external line reads offset by −ε·f. Two numbers set the
scale, from 2²¹-point peak bins (1.14 Hz):
- **The tune residual at the 519 MHz tune is −32.0 Hz.** It comes from the crystal harmonic 18 × 28.8 = 518.4 MHz,
  read at 518,399,967.96 Hz in all four captures 12:59–14:16Z. At the 100 MHz tune it is −23.7 Hz, from 100.8 MHz.
- **NESDR2's ε ≈ −1.52 ppm.** The ch22 pilot line reads −821 to −824 Hz from 518.309441 MHz, or −789 Hz net of the
  residual. That assumes the line IS the pilot, which is the likeliest reading but not proven.

| line | read offset from the round number | net of the tune residual | crystal product predicts | external at the round number predicts | verdict |
|---|---|---|---|---|---|
| 520.000 | −201.8 to −213.2 Hz (drifts +11 Hz over 77 min) | **−170 to −181 Hz** | 0, and constant | −791 Hz | **neither: a third clock.** At the round number +0.61 kHz (≈ +1.2 ppm), drifting. 520 = 20 × 26 MHz, and 26 MHz is a common TCXO frequency (GNSS modules, Wi-Fi). That is a hypothesis [A], not an identification |
| 161.960 | +20.4 Hz, the same bin in every capture | unknown: no internal reference line in the 162.55 window. Residuals at the other tunes are 24–32 Hz | ≈ 0 ± ~50 | −246 Hz | **internal, most likely [D]**: +20 Hz sits within the residual's range and 266 Hz from the external prediction. Not a crystal harmonic (161.96 / 28.8 = 5.624), so the tuner's synthesizer is the first suspect |

**Same line, two hosts (Survey's discriminator 1).** These are MadHat's terminated records at the same 519 MHz tune
(`~/birdies/rtl-{BBG3,NANO1}-tuner-*`). The 518.4 crystal harmonic reads −32.0 Hz on all three boards, so the tune
residual is the same deterministic −32 Hz everywhere.

| board, host, UTC | 520 line, net of residual | that board's ε | true frequency |
|---|---|---|---|
| NESDR2, TimeHat, 10-20 12:59Z | −181 Hz | −1.52 ppm (pilot line, −789 Hz net) | **520.000610 MHz** |
| NANO1, MadHat, 10-04 00:04Z | +259 to +264 Hz | −0.67 ppm (pilot line, −348 Hz net) | **520.000608 MHz** |
| BBG3, MadHat, 10-03 22:40Z | +19 to +44 Hz | not pilot-derived in that record (no pilot line); the V4's TCXO is quoted at ≈ 0.1 ppm | ≈ 520.00008 MHz **if** ε ≈ +0.1 ppm |

⚠ *Sign convention:* ε in this table is the **read offset**: negative means the dongle reads an external line low. bbgld and contobs write the opposite sign, eps = −(f_meas − f_nom)/f. So NANO1's −0.67 ppm here is +0.67 ppm in bbgld's convention. That is consistent with bbgld's pn511 eps_ppb of **+527.9 ppb** at 2026-10-21 00:01Z, a 0.14 ppm move in 17 days on a 0.5 ppm TCXO.

NANO1 and NESDR2 put the line at **the same true frequency to ~2 Hz, 16 days apart, on two hosts with two different
crystals**. That is what one source both can hear predicts, and it is not what a per-host source predicts [D]. It rests
on both pilot-line identities. BBG3 disagrees by ~530 Hz unless its ε is ≈ −1.0 ppm, which that record cannot check.
So BBG3 is unresolved, not a contradiction. Discriminator 2 (a GNSS receiver's logged clkD) is parked: the line is a
mask candidate whatever its source, so identifying it changes no decision (Bob's sizing rule).

### Which clock, corrected (2026-10-29): there is no third clock

⚠ **The two tables above WITHDRAWN.** Every ε in them came from the ch22 pilot, taken to be at nominal. It is not. The
X310 on the GNSSDO+ reads it at **−601.97 Hz, −1.161 ppm** (Survey, 2026-10-29), in line with −588 Hz (X310) and
−595.55 Hz (a dongle against the comb) a month earlier. So every pilot-derived ε above is biased by −1.16 ppm:

| board | ε as published | ε net of ch22's own offset | 520 line, net of residual | true offset from 520.000000 MHz |
|---|---|---|---|---|
| NESDR2 | −1.52 ppm | **−0.36 ppm** | −181 Hz | **+6.6 Hz** |
| NANO1 | −0.67 ppm | **+0.49 ppm** (agrees in sign and size with bbgld's eps +527.9 ppb; the *sign-convention* note above had it backwards) | +261.5 Hz | **+6.7 Hz** |
| BBG3 | not pilot-derived | — | +19 to +44 Hz | agrees to ~25 Hz if its ε ≈ +0.05 ppm, inside the V4 TCXO's quoted ≈ 0.1 ppm |

- **The "external at the round number" column now fits:** it predicts −188 Hz on NESDR2, against −170 to −181 measured.
  The "third clock" verdict came only from the bias. The +0.61 kHz (+1.2 ppm) offset and the 26 MHz TCXO hypothesis are
  both **withdrawn**.
- **The two-host agreement survives, and now it agrees with the round number:** NESDR2 and NANO1 put the line at
  520.000007 MHz to 0.1 Hz. Read as an error, +6.7 Hz is +13 ppb. It is not separated from zero by anything on this page,
  because the residual and pilot lines themselves carry a few Hz.
- **Survey's reading [D]: a harmonic of a 10 MHz reference** (520 = 52 × 10 MHz), the likeliest source on a bench full of
  10 MHz distribution. The cheap test is its siblings at 510.000 and 530.000 MHz. **The retained records cannot run it:**
  the 519 window spans only 517.8–520.2 MHz. It is **OPEN**, and needs a terminated capture at those tunes.
- **What it does not change:** 520.000 MHz is still a mask candidate inside ch22 on any R820T unit, whatever its source.
- **The error, for the record:** I took the ch22 pilot as a frequency reference because it was the strongest line in
  channel. Strength is not stability, the survey's founding distinction, and two readings sharing a bias agree perfectly.

**Why it matters (Survey):** 520.00 sits inside ch22 (518–524 MHz), the survey's pilot channel. A fixed line there
affects any in-channel floor or comb read at 519. It is now on three boards and two hosts, so it is a **mask
candidate** for ch22 work on any R820T unit. It has not yet been checked on BBG0/NESDR1-class units under a load.

## 2. Direct-sampling branch: Q (`direct=2`), with a stimulus (14:15Z)

`tools/adcsweep.py --serial NESDR2 --control none`, 2.048 MS/s, 1 s per point, pins read `2 0 0 0`.
**On the 50 Ω load (13:00Z) both branches read the stuck signature** (1 code / 0.71 LSB / peak 0.0055 from 2 MHz
up). That is a **null, as pre-registered**: a terminated direct-sampling input has no gain stage, so this method
cannot separate wired from unwired (`adcsweep.py`, method limit of 2026-10-05). The verdict comes from the
stimulated sweep.

Stimulus: the BG7TBL-style broadband noise source (`docs/reference/lab-instruments.md`) on its wall adapter →
30 + 10 + 6 dB → NESDR2. This is the same 46 dB composition BBG2 used on 10-06.

| tune MHz | `direct=1` codes / rms LSB / peak | `direct=2` codes / rms LSB / peak |
|---|---|---|
| 0.5 | 3 / 1.69 / 0.0200 | 191 / 87.0 / **1.414** |
| 1.0 | 2 / 0.72 / 0.0124 | 191 / 99.3 / **1.414** |
| 2.0 | 1 / 0.71 / 0.0055 | 191 / 102.2 / **1.414** |
| 3.0 | 1 / 0.71 / 0.0055 | 191 / 80.7 / **1.414** |
| 5.0 | 1 / 0.71 / 0.0055 | 191 / 42.4 / 1.318 |
| 7.0 | 1 / 0.71 / 0.0055 | 133 / 27.5 / 1.068 |
| 10.0 | 1 / 0.71 / 0.0055 | 98 / 19.0 / 0.570 |
| 12.0 | 1 / 0.71 / 0.0055 | 87 / 16.8 / 0.533 |
| 14.0 | 1 / 0.71 / 0.0055 | 98 / 15.9 / 0.610 |

1. **Q is wired and I is not, the same as NESDR1** (`2026-09-27-nesdr1-wired-branch-is-Q.md`). The I branch stays
   stuck with the same stimulus on the connector, so its stuck reading is now a measurement and not a null.
2. **Through 46 dB the Q branch RAILS at 0.5–3 MHz** (peak 1.414 means both converters are clipped), and is near
   the rails to 7 MHz. BBG2 through the same 46 dB peaked at ≤ 0.66 (10-06). So NESDR2's direct-sampling input is
   much hotter than a Blog V3's at MF/HF. That fits NESDR1's "hotter than BBG0 at MF" and the vendor's "up to
   15 dB better HF". The rms values at 0.5–3 MHz are values from a clipped stream. **They are not levels**, and no
   response curve is drawn from them. A level comparison needs ≥ 10 dB more pad.

## 3. Tuner path with the stimulus (14:16Z)

Same source and pad. `birdies.py` at gains 0 and 14.4. Records:
`~/birdies/rtl-NESDR2-tuner-g{0,14.4}-2026-10-20T1416*Z.json`.

| gain dB | ADC peak | floor at 100 / 162.55 / 519 MHz (dB) | vs terminated |
|---|---|---|---|
| 0 | 0.020–0.023 | −113.27 / −113.10 / −113.91 | +0.9 / +1.1 / +0.3 (still converter-limited) |
| 14.4 | 0.078–0.154 | −99.15 / −98.65 / −103.54 | ≥ +13 dB over the terminated g29.7 floor |

The tuner path is live at all three tunes, and nothing clips at ≤ 14.4 dB gain. The 519 MHz floor sits ~5 dB below
100/162.55 MHz. That gap **cannot be attributed between the source's own slope and the receiver** (uncalibrated
source, sloped outcome: `noise-source-what-it-can-and-cannot-settle.md`), so no response claim is made from it.

## Not done, and why

- **The same-feed comparison with BBG1, and the LO-leak test** are waiting until booster out 2 can be reached. The
  LO-leak test was designed with Survey: BBG1 fingerprinted A / B-idle / B-streaming, with NESDR2's LO placed in
  BBG1's 519 MHz window and an identity retune of +100 kHz. BBG1's "A" fingerprint is taken: 13:03Z, outs 2/3
  open, `~/birdies/rtl-BBG1-tuner-g{0,29.7}-2026-10-20T1303*Z.json`.
- **A two-host control for the 49.6 rasters** has not been run.
- **The crystal ppm** should come from an off-air pilot with an antenna, not from the leak line.
