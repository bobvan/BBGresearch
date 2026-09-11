# One on-air carrier, measured three ways

**2026-09-10, MadHat.** An FM-band carrier at 98.4859 MHz, captured simultaneously by an
X310 and an RTL-SDR sharing one injected comb, and measured three ways: the dongle
disciplined by the comb, the X310 disciplined by the same comb, and the X310 on its own
GPS-locked reference as the truth.

## Why frequency and not absolute time

The RTL-SDR has no hardware timestamps, and the comb fixes delay only modulo 10 µs — which
at 98 MHz holds about 980 carrier cycles, so carrier phase cannot be pinned. **Frequency
needs no epoch, only a correct rate**, and a correct rate is exactly what the comb supplies.
Captures are simultaneous, so the transmitter's own drift is common-mode and cancels between
receivers. Absolute-time comparison waits on the PPS.

## Conditions

| | |
|---|---|
| carrier | 98.4859 MHz, FM band, 35–49 dB SNR in both receivers |
| comb | i226 PHC, PEROUT SDP1, 50 kHz square; 22/22 lines in both receivers |
| X310 | ch0 RX2, **gain 22 dB**, 2.409639 MS/s, external 10 MHz + PPS from M600 |
| RTL-SDR | RTL2832U + R820T, 2.4 MS/s, gain 40.2 dB, AGC off, `rtl_sdr` capture |
| per trial | 0.5 s simultaneous, 8 trials |

## Result

| | method | mean carrier | sd |
|---|---|---|---|
| **3** | X310 refclock (GPS-locked) — truth | 98.485931 MHz | 0.21 Hz |
| **2** | X310 comb-calibrated | 98.485944 MHz | 0.46 Hz |
| **1** | RTL-SDR comb-calibrated | 98.485939 MHz | 0.19 Hz |
| — | RTL-SDR raw, no comb | 98.485834 MHz | 1.79 Hz |

Receiver-to-receiver, per trial, on the same carrier at the same instant:

| | offset | scatter |
|---|---|---|
| uncalibrated | **−97.03 Hz** (−0.985 ppm) | 1.84 Hz |
| comb-corrected | **+8.89 Hz** (+0.090 ppm) | **0.30 Hz** |

**The comb removes 97 Hz of the dongle's error and leaves 9 Hz, with 0.30 Hz
repeatability** — 0.003 ppm at 98.5 MHz.

## The residual is the PHC readback's own error, not the method's

The leftover offset is systematic and appears in *both* comb-calibrated numbers:
+13.22 Hz for the X310 (whose clock is GPS-locked, so its true error is zero) and +8.89 Hz
for the dongle. Expressed as a clock error the comb implies **+0.134 ppm for the X310**,
which must be wrong — and it matches the discrepancy already on record between what the PHC
frequency readback reports (+11.113 ppm) and how the comb actually behaves (+10.979 ppm
here; 10.90–10.93 µs/s measured directly on 2026-09-10).

So the error budget separates cleanly:

- **Precision** — 0.30 Hz per 0.5 s measurement, i.e. 0.003 ppm. This is the comb method.
- **Accuracy** — limited to ~0.13 ppm by trusting the PHC readback for the comb's own rate.
  Calibrating the comb's actual rate against any GPS-locked receiver removes it.

The dongle's own TCXO error comes out at **+1.075 ppm**, consistent with the +1.20 ppm on
record for this hardware.

## Two method notes that mattered

**Estimate the comb scale over the whole span, not adjacent pairs.** Taking
`median(diff(line positions))` uses pairs spanning 100 kHz each; a least-squares fit of
measured against nominal line frequency spans the full 2.2 MHz — about 22× the leverage.
The change cut per-measurement scatter from **20.5 Hz to 0.30 Hz**, roughly 70×, and it
was the difference between "the comb fixes the offset but adds noise" and a usable result.

**Lock the carrier, do not take the strongest.** Picking the strongest line compared
*different FM stations* between receivers as programme content changed, and a ±20 kHz
window still let the dongle hop to a neighbour 15 kHz away. ±3 kHz fixed it.

Also: at full gain (37.5 dB) the X310's carrier SNR fell to 14–23 dB and its comb lines to
11 of 22 — front-end compression in the FM band. At 22 dB both recovered fully.

## Open

The X310 **loses the comb entirely at 180 MHz** (median 11.7 dB with the comb on against
12.1 dB off) while the RTL-SDR still sees it at 31 dB there. Unexplained, and it blocks
using the VHF ATSC pilots — which are GPS-referenced and far better references than an FM
carrier — for this comparison.
