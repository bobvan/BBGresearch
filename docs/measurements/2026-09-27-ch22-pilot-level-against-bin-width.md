# One pilot, one capture, six bin widths: the level over the median runs from 21 dB to 49 dB

**MEASURED** from captures of 2026-09-27 at FoB0; recomputed and written 2026-11-20. Author: Survey. This is the owner
page for the survey paper's bandwidth example (section 4.3) and for the GLOSSARY's *peak-over-median* entry, which had
carried the numbers since 2026-09-27 with no measurement page behind them.

## Why

The survey's usual level figure is a line's peak bin over the band's median. A carrier's power sits in one bin whatever
the bin's width, while the noise in a bin falls with its width. So the figure depends on the bin width as much as on the
signal.

## What was recorded at the time

On the night of 2026-09-27 two runs read the RF 22 pilot on the same consumer receiver about an hour apart:

| who | bin width | pilot over the median |
|---|---|---|
| Caleb | about 9.2 Hz | **+44.6 dB** |
| Survey (the overnight scan, run1) | 1 kHz (2048-point Hann, averaged) | **+20.6 dB** |

Read as levels, that is a 24 dB fall in an hour. The ratio of the bin widths alone accounts for 20.4 dB of it. The pair
was entered in the GLOSSARY that night (commit f1c7fd0) as the reason every level carries its bandwidth.

**Not recovered:** Caleb's capture and the exact overnight cycle behind +20.6 dB. The two figures stand as recorded. What
follows reproduces the effect from samples that were kept.

## Recomputed from one capture

| | |
|---|---|
| host, site | NewHat, FoB0, indoors (run1 of the dongle baseline, [2026-09-28](2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md)) |
| receivers | BBG0 (RTL-SDR Blog V3, 72 cm whip) and NESDR1 (NooElec NESDR SMArt v5, 14.4 cm whip), tuner mode |
| capture | 0.512 s at 2.048 MS/s (1,048,576 samples), tuned 500 kHz above the pilot; raw 8-bit samples kept |
| files | `/exp/survey/survey_night_archive/newhat/run1/BBG0/raw/c0015_t40.u8` (05:03:04Z, sha256 dd3bed0ecf95…); `…/NESDR1/raw/c0000_t40.u8` (04:03:08Z, 468a4e899522…) |
| analysis | `tools/nightscan.py::analyse`, unchanged, with only its FFT length varied: Hann window, segments averaged in power, the largest bin within ±5 kHz of the expected pilot over the median of the band (centre bins and the outer 10 % excluded) |
| headroom | no clipping: sample codes 110 to 145 (BBG0) and 96 to 157 (NESDR1) of 0 to 255 |

| bin width | segments averaged | BBG0: pilot over median | NESDR1: pilot over median | a pure carrier would give (from the 1 kHz row) |
|---|---|---|---|---|
| 1,000 Hz | 512 | **21.1 dB** | **24.7 dB** | — |
| 250 Hz | 128 | 27.5 | 30.5 | +6.0 |
| 62.5 Hz | 32 | 32.9 | 37.3 | +12.0 |
| 15.6 Hz | 8 | 38.9 | 43.9 | +18.1 |
| 7.8 Hz | 4 | **42.9** | **47.2** | +21.1 |
| 1.95 Hz | 1 | 49.5 | 54.5 | +27.1 |

- **The same samples give 21 dB or 49 dB.** On BBG0 the figure rises 28.3 dB over a 512-fold change in bin width, where
  a pure carrier in white noise would rise 27.1 dB. On NESDR1 it rises 29.8 dB.
- **It reproduces the pair recorded that night.** BBG0 reads 21.1 dB at 1 kHz (recorded: 20.6) and 42.9 dB at 7.8 Hz
  (recorded: 44.6 at about 9.2 Hz, in another capture).
- **The line's own level moves as the bins narrow; the median barely does.** In the tool's units the BBG0 pilot goes
  from −12.7 to +14.0 dB and the median from −33.8 to −35.5 dB.

## Why the rise is not exactly 3 dB per halving

- **Fewer segments lower the median.** The median of a power spectrum sits below its mean by an amount that grows as
  fewer segments are averaged: about 1.6 dB for one segment, 0.4 dB for four, nothing to speak of for 512. That is the
  1.6 dB fall of the median in the table, and most of the excess in the last rows.
- **A line between bin centres reads low at wide bins.** The pilot sat 771 Hz (BBG0) and 641 Hz (NESDR1) below the
  expected frequency, so at 1 kHz bins it falls between two bin centres and a Hann window loses up to 1.4 dB there. The
  larger excess on NESDR1 is consistent with that; it was not separated from the first cause.
- **The pilot is not a pure carrier.** 8VSB data surrounds it, so the "noise" under it is the station's own signal.

## Bounds

- Two captures, one channel, one night, 0.512 s each. The two receivers' captures are an hour apart and on different
  whips, so the 3.5 dB between them is not a receiver comparison.
- The pilot's offset from its expected frequency is the dongle's crystal and tuner together with the station's own
  offset; it is not analysed here.
- `/exp` is the bulk tier and is not replicated; the two files total 4 MB.

## What this changes

Nothing in the record: every level in the dongle baseline was already stated at 1 kHz. The rule it supports is in the
GLOSSARY and in the paper's section 4.3: quote the bin width beside every level over a median, and never difference two
taken at different widths.
