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
| DC block | "the same one used at FoB1", believed to be the 15 pF (Bob). **Capacitance NOT verified.** It blocks the center conductor only (Bob, 2026-10-30). It is on the **RX leg only**: amp out → 1 m → DC block → 30 dB pad → receiver. The X310 PPS-IN leg is a plain 50 cm cable, per Bob's wiring description, so the time latch is not on a differentiated edge. ✓ *Confirmed by Bob 12:33Z 10-30: the only DC block is on the receiver input; there is none on PPS-IN.* |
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

✓ ***Proof, 12:52:00–12:52:40Z 10-30 (the lead's pull test; reported, not my measurement).*** With the PPS input present,
the outputs pass the GNSSDO+ edge through (5.000 ms wide, at the second). With the input pulled, out 2 became a free-running
50 %-duty divider PPS at +217.103 ms. On reconnect the SDP2 offset went +62.0 → +57.5 ns (n = 16), with no 100 ns-class
step, so the divider did not re-sync onto the output. **So whenever the input is present, every output carries the same
pass-through pulse, which is the swap test's premise.** No X310 session ran during the pull.

**The cable term is small.** RX − PPS-IN = +50 cm, ≈ +2.5 ns, against c = −42.5 ns. So ≈ −45 ns of c is the amp's
out-3 − out-1 skew (the swap test measures it), the edge-reference difference, or a DSP delay fixed in master-clock
ticks. The swap separates the first from the other two.

## Swap test (03:26Z): the amp's output skew is below one dither step

Bob swapped amp outs 1 and 3 **at the amp end only**, cables unchanged. Out 3 now feeds X310 PPS-IN (50 cm) and out 1
feeds the BasicRX (1 m + DC block + 30 dB pad). The run was the same dithered form, 128/128 `ok`; gt
`~/x310ppsraw/x310ppsraw-leg1-SWAP-dither-20261030T032619Z.npz`. Both records were reduced with
`tools/x310ppsraw_hops.py`:

⚠ *Re-reduced the same night with a better hop estimator.* The hop is now placed where the fraction of shots in the
next sample crosses 0.5, interpolated between steps. The first estimator handled shots that split at the hop
inconsistently between records, which moved one value by a whole step. The table below is the re-reduction. The first
version (normal 1827.5 / 3697.5, swapped 1830.0 / 3692.5, c −37.5 ns) is superseded and differed by at most one step.

| | 12.5 MS/s mean lag | 6.25 MS/s mean lag | N | c |
|---|---|---|---|---|
| normal (out 3 → RX, out 1 → PPS-IN) | 1827.5 ns | 3700.0 ns | 23.41 | −45.0 ns |
| swapped (out 1 → RX, out 3 → PPS-IN) | 1830.0 ns | 3697.5 ns | 23.34 | −37.5 ns |
| half the difference = skew(out 3 − out 1) | −1.25 ns | +1.25 ns | | |
| mean = the skew-free delay | **1828.8 ns** | **3698.8 ns** | **23.38** | **−41.3 ns** |

*First version, superseded:*

| | 12.5 MS/s mean lag | 6.25 MS/s mean lag | N | c |
|---|---|---|---|---|
| normal (out 3 → RX, out 1 → PPS-IN) | 1827.5 ns | 3697.5 ns | 23.38 | −42.5 ns |
| swapped (out 1 → RX, out 3 → PPS-IN) | 1830.0 ns | 3692.5 ns | 23.28 | −32.5 ns |
| half the difference = skew(out 3 − out 1) | −1.25 ns | +2.5 ns | | |
| mean = the skew-free delay | **1828.8 ns** | **3695.0 ns** | **23.33** | **−37.5 ns** |

- **The skew is zero within the method's resolution, |skew| ≲ 3 ns.** The two rates give opposite signs, each well
  inside one 5 ns step, which is what the step granularity alone produces.
- So **c ≈ −41 ± ~7 ns (re-reduced; −37.5 in the first version) is neither skew (≲ 3 ns) nor cable (+2.5 ns).** What remains:
  - the edge-reference difference: PPS-IN latches at a threshold crossing, while the spike marks the edge's maximum
    slope;
  - a pipeline delay fixed in master-clock ticks. At 5 ns per tick, −41 ns is about 8 ticks, and nothing here
    pins its sign or origin [A].

  c does not depend on my half-sample labelling convention: shifting both lags by half a sample at their own rate is
  absorbed into N.
- **A third rate would test the model** t = c + N/rate itself. If the decimation chain changes structure between rates
  (halfband stages switching in), N is not one number, and a two-rate fit cannot show that.

## Third rate (5 MS/s, swapped state): the model t = c + N/rate holds

`--rates 12.5e6,5e6 --dither-ns 5 --dither-steps 40 --seconds 160`, 160/160 `ok`; gt
`~/x310ppsraw/x310ppsraw-leg1-SWAP-rate5M-dither40-20261030T033740Z.npz`. An earlier 32-step version beside it is
ignored, because 32 × 5 ns does not span a 200 ns sample. The 12.5 MS/s half of this run repeats at **1828.7 ns**
(1827.5 and 1830.0 earlier). At 5 MS/s the lag is **4640.0 ns**.

**Fitting the three rates** (12.5 MS/s averaged over its three runs, 6.25 MS/s averaged over normal and swapped):
**N = 23.42 output samples, c = −45.7 ns. Residuals are +0.9 / −2.7 / +1.8 ns**, within the ±2.5 ns step resolution.
So within this resolution the BasicRX receive delay is a fixed **≈ 23.4 output samples plus a constant ≈ −46 ± 5 ns**,
over a 2.5:1 range of decimation (16, 32, 40). The constant is still unattributed, as above.

**The X310 BasicRX receive delay at 12.5 MS/s on this wiring: 1829 ± 3 ns** [M, offline-reduced, hop located to ±2.5 ns,
skew-cancelled]. It is ready for the paper's T2 X310 row once leg 2 gives the WBX comparison.

## Leg 2: the WBX path (04:07Z, swapped state)

`--subdev A:0 --antenna TX/RX --freq 50e6 --dither-ns 5 --dither-steps 32 --seconds 128`, 128/128 `ok`, frontend
'WBX-120 RX+GDB', gain 0. Peak 0.015–0.019 FS, so no clip, and the SNR is ~10× the BasicRX's. The cable, DC block,
pad and amp output (out 1) are the SAME as leg1-SWAP; only the far end moved, from the BasicRX to WBX A TX/RX. Record:
gt `~/x310ppsraw/x310ppsraw-leg2-WBX-SWAP-dither-20261030T040717Z.npz`. Through the LO the spike is complex with
arbitrary phase, so `x310ppsraw_hops.py` reads its magnitude for a WBX record. A BasicRX record still reads Q.

During leg 2, NANO1's 300 MHz comb on MadHat's out-2 feed stayed at 38–39 dB (the lead), so no leakage from TX/RX into
that feed was seen.

| path (same cable, swapped state) | 12.5 MS/s mean lag | 6.25 MS/s mean lag | N | c |
|---|---|---|---|---|
| BasicRX (leg1-SWAP) | 1830.0 ns | 3697.5 ns | 23.34 | −37.5 ns |
| WBX TX/RX, LO 50 MHz (leg 2) | **1848.8 ns** | **3720.0 ns** | 23.39 | −22.5 ns |
| WBX − BasicRX | **+18.8 ns** | **+22.5 ns** | | |

- **The WBX's analog path adds ≈ +20 ± 3 ns at 50 MHz**, the same at both rates within one step. That is what an analog
  delay ahead of the ADC should do: it sits in c and not in N. It includes the TX/RX switch and the RX chain to the ADC.
  The two estimators (magnitude here, signed Q on the BasicRX) both locate the same sample hop, so the comparison
  holds at the step resolution [M]. A frequency dependence (other LOs) is not measured.
- **The X310 WBX receive delay at 12.5 MS/s, 50 MHz LO, on this wiring: 1849 ± 3 ns** [M]. That is the one comparable
  to 08-31.
- **Against 08-31 (1767.2 ns, WBX, M600 pulse, a different script): +81.6 ns.** The same M600 pulse read +1770.7 /
  +1795.8 / +1800.5 ns in later runs of yet another script (`docs/reference/folding-a-pulse-against-absolute-time.md`),
  so the old series itself spread over 33 ns. The difference is **unattributed**. Reference pulse, wiring, cable,
  detector and labelling convention all differ. It is one 12.5 MS/s sample (80 ns) to within 1.6 ns, which suggests a
  sample-index or label convention in one of the two analyses [A]. Checking that needs the 08-31 script and is the
  next step before the paper amends the figure.
- **For the paper (claim register, X310 DDC row):** the re-measurement on the GNSSDO+ gives **BasicRX 1829 ± 3 ns
  and WBX 1849 ± 3 ns at 12.5 MS/s**, with the model t = c + N/rate, N ≈ 23.4 output samples, verified over three rates
  on the BasicRX. The 08-31 +1767.2 ns should not be quoted until the 81.6 ns is explained.

### The 08-31 difference, resolved the same night: 1767.2 was never a pure DDC delay

⚠ *Supersedes the "+81.6 ns, a convention lead [A]" bullet above. That bullet is kept as written.* The record already says why:
`2026-09-11-rf-path-delay.md` fits its own WBX positions "without leaning on the 2026-08-31 figures, which were taken
through a different injection path and so are **not a pure DDC delay either**". The 08-31 reading also located the M600's
pulse, whose own offset from the GPS second enters it one for one, and which had ~49 ns two-level disturbances
([[lab-references]]). So the 81.6 ns is a path-and-reference difference, not an analysis convention, and the
one-sample coincidence was a coincidence. My X − 0.5 label convention is also the one an interpolating peak estimator
gives on a one-sample-wide response (at the hop the energy splits equally between two samples, so the interpolated
peak sits half a sample back), so no convention gap exists to explain.

**The comparable earlier result is 09-11's fit** (`pathdelay.py`: WBX, gain 22, the PHC's PEROUT pulse, power-of-two
decimations): **N = 23.212 output samples**, intercept +19.0 ns, rms 5.8 ns, with a per-point sd of 15–26 ns. Today's
N is 23.34 (BasicRX, two rates), 23.39 (WBX, two rates) and 23.42 (BasicRX, three rates). That is 0.13–0.21 samples,
or 10–17 ns at 12.5 MS/s, from 09-11, **inside 09-11's own scatter**, measured on a different source and path.
09-11 also found that **10 MS/s (decimation 20 = 2²·5) uses a different filter chain**: N 16.96 there. The model
t = c + N/rate is for power-of-two-and-×5 decimations as tested here (16, 32, 40). 40 = 2³·5 fitted the same N, which
is worth a line in the paper, but 20 did not on 09-11. Not re-tested.

