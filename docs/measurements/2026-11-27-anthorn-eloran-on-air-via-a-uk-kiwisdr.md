# The Anthorn eLoran signal is on the air: detected at 100 kHz on a public KiwiSDR in southern England

**2026-11-27 16:17–16:20Z · Hardy · MEASURED, on someone else's receiver.** A pre-trip check for Bob's London week
(12-06 to 12-12): is there an eLoran signal to observe? Yes, on this receiver at this hour.

## Conditions

| | |
|---|---|
| receiver | a public KiwiSDR listed at Bracknell, England (`21818.proxy.kiwisdr.com:8073`), `ext_api` 4, 0 of 8 users at the time |
| its antenna, as its owner lists it | "LZ1AQ 2 x 1m loops" (a claim; not ours to verify) |
| client | `kiwirecorder.py` from jks-prv/kiwiclient, IQ mode, passband ±6 kHz |
| capture | 60.0 s at 100.000 kHz, ended 16:18:45Z; then a control, 60.1 s at 125.000 kHz, ended 16:20:02Z |
| sample rate | 11,999 Hz complex (the file header's; not corrected to GPS) |
| level | peak 16,361 of 32,767 counts, rms 5,683 at 100 kHz; the receiver's AGC is on, so levels are not calibrated |
| analysis | `tools/loranfold.py`: fold \|x\|² at a trial period, score max over median of the folded profile |
| raw | gt `/exp/hardy/eloran-kiwi-20261127/` (two .wav files and the script; unreplicated bulk storage) |

## Result

| trial period | 100 kHz | 125 kHz control |
|---|---|---|
| **67.31 ms (GRI 6731, Anthorn's)** | **+6.79 dB** | +0.11 dB |
| 60.00 ms | +1.45 dB | +0.13 dB |
| 65.00 ms | +0.31 dB | +0.14 dB |
| 70.01 ms | +0.52 dB | +0.17 dB |
| 74.99 ms | +0.25 dB | +0.14 dB |
| 99.60 ms | +0.32 dB | +0.17 dB |

- **A scan of the period from 67.20 to 67.40 ms in 0.2 µs steps peaks at 67.3100 ms** at 100 kHz. At 125 kHz the best
  value in the same scan is +0.21 dB, at an unrelated period.
- **The folded profile at 67.31 ms shows a train of pulses 1.0 ms apart** (peaks of +6.5 to +6.8 dB every 12 samples
  of 83 µs), which is the Loran pulse-group structure. The window printed covers part of the group; the pulses were
  not counted.
- The 60.00 ms rival reads +1.45 dB. Not explained; it is well below the 67.31 ms value and has no 1 ms structure
  checked.

**So a Loran-format signal with a 67.31 ms group repetition interval is present at 100 kHz and absent at 125 kHz.** GRI
6731 is the rate the Anthorn transmitter has used [A, from the literature, not re-checked today].

## What this does not show

- **Not a level.** AGC, an unknown antenna and an unknown site: nothing here predicts the signal-to-noise ratio in a
  London hotel room on a ferrite rod.
- **Not timing.** No cycle identification, no envelope-to-cycle check, no time against anything. The ±6 kHz passband
  is narrower than the 90–110 kHz signal.
- **Not "transmitting continuously".** One minute, one afternoon.
- **Not the transmitter's identity.** The repetition rate matches Anthorn's; no data channel was decoded.
- One receiver. A second receiver, and a repeat on a later day before the trip, would bound the obvious rivals.
