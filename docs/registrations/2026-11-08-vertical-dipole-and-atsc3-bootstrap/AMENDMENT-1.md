# AMENDMENT-1 to REGISTRATION ce3442c8 — add VOR (registered before any vertical-dipole data exists)
Why (Bob, 2026-11-10): take more VOR and ATIS measurements with the new antenna. VOR is HORIZONTALLY polarised (ICAO
Annex 10), unlike NOAA and airport voice, so its natural antenna is the existing horizontal 1.14 m dipole, and the swap
gives VOR a polarisation control in the opposite sense.
## Part 3 — VOR carrier, both polarisations
- Capture: BBG1, 240 kS/s centred on 114.200 MHz (CGT), 20 min on the HORIZONTAL dipole immediately BEFORE Part 1's swap,
  and 20 min on the VERTICAL immediately after Part 1's vertical half. Same gain rule as Part 1. Raw to /dev/shm.
- Level: carrier peak over the local median (2–100 kHz from the peak) at ~1 Hz RBW, per minute, median over the record.
  Prediction (V4): horizontal minus vertical ≥ +6 dB.
- Timing (descriptive, horizontal record only): carrier phase at 10 Hz from a narrow filter on the carrier, standard
  TDEV at τ = 0.1, 1, 10, 30 s. BBG1 runs on its own crystal with no watermark on TimeHat, so this is a BOUND on
  receiver + transmitter + path, reported as such, and compared with the paper's 1.5 ns @0.1 s / 18.2 ns @30 s bound
  only as "tighter or not".
- Recorded beside it: tune readback, gain, ADC peak at the tune, antenna orientation and height, times.
