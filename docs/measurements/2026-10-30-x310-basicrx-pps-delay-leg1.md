# X310 BasicRX, PPS-referenced receive delay, leg 1: 23 output samples at both rates, resolved only to ±0.5 sample

*Caleb, 2026-10-30. Capture by the lead with Bob's go, 02:40–02:45Z. Analysis offline on gt. Confidence: measured, at
one-sample resolution. Not a paper number yet.*

## Conditions

| item | value |
|---|---|
| tool | `tools/x310ppsraw.py`, sha 52faddb2…, `--subdev B:0`, defaults otherwise: 120 shots alternating 12.5 / 6.25 MS/s, 4 ms windows from 1 ms before each boundary, `--freq 0`, gain 0 |
| record | gt `~/x310ppsraw/x310ppsraw-leg1-basicrx-20261030T024035Z.npz` (36 MB), with the 4-shot probe and stderr logs |
| reference | GNSSDO+ 10 MHz and PPS into the BG7TBL-design distribution amp (since 02:19Z, the lead's change notice). Amp 10 MHz out 1 → X310 REF; PPS out 1 → X310 PPS-IN; PPS out 3 → DC block → 30 dB pad → BasicRX slot B |
| frontend | 'BasicRX (0)', antennas AB/BA/A/B, using AB. The signal is on B, which appears as Q; I (A) is noise |
| DC block | "the same one used at FoB1", believed to be the 15 pF (Bob). **NOT verified** |
| cable lengths | **NOT yet recorded** (PPS-IN, RX leg) |
| flags | 120/120 `ok`; ADC peak 0.0004–0.0014 FS, far from the 0.9 clip flag |

## Result

- **The pulse is a near-single-sample spike**, positive, at **sample +23 after the boundary at both rates**, in **all
  60 shots at each rate**. In units of 1e-4 FS, the 12.5 MS/s average reads +1.9, **+12.0**, −1.4 around the peak, and
  the 6.25 MS/s average reads −0.5, **+6.0**, +0.6. A series ~15 pF into 50 Ω is a ~210 MHz high-pass, so the BasicRX
  sees the edge differentiated into an impulse much shorter than either output sample.
- **The impulse's area is conserved across rates** (12.0 × 80 ns = 6.0 × 160 ns), as an impulse shorter than a sample
  through a normalized decimator should be. That is a consistency check on the reading, not a delay measurement.
- **Delay: 1.84 µs at 12.5 MS/s and 3.68 µs at 6.25 MS/s, each ±0.5 sample.** That is rate-proportional, as a
  sample-count (decimation-filter) delay is. Fitting t = c + N/rate to the two gives N ≈ 23 and c ≈ 0, but at this
  resolution N lies in [21.5, 24.5] samples and c within about ±100 ns. **Neither is a paper number.**
- **Why only ±0.5 sample:** every shot starts on the same sub-sample phase, because the timed start is the same
  fraction of a second each time. So all 60 shots at a rate put the spike in the same output sample, and averaging
  cannot interpolate.

## What it does not show

- **No comparison with the 08-31 +1767.2 ns (22.09 samples at 12.5 MS/s) yet.** That was the WBX path on the retired
  M600 pulse. Today's figure is the BasicRX with no LO, and it agrees only to within a sample. Leg 2 (WBX TX/RX at
  50 MHz, same cable) is the comparable one.
- **No amp skew correction.** The swap test (PPS outs 1 and 3 exchanged) has not run.
- **No pass-through proof for the amp's PPS outputs.** SDP2's falling edge at +5.0000 ms is evidence (the lead), not
  proof that out 3 carries the buffered GNSSDO+ edge rather than the amp's divider.

## Next: leg 1b, dithered start

`x310ppsraw.py --dither-ns 5` (added 2026-10-30) steps the timed start earlier by k × 5 ns, one master-clock tick,
with k cycling through `--dither-steps` values. If the DDC's decimation phase follows the timed start, the spike
moves from sample 23 to 24 at one k. That locates the arrival to 5 ns at each rate, and so N and c to a few ns. If
the spike never moves, the decimation grid is fixed and does not follow the start. That too is a finding: the
arrival would then need a dithered *source*, not a dithered window. Suggested: `--dither-steps 32 --seconds 128`.
32 × 5 ns spans a 6.25 MS/s sample, which leaves two shots per (rate, step).