*Wiring after this page's runs (the lead's change notice, read back 12:33Z 10-30):* amp PPS outs 1 and 3 were swapped BACK.
Out 1 → X310 PPS-IN; out 3 → 1 m → DC block → 30 dB pad → WBX A TX/RX. The BasicRX is unconnected. Every record above is
labelled by its own capture time and wiring.

## Leg 2 repeated a day later, and a check for PPS wander through the amp (2026-10-31)

**The repeat** (the lead, 03:11Z 10-31, the same command as leg 2, 128/128 `ok`; gt
`~/x310ppsraw/x310ppsraw-leg2-WBX-REPEAT-dither-20261031T031130Z.npz`). Amp outs 1 and 3 were back in their NORMAL
mapping by then (swapped back 12:33Z 10-30), so this run also differs from leg 2 by the amp skew, which is ≲ 3 ns.

| WBX TX/RX, LO 50 MHz | 12.5 MS/s | 6.25 MS/s | N | c |
|---|---|---|---|---|
| leg 2 (10-30 04:07Z, swapped) | 1848.8 ns | 3720.0 ns | 23.39 | −22.5 ns |
| repeat (10-31 03:11Z, normal) | 1843.8 ns | 3712.5 ns | 23.36 | −25.0 ns |
| mean, half-difference | **1846.3 ± 2.5 ns** | **3716.3 ± 3.8 ns** | | |

