# What holdover demands of a BBG arm: how good, how many, and how long a warm-up

**Date:** 2026-09-21 · **Status:** simulation from measured constants; the assumptions are
listed and one of them is unmeasured · **Tool:** `tools/bbgkf.py warmup`

A BBG clock holds over by having watched broadcast transmitters *before* GNSS went away.
That raises three design questions that have to be answered before any hardware is
specified:

1. **How long must a clock see the sky** before its arms are calibrated?
2. **How good must an arm be** to carry a holdover inside the gen-1 10 ns budget?
3. **How many arms** does it need?

All three are answerable from the filter plus constants we have measured, without a
bench. All three answers below are simulation, and the section on assumptions is not
boilerplate — one constant is a guess and it is named.

## 1. Sky time saturates in MINUTES, not hours

Median of 40 seeds, one arm at 1 ns, 1 Hz, 300 s outage:

| sky time before the outage | arm bias learned to | holdover error @300 s |
|---|---|---|
| 60 s | 0.32 ns | 0.8 ns |
| 300 s | 0.22 ns | 0.6 ns |
| 900 s | 0.22 ns | 0.5 ns |
| 7200 s | 0.22 ns | 0.6 ns |

**Two hours of sky is worth almost nothing over five minutes.** The reason is structural,
not a quirk of these numbers: the arm's bias is modelled as a random walk, so its estimate
converges to a **steady-state floor** set by the balance between `Q_BIAS` and the
measurement rate — not to zero as 1/sqrt(N). Past the point where that floor is reached,
more observation buys nothing.

This is a favourable result for deployment. A clock that is moved, power-cycled, or whose
GNSS recovers briefly does not need a long requalification; it needs minutes.

**The counterpart is unfavourable and worth stating in the same breath:** a clock that has
*never* seen the sky has an unobservable bias on every arm, and this does not improve with
time. Holdover is not a property a BBG clock has; it is a property it has *earned*, and
the earning is quick but not optional.

## 2. An arm must be better than about 10 ns

One arm, 300 s sky, 300 s outage, median and p90 over 40 seeds:

| arm noise | bias learned | holdover @300 s (median) | **p90** | vs no-arm coast |
|---|---|---|---|---|
| 0.3 ns | 0.21 ns | 0.3 ns | 0.5 ns | 12600x |
| 1 ns | 0.22 ns | 0.6 ns | 1.5 ns | 5500x |
| **10 ns** | 0.62 ns | 3.6 ns | **9.5 ns** | 890x |
| 50 ns | 2.90 ns | 19.2 ns | 37.3 ns | 166x |
| 250 ns | 14.44 ns | 52.2 ns | 127.3 ns | 61x |

**A single arm at 10 ns RMS lands exactly on the gen-1 10 ns budget at p90.** That is the
specification this analysis exists to produce:

> **For a single-arm 300 s holdover inside 10 ns, the arm must be at or below ~10 ns RMS.**

Mapping that onto what has actually been measured in this project:

| arm class | measured | verdict for single-arm holdover |
|---|---|---|
| ATSC pilot, VHF, timestamped | 2.39 ns | **passes with margin** |
| ATSC pilot on a $25 dongle | TDEV 1.0 ns @10 s | **passes with margin** |
| PN511 two-transmitter differential | ~250 ns residual, multipath-limited | **fails by 1.5 orders** |
| AM carrier phase | ~18 m ≈ 60 ns | **fails** |

Note the response is strongly sub-linear: a 50x worse arm gives only a 32x worse holdover,
because the filter averages the arm against the clock's own model. A bad arm is not
useless — it is just not sufficient alone.

## 3. More arms buy roughly sqrt(N), which rescues the mediocre ones

300 s sky, 300 s outage, independent biases:

| arms | at 10 ns each | at 50 ns each |
|---|---|---|
| 1 | 3.6 ns (p90 9.5) | 19.2 ns (p90 37.3) |
| 2 | 3.8 ns (p90 9.5) | 13.7 ns (p90 30.0) |
| 3 | 2.5 ns (p90 7.8) | 12.5 ns (p90 30.9) |
| 5 | 2.1 ns (p90 4.7) | 7.5 ns (p90 18.6) |
| 8 | 1.5 ns (p90 5.5) | 8.2 ns (p90 17.8) |

Eight arms improve on one by 2.4x where sqrt(8) = 2.8, so this behaves as independent
averaging and nothing more. The practical consequence:

> **Five arms at 50 ns are worth about one arm at 10 ns** — at the median. At p90 they are
> still 18.6 ns, so quantity does not fully substitute for quality where the requirement is
> a bound rather than an average.

This is the argument for a receiver that can watch several transmitters at once, and it is
also the argument for not trying to rescue the AM rung by adding stations.

## 4. An independent check that the clock model is right

The "no-arm coast" column is an identical filter with no arms, predicting open loop on the
same random draws. It gives **2900–4600 ns at 300 s**.

The real i210 PHC, measured open-loop against the TICC on 2026-09-20, coasted **3731 ns in
6 minutes**. The simulation was not tuned to that number. This is a **third** independent
route to `Q_FREQ = 3.0` — the others being measured free-run ADEV and empirical 1-sigma
coverage — and the first that checks the end-to-end path rather than the constant.

## Assumptions, including the one that is a guess

- **`Q_BIAS` is NOT measured.** It is the rate at which an arm's lumped bias (receiver
  delay + transmitter clock offset + ambiguity) wanders, and nothing on this bench has yet
  watched one arm long enough to bound it. Sweeping it over 0.005–0.10 ns/sqrt(s) changes the
  *learned bias sd* by 4.5x (0.11 -> 0.49 ns) but changes the **holdover error by almost
  nothing** (0.5 -> 0.7 ns), because the holdover is dominated by the clock and the arm
  noise rather than by bias wander. **The conclusions above are therefore insensitive to
  the one constant we are guessing**, which is the only reason they are offered.
- **The arm is assumed continuously available at 1 Hz throughout the outage.** Real
  broadcast arms fade, and a 300 s outage with a 50% duty arm is not modelled here. This
  is the largest unmodelled optimism in the analysis.
- **Arm biases are assumed independent.** They are not, for arms sharing one antenna and
  one receiver: the PN511 differential's ~250 ns residual is multipath, which is common-mode
  across co-sited arms. Correlated biases would flatten the sqrt(N) curve in section 3, so
  **treat the multi-arm numbers as an upper bound on the benefit.**
- **The clock is the bench i210's commodity crystal**, which is not the field part. A
  better oscillator shifts the no-arm coast column and therefore every "gain" figure, but
  does not change the arm-quality threshold in section 2 — that is set by the arm.
- 300 s outage only. Longer outages are not a scaled version of this: the clock term grows
  as tau^1.5 for random-walk FM while the arm term does not grow at all.

## What would replace the guess

A long GNSS-present capture on one arm, with the residual `z_arm - phase_extint`
differenced and its ADEV taken. That is `Q_BIAS` directly, and it needs no outage — only a
warm bench and patience. It is the cheapest remaining item that converts an assumption in
this document into a measurement.
