# PN511 per-field detection significance on two continuously observing dongles (2026-10-22)

**Survey (measuring agent).** Confidence: **measured**. How strongly a SINGLE ATSC field sync is detected on the survey's working
channel at both sites. It answers whether one field per dwell suffices: it does. It feeds the survey paper's PN511 class and the
fast-retune design (`docs/design/simultaneous-soop-observation.md`).

## Conditions

| | FoB1 | FoB0 |
|---|---|---|
| host / receiver | NewHat / **BBG0** (RTL-SDR Blog V3, R820T) | MadHat / **BBG2** (RTL-SDR Blog V3, R820T) |
| antenna | 72 cm whip, L leg (20 dB comb pad, unpadded PPS) | DB8e combined via CM-3424 out 2 and MadHat's watermark combiner |
| channel | ATSC RF 33 | ATSC RF 33 |
| capture | contobs v7 (`contobs.py` sha256 prefix 8505d68b), tuner gain 22.9 dB, 2.048 MS/s, continuous with 10 s HF epochs every 300 s | same |
| segment | `NewHat-BBG0-ch33-20261022T043143Z` (24 h) | `MadHat-BBG2-ch33-20261022T043644Z` (12.3 h, GNSS-valid) |
| statistic | each field's detection significance `s` in `fields.jsonl`: the correlation peak over a MAD floor, dimensionless (GLOSSARY *σ (detection)*); every 10th field sampled | same |

## Result

| | fields (sampled) | p1 | p5 | **median** | p95 | fraction < 10σ | fraction < 8σ |
|---|---|---|---|---|---|---|---|
| FoB1 BBG0 | 3,418,426 (341,843) | 10.5σ | 11.9σ | **15.5σ** | 19.5σ | 0.58 % | 0.10 % |
| FoB0 BBG2 | 1,754,751 (175,476) | 15.0σ | 16.3σ | **20.0σ** | 24.5σ | 0 | 0 |

## Reading

- **A single field is reliably detected** at both sites on ch33. No dwell needs to combine fields for detection.
- **Detection is not the timing limit.** PN511 arrival time is multipath-limited: dongle per-field MAD 95–176 ns, and TDEV flat at
  ~127–172 ns from 46 s to 25 min on the X310 (`2026-09-16-pn511-on-a-dongle.md`,
  `2026-09-13-pn511-two-transmitter-differential.md`). More fields per dwell don't improve the absolute arrival time.
- The FoB0–FoB1 difference (20.0 vs 15.5σ median) reflects antenna, feed and site together. It is not a receiver comparison.
