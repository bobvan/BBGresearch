# FiL1, DVB-T: per-symbol timing from the continual pilots (0.56 to 0.81 ns at full width, a slow wander of 0.45 to 0.8 ns that does not average down), and the multiplexes' clocks against the watermark comb (within about 10 to 20 ppb)

*Caleb, 2026-12-08. Exploratory: NOT registered before the look; the estimator was validated on constructed data before
it saw real data. Confidence: [M] measured, [D] derived, [A] assumed. No position, bearing, delay or arrival time is given
here (only scatter and rates), per `docs/reference/site-privacy-and-rounding.md`.*

## What was asked

Bob: London's multiplexes are 8 MHz wide, so what does a wide receiver buy for timing? Survey's captures at FiL1 carry
DVB-T and TimeHat's watermark in the same samples; she owns the TIME CODE side (TDT/TOT), and this page is the TIMING MARK
side: (a) an estimator, (b) the scatter against bandwidth, (c) the multiplex measured against the watermark.

## Conditions

| | |
|---|---|
| receiver | SDRplay RSPduo 1905005D32, "Tuner 2 50 ohm", 9,142,857 S/s (the DVB-T 8 MHz elementary rate), IF bandwidth 8 MHz, IFGR 59, no hardware timestamps |
| chain | a whip on a tee carrying TimeHat's one-line watermark board, a resistive divider, this leg to the RSPduo (Survey's site log) |
| watermark | TimeHat's i226: 32 kHz comb on SDP3, PPS on SDP0, PHC disciplined by `tm2servo` from its F9P; edges on a 3.2 or 6.4 ns grid (`2026-12-08-timehat-i226-comb-edges-on-a-3p2-or-6p4ns-grid.md`) |
| captures | ch 23, 490 MHz, 3.0 s, 10:01:23Z, peak 0.127, clean (gt `/exp/survey/london_dvbt/dvb23_a_3s.cs16`, sha256 8b0c60b33310eb5a…); ch 22, 482 MHz, 2.0 s, about 10:15Z (TimeHat `/tmp/survey-keep/dvb22_1208T1015_2s.cs16`, tmpfs) |
| mode | 8K, GI 1/32, 64-QAM on both: **ch 23 CR 2/3** (Survey decoded it, every sync byte good); **ch 22 CR 3/4** [M, by decode, Survey 12-08: 26,064 packets in 2 s, 12 % transport-error flags at 3/4, against 49 % at 2/3]. *Corrected 12-08 (Survey): this row first said ch 22 was "assumed the same" as ch 23. The timing results do not depend on the code rate: the continual pilots are the same in both.* |
| tools | `tools/dvbt_timing.py` (selftest passes), `tools/comb_vs_dvbt.py` |

## (a) The estimator [M on constructed data]

Guard-interval correlation gives the symbol timing and the fractional carrier offset; the sample-clock rate comes from where
that correlation peaks at the start and end of the capture, and each symbol's FFT window is placed at its predicted
real-valued position. The **continual pilots** are found empirically (carriers whose value repeats symbol to symbol) and
then intersected with the standard's 177 positions in 8K mode (EN 300 744: the 2K list repeated every 1704 carriers).
**On ch 23 the empirical set was exactly the standard 177 plus one steady line at carrier +394**, which checks both the
recalled table and the method. Per symbol, a delay search then a weighted fit of the residual phase across the pilots gives
the symbol's arrival to a small fraction of a sample (a first version unwrapped the phase across carriers and failed in
noise: kept out).

Constructed 8K signal (multipath, 300 Hz offset, a known 0.03-sample timing wobble, a known −4.1 ppm rate): estimator
error **0.08 / 0.22 / 0.76 ns per symbol at 30 / 20 / 10 dB SNR** over the full band.

