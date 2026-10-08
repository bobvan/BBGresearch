# PlutoSDR clone: terminated baseline, then the comb path — NF ≈ 11 dB flat 161–521 MHz, crystal ≈ +17 ppm slow, a bad tune at 161.000 MHz

⚠ **AMENDED 2026-10-06 ~14:35Z (Caleb): the floors on this page read 1.59 dB HIGH.** `plutouhf.py` averaged 96 FFT segments with a MEAN and then divided the median bin by ln 2 — a correction that converts the median of ONE exponential bin to its mean, and is wrong for an average (simulated: +1.59 dB). Subtract 1.59 dB from every floor and NF here: **NF ≈ 9.4 / 9.8 / 9.6 dB** at 161 / 301 / 521 MHz, not 11 / 11.4 / 11.2. Conversions and crystal figures are unaffected. Found while building the X310 version (`2026-10-06-x310-wbx-and-lfrx-terminated-baseline.md`); `plutouhf.py` now takes the median over segments, for which the ln 2 is correct. The dongle tools take a single FFT and were never affected.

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

## Through the comb path (2026-10-06 02:42Z) — same source, pad and levels as the three dongles

SDP0 re-armed 1.25 MHz at 02:42:12Z (USB events had reset the igc again) → 50 cm → pad B → Pluto RX; injected levels from 00:49Z;
manual gain, TX LO off, 3.072 MS/s, tune 300 kHz above each line (161.55 MHz, clear of the bad 161.000 tune); receiver-only control
with SDP0 at 1 Hz (`tools/plutouhf.py`, raw `~/combprove/plutouhf-conv-*.json`, `plutouhf-floor-*.json`).

| | 161.25 MHz | 301.25 MHz | 521.25 MHz |
|---|---|---|---|
| conversion, gain 20 / 40 / 50 / 60 / 71 (dB) | 15.2 / 35.8 / 45.5 / 51.8 / 59.4 | 14.6 / 34.4 / 44.2 / 50.7 / 60.0 | 14.9 / 32.9 / 42.8 / 50.0 / 60.1 |
| best receiver-only floor | −163.1 dBm/Hz (60) | −162.6 (50) | −162.8 (71) |
| **NF** | **≈ 11 dB** → **9.4** (amended) | **≈ 11.4 dB** → **9.8** | **≈ 11.2 dB** → **9.6** |
| line offset → crystal | +2625 Hz → +16.3 ppm | +5250 Hz → +17.4 ppm | +9000 Hz → +17.3 ppm |

- **NF ≈ 11 dB, flat from 161 to 521 MHz** — including 161 MHz, inside the unlocked sub-325 MHz range. Level with the R820T dongles at
  UHF, ≈ 11 dB better than the V4 at VHF; plus 12-bit and up to 56 MHz BW.
- **Conversion flat across frequency** (≈ +60 dB at gain 71) and stepping cleanly with the gain setting — unlike the RTL gain labels.
- **Crystal ≈ +17 ppm (lines arrive HIGH → the 40 MHz XO runs SLOW)**, each ±1 ppm (375 Hz bins). Correctable via `xo_correction`
  → **APPLIED 02:45Z (Bob's go): see below.**
- Floor control: with SDP0 at 1 Hz the high-gain floors fall 1.5–3.5 dB — the comb's own broadband noise contributes slightly through
  this path; NF above is from the receiver-only floors. Gain 0 at 161.25 MHz is void (the line was in the floor).

## xo_correction applied and verified (2026-10-06 02:44–02:51Z, Bob's go)

Sign: lines arrive ≈ 17 ppm HIGH → the Pluto's LO and sample clock run slow → the true crystal is below 40 MHz, and `xo_correction` is
the crystal's TRUE frequency: 40 MHz × (1 − 17.35 ppm) = **39 999 306 Hz** (weighted to the 301/521 MHz readings).
1. **Runtime** (libiio `xo_correction` 40 000 000 → 39 999 306): line offsets **+2625 / +5250 / +9000 Hz → 0 / 0 / −375 Hz** at
   161.25 / 301.25 / 521.25 MHz — within one 375 Hz bin, i.e. **≲ 0.5 ppm** (±1.2 / ±0.6 / ±0.36 ppm per bin), limited by the bins, not
   the correction. Conversion and floor unchanged (±0.05 dB).
2. **Persistent:** `fw_setenv xo_correction 39999306` (U-Boot env); after a reboot (uptime 13.75 s) the driver reports 39 999 306 from
   boot and the 70 MHz–6 GHz range held. Re-verified on all three lines after the reboot: 0 / 0 / −375 Hz.
3. **REVERT:** `fw_setenv xo_correction` (empty) or set 40000000, reboot.

**A retracted aside, and the rule it produced.** After that reboot one capture showed no 161.25 MHz line, and I first read it as the
synthesizer failing to lock in the unlocked range; then ALL lines vanished. Neither was the Pluto. (a) The first capture came right
after a `--align` arm, before the PEROUT's start at the next whole second. (b) The arm itself was **2 s after the igc link came back**
from a Tx-hang reset (21:45:51 → link up 21:45:56 local; arm 02:45:58Z): the PEROUT ran ≥ 3 s, then vanished with **nothing in dmesg**
— consistent with the igc driver finishing its PTP re-init in deferred work after link-up and zeroing TSAUXC under the arm (inference
from timing; mechanism not traced). Re-armed 02:47:44Z, ~2 min after any reset: +66.7 dB steady for 3 min, and all three lines correct.
**Rule: after an igc/igb reset, wait ≥ 30 s past link-up before arming a PEROUT, then re-prove from the RF.** Every earlier re-arm
tonight was minutes after its reset, and all survived.

## Passband with the noise source (2026-10-06 02:52–02:55Z)

Noise source → 30 + 10 + 6 dB → Pluto RX; RF bandwidth = sample rate; manual gain 30 / 45; tunes 100 / 161.55 / 301 / 521 / 915 MHz
/ 2.4 GHz (`tools/plutopassband.py`, raw `~/combprove/plutopassband-on46-*.json`). At gain 45 (well above the converter floor) the
shape is **identical at every tune 100–915 MHz** and depends only on the rate:

| rate | 70–80 % Nyq | 80–90 % | 90–100 % | −3 dB | flat to ~1.3 dB |
|---|---|---|---|---|---|
| 3.072 MS/s | −1.25 | −2.6 | −4.0 | **0.88 Nyq = ±1.35 MHz** | ±1.1 MHz |
| 10 MS/s | −1.45 | −2.85 | −4.3 | **0.86–0.87 = ±4.3 MHz** | ±3.5 MHz |
| 20 MS/s | −1.5 | −3.0 | −4.7 | **0.85–0.86 = ±8.5 MHz** | ±7 MHz |

Tilt < 0.2 dB. Edge behaviour close to the RTL2832's (−3 dB at 0.85–0.88 Nyq) through an entirely different chain (AD9363 analog
filters + FIR), so **on all four receivers the outer 20–30 % of a capture reads low** — mask or correct before comparing levels.
Discarded: gain 30 above ~300 MHz (the source falls with frequency → near the floor → floor-filled edges); **2.4 GHz** (source too
weak; edges come out HIGHER, +5 … +14 dB with tilt — Wi-Fi in the window, not a filter); 20 MS/s at 100/161 MHz gain 45 (peak > 1.0,
clipping on the 20 MHz total; gain 30 gives the shape there and agrees).
