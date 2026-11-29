# Overnight three-way comparison across three WWV frequencies

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** The 10 MHz arm at 57.3 dB is **unverified as WWV; presumed the laboratory carrier** (03:04 to 10:11Z 2026-09-12, no ticks demonstrated). The 5 and 2.5 MHz arms are unverified. A laboratory leak need not reach two receivers through the splitter alone, so the comparison's common-path premise is not established for that arm either. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**2026-09-12, 03:04–10:11 UTC.** Seven hours, 49 blocks, ~1215 simultaneous captures,
cycling WWV 10 → 5 → 2.5 MHz. The X310 and the RTL-SDR share one splitter and capture
together, so transmitter and propagation are common-mode; each block is one invocation with
its own comb arming.

## Result

**Per block**, because that is the unit over which the comb's phase is fixed:

| WWV | carrier SNR | blocks | reps | X310 comb+PPS vs GPS | **RTL comb+PPS vs X310 GNSS** |
|---|---|---|---|---|---|
| 10 MHz | 57.3 dB | 17 | ~~415~~ **425** | 2.84 ns | ~~5.69 ns~~ **5.43 ns** *(corrected 2026-11-05, below)* |
| 5 MHz | 25.7 dB | 16 | 400 | 2.93 ns | 60.83 ns |
| 2.5 MHz | 18.9 dB | 16 | 400 | 2.71 ns | 108.65 ns |

(medians of the per-block standard deviations)

