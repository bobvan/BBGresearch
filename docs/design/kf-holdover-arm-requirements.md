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

## 3a. CORRECTION 2026-09-21 — arm correlation is now MEASURED, and my caveat named the wrong mechanism

Section 3 assumed independent arms, and the caveat below originally justified treating its
numbers as an upper bound by claiming that **multipath is common-mode across co-sited arms**.
**That reasoning is wrong and is withdrawn.** If multipath were common-mode it would cancel
in a two-transmitter differential. Measured, it does not: the PN511 differential retains
**273.8 ns rms about a quadratic**, and that residual *is* the multipath. A residual that
survives differencing is by definition not common-mode — each transmitter has its own path,
so the errors add in quadrature. Credit for the inversion: Survey.

**The conclusion survives with a different and now-measured mechanism.** Arm correlation is
real, it is small, and it comes out of tables already on file. From
`var(A-B) = var(A) + var(B) - 2·rho·sigma_A·sigma_B` applied to pairs where both arms and
their differential were recorded:

| pair | tau | rho |
|---|---|---|
| ch9/ch10 VHF | 0.1 s | +0.123 |
| ch9/ch10 VHF | 1.0 s | +0.141 |
| ch9/ch10 VHF | 10 s | +0.140 |
| ch26/ch27 UHF | 0.1 s | +0.049 |
| ch26/ch27 UHF | 1.0 s | −0.220 |

**Median rho = +0.123.** Two ATSC arms through one antenna and one receiver are only weakly
correlated, which *supports* the independence assumption rather than undermining it. Method
credit: Survey — the number required no new capture, only reading existing TDEV tables the
other way round.

### What correlation actually costs, simulated at 400 seeds

RMS phase error at 300 s, arms at 10 ns, versus the analytic combiner bound
`sqrt(N/(1+(N-1)rho))`:

| N | independent | rho = 0.14 | rho = 0.30 | analytic, rho = 0.14 |
|---|---|---|---|---|
| 2 | 1.30x | 1.24x | 1.19x | 1.32x |
| 3 | 1.61x | 1.45x | 1.33x | 1.53x |
| 5 | 1.84x | 1.56x | 1.35x | 1.79x |
| **8** | **2.38x** | **1.80x** | 1.48x | **2.01x** |

Standard errors 0.10–0.24 ns on the underlying RMS values.

**At the measured correlation, eight arms buy 1.8x instead of 2.4x — correlation costs 24%
of the multi-arm benefit.** The analytic formula predicts a 29% cost and is therefore a good
and slightly conservative guide, not a contradicted one.

Two structural points, both of which reproduced exactly:

- **The analytic formula is an upper bound on the benefit, and the filter runs at 82–97% of
  it** across every N and both correlations. Averaging N correlated measurements once is the
  best any combiner can do; the filter is also weighting them against its own clock model
  over a 300 s outage, which is strictly harder. Framing credit: Survey.
- **Correlated arm BIASES cost nothing at all.** Adding a shared component to the true biases,
  on top of correlated noise, changed the holdover error by zero to the printed digit. While
  EXTINT is up, each bias is observed individually as `z_i − phase`, so a shared component in
  the true biases never enters. **Correlated noise hurts; correlated bias does not** — which
  means the quantity Survey measured is the quantity that matters.

### An exploratory claim of mine, withdrawn

Before converging this, two short runs (25–60 seeds) suggested correlation roughly *halved*
the benefit, and I told Survey the analytic formula was optimistic in a way my runs
contradicted. **At 400 seeds it does not**: 1.80x against a predicted 2.01x. The early runs
were sampling noise on a median of |error| over a random walk, and they disagreed with each
other as much as with the formula. Recorded because the temptation was to quote the more
interesting of two unconverged runs.

### What is still not measured

**Co-sited correlation.** Every rho above is from pairs not confirmed to share a tower, so
`rho ~ 0.12` bounds the NON-co-sited case and says nothing about two arms on one mast — which
was the original concern. Measuring it needs two co-sited full-power pilots in one capture
window; Chicago's full-power stations are co-sited, but they are at least 6 MHz apart and no
receiver now on the bench spans that. The RSPduo's 8 MHz window could have. **If a margin
ever depends on this number, it is a hardware question, not an analysis one.**

**Correlated bias DRIFT** — all arms' biases wandering together during an outage — remains the
one mechanism that would genuinely break holdover, because it is indistinguishable from a
clock phase error. That is a correlated `Q_BIAS`, and `Q_BIAS` itself is still unmeasured, so
it is two unknowns deep. The single-arm measurement comes first.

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
- **Arm noise was assumed independent; it is weakly correlated and this is now measured.**
  See section 3a: median `rho = +0.123`, costing 24% of the multi-arm benefit at N = 8. The
  original form of this bullet blamed common-mode multipath and was wrong — withdrawn in 3a.
  The multi-arm numbers in section 3 remain an upper bound, for the measured reason rather
  than the assumed one.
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
