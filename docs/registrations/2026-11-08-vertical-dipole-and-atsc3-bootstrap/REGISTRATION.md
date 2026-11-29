# Vertical VHF dipole: NOAA and airport voice channels, horizontal vs vertical. Registered BEFORE the antenna arrives.
Why (Bob, 2026-11-06): both NOAA Weather Radio and aviation VHF are vertically polarised. Our 1.14 m VHF dipole on BBG1
(TimeHat) has been horizontal, so every NOAA and ATIS result so far carries an unknown cross-polarisation loss. The
KWO39 question: it is strong at FoB1 on a vertical whip and weak at FoB0.
## Part 1 — A/B level, same session (scored)
- Capture: BBG1, 240 kS/s at 162.475 MHz (all seven NOAA channels), 10 min on the HORIZONTAL dipole. Then Bob swaps in the
  vertical dipole on the same cable and the same mast position as far as practical, and we take 10 min on the VERTICAL.
  Same gain throughout (19.7 dB unless the first 2 s clips, in which case the highest clean step, held for both).
- Per channel, P = 10·log10(mean PSD in ±7.5 kHz of the channel / median PSD of the band with every ±10 kHz channel
  window excluded), Welch 1024 points; per-minute values, median over the 10 min. Gain G = P_vertical − P_horizontal.
- Predictions:
  - (V1) KWO39 162.550: G ≥ +10 dB.
  - (V2) the median G over the channels with P_horizontal ≥ 3 dB is ≥ +6 dB.
  - (V3, control) the band median itself moves by less than 3 dB, so G is not a floor change.
  - Each prediction is CONFIRMED or NOT, separately.
- Recorded beside it: both antennas' heights and orientations, cable, time of each half, ADC headroom.
## Part 2 — the frozen rules, re-run on the vertical dipole (scored by the tools as frozen, unchanged)
- NOAA: `tools/noaapauses.py` (frozen 490331ca) on a 90-min record of 162.425 MHz (KZZ81), as on 11-04, plus AMENDMENT-1's
  verbatim-loop read. Prediction: the clean-block fraction rises above the 11-04 horizontal value (stated in that RESULT);
  P1 and the pause-length results reproduce.
- Airport voice: `tools/airbandcarriers5.py` (frozen 12b7c2cf, v5a) for one night, same tunes and gain as v5a.
  Predictions: DPA 132.075 OBSERVED (it failed on the horizontal dipole); ORD 135.400 OBSERVED (a near miss, p 1.7e-4, then).
## Order and hardware
Part 1 first, because it needs the swap. Part 2 on the vertical. BBG1 under radiolock; raw to /dev/shm only (SD write
budget). The swap is a change notice (antenna on BBG1's feed).