**Rate bias, checked at the measured rate (the lead's review):** constructed cases at −150 ppb, 600 to 3,200 symbols, 10 to
30 dB, with and without multipath and a wobble: the fitted rate is within **±0.05 ppb** of the truth's own fitted slope at
full width and within 0.7 ppb at 2.2 MHz, so it is negligible beside the ±10 to 19 ppb of (c). (The selftest's "2292.8
against 2300 ppb" is not an estimator error: its injected wobble tilts any line fit, and the truth's own fitted slope is
2292.8.) **A bug found on the way and fixed before any number here was final:** the guard-correlation peak is taken modulo
one symbol, so it can lock on the second slot, and the last "symbol" then ran past the end of the data; on constructed data
it read 4 samples wrong and tilted the rate by 2 ppb at 1,200 symbols. The symbol count now starts from the peak with a
spare, and the line fit carries an outlier guard that reports what it excludes. Both real captures were re-run: **zero
symbols excluded, every figure unchanged to 0.01 ns and 0.01 ppb** (a live stream has signal after its last symbol).

## (b) Timing scatter against bandwidth [M]

Per-symbol arrival (one symbol = 924 µs) with a straight line removed; then the same residuals averaged in blocks of 26
symbols (24.0 ms, about one ATSC field) and 68 (one DVB-T frame):

| channel | band | pilots | per symbol | 24 ms blocks | 68-symbol blocks |
|---|---|---|---|---|---|
| ch 23 | 7.6 MHz | 177 | **0.56 ns** | 0.48 ns | 0.46 ns |
| | 5.6 MHz | 130 | 0.66 | 0.47 | 0.43 |
| | 3.6 MHz | 83 | 0.86 | 0.43 | 0.39 |
| | 2.2 MHz | 55 | 1.43 | 0.66 | 0.56 |
| ch 22 | 7.6 MHz | 173 | **0.81** (robust 0.60) | 0.78 | 0.78 |
| | 5.6 MHz | 126 | 1.26 | 1.22 | 1.20 |
| | 3.6 MHz | 83 | 1.86 | 1.78 | 1.73 |
| | 2.2 MHz | 55 | 2.15 | 2.05 | 1.98 |

- **The scatter does not average down with block length.** It is dominated by a slow wander, about 0.45 ns rms on ch 23
  and 0.8 ns on ch 22 at full width, within captures of 2 to 3 s. The white part per symbol on ch 23 is about
  sqrt(0.56² − 0.46²) ≈ 0.3 ns [D], which is the estimator's own level on constructed data at about 20 dB.
- **Where the wander comes from is NOT known**: the receiver's sample clock, the transmitter, or the indoor channel
  changing. The comb in the same capture was meant to separate the first (below) and could not at this level.
- **Width pays:** at 2.2 MHz (a dongle's width) the per-symbol scatter is 2.6 to 2.7 times the full-width figure on both
  channels; at 24 ms the gain is smaller on ch 23 (1.4×), where the wander dominates.
- Against the ATSC field sync at FoB0 (12-04, an RSPduo at 5.6 MHz, 1.60 ns per 24 ms field): ch 23 gives 0.47 ns per
  24 ms at 5.6 MHz, ch 22 1.22 ns. Different site, antenna, chain and signal, so this is a loose comparison, not a ratio.

## (c) The multiplexes against the watermark [M]

The comb's lines on its exact 32 kHz grid (its i226 sidebands sit at ±12 kHz and are not used) are tracked in phase. The
**slope** of their frequency offsets against RF frequency is the receiver's clock against the comb, independent of the
receiver's tuning offset (the intercept, which is not used). **Only the lines in the guard bands either side of the
multiplex are used:** on ch 22 the in-band "lines" included the multiplex's own pilot spectral lines near the grid and gave
−275 ppb against −154 ppb from the guard bands.

| channel | receiver vs comb (guard-band lines) | receiver vs the multiplex's symbol clock | multiplex vs comb |
|---|---|---|---|
| ch 23, 10:01Z | −153.7 ± 9.7 ppb (12 lines) | −151.15 ppb | **−2.6 ± 9.7 ppb** |
| ch 22, about 10:15Z | −154.2 ± 18.6 ppb (9 lines) | −135.6 ppb | **−18.6 ± 18.6 ppb** |

So both multiplexes' symbol clocks agree with TimeHat's GPS-disciplined comb within about 10 to 20 ppb (1σ) [M], which a
GPS-locked transmitter would satisfy; this capture length cannot test it more finely. The two multiplexes differ from each
other by 15.6 ppb against the same receiver in captures 14 minutes apart; whether that is the transmitters or the
receiver's clock moving is not separated (the comb's ±10 to 19 ppb is too coarse).

**The comb could NOT attribute the slow timing wander.** Tracked in 24 ms blocks from the guard-band lines, the comb's own
timing scatters 6.4 to 6.9 ns per block (2.7 ns at 126 ms), against the DVB-T's 0.5 to 0.8 ns, and its correlation with the
DVB-T series changed sign between captures and block lengths. A comb about 20 dB stronger in the guard bands, or longer
captures, would be needed.

## Not done

A registered run; more channels and times (Survey's runner keeps the first 2 s of each DVB-T capture on TimeHat); the
Airspy R2 on the same multiplex for a receiver comparison at full width; the source of the slow wander.
