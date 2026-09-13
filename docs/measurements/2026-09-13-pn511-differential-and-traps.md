# Why the single-transmitter run was abandoned for a differential, and three traps on the way

**2026-09-13, afternoon.** An interleaved single-transmitter PN511 run was started to answer
whether the ~3 ns per-field residual is **noise** (so averaging resolves a UHF pilot cycle) or
a **standing multipath bias** (so it does not). It was stopped after 114 captures because
**it cannot answer that question even in principle**, and replaced with a simultaneous
two-transmitter differential. The reasoning is worth recording, as are the three faults found
getting there — all three were silent.

## Trap 1: a Unix epoch in float64 quantises at 238 ns

The first analysis computed sync phase as `np.mod(t_absolute, field_period)` with
`t_absolute` a Unix timestamp.

    Unix epoch ≈ 1.789e9 s;  np.spacing(1.789e9) = 238 ns

**A float64 cannot represent the current Unix epoch to better than ~238 ns.** Every phase
computed that way was quantisation noise. It produced a confident *"a slowly varying bias
dominates, 158×"* — a clean, plausible, entirely manufactured result.

**Rule: never do nanosecond arithmetic on an absolute epoch.** Keep integer seconds separate
from the fraction, or difference against a nearby reference first. Our capture metadata
already provides this as `(full_secs, frac_secs)`; the fault was collapsing the two into one
double. Checked: no committed analysis is affected — the comb and fringe code all work in
sample counts relative to a capture start.

## Trap 2: sparse captures lose a free-running transmitter's cycle count

Fixing the arithmetic gave a *second* wrong answer (a −0.0192 ppm drift where the pilot says
−1.1425 ppm). That one is not an arithmetic fault but a design fault, and it is the reason the
run was abandoned.

A transmitter's sync phase against the GPS second is `(T₀ − S) mod P_tx`. Recovering it
*between* captures means propagating `P_tx` across the gap:

| `P_tx` known to | error accumulated over a 1400 s span |
|---|---|
| 1000 ppb | 1400 µs = 0.058 periods |
| 100 ppb | 140 µs |
| 10 ppb | 14 µs |
| **1 ppb** | **1.4 µs** |

Nanosecond phase over that span needs `P_tx` to **~0.7 ppb**. Measured per-capture scatter:
**41 ppb (ch22) and 6 ppb (ch24)** — accumulating 58 µs and 9 µs. The cycle count between
captures is simply lost, and running longer makes it worse, not better.

**This is a general limit on sparse sampling of a free-running source, not a flaw in the
script.** Continuous tracking would fix it; so would a differential.

## What the run *could* answer: the residual is outlier-free

| | within-capture robust | median rms | **rms ÷ robust** | fraction > 2× |
|---|---|---|---|---|
| ch22 (n=51) | 4.22 ns | 4.33 ns | **1.00** | 4% |
| ch24 (n=51) | 2.56 ns | 2.31 ns | **0.92** | 0% |

A ratio near 1 means the per-field residual is Gaussian-like and **not outlier-driven** — one
real failure mode removed, and it retires the earlier 3.6–110 ns confusion as estimator
artefact. ch24's 2.56 ns over 41 fields implies a **0.40 ns mean**, which would resolve a
1.93 ns UHF pilot cycle at ~5σ.

**Stated precisely: this shows the distribution is clean, not that the residual is white.** A
slow wander *within* the second would give the same ratio and would not average down as
1/√n. Testing that needs the per-field residuals logged, which they were not. So the
averaging claim remains provisional.

## The replacement: both transmitters in the same samples

ch22 and ch24 pilots are 12.0 MHz apart, so **20 MS/s centred at 527 MHz holds both channels
whole** (517–537 MHz). Verified: 20,000,000 of 20,000,000 samples, no overflow.

A differential has none of Trap 2's problem. Each capture yields an **independent** difference,
so nothing is propagated across gaps. The receiver's clock, epoch and comb cancel as common
mode — the same reason BBG differences a base against a rover, and a reminder that the
single-receiver-against-transmitter quantity was never the BBG observable. Residual drift is
only (f₂₂ − f₂₄) ≈ 1.06 ppm, giving 15 ms over four hours against a 24.2 ms period, so it does
not even wrap.

First measurements: **ch22 27.0σ / 3.23 ns, ch24 30.8σ / 1.29 ns, difference +638.770 µs.**

## Trap 3: a spectral mask applied on the wrong frequency grid

The first differential attempt returned **0 good, 2 bad**, which looked like a 20 MS/s capture
limit. It was not — the capture was clean.

In the reference builder the analytic signal is constructed on a **pilot-relative** grid and
only afterwards shifted to the LO. The channel mask was being applied *before* that shift but
with its window expressed in **LO-relative absolute** frequency. For ch24 (pilot above the LO)
the two grids partially overlap, so it worked — at reduced amplitude, which is why it read
21.7σ. For ch22 (whole channel below the LO) the overlap is empty and the mask **zeroed the
reference**, giving exactly 0.0σ.

**A partially-overlapping wrong answer is worse than a total failure**, because one channel
kept working and invited the conclusion that the other channel or the sample rate was at
fault. Fixed by expressing the window pilot-relative. Both channels now detect at 30.8σ and
31.3σ in one capture.

**Rule: a mask and its window must be on the same grid, and the grid changes under a frequency
shift.** State which grid every frequency window is expressed in.

## A free improvement: taper, don't brick-wall

Switching the channel selection from a rectangular mask to a **Tukey taper** (0.4 MHz
raised-cosine edges) lifted ch22 from **20.4σ to 29.8σ at the same sample rate** — before any
of the bandwidth argument. The rectangular mask was costing ~9 dB of peak height as well as
destabilising peak position, which is the same fault that made
[the bandwidth-vs-precision numbers](2026-09-13-pn511-atsc-rung.md) meaningless.