> ⚠ **CORRECTED 2026-11-05 (Caleb, while drawing the paper's F5 from the raw).** The 10 MHz row was computed while
> the run's LAST block was still in progress. `parse_blocks.py` was written at 10:08Z, and the final 10 MHz block ran
> 10:02:40–10:11:24Z, so the table held 16 complete blocks plus 15 of the last block's 25 reps: **415**. Over the
> complete log the same parser gives **425 reps and a median per-block sd of 5.43 ns** (RTL vs comb 4.90 ns). The
> 5 and 2.5 MHz rows were complete at the time and reproduce exactly (60.83 / 108.65 ns, 2.93 / 2.71 ns), as does the X310 column at 10 MHz (2.84 ns). The quadrature
> reading below (√(4.9² + 2.8²) = 5.6 ns) is unchanged in substance. Raw and parser, sha256-verified against MadHat:
> gt `~/bbg-archive/calibration-paper-sources/2026-09-12-three-way-multifrequency/`.

> ⚠⚠ **CORRECTED 2026-11-05 (Caleb), and this one changes the reading: the 5 and 2.5 MHz RTL figures are NOT agreement
> figures. They are the WRAP CEILING of the statistic.** The RTL column is a linear sd of a phase wrapped into ±P/2, and
> for a uniformly random phase that statistic is P/√12: **57.7 ns at 5 MHz and 115.5 ns at 2.5 MHz**, against the 60.83
> and 108.65 recorded. A circular test on the same rows: the Rayleigh test of the 25 reps in each block against a
> uniform phase (closed-form p, Zar 1999 eq. 27.4; a Monte Carlo threshold was tried first and two blocks sit on it,
> so its counts moved with the seed):
>
> | WWV | blocks resolved, p < 0.05 | p < 0.01 | median R | median circular sd |
> |---|---|---|---|---|
> | 10 MHz | **17 / 17** | 17 / 17 (min p 1e-15) | 0.945 | 5.3 ns |
> | 5 MHz | **1 / 16** (0.8 expected by chance) | 0 / 16 | 0.231 | 54.5 ns (ceiling 57.7) |
> | 2.5 MHz | **2 / 16** (0.8 expected by chance) | 0 / 16 | 0.206 | 113.1 ns (ceiling 115.5) |
>
> So the RTL arm is **resolved at 10 MHz and NOT resolved at 5 or 2.5 MHz**: no agreement was measured there, and
> "degrading 19× from 10 MHz to 2.5 MHz" describes a statistic saturating, not a receiver degrading. It is a **cliff,
> not a slope**. The practical reading below, *this method needs a strong carrier*, stands, and more strongly. What
> must not be quoted is "61 ns at 5 MHz" or "109 ns at 2.5 MHz" as a performance. Same family as CLAUDE.md's
> *a residual rms ≈ cell/√12 is a uniform wrap, not precision*. The X310 column is an unwrapped absolute offset and is
> unaffected.

**The X310 arm is independent of frequency at 2.7–2.9 ns**, as it must be — it is the same
hardware comparing two clocks on identical samples, and the broadcast carrier is only the
readout. **The RTL arm is entirely governed by carrier SNR**, ~~degrading 19× from 10 MHz to
2.5 MHz~~ *(corrected 2026-11-05: resolved at 10 MHz, unresolved, at the wrap ceiling, at 5 and 2.5 MHz; see above)*. At 10 MHz the 5.43 ns (5.69 as first computed, on an incomplete log) is consistent with the two receivers' own comb-epoch
qualities added in quadrature (√(4.9² + 2.8²) = 5.6 ns), so the carrier is not the limit
there; at 5 and 2.5 MHz it plainly is.

The practical reading: **this method needs a strong carrier.** It is not a 2.5 MHz technique.

## A cross-rate confirmation of the DDC delay, for the fourth time

The X310's offset sits at **+1869 ns at 12.5 MS/s and +944 ns at 25 MS/s**. The difference,
925 ns, against 23.2 output samples of DDC group delay predicting 23.2 × (1/12.5 − 1/25) µs
= **928 ns**. That figure was measured in an unrelated experiment and has now survived at
four sample rates.

## Why the block *means* move, and why that is not receiver performance

**The observation below is sound and its original explanation was refuted on 2026-09-14. The
evidence offered as confirmation actually refutes it, which is why this is kept in full.**

Aggregating the night gives a misleadingly large scatter (25 ns for the X310 arm, 25–110 ns
for the RTL arm). The absolute offset moves between blocks while staying fixed within one —
**that part stands and is the useful result: analyse this run per block, never pooled.**

*Original explanation, now withdrawn:* "**the comb is re-armed at the start of every block**,
and a frequency-mode PEROUT takes whatever phase it has at arming."

*Original test, which the doc reported as passing:* block means divided by the 25 ns comb cell
leave a residual of **1.99 ns at 10 MHz and 4.77 ns at 5 MHz** — i.e. **the means move in whole
cells**. (At 2.5 MHz the residual is 6.79 ns, but there the block means are themselves uncertain
by ~22 ns, so the test has no power.)

> ### The test passed, and it was evidence against the hypothesis
>
> **Whole cells is a cell-selection signature, not an arming-phase one.** An arbitrary arming
> phase would move the means *uniformly* over the cell, not quantise them to integer multiples
> of it. The very residuals quoted as confirmation — 1.99 and 4.77 ns against a 25 ns cell — are
> the fingerprint of the pulse picking a different cell between blocks.
>
> Arming was measured on 2026-09-14 to be **deterministic** (15 interleaved armings spanning
> 6.8 ns of 15625; KS rejects uniformity at p = 1.8×10⁻⁵), so the withdrawn mechanism cannot
> produce this at all.
>
> **The correct attribution is weak pulse detection**, the same mechanism as the
> [16-of-751 cell slips](2026-09-13-atomichron-reference-swap.md) measured later, where slip
> rate ran 20.6% in the lowest pulse-sigma decile against 0.3% elsewhere. **This run's `psig`
> column should be re-read against its block means** — that is an open analysis task on existing
> data, needing no bench time.
>
> The general lesson is the sharper one: **a test that confirms a hypothesis while its
> *quantisation* contradicts it has been read for its headline and not its shape.** "The test
> passes" was true. It was passing for the other side.

A pleasing detail: the comb cell is **25 ns at all three frequencies**. The comb's 15.625 µs
ambiguity times each carrier leaves fractional 0.25, 0.125 and 0.0625 cycles, and multiplied
back by each period that is 25 ns every time.

## A ~49 ns two-level effect, not explained

The X310's own comb-vs-GPS offset takes two values all night, about 49 ns apart, at both
rates:

```
12.5 MS/s   1869 1871 1871 1822 1823 1868 1872 1819 1868 ...
25   MS/s    944  950  944  944  901  902  950  944  900 ...
```

Blocks with intermediate means (1830, 1840, 1843, 1860) and 22–26 ns scatter are ones where
it switched *during* the block.

**My first explanation was wrong and the log disproves it.** I guessed ts2phc was stepping
the PHC. It never steps: every entry all night is `s2`, frequency-only, holding a median
offset of 0 ns with p10/p90 at ∓5 ns. But its offset *tail* reaches **min −47, max +51 ns** —
the same ~49 ns quantum. So something in the i226's PPS timestamping or PEROUT arming has a
~50 ns granularity, and both ts2phc and our epoch see it. Not diagnosed further.

It moves the between-block level only; within a block the X310 arm is 2.7–2.9 ns regardless. *(Precision added 2026-11-05: as a MEDIAN of per-block sd. 7 of 49 blocks switch during the block and read 10–26 ns; the 42 step-free blocks pool to 2.73 ns. The effect was later traced to the M600's PPS, `2026-09-13-atomichron-reference-swap.md`.)*

## What this adds

- The **10 MHz figure now rests on 425 captures across 17 independent comb armings** *(415 as first written, on an incomplete log; corrected 2026-11-05)*, not a
  single run of 16.
- **Cross-frequency agreement**: the same technique on three independent carriers gives
  block means consistent with a common offset plus whole comb cells, which one frequency
  could not have shown.
- **A scaling law worth knowing**: the comparison degrades as the carrier weakens, and at
  10 MHz it has already stopped being carrier-limited.