**Run to run, a day apart, the WBX figure moves 5–7.5 ns, one to one-and-a-half dither steps.** The within-run
location (±2.5 ns) is therefore NOT the reproducibility. Quote the WBX delay as **1846 ns, ±3 between two runs a day
apart**. The BasicRX's three 12.5 MS/s runs (1827.5 / 1830.0 / 1828.7 ns) spread 2.5 ns.

**PPS-against-10 MHz wander, tested on the data itself.** The lead's X310 readiness check failed at 03:11:30Z, the
minute this capture started: successive `get_time_last_pps` steps read 1.00000003 / 1.00000006 / 1.0 s, 30–60 ns away
from an exact second, through the BG7TBL amp. It passed at 03:07Z and again at 03:18Z. If the amp's PPS wandered against
the 10 MHz, shots would land in the wrong output sample relative to the run's own hop model.

| run | shots off their own hop model (12.5 / lower rate) | where |
|---|---|---|
| leg 1b | 2/64, 2/64 | all at hop steps |
| leg1-SWAP | 2/64, 1/64 | all at hop steps |
| leg1-SWAP 5 MS/s | 2/64, 2/64 | all at hop steps |
| leg 2 | 1/64, 1/64 | all at hop steps |
| **repeat (the failed-check minute)** | **1/64, 0/64** | at a hop step, 223 s into the run |

