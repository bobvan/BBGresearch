# NOAA Weather Radio, 90 minutes continuous: the carrier is clean 25 % of the time in runs of about 0.3 s; the pause mechanism narrowly not confirmed, no loop-period repeat shown

**MEASURED** 2026-11-04, 03:22:59Z + 5400 s, FoB0. Author: Survey. Registered: the analysis tool `tools/noaapauses.py`
(490331ca) was frozen at 03:22:36Z, before the capture. AMENDMENT-1 (3843badc, from Caleb's review) changed how one test is
read; it was registered at 03:27:40Z, during the capture and before the record was read. Files and hashes are in
`docs/registrations/2026-11-04-noaa-pauses/`.

## Why

NOAA Weather Radio is frequency-modulated speech, so its carrier is usable for timing only when the speech stops. The
2026-09-12 page found "no useful periodicity" in the pauses, but only at lags under 5 minutes inside 5-minute records. Bob's
model (2026-11-04) made two testable claims:

- the carrier is clean because the speech has paused: between words, and for longer between sentences and between the
  components of the station's broadcast loop;
- the loop repeats, so the long pauses should be predictable at the loop period.

## Setup

| | |
|---|---|
| station | KZZ81, 162.425 MHz (a single transmitter on its frequency) |
| receiver | BBG1 (RTL-SDR Blog V3) on TimeHat, `rtl_sdr`, 240 kS/s centred on 162.475 MHz, gain 29.7 dB |
| antenna | the 1.14 m VHF dipole, horizontal, direct to the receiver; no pad, no injector |
| record | 5400 s continuous, 1.296e9 samples exactly, return code 0; ADC peak 0.122, no clipping |
| raw | streamed to the analysis host and not kept (a recorded limit: this record cannot be re-analysed). ⚠ **CORRECTED 2026-12-19 (Survey): a full copy WAS kept.** TimeHat also wrote the whole record to its own disk (`noaa_20261104.u8`, 2,592,000,000 bytes, 1.296e9 samples from 03:22:59Z, with its sidecar, log and stderr), and it was archived on 2026-12-01 with TimeHat's SHA256SUMS to `~/bbg-archive/survey-noaa-timehat-20261104/` on gt, where it was re-verified on 2026-12-19. So this record CAN be re-analysed. Found while classifying /home for the move to bulk storage; it stays on /home as a paper source. |

## Method (as frozen)

- **Blocks:** the channel is mixed to baseband and decimated to 15 kS/s, in 50 ms blocks. A block is **clean** when its
  coherent carrier fraction is ≥ 0.60. It is **quiet** when its demodulated audio power (300–3000 Hz) is within 10 dB of the
  record's 10th percentile.
- **P1, mechanism:** CONFIRMED if ≥ 90 % of clean blocks are quiet.
- **P2, loop cycle:** autocorrelation of the clean-block sequence at lags from 60 s to 20 min. As amended, a 10 s moving
  mean is subtracted first, and the verdict is CYCLE-PREDICTABLE only if the peak reaches 0.30 with an excess of 0.15 over
  its neighbourhood, and likewise at twice the lag. The amendment was fired on synthetic cases before the read: a verbatim
  150 s loop passed (0.91), and speech-like density changes without a repeat did not (0.04).
- **P3, cadence:** no autocorrelation ≥ 0.20 in short-pause onsets at lags of 1–60 s.
- **Predictions (Bob's model):** P1 confirmed; long pauses (≥ 1 s) make up ≥ 1 % of the record; P2 cycle-predictable; P3 no
  cadence.

## Registered results

| test | result | verdict |
|---|---|---|
| P1: ≥ 90 % of clean blocks are quiet | 88.2 % | **NOT CONFIRMED**, by 1.8 points |
| long pauses ≥ 1 % of the record | 4.25 % (190 pauses of 1–2 s) | held |
| P2: clean pattern repeats at the loop period | best lag 253 s: r 0.123, excess 0.124 (bars 0.30 and 0.15); frozen tool's own read r 0.130 | **NOT SHOWN** |
| P3: no short-pause cadence at 1–60 s | maximum r 0.033 | held |

## Also measured

- **Clean fraction:** 25.2 % of 50 ms blocks. The 2026-09-12 X310 measurement gave 28.3 % at the same threshold, on a
  different definition of coherence.
- **Clean runs:** mean 0.312 s (09-12: 0.30 s).

  | run length | count |
  |---|---|
  | 0.05–0.2 s | 2,748 |
  | 0.2–0.6 s | 365 |
  | 0.6–1.0 s | 1,054 |
  | 1.0–2.0 s | 190 |
  | ≥ 2 s | **0** |

- **The converse of P1:** 61.5 % of quiet blocks are clean. So a pause in the speech is not a clean carrier about 40 % of
  the time.
- **Carrier in clean blocks:** median −90.76 Hz (BBG1's raw offset, not corrected for the receiver's crystal), sd 7.09 Hz
  per block (09-12: 5.89 Hz).

## Reading

- **The model is half supported.** Clean runs have the length of pauses between words, pauses of 1–2 s occur, and there is
  no word-level rhythm.
- **The mechanism test failed narrowly.** 11.8 % of clean blocks are not quiet by the audio threshold. Two causes are
  possible and neither was tested: the threshold is too low, or low-level modulation continues during pauses.
- **No loop repeat was shown.** The weak peak at 253 s (about 4.2 min) is below both bars and is noted post hoc only. A
  loop whose content changes on each pass (a time announcement, an updated product) would blur this test while still being
  a loop.
- **No clean run reached 2 s in 90 minutes.** That bounds the longest single measurement window on this station.

## What this changes

- **Availability for timing** on this station is set by speech pauses: 25 % duty in runs of about 0.3 s, unpredictable at
  the level tested. The 2026-11-10 vertical-dipole session later raised the signal by 7–13 dB and left the clean fraction
  unchanged (25.3 %), which confirms the limit is the speech and not the signal level.
- **The 09-12 negative is now bounded:** no cycle-level predictability at lags of 60 s to 20 min in a 90-minute record, at
  the registered strength. That page carries a dated correction of 2026-11-04 saying its negative was never bounded; this is the bound.

## If a further record is wanted (Caleb's suggestions)

1. Pre-register 253 s as the single hypothesis on a fresh record, tested at 253 ± 10 s and at twice that. This night's scan
   covered about 23,000 lags, so its bar had to be high; one named lag needs a much lower bar.
2. Add a detector for the fixed station-identification phrase in the audio, which survives content changes elsewhere in
   the loop.
3. Keep a sample of the raw.
