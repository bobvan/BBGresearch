# NOAA Weather Radio's carrier, recovered in the gaps in its speech, resolves to 0.3–0.5 ns

**MEASURED** 2026-11-09 (registered result) and 2026-11-11 (registered extension), FoB0. Survey. The registration
(8088bacc), its deviation, the extension's registration (d8171817) and both scripts with hashes are in
`NOTES/noaa-resolution-20261109/`.

## Why

NOAA Weather Radio is frequency-modulated speech, so its carrier exists only in the gaps between words, sentences and
announcements (paper section 5.5). The ambiguity chain needs to know how finely that carrier resolves time within a gap,
and its earlier entry was "carrier only in pauses", with no number.

## Method (as registered)

- **Blocks:** 50 ms blocks, each channel mixed to baseband at 15 kS/s. A block is clean when its coherent carrier fraction
  is at least 0.60 (the threshold frozen in `tools/noaapauses.py`).
- **Runs:** a run is two or more consecutive clean blocks. For each run, remove its own frequency, unwrap the phase, and
  estimate the phase at the run's midpoint separately from its first and second halves.
- **Resolution:** σ_t = sd(first-half minus second-half phase) / 2, converted to time at the carrier frequency. It is
  reported with the dynamic range log₁₀(6.157 ns cell / σ_t).
- **Bound:** the per-run frequency fit removes the transmitter's frequency wander within a run rather than measuring it. So
  this is a one-shot resolution within a gap, not a stability figure.

## Results

| data | receiver and antenna | channel | runs | median run | σ_t | dynamic range |
|---|---|---|---|---|---|---|
| two 6 s captures, 2026-11-08 | NANO1, DB8e UHF array (watermark comb notched) | 162.425 (KZZ81) | 5 | 0.45 s | 360 ps | 1.23 |
| | | 162.550 (KWO39, at the tune centre) | 8 | 0.15 s | 269 ps | 1.36 |
| 90 min, 2026-11-11 | BBG1, vertical 1.14 m dipole | 162.425 (KZZ81) | 2,924 | 0.20 s | 511 ps | 1.08 |
| | | 162.550 (KWO39) | 2,624 | 0.25 s | 372 ps | 1.22 |

By run length, on the 90-minute record (162.425 / 162.550):

| run length | runs | σ_t |
|---|---|---|
| 2–3 blocks (0.10–0.15 s) | 1,314 / 1,137 | 666 / 497 ps |
| 4–9 blocks | 324 / 276 | 287 / 178 ps |
| 10 blocks or more (≥ 0.5 s) | 1,286 / 1,211 | 343 / 245 ps |

- **The carrier resolves to 0.3–0.5 ns within a gap**, a dynamic range of about 1.1–1.4 decades. The large-sample result
  confirms the small one to within its stated uncertainty.
- **Resolution depends on the gap's length, and not monotonically.**
  - The shortest gaps resolve worst.
  - Gaps of 0.2–0.45 s resolve best.
  - The longest are slightly worse again, consistent with frequency wander that a single linear fit per run does not
    remove [inferred, not tested].
- **The stronger channel did not resolve better.** KZZ81 is about 23 dB stronger on the vertical dipole, yet its
  resolution is 511 ps against KWO39's 372 ps, so the limit within a gap is not SNR at these levels. Whether it is residual
  modulation or the transmitter's own phase noise is not determined.

## Bounds

- One site. Two receivers and antennas, so the two data sets are reported side by side rather than pooled.
- Neither receiver is GNSS-referenced, and none is needed for a resolution within a run.
- 162.550 MHz is shared by two transmitters; the one measured is assumed to be the stronger, KWO39.
- The extension splits runs that straddle its 60 s processing chunks, a small bias toward shorter runs (disclosed in its
  registration).

## Records

- NOTES/noaa-resolution-20261109: REGISTRATION.md, DEVIATION.txt, resolution.py, RESULT.json; REGISTRATION-ext1.md,
  resolution_ext1.py, RESULT-ext1.json, SHA256.
- Raw: ~/bbg-archive/madhat-gnss-event-20261108/wm (the two 6 s captures) and ~/survey_vdipole/raw/P2_noaa90.u8 (90 min).
