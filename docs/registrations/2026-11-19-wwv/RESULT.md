# 10 MHz source hunt, cut 2: the GNSSDO+ chain, step by step (Bob at the bench, 2026-11-19 00:00-00:20Z)

The lead, MEASURED. RSPduo Tuner 1 50 ohm on the test leg (tee + generator at 1 mVpp behind 50 dB still in), IFGR 40,
2 MS/s read back, tune 10.3007 MHz; three 8 s captures per step, Hann, 0.125 Hz bins; frequencies on the comb's scale
(line10d.py). Geppetto GPSDO and its amplifier off since 11-17 20:33Z throughout. Comb line 313 at -48.4 to -49.3 dBFS
and floor -125.5 to -125.9 dBFS in every capture. Levels in dBFS, three captures each.

| step, time | exactly 10 MHz | line at +28.3 to +30.1 Hz | line at -48.1 to -48.9 Hz |
|---|---|---|---|
| 0 baseline, 00:00Z | -74.8 -74.7 -74.6 | -69.6 -70.0 -71.0 | -87.9 -87.8 -88.0 |
| 1 GNSSDO+ PPS/10 MHz distribution amp powered OFF, 00:07Z | -85.6 -84.6 -87.2 | -78.9 -80.1 -81.7 | -88.4 -87.5 -88.8 |
| 2 GNSSDO+ 10 MHz output terminated at the GNSSDO+, 00:12Z | -93.2 -89.4 -88.9 | -80.0 -81.5 -82.4 | -87.2 -87.0 -87.2 |
| 3 PPS output closed with an open 30 dB pad, 00:16Z | -89.3 -89.2 -89.0 | -80.7 -81.1 -82.3 | -86.3 -87.5 -86.3 |
| 4 GNSSDO+ powered OFF, 00:19Z | -88.2 -96.0 -91.2 | -80.6 -81.5 -82.9 | -87.1 -87.3 -88.0 |

- The amplifier carried most of the exactly-10 MHz line (11 dB) AND 10 dB of the +29 Hz line. Terminating the 10 MHz
  output took a few dB more off the exact line and nothing off the +29 Hz line.
- **With the GNSSDO+ powered off the exactly-10 MHz line is still there**, -88 to -96 dBFS, 30 to 37 dB over the floor,
  still at 0.00 to -0.10 Hz on the comb's scale. It is not the comb's own product: the neighbouring half-grid points
  (m x 16 kHz, m = 617..633 odd) read -109 to -121 dBFS in the same captures (halfgrid.py). So a second GNSS-coherent
  10 MHz source exists in the lab. Not identified. (lab-references records the M600 radiating at exactly n x 10 MHz.)
- The +29 Hz line (+2.9 ppm, wanders about 1 Hz in a minute) lost 10 dB with the amplifier and nothing afterwards. Not
  identified.
- The -48 Hz line did not respond to any step. Presumed the rubidium; not shown.
- bbgld on MadHat stayed LOCKED (own GNSS receiver). DEFECT seen: with no PPS at all on SDP2 the health line
  "extts:gnssdo-pps" prints OK ("0 PPS obs, 0 falling edges").
