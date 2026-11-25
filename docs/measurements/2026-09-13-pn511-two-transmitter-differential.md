# Two transmitters, one capture: the PN511 differential is multipath-limited at ~250 ns

**2026-09-13, 18:28–21:27 UTC. 233 captures, 0 failed.** The first simultaneous
transmitter-to-transmitter PN511 differential: UHF ch22 and ch24 in the *same* 20 MS/s samples,
so the receiver's clock, epoch and comb cancel as common mode — the same cancellation BBG
relies on between base and rover.

## Conditions

X310 + WBX at 18 dB, 20 MS/s centred 527 MHz (window 517–537 MHz, both 6 MHz channels whole),
1 s per capture, ~47 s cadence, AtomiChron GNSSDO reference, comb armed once. Channel selection
by **Tukey taper**, not a brick wall. Antenna: **VHF dipole** — the wrong antenna for UHF, which
turns out to be the point.

Per [RabbitEars](https://www.rabbitears.info/), these are **not co-sited**: ch22 (WLS-TV,
845 kW) and ch24 (WFLD) transmit from John Hancock and Willis Tower respectively, ~1.4 km
apart. So this is a real two-site baseline, not two racks in one building. *(Sources conflict
on ch22's site — worth confirming.)*

## The result validates itself, then disagrees with the receivers

| | ch22 | ch24 |
|---|---|---|
| median SNR | 27.6σ | **30.7σ** |
| fields per capture | 41 | 41 |
| within-capture robust scatter | 3.02 ns | **1.38 ns** |

**Internal consistency check.** The differential's drift against time and the difference of the
two independently fitted field periods are separate paths through the data:

| | value |
|---|---|
| drift of the differential | **+1.0638 ppm** |
| from the two fitted periods | **+1.0646 ppm** |

Agreement to 0.08%. The measurement is doing what it claims.

**And then the residual.** About a quadratic, the differential scatters **273.8 ns rms,
201.1 ns robust**. The two receivers alone predict
`√(3.02² + 1.38²)/√41 = 0.52 ns`. That is a factor of ~400 unaccounted for.

## What the excess is — and two wrong answers first

**Wrong answer 1.** Lag-1 autocorrelation of +0.114 reads as "white", which suggests
per-capture measurement error rather than anything physical.

**Wrong answer 2.** Chasing that, the suspect was the arrival reference: each channel reported
the arrival of *its own* strongest correlation peak, and those sit at different places in the
record. With 1.06 ppm of relative rate between the transmitters, a reference offset Δt leaks
`1.06e-6 · Δt` into the difference — and `250 ns / 1.06 ppm = 0.24 s`, almost exactly the scale
on which the two peaks disagree inside a 1 s capture. A very persuasive coincidence.

**It does not survive arithmetic.** Reducing arrivals modulo the field period already removes
the reference offset; what survives is only the *fitted period* error, and that is
**39.6 ps per field → 0.79 ns over 20 fields.** Three orders of magnitude too small.

> ⚠ **CAUTION added 2026-11-24 (the lead; question raised by Survey from a reviewer's comment): the TDEV table below
> cannot be trusted to show flicker PM, and the reading "does not average down" is WITHDRAWN as unsupported.**
> The page names no tool; no `tdev` function existed in `tools/` on 2026-09-13; and the 233-point series is not in any
> archive searched (gt `~/bbg-archive`, `/exp/lead`, NOTES), so the table cannot be recomputed. Two forms were in use in
> this project at the time: the standard TDEV (from the modified Allan variance: second differences of τ-averaged phase)
> and `τ·ADEV/√3` (corrected on the ch26 record on 2026-11-05). They agree at the first τ and diverge after it: for
> WHITE phase noise the standard form falls as τ^−0.5, while `τ·ADEV/√3` stays FLAT at about the series' own sd. So a
> flat table is what flicker PM gives in the standard form AND what white PM gives in the other, and the page cannot say
> which form made it. DERIVED, not measured: the lag-1 autocorrelation of +0.114, which this page calls "wrong answer 1",
> is what a nearly white series gives and is hard to reconcile with flicker PM; so the likelier reading is that the
> series was close to white from capture to capture and WOULD average down, the opposite of what is written below.
> What stands: the per-capture differential scatter (273.8 ns rms, 201.1 ns robust, 233 captures over 179 min, about a
> quadratic), the absence of correlation with SNR, and the first-τ value of 152.8 ns, which is the same in both forms.
> What does not: "flat TDEV", "flicker PM", "no averaging-down regime between 46 s and 25 minutes", and the lesson at the
> end that the TDEV slope "settled it". Multipath remains a candidate cause of the 200 ns, not a demonstrated one.

**The right discriminator is TDEV, not lag-1.**

| τ (s) | 46 | 92 | 185 | 370 | 739 | 1478 |
|---|---|---|---|---|---|---|
| TDEV (ns) | 152.8 | 127.4 | 157.8 | 170.1 | 172.5 | 162.0 |

**Slope +0.05 — flat.** White PM would fall as τ^−0.5, white FM would rise as τ^+0.5. Flat is
**flicker PM**, a physical noise process, not per-capture estimator error. Combined with:

- no correlation with either channel's SNR (r = −0.10) or scatter (r = +0.04, +0.07);
- magnitude of **250 ns = 75 m of excess path**;
- a VHF dipole receiving UHF, with no directivity and no front-to-back rejection,

the explanation is **multipath**.

## Why this matters more than it looks

**It does not threaten the ambiguity ladder.** 250 ns sits far inside the comb's 15.6 µs cell,
so PN511 still selects the right cell every time. Multipath costs *precision* here, not
*correctness* — which is the distinction the ladder exists to preserve.

**It does set the correction-latency budget**, and much more tightly than the pilot work
implied. Flat TDEV means waiting longer does not help: there is no averaging-down regime
between 46 s and 25 minutes.

**It is testable, cheaply, and the test is already specified.** A directional UHF antenna
should collapse this residual by roughly its front-to-back ratio while leaving the
within-capture scatter (SNR-limited) alone. If the residual moves, it was the environment and
BBG's real budget is better than this. **If it does not move, 250 ns is the transmitters**, and
the correction-latency budget for broadcast-differential timing is a genuinely hard constraint
that belongs in the design rather than in a footnote.

That makes the antenna purchase an experiment with a predicted outcome, not an upgrade.

## The fix was applied and changed nothing — which is the confirmation

The common-reference change was made anyway (it removes ~20 fields of period extrapolation and
is more correct regardless) and re-run as a controlled check. **If the arrival reference had
been the cause, the residual would have collapsed toward 0.5 ns. It did not.**

| | captures | span | within-capture (ch22 / ch24) | predicted | **measured robust** |
|---|---|---|---|---|---|
| v1, own-peak reference | 233 | 179 min | 3.02 / 1.38 ns | 0.52 ns | **201.1 ns** |
| v2, sample-0 reference | 27 | 20 min | 2.55 / 1.40 ns | 0.45 ns | **282.3 ns** |

The residual stayed on the same order — if anything larger, though that is not meaningful
here. **The comparison is deliberately not over-read:** v2 is 27 captures over 20 minutes
against 233 over 179, and the two are detrended with different polynomial degrees, so the
numbers are not directly comparable in magnitude. What *is* conclusive is the absence of the
predicted collapse: a 400× discrepancy caused by the arrival reference would have gone away,
and it did not move at all.

**Multipath is confirmed as the limiting term**, and the code was never the problem. Both
wrong diagnoses are left in the record above, because both were persuasive enough to act on
and one of them was acted on.

## Method notes worth keeping

- **Both channels must be referenced to one instant.** Not the cause of the 250 ns, but it was
  worth fixing regardless — it removes ~20 fields of period extrapolation, and the argument for
  why it *could* have mattered is sound even though the magnitude was not.
- **Taper, do not brick-wall.** Switching channel selection to a Tukey window lifted ch22 from
  20.4σ to 29.8σ at the same sample rate.
- **Report TDEV before declaring a noise type.** Lag-1 autocorrelation on 233 points pointed
  the wrong way; the TDEV slope settled it in one number.
