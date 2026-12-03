# An Airspy R2 on a 50 ohm load: first baseline

**2026-12-03, Caleb. MEASURED. One unit, one host, one gain setting, no signal.**

A baseline of the receiver alone, before it is given anything to receive. Every statement below is about **this unit
(serial ending 2E596AD7, firmware v1.0.0-rc10 of 2016-09-19), with its input on a 50 Ω load, at gains LNA 5, mixer 5,
VGA 5, on clkPoC3**. It is not a statement about the model.

⚠ **Corrected 2026-12-03 03:10Z: every "dBFS" on this page is 24.1 dB too high, every "fraction of full scale" is 16
times too high, and "no sample at the rails" was not a clip test.** The tool took full scale as 2048 counts. The
receiver's library writes its 16-bit samples as the 12-bit converter's value less 2048, shifted left four places
(libairspy, `airspy.c`, `convert_samples_int16`), so full scale is ±32,768 and one converter step is 16 counts. The
"railed" count was therefore a count of samples above 1/16 of full scale. Subtract 24.1 dB from every dBFS figure below
(floor −112 → −136 dBFS/Hz at 10 MS/s; spurs −68 → −92 dBFS) and divide every peak fraction by 16 (the start-up
transient was 0.41 of full scale, not six times). The levels in counts, the steadiness, the kurtosis and the spur offsets
are unchanged. **This unit's converter was never checked for clipping**; it is no longer on a bus to check. The tool now
reads the clip from the converter's own samples (`airspy_rx -t 4`).

## Conditions

- **Host:** clkPoC3, a Raspberry Pi Compute Module 4 (905 MB of memory, USB 2 only), with a tinySA Ultra on the same
  USB hub. Debian `airspy` 1.0.10 (`airspy_rx`, 16-bit I and Q).
- **Tool:** `tools/airspy_baseline.py`, sha256 `2ec8f085a7eb2210…`. One-second captures to `/dev/shm`, analyzed in chunks,
  deleted after. The first 65,536 samples of each capture are skipped (see the first finding).
- **Tunes:** 30, 91, 151, 251, 351, 519 and 900 MHz, at 10 MS/s and at 2.5 MS/s.
- **Full scale** is taken as 2048 counts (a 12-bit converter). Spectra: 65,536-point Hann segments; a spur is a peak
  over a threshold that scales with the number of bins searched.

## Findings

1. **Every capture starts with a transient.** Two Q samples near 13,000 counts, six times full scale, in the first dozen
   samples, with a ringing I. It is the start-up of the conversion to I and Q. Unskipped, it reads as a clipped
   capture.
2. **At 10 MS/s, on this unit on a load, the floor is steady.** 13.0 to 13.2 counts rms at every tune; over 1 ms
   blocks it stays between 12.4 and 14.4. Floor −112 dBFS/Hz. No sample at the rails. DC under one count.
3. **At 10 MS/s there is a fixed family of spurs** about 100 kHz apart between +3.1 and +4.4 MHz from center, the
   strongest −68 dBFS at +4.112 MHz. They sit at the same baseband offsets from 30 to 900 MHz, which is the signature
   of something in or after the converter, **or of a pickup that does not pass through the tuner**: this host's own
   USB and the analyzer beside it are candidates that this measurement cannot separate from the receiver. A second
   host would.
4. **At 2.5 MS/s, on this unit on a load, the floor is not steady.** Over 1 ms blocks it swings between 6 and 23
   counts; kurtosis 9 to 10 where Gaussian noise gives 3. Its level sits in one of two states by tune (14.5 counts at
   251, 351 and 519 MHz; 17.8 at 30, 91, 151 and 900 MHz). Spurs at +0.85, +0.95 and +1.05 MHz, up to −64 dBFS.
5. **The floor does not depend on the tune at either rate**, so at these gains on a load the tuner's own noise is not
   what is being measured.

### 10 MS/s

| tune, MHz | rms, counts | 1 ms block rms | kurtosis | peak, of full scale | floor, dBFS/Hz | strongest spurs: offset MHz (dBFS) |
|---|---|---|---|---|---|---|
| 30 | 13.1 | 12.6 to 13.9 | 2.2 | 0.045 | -111.9 | +4.112 (-68) +3.912 (-69) +4.408 (-70) |
| 91 | 13.1 | 12.5 to 13.9 | 4.8 | 0.044 | -112.1 | +4.112 (-68) +3.912 (-69) +4.408 (-70) |
| 151 | 13.2 | 12.4 to 14.4 | 2.2 | 0.047 | -112.0 | +4.112 (-68) +3.912 (-69) +4.408 (-70) |
| 251 | 13.0 | 12.5 to 13.8 | 2.2 | 0.047 | -112.1 | +4.112 (-68) +3.912 (-69) +4.408 (-70) |
| 351 | 13.1 | 12.5 to 14.0 | 4.7 | 0.043 | -112.0 | +4.112 (-68) +3.912 (-69) +4.408 (-70) |
| 519 | 13.1 | 12.6 to 13.9 | 4.8 | 0.043 | -112.1 | +4.112 (-68) +3.912 (-69) +4.408 (-70) |
| 900 | 13.1 | 12.5 to 13.9 | 4.7 | 0.045 | -112.1 | +4.112 (-68) +0.000 (-69) +3.912 (-69) |

### 2.5 MS/s

| tune, MHz | rms, counts | 1 ms block rms | kurtosis | peak, of full scale | floor, dBFS/Hz | strongest spurs: offset MHz (dBFS) |
|---|---|---|---|---|---|---|
| 30 | 17.8 | 6.4 to 22.8 | 9.7 | 0.074 | -102.5 | +1.050 (-65) +1.051 (-65) +1.049 (-66) |
| 91 | 17.8 | 6.4 to 22.7 | 9.7 | 0.071 | -102.5 | +1.050 (-65) +1.051 (-65) +1.049 (-66) |
| 151 | 17.8 | 6.3 to 22.9 | 9.7 | 0.072 | -102.5 | +1.050 (-64) +1.051 (-65) +1.049 (-65) |
| 251 | 14.5 | 6.1 to 18.7 | 9.2 | 0.052 | -104.3 | +1.051 (-69) +1.050 (-69) +0.954 (-70) |
| 351 | 14.5 | 6.2 to 18.4 | 9.1 | 0.058 | -104.2 | +1.051 (-69) +1.050 (-69) +1.049 (-70) |
| 519 | 14.5 | 6.2 to 18.8 | 9.1 | 0.059 | -104.3 | +1.051 (-69) +1.050 (-69) +1.049 (-70) |
| 900 | 17.7 | 6.3 to 22.9 | 9.7 | 0.072 | -102.5 | +1.050 (-65) +1.051 (-65) +1.049 (-66) |

The kurtosis at 10 MS/s reads 2.2 at some tunes and 4.7 at others. Not explained; with noise this few counts wide the
figure is sensitive to quantization.

## Not tested

- **Sample loss.** The capture program reports an average of 10.01 MS/s and prints nothing about loss, but a
  terminated input has nothing in it that a gap would break. It needs a signal with known timing.
- **Other gains.** One setting only; where the tuner's noise overtakes the converter's is not known.
- **The external reference input.**
- **Anything with a signal:** sensitivity, linearity, absolute level, tuning error, the watermark.
- **Whether the spur family is the receiver's or this host's** (finding 3).
- **A second unit.**
