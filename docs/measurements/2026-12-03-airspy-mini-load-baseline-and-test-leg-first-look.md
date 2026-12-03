# An Airspy Mini: a baseline on a load, and a first look at the watermark on the test leg

**2026-12-03, Caleb. MEASURED. One unit, one host, gains LNA 5, mixer 5, VGA 5 unless stated.**

Every statement is about **this unit (airspy-2E9C7DD7, firmware "AirSpy MINI v1.0.0-rc10" of 2016-09-19), on clkPoC3**.
It is not a statement about the model. Tool: `tools/airspy_baseline.py`.

## Conditions

- **Host:** clkPoC3, a Compute Module 4 (905 MB, USB 2 only), with a tinySA Ultra on the same hub running an
  overnight read-only measurement; every Mini capture was taken between its readings, and none of its readings was
  missed or short.
- **Full scale** is ±32,768 in the 16-bit samples (libairspy writes the 12-bit converter's value less 2048, shifted
  left four places). The load baseline below was taken with the tool's earlier full scale of 2048; its dBFS figures
  here have been CORRECTED by −24.1 dB. Clipping on the test leg was read from the converter's own samples.
- **Sample rates** reported by the board: 6 and 3 MS/s. Captures of one second; the first 65,536 samples skipped.

## On a 50 Ω load (02:57 to 02:58Z)

1. **At 6 MS/s the floor is steadier than at 3 MS/s,** as on the R2: 1 ms blocks between about 16 and 22 counts at
   6 MS/s, between about 6 and 17 at 3 MS/s, kurtosis 4 and 7.
2. **Fixed spurs at the same baseband offsets at every tune:** near +2.50 and +2.60 MHz at 6 MS/s, near +1.20 and
   +1.30 MHz at 3 MS/s, about −88 to −90 dBFS. As for the R2, the receiver or a pickup that does not pass through the
   tuner (this host's USB, the analyzer beside it): not separated.
3. **351 MHz at 6 MS/s reads differently** from every other tune (lower floor, kurtosis 1.1). Not explained.

### 6 MS/s
| tune, MHz | rms, counts | 1 ms block rms | kurtosis | floor, dBFS/Hz | strongest spurs: offset MHz (dBFS) |
|---|---|---|---|---|---|
| 30 | 19.2 | 16.1 to 22.2 | 4.4 | -129.6 | +2.600 (-88) +2.504 (-88) +2.608 (-90) |
| 91 | 19.1 | 16.0 to 22.1 | 4.4 | -129.7 | +2.600 (-88) +2.504 (-88) +2.608 (-90) |
| 151 | 19.1 | 16.0 to 22.1 | 4.4 | -129.7 | +2.600 (-88) +2.504 (-88) +2.608 (-90) |
| 251 | 19.1 | 16.0 to 22.1 | 4.4 | -129.7 | +2.600 (-88) +2.504 (-89) +2.608 (-90) |
| 351 | 16.8 | 14.1 to 19.3 | 1.1 | -131.3 | +2.504 (-91) +2.600 (-92) -2.600 (-94) |
| 519 | 19.2 | 16.1 to 22.4 | 4.1 | -129.7 | +2.600 (-88) +2.504 (-88) +2.608 (-90) |
| 900 | 19.0 | 16.0 to 22.1 | 4.2 | -129.7 | +2.600 (-88) +2.504 (-88) +2.608 (-90) |

### 3 MS/s
| tune, MHz | rms, counts | 1 ms block rms | kurtosis | floor, dBFS/Hz | strongest spurs: offset MHz (dBFS) |
|---|---|---|---|---|---|
| 30 | 12.9 | 5.5 to 15.1 | 6.8 | -130.2 | +1.300 (-90) +1.301 (-90) +1.204 (-91) |
| 91 | 14.2 | 6.2 to 16.6 | 6.9 | -129.4 | +1.300 (-89) +1.301 (-89) +1.204 (-90) |
| 151 | 14.2 | 6.2 to 16.6 | 6.9 | -129.4 | +1.300 (-89) +1.301 (-89) +1.204 (-90) |
| 251 | 14.2 | 6.2 to 16.5 | 6.9 | -129.4 | +1.300 (-89) +1.301 (-89) +1.204 (-90) |
| 351 | 14.9 | 5.6 to 17.3 | 7.0 | -129.0 | +1.300 (-88) +1.301 (-89) +1.204 (-89) |
| 519 | 14.2 | 5.7 to 16.8 | 7.0 | -129.3 | +1.300 (-90) +1.301 (-90) +1.204 (-90) |
| 900 | 14.2 | 6.0 to 16.8 | 6.9 | -129.3 | +1.300 (-90) +1.301 (-90) +1.204 (-90) |

## On the test leg (03:01Z onward)

The Mini was moved at 03:01Z to the test leg's second resistive split port (the X310 BasicRX on the other), which
carries the antenna and MadHat's watermark (comb at a PEROUT of 32,000 Hz).

- **Levels:** a strong FM station near 90.9 MHz dominates 91 MHz. The converter's own samples at 91 MHz peaked at 0.009,
  0.042 and 0.70 of full scale at gains 0/0/0, 5/5/5 and 10/10/10, with no sample at the rails: no clip even at the
  highest gain on this leg.
- **The comb, by `tools/combverify.py`** (captures resampled to 2.4 MS/s so the 32 kHz grid is a whole number of bins),
  against a prediction written before the look (`docs/registrations/2026-12-03-airspy-mini-test-leg/`):
  - **30.5 MHz: SEEN.** 32 and 64 kHz both score +27.5 and +27.0 dB, the unrelated spacings (12.5, 25, 50, 100 kHz)
    at most +18.0: a margin of 9.5 dB. The tie between 32 and 64 kHz is what the comb does at HF.
  - **91 MHz: MARGINAL.** 32 kHz +11.7 dB against 100 kHz +8.2. The FM station is the likely spoiler, unproven.
  - ⚠ **Superseded the same night (03:43 to 04:01Z):** see
    `2026-12-03-comb-at-uhf-on-the-test-leg-mini-and-x310.md`: 587 MHz is inside ch33, where neither receiver saw the
    comb; at an empty tune (611 MHz) both did, the Mini at gains 10/10/10 and above, not at 5/5/5.
  - **587 MHz: NOT SEEN, cause not separated.** Every spacing within 1 dB of every other. No other receiver was read
    on this leg at 587 MHz, so whether the leg carries too little comb there or this receiver misses it is not known.
- **As registered the prediction FAILED at all three tunes,** partly through an error in it: it listed 8 kHz, a quarter
  of 32 kHz, as a rival. The outcome file gives both readings.

## Not tested

Sample loss (the tool reports 6.00 MS/s delivered and prints nothing of loss; nothing here is timed); sensitivity in
dBm; the harmonic fit, sample-rate error and tune error against the comb; the comb at UHF against another receiver on
the same leg; gains other than those named; a second unit.