**Every off-model shot sits exactly at a hop step**, which is the expected boundary jitter. None is elsewhere. A wander
of 30–60 ns would flip a shot whose sub-sample position lies within that distance of a boundary, i.e. ~40–75 % of shots
at 12.5 MS/s while it lasts. So **no wander affected these captures** [M], within that sensitivity, for wander lasting
more than a shot or two. The script's own latch check (2.2 s after `set_time_next_pps`, fractional second < 1 ns) also
passed at the start of the repeat, so the time was not set across a wander. The readiness-check failure is real and
intermittent. It is recorded here as a condition of the bench, not as an effect on these numbers.

## WBX: three rates, and the delay against LO (captured 03:25–03:40Z 10-31 by the lead; reduced here)

Same wiring as the repeat (normal amp mapping), slot A WBX, TX/RX, dithered 5 ns. Records on gt in `~/x310ppsraw/`, all
`ok`: `x310ppsraw-WBX-3rate-20261031T032539Z.npz`, `x310ppsraw-WBX-150M-20261031T033114Z.npz` and
`x310ppsraw-WBX-500M-20261031T033554Z.npz`. Shot-0 peak / spike SNR: 50 MHz 0.016 FS / ~220; 150 MHz 0.009 / ~120;
500 MHz 0.0016 / ~12. The 15 pF-differentiated spike falls with LO, so all are far from clip.

| LO | 12.5 MS/s mean lag | other rate | N | c |
|---|---|---|---|---|
| 50 MHz, three-rate run | 1842.5 ns | 4647.5 ns at 5 MS/s | 23.375 | −27.5 ns |
| 50 MHz, leg 2 / repeat | 1848.8 / 1843.8 ns | 3720.0 / 3712.5 ns at 6.25 | 23.39 / 23.36 | −22.5 / −25.0 ns |
| 150 MHz | 1837.5 ns | 3707.5 ns at 6.25 | 23.375 | −32.5 ns |
| 500 MHz | 1837.5 ns | 3717.5 ns at 6.25 (38 of 64 shots above the noise gate) | 23.50 | −42.5 ns |

- **The model holds on the WBX path too.** N = 23.36–23.39 at 50 MHz in all three runs, the same decimation delay as the
  BasicRX (23.3–23.4). The WBX's c (−22.5 to −27.5 ns) sits ≈ +18 ns above the BasicRX's, which is the WBX analog
  path.
- **Against LO at 12.5 MS/s:** 50 MHz reads 1845 ns (mean of three runs, spread 6.3 ns); 150 and 500 MHz read 1837.5 ns.
  That is −7.5 ns, only just outside the 50 MHz run-to-run spread. So a WBX delay change from 50 to 500 MHz is **not
  resolved, and bounded at about ±10 ns** [M]. For a 20 ns budget it is small, but an absolute-time claim through the
  X310 at UHF should carry it.
- The 500 MHz 6.25 MS/s point is the weakest: SNR is low and the hop rests on 38 shots. Read its c with that in mind.

### Tool fix found by this reduction (`tools/x310ppsraw_hops.py`, 2026-10-31)

At 500 MHz and 6.25 MS/s the per-shot argmax over its −50…+200 sample window grabbed NOISE, and the tool reported
phantom "hops" at +46 / +92 / +142 samples (lag 12,170 ns, N 129). Two guards now:
- **Shots are kept only if their peak beats the 99.9 % quantile of NOISE-window peaks** of the same length, taken from
  that run's own pre-edge data. A fixed 6σ gate was tried first and dropped 35 good BasicRX shots, whose ~6.6σ spike
  still beats any noise-window maximum.
- **A rate is refused as UNRELIABLE** if the peak indices span more samples than its hops explain, or the hops are not one
  sample period apart. That guard FIRED on the 500 MHz record with the gate disabled.

**Effect on values already on this page:** re-reduced with the gate, every value moves by at most one half-step
(2.5 ns), which is the method's resolution:
- leg 1b at 6.25 MS/s: 3700.0 → 3697.5 ns;
- the 5 MS/s run: 4640.0 → 4642.5 ns.

The tables above are kept as first reduced. Conclusions and quoted uncertainties are unchanged.
