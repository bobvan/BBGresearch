# bbgnd's transmitter filter, first test: FoB0's clock predicted from FoB1 alone

**Confidence:** measured, offline, on the 2026-10-06 overnight data (147 paired 4-minute slots). Code is
`src/bbg/bbgnd_txfilter.py`, as designed in `docs/design/bbgnd-transmitter-filter.md`. Shadow mode: both clocks stayed
on GNSS, so FoB0's true clock offset is 0 within its own ~7 ns rms.

## Method

- **Training:** the first 50 slots (3.3 h), with both sites updating. This fits the noise parameters by training NIS
  only, and calibrates FoB0's per-channel path terms `b`.
- **Test:** the remaining 97 slots. **FoB0 is withheld**, as if in outage. Each slot, its clock is estimated from its own
  PN511 arrivals and the filter's transmitter phases, which come from FoB1 alone.
- **Station rate priors:** this morning's measured rates (ch19 −92.46, ch24 −78.93, ch33 −22.85 ppb).
- **Coast:** FoB1's updates are also withheld in alternating windows of 1 h or 2 h, so the filter predicts on rate alone.
- **Selftest:** on a synthetic two-site case of known truth, robust sd 138 ns against ~130 theoretical, 68 % coverage.
  The coverage check is shown able to fail: it drops to 24 % if the shared per-session term is ignored.

## Results

| input | bias | per-slot robust sd | hourly-average sd | claimed 1σ | coverage |
|---|---|---|---|---|---|
| as logged | +20 ns | 142 ns | 47 ns | 89 ns | 46 % |
| smoothed ε (causal, last 15 sessions) | −94 ns | **83 ns** | 42 ns | 311 ns | 80 % |
| closure interpolation | −173 ns | 87 ns | **23 ns** | 311 ns | 76 % |

- **The comparison baseline** is plain same-slot common view on the same test span, with `b` from the same training
  span. As logged it gives 118 / 398 / 169 ns (ch19 / ch24 / ch33), and with smoothed ε 95 / 259 / 129 ns.
- **The filter's combined estimate (83 ns) beats the best single channel (95 ns)** and all three channels averaged.
- **Coasting does not grow the spread.** With FoB1 also withheld, the smoothed-ε spread stays at 49–101 ns through
  1 h and 2 h windows, no worse than while FoB1 updates. The **mean wanders 100–250 ns** across those windows.
  - So the measured stations' rates carry time for **at least 2 h at the ~100–250 ns level**, the network-holdover class.
  - With 12–20 slots per coast bin, that is an indication, not an E(τ) curve.

## What this does not yet establish

- **Coverage is not validated.** The noise parameters came from a coarse grid that brings training NIS to ~1, and they
  did not transfer. The as-logged run claims too little (46 %), and the corrected inputs claim far too much (311 ns
  against an actual ~85 ns). The per-observation and shared noises trade off, and NIS alone cannot separate them.
  Next: fit by likelihood with σ_e estimated from the multi-channel residuals, and judge coverage on a second night.
- **The −94 / −173 ns biases are unexplained.** The likeliest cause: `b` is calibrated over the training span while ε
  and the closure drift through the night, and both corrections use a training-span reference. A longer training span,
  or `b` continuing to learn while GNSS is up, which is the real deployment case, would test it.
- **Closure interpolation** is partly fitted to what it is scored on (Caleb's caution). Its hourly 23 ns is the most
  in-sample figure here.

## Amendment (same afternoon): the bimodal mode is an off-air echo, and fixing its handling improves the result

⚠ **RETRACTED 2026-10-09 (Caleb, with the lead's overnight data): there was no echo.** The ~5.9 µs mode was a **field-count flip**: one ATSC field (24.2 ms) folded into the 15.625 µs comb cell is exactly 5.93 µs, and each session re-derived the field count from a host timestamp taken 32–72 ms before its first sample (more with a device open). After callback-timed sample 0 (deploy 2026-10-08b) and with a real antenna on NANO1, MadHat ch24 was detected in **217 of 217** sessions overnight (peak/control 23) with **0 flips** in 216 pairs and a jump robust sd of 75 ns: no second mode at all. The "~1.8 km longer path" arithmetic below (mine, 10-06) and the reading that the extra mode was a late off-air echo are withdrawn. The text is kept as the record of the error. `2026-10-07-pn511-field-count-flips.md`.

**Caleb's correction, adopted.** A reflection *in the indoor feed* would be metres of cable, i.e. nanoseconds. 5.9 µs is
~1.8 km of air, so this is an **off-air** echo or second source. **Measured:**

- **One peak per capture, never two.** In all 13 raw FoB0 ch24 captures in the spool (01:00–13:08Z), the folded profile
  has a single peak at 36–133. The runner-up is at noise level (4–6) at random offsets, never 5.9 µs away. So each 2 s
  capture sees one path or the other, not both.
- **The extra mode belongs to FoB0 alone, and it is LATE.** Against each site's own station-rate model:

  | site | channel | modes |
  |---|---|---|
  | FoB0 | ch24 | 79 slots in the main mode, **30 slots about 6 µs later** |
  | FoB0 | ch19 | 27 slots about 1.0–1.5 µs later |
  | FoB1 | all three | a single mode |

  So the direct path usually wins, and in roughly a fifth of slots an echo **~1.8 km longer** wins at FoB0. That fits
  an antenna looking through a window and trees. The "early" sign in the first write-up was an artefact. The filter
  seeded `b` from the first slot, which happened to be an echo slot, so the majority mode then read as 5.9 µs early, and
  most of ch24 was discarded as outliers.
- **Fix:** `b` is now seeded from the **mode** of the same-slot differences over the training span (`b_modes`). Rerun on
  the same split:

  | input | bias | per-slot robust sd | hourly sd | claimed 1σ | coverage |
  |---|---|---|---|---|---|
  | as logged | +25 ns | 176 ns | 38 ns | 87 ns | 40 % |
  | **smoothed ε** | **−41 ns** | **77 ns** | **19 ns** | 186 ns | 80 % |
  | closure interpolation | −127 ns | 121 ns | 25 ns | 203 ns | 58 % |

  Smoothed ε is now clearly the best input: per slot below every single channel's common view (95 ns), and **19 ns
  hourly**. Coverage remains unvalidated. Closure interpolation got worse once ch24 rejoined, which is Caleb's in-sample
  caution borne out.

## A new finding on the way: FoB0's ch24 arrival is bimodal

FoB0's ch24 residual is **either ~0 or ~−5.9 µs**, and the −5.9 µs mode appears in roughly a third of slots. ch19
occasionally jumps +1.3–1.4 µs. ~~The likeliest reading: on the indoor feed a strong reflection sometimes wins the fold
over the direct path.~~ **Corrected above:** an off-air echo, and the extra mode is LATE. The −5.9 µs mode would mean the fold sometimes locks onto a path 1.8 km longer, if the direct
path is what usually wins.

This is what made ch24's common view 411 ns. The filter's first withheld estimate was biased by −1.9 µs until the
clock estimate learned to drop a channel that disagrees with the median of the others by more than 4σ. A per-channel
two-mode model, or folding with a known reflection excluded, would recover ch24 rather than discard it.
