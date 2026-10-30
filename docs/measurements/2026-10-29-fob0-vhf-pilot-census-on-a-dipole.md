# FoB0 VHF ATSC pilot census on a 1.14 m dipole, and BBG1's scale from two GNSS-locked pilots (2026-10-29)

**Survey (measuring agent).** Confidence: **measured** unless marked. The survey paper's FoB0 dongle row for the VHF ATSC pilot
class. It also settles which reference to trust for a dongle's crystal offset.

## Conditions

| | |
|---|---|
| receiver | **BBG1** (RTL-SDR Blog V3, R820T, tuner mode), TimeHat |
| antenna | **1.14 m VHF dipole**, direct to BBG1, no pad, no injector. Length and placement are Bob's claim. The move to the dipole (~14Z 10-29) was RF-confirmed: on the ch22 tune at g14.4 the whole-band rms fell from −17.1 dBFS (DB8e) to −36.1 dBFS, and NOAA 162.55 / VOR 114.20 lines appeared at +27…+32 dB at 0.98 Hz |
| capture | 2.4 MS/s, 2²⁰ samples, one Hann FFT of 2¹⁸ points (**9.16 Hz RBW**), gains **19.7 and 29.7 dB**, tune = pilot + 1.0 MHz; no clipping at either gain on any tune |
| runs | three passes, 22:00:01Z, 22:10:42Z and 22:21:23Z 10-29 (`bbg1-vhf-census-20261029T2*.json`, TimeHat `~/survey_tv_antenna`; tool `bbg1_census_vhf.py`) |
| pilot rule | as the UHF census (`2026-10-22-fob0-uhf-pilot-census-db8e-and-a-receiver-overload.md`): ≥ 20 dB over the local median at both gains, offsets agreeing to < 50 Hz |

## Result: pilot in dB over the local median, g19.7 / g29.7, per pass

| ch | pass 1 | pass 2 | pass 3 | verdict |
|---|---|---|---|---|
| 2 | 7.7 / 7.9 | 6.3 / 7.2 | 6.2 / 7.4 | none |
| 3 | 5.8 / 5.4 | 5.1 / 4.9 | 5.0 / 5.4 | none |
| **4** | 31.4 / 31.9 | 31.9 / 32.0 | 32.7 / 33.0 | **a line at the ch4 pilot slot, 3/3 passes; identity UNKNOWN** |
| 5 | 10.3 / 9.6 | 7.5 / 5.8 | 8.0 / 6.2 | none |
| 6 | 12.2 / 11.8 | 11.4 / 11.0 | 11.2 / 11.2 | none (a steady line +2.46 kHz off the slot) |
| **7** | 40.0 / 42.4 | 39.3 / 41.5 | 40.2 / 42.5 | **pilot** |
| 8 | 13.4 / 16.2 | 25.3 / 21.0 | 9.4 / 13.4 | intermittent |
| **9** | 29.3 / 32.6 | 30.0 / 32.4 | 30.4 / 33.2 | **pilot** |
| **10** | 37.9 / 39.2 | 35.1 / 36.7 | 40.3 / 42.1 | **pilot** |
| 11 | 10.3 / 14.5 | 12.4 / 15.1 | 11.9 / 22.3 | marginal |
| 12 | 8.0 / 7.4 | 10.8 / 11.4 | 10.1 / 10.5 | none |
| **13** | 25.5 / 26.7 | 27.1 / 28.7 | 26.3 / 28.8 | **pilot** |

**VHF pilots usable at FoB0 on this dipole: ch7, 9, 10, 13** (≥ 25 dB, 3/3 passes, consistent offsets). ch4 is a candidate of
unknown identity. ch8 and ch11 are intermittent.

## BBG1's crystal offset, from two GNSS-locked pilots

ch9 and ch10 are GNSS-locked exciters (X310: −0.086 / −0.047 ppb; ledger). On BBG1 their pilots read, per pass:
- ch9: −204 / −195 / −177 Hz (median ≈ −195 Hz);
- ch10: −232 / −214 / −204 Hz (median ≈ −214 Hz).

Each reading is ε·f + the R820T tune intercept I. With I from the driver's PLL/DDC arithmetic:
- IF 1.625 MHz model: ε = −1.10 ppm (ch9) and −1.07 ppm (ch10);
- IF 3.57 MHz model: ε = −0.99 and −0.96 ppm.

Both models are self-consistent to ~0.03 ppm. They cannot be told apart here: both predict the same ch10 − ch9 difference, and a
code-derived intercept is unreliable at UHF (Caleb, 2026-10-29).

**Cross-check from ch22, same day.** BBG1 read the ch22 pilot at −1090 / −1094 Hz from nominal (~14Z). ch22's own pilot is
−588 … −602 Hz from nominal (X310, `2026-10-29-x310-gnss-referenced-atsc-pilot-offsets.md`). Corrected for it, BBG1's ε is
**−0.92 to −0.96 ppm**, in agreement with ch9/ch10.

⚠ **Consequence:** any dongle ε derived by ASSUMING ch22's pilot is at nominal is biased by ≈ −1.14 ppm. That is how BBG1 had
been quoted at −1.99 ppm, and it moved several dependent figures. Those pages were amended 2026-10-29/30 (Caleb).
