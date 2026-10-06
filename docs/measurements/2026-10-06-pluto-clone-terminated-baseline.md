# PlutoSDR clone, terminated baseline: ADC floor at gain 0, front end from ~gain 30; a tune-specific +20 dB floor at 161.000 MHz

**Date** 2026-10-06, 02:38–02:42Z · **host** TimeHat (3 A supply) · **DUT** `pluto-03df67c2` — 'Analog Devices PlutoSDR Rev.B
(Z7010-AD9363A)' clone, serial 03df67c2125326153ed76fca1a4b3e0d26, firmware v0.39-dirty, **range extended to RX 70 MHz–6 GHz**
(U-Boot `attr_val=ad9364`, 02:33Z; outside the AD9363A datasheet's 325 MHz–3.8 GHz) · **input** 50 Ω load on RX; TX LO powered
down · **settings, set and read back** (`tools/plutobase.py`): 3.072 MS/s, RF BW 3.072 MHz, **manual gain** (boots in slow_attack
AGC), xo_correction 40 000 000 (untrimmed) · libiio 0.26 over `usb:` · **status: MEASURED; the baseline record**
(`~/combprove/plutobase-20261006T023916Z.json`, TimeHat).

## Floor by tune and gain (dBFS/Hz; full scale = complex amplitude 1.0 = 2048 counts)

| tune (MHz) | gain 0 | 30 | 50 | 71 | rms LSB at 71 |
|---|---|---|---|---|---|
| 70 | −128.9 | −123.9 | −116.9 | −103.5 | 18.9 |
| 100 | −128.4 | −123.5 | −117.0 | −103.0 | 20.2 |
| **161** | −128.8 | −123.5 | **−108.4** | **−87.1** | **123.6** |
| 301 | −128.7 | −124.6 | −118.6 | −103.1 | 19.8 |
| 521 | −128.7 | −124.8 | −119.3 | −103.7 | 18.9 |
| 915 | −128.7 | −124.8 | −119.5 | −103.5 | 19.1 |
| 2400 | −128.3 | −128.1 | −121.3 | −103.0 | 22.9 (peak 0.226) |

- **Gain 0: the converter floor** (−128.7 dBFS/Hz, 2.4 LSB rms), identical at every tune. The front end's noise takes over between gain
  30 and 50 and lifts the floor smoothly to ≈ −103 dBFS/Hz at gain 71. NF needs a known source (the comb path), as for the dongles.
- **Zero-IF DC term +9 … +17 dB over the floor** at every tune — keep lines of interest off DC (the RTL dongles have no such term).
- **No discrete spur passed the extreme-value gate** at any tune/gain (lines within ~25 kHz of DC at +6 … +11 dB are DC/LO-leakage
  skirts, normal for a zero-IF chip).
- **2.4 GHz, gain 71:** peak 0.226 with an ordinary floor — bursty pickup (Wi-Fi-like) through the board, RX terminated.

## The 161 MHz anomaly is TUNE-specific, not RF

At gain 71: tune **161.000 MHz → 200 LSB rms, broadband +20 dB, no line**; tunes 158 / 160 / **162** / 164 MHz → 20–21 LSB, normal —
and the 160 and 162 MHz captures both CONTAIN 161 MHz. So nothing is arriving at 161 MHz; the Pluto's own synthesizer misbehaves at
that commanded tune, which lies in the newly unlocked range below the AD9363's specified 325 MHz. Only seven tunes were sampled, so
other bad tunes are not excluded. **Rules: do not tune exactly 161.000 MHz; check any tune below 325 MHz for this before trusting it.**
(Unrelated to the 161.96 MHz line every RTL dongle showed on a terminated input tonight.)
