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
| **519.9998** | +18.4 (sub-gate) / +50.0 / +59.3 | the 520.00 line NANO1 and BBG3 showed on **MadHat**. Seen here on a different host and a different board, so it is environmental (or common to both hosts), not MadHat-borne |
| **161.960** | +41.3 / +37.7 / +27.2 | constant absolute level, like NANO1/BBG3 on MadHat. Environmental on both hosts. Marine VHF ch 25 (161.950) is still the first suspect |
| **518.3086** | — / +28.9 / +37.1 | 0.82 kHz below the ch22 pilot (518.309441). With a load on, leakage of the real pilot is the first suspect, as on NANO1. The offset would be the dongle's crystal at ≈ −1.6 ppm. Not used as a ppm measurement, because the line's identity is the question |
| rasters at 49.6 only | 12 to 31 lines, modal 5–13 kHz | unattributed; no two-host control yet |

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
