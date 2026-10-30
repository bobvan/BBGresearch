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
| cable lengths | *(Bob, 2026-10-30, by hand)* GNSSDO+ 10 MHz and PPS → amp, 50 cm each; amp → X310 REF and PPS-IN (out 1), 50 cm; amp → SDP2 (out 2), 85 cm; amp → BasicRX (out 3, through the DC block and 30 dB pad), 1 m. **RX − PPS-IN = +50 cm, ≈ +2.4–2.5 ns** at a velocity factor of 0.66–0.70 (dielectric unknown), plus the DC block's and pad's own few cm, not measured |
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

## Leg 1b, dithered start (captured 02:48Z by the lead under Bob's standing go; reduced 2026-10-30)

`--subdev B:0 --dither-ns 5 --dither-steps 32 --seconds 128`, tool sha 702de1695cd5, the same wiring as leg 1, 128/128
`ok`, master clock 200 MHz. Record: gt `~/x310ppsraw/x310ppsraw-leg1b-dither-20261030T024825Z.npz`. Two shots per
(rate, step).

- **The DDC's decimation grid follows the timed start.** As the start moves earlier in 5 ns steps, the spike stays in
  one output sample and then hops to the next:
  - at 12.5 MS/s: at dither **50 ns**, the shots split one each side, and again at **135 ns**, one 12.5 MS/s sample
    (80 ns) plus one step later;
  - at 6.25 MS/s: at **60–65 ns**, split the same way; the next hop falls beyond the 155 ns sweep.

  Between hops the energy moves smoothly into the neighbouring sample, which confirms the reading. So the method works,
  and the arrival is located to about one step (±2.5 ns).
- **Reading the hop.** Measured from the window's first timestamp, sample j carries the label t_start + j/rate. Where
  the label jumps, the spike's lag behind the boundary is X = 23.344 samples at 12.5 MS/s (the two hops give 23.375 and
  23.313) and X = 23.609 samples at 6.25 MS/s. Averaged over a uniform sub-sample phase, the lag of the output label
  behind the PPS edge is X − 0.5:

  | rate | mean lag | in time |
  |---|---|---|
  | 12.5 MS/s | **22.844 samples** | **1827.5 ns** (±~3) |
  | 6.25 MS/s | **23.109 samples** | **3697.5 ns** (±~3) |

- **Fitting t = c + N/rate to the two:** **N = 23.38 ± 0.05 output samples** and **c = −42.5 ± ~7 ns**. The constant c
  is NOT a cable number yet. It holds all of these together:
  - the RX-leg cable minus the PPS-IN cable (lengths not recorded);
  - the amp's out-3 − out-1 skew (the swap test is not run);
  - the difference between where PPS-IN triggers (a threshold crossing) and where the 15 pF spike peaks (the edge's
    maximum slope), a few-ns-class term set by the edge's rise time;
  - any DSP delay fixed in master-clock ticks rather than output samples.

  A negative c means the sum is not dominated by the RX cable being longer.
- **Against 08-31:** 22.09 samples, or 1767.2 ns at 12.5 MS/s, through the WBX on the M600 pulse. Today's BasicRX
  figure at the same rate is **+60 ns longer** (22.84 samples). The record cannot attribute that difference: the path
  (BasicRX against WBX), the reference (amp against M600) and the edge detector all differ. Leg 2 (WBX TX/RX, same
  cable) isolates the path term.
- **Not a paper number until** the swap test, the cable lengths and leg 2 are in. What this leg settles is the method
  (dithered timed start, located to one tick), N at the BasicRX (23.4 output samples), and that the delay is
  rate-proportional to within c.

### Pass-through on out 3 (the lead's suggestion)

The GNSSDO+ pulse is ~5 ms wide, and SDP2 (out 2) sees the falling edge at +5.0000 ms. If out 3 passes the same pulse,
the 15 pF gives a NEGATIVE spike at +5 ms in out 3's capture too. That is evidence of pass-through on the very output
we measure. The windows here end at +3 ms. A cheap check: `--seconds 16 --win-s 0.0065`, about 0.65 MB per shot,
covering −1 to +5.5 ms.

**Done 02:55Z (the lead; checked by me from the record).** `--seconds 16 --win-s 0.0065`, 16/16 `ok`, gt
`~/x310ppsraw/x310ppsraw-out3-fall-20261030T025535Z.npz`. In **every shot** Q/B carries:
- a positive spike at the rise (+1.840 µs at 12.5 MS/s, +3.680 µs at 6.25);
- a **negative spike exactly 5.00000 ms later** (to one sample, 80 / 160 ns), at the same sample offset;
- the two of nearly equal size: 0.0011–0.0013 against 0.0011–0.0013 FS at 12.5 MS/s, about 13σ each.

So **out 3 carries the GNSSDO+'s own 5.000 ms pulse**, as out 2 does at SDP2. That is strong evidence that the outputs
in use pass the input pulse through, and so for the swap test's premise that out 1 and out 3 differ only by skew.
Hardy's pull-the-PPS-input test is the proof: if the outputs go dead, nothing is derived from the 10 MHz.

**The cable term is small.** RX − PPS-IN = +50 cm, ≈ +2.5 ns, against c = −42.5 ns. So ≈ −45 ns of c is the amp's
out-3 − out-1 skew (the swap test measures it), the edge-reference difference, or a DSP delay fixed in master-clock
ticks. The swap separates the first from the other two.
