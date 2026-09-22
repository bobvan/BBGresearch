# Sub-tick sawtooth on a PHC periodic output: the general statement

**2026-09-20.** Written at PePPAR-Fix's request after the `r = 0` correction propagated from
BBG's comb to their 1 PPS output. It is deliberately stated in terms that do not mention combs,
because **it applies to any periodic output generated from a PHC**, and both projects reached it
from opposite directions.

Confidence: the mechanism and the BBG numbers are **measured**
(`docs/measurements/2026-09-18-comb-phase-modulation-4.4kHz.md`, predicted from ts2phc's own
reported correction to 0.06 Hz, no free parameters); the regime boundaries below are **derived**.

## The mechanism in one line

A PHC advances SYSTIM in ticks of `T = 8(1+adj)` ns — 8 ns nominal, scaled by the frequency
correction the servo is applying, which in steady state *equals the oscillator's error*. A periodic
output of period `P` ns can only place edges on tick boundaries, so if `P/T` is not an integer the
placement residue advances by `φ = frac(P/T)` every output cycle and wraps: **a sawtooth of
amplitude exactly one tick**, sweeping at

```
f_m = f_out · min(φ, 1−φ)        aliased to ≤ f_out/2
```

> **The amplitude is one tick — 8 ns pk-pk, 2.31 ns rms — no matter what you choose.**
> Nothing in the output period changes it. **The only thing any choice changes is `f_m`,
> i.e. how fast the sawtooth sweeps.** That is the whole design space.

## The trap: "make P divide the tick evenly" selects the WORST case

The intuitive fix is to pick `P` an exact multiple of 8 ns so `φ = 0` and the sawtooth vanishes.
It does not, because the tick is `8(1+adj)` and not 8. Setting `P mod 8 = 0` puts the null at
`adj = 0` — so the artefact **gets worse as the oscillator or the servo gets better**, the
sawtooth slowing to a stop and degenerating into a **static offset of up to ±4 ns that no
averaging removes.**

| output | P (ns) | P mod 8 | f_m @ 28.8 ppm | @ 1 ppm | @ adj = 0 |
|---|---|---|---|---|---|
| BBG comb, 32 kHz | 31250 | 2 | 4400 Hz (**4395 measured**) | 7875 Hz | **8000 Hz — survives** |
| a 1 Hz PPS | 10⁹ | **0** | 3600 Hz\* | 125 Hz\* | **0 Hz — collapses** |
| 25 / 50 / 100 / 200 kHz comb | — | **0** | 3600 Hz | 125 Hz | **0 Hz — collapses** |

\* *aliases to ≤ 0.5 Hz for a 1 Hz output; see the aliasing note below.*

**Choose `P mod T ≠ 0` deliberately.** The oscillator's *error* is what protects you, which is an
uncomfortable thing to depend on and is why it should be a design choice instead.

## The four regimes — the boundary PePPAR-Fix asked for

Two timescales matter, not one: `T_obs`, a single observation, and `T_run`, the whole comparison.
Let `N_obs = f_m·T_obs` and `N_run = f_m·T_run`.

| regime | condition | what you see | severity |
|---|---|---|---|
| **dithers** | `N_obs ≫ 1` | averages away inside each observation; residual ≤ `T/(2N_obs)` | benign |
| **noisy** | `N_run ≫ 1 ≫ N_obs` | parked within an observation, different each time → a **deterministic periodic** ~2.3 ns rms component at `f_m`, no bias (**not white — see below**) | tolerable; averages over the run |
| **⚠ masquerades** | `N_run ≈ 1–10` | sweeps once or a few times across the run → **looks exactly like clock wander or drift** | **worst** |
| **parks** | `N_run ≪ 1` | one static offset, uniform in ±4 ns, **different on every host** | bias, not noise |

**The hazard is not `f_m → 0`, which is how it naturally presents itself.** A truly static offset is
at least in principle calibratable. The genuinely worst case is the *middle* — `f_m ≈ 1/T_run` —
where the artefact is too slow to average and too fast to calibrate, and arrives wearing the
costume of the thing you are trying to measure.

**Residual after averaging** (deterministic bound `T/(2N)`; the `rms/√N` you would write for random
jitter is close at `N ≈ 3` and far too pessimistic beyond):

| N | 0.3 | 1 | 3 | 10 | 100 | 1900 |
|---|---|---|---|---|---|---|
| residual | 4000 ps | 4000 ps | 1333 ps | 400 ps | 40 ps | 2 ps |

## ⚠ Aliasing makes a 1 Hz output a special case

`f_m` aliases at `f_out/2`. **For a 1 Hz output that is 0.5 Hz — so `N_obs ≤ 0.5` at a one-second
observation, for every possible value of `adj`.**

> **A 1 PPS generated from a PHC is *always* in a parked or noisy regime at one-second sampling.
> There is no oscillator good enough, or bad enough, to dither it away.**

This is not a bad-luck `adj`; it is the output rate. Escaping needs `T_obs ≫ 2 s`. A high-rate
output (a comb at 32 kHz) has 32000× the headroom and sits at `N ≈ 1900` in a 0.44 s capture —
which is why the same mechanism is a curiosity for BBG's comb and a real error budget for
PePPAR-Fix's PPS.

## Where the nulls are, and how often a servo drives through one

`f_m = 0` whenever `P·adj/T` is an integer. For a 1 Hz output that is **every 8 ppb of `adj`**
(`adj = k × 8 ppb`). So a servo whose correction wanders at the ppb level **sweeps through a null
every 8 ppb of motion** — this is not a rare coincidence, it is a periodic visit.

Width of the bad zone, taking "fails to average over the run" as `N_run < 10`:

| run length | `f_m` needed | half-width in `adj` | duty |
|---|---|---|---|
| 100 s | 0.10 Hz | 0.80 ppb | 20% |
| 1000 s | 0.010 Hz | 0.080 ppb | 2.0% |
| 10000 s | 0.0010 Hz | 0.0080 ppb | 0.20% |
| 1 day | 0.00010 Hz | 0.0009 ppb | 0.02% |

Long runs are mostly safe and short ones are not — the opposite of the usual intuition, and worth
noting before anyone "fixes" an anomaly by shortening the comparison.

## It is predictable, not merely detectable

`adj` is logged (`adjfine`), so `f_m` is computable *a priori* — which gives three things in
increasing order of ambition:

1. **Prediction.** Mark the windows where `f_m` is small before looking at the data. If the
   anomaly parks in exactly those windows and dithers elsewhere, the mechanism is confirmed
   without a new run.
2. **A discriminator.** The signature correlates with `f_m` — i.e. with servo state — and **not**
   with temperature, load, or link activity, which is what makes it separable from the usual
   suspects. A thermal explanation and this one make opposite predictions about which windows are
   bad.
3. **Correction.** The sawtooth has known amplitude (one tick) and known frequency (`f_m` from
   `adjfine`); only its phase is unknown, which is a **one-parameter fit** over a run. Subtracting
   a fitted sawtooth is far cheaper than new silicon. *Derived, not yet demonstrated on either
   project's data — worth trying before anyone specifies a clock generator to escape it.*

### ⚠ CORRECTION — the "noisy" regime is NOT white noise

An earlier version of this table called the noisy regime "white noise of ~2.3 ns rms." **That is
wrong, and in a way that gives away a much better test.** The residue is

```
e_k = T · (1 − frac(k·P/T))
```

— SYSTIM fires at the first tick at or past the target `k·P`, so `e_k` is **deterministic in the
cycle index `k`**. Sampling it once per output cycle does not randomise it; it reproduces the
sawtooth exactly. For a 1 Hz output the residue is a *staircase*, not a noise floor:

| host | `adj` | `φ = frac(−adj_ppb/8)` | sequence |
|---|---|---|---|
| clkPoC3 | +21 ppb | 3/8 | 8, 5, 2, 7, 4, 1, 6, 3, **repeat** — period 8 s |
| PiFace | −135 ppb | 7/8 | 8, 1, 2, 3, 4, 5, 6, 7, **repeat** — period 8 s |

For a 1 Hz output `φ = frac(−adj_ppb/8)` exactly, so an **integer-ppb `adj` gives an exactly
8-second periodic staircase of 8 levels, 1 ns apart, spanning the full 8 ns tick.**

Three consequences, all favourable:

1. **Detection predicts a FREQUENCY, not an amplitude.** Look for a spectral line at the predicted
   `f_m` in the phase residuals. A matched periodicity is far stronger evidence than a matched
   magnitude — a lesson this project has paid for more than once
   (`docs/reference/agent-handoff-gotchas.md`, the four-candidates coincidence).
2. **The ADEV/TDEV signature is a null structure, not a white-phase slope.**
   ⚠ *An earlier version of this said "a bump near `τ ≈ 1/(2 f_m)`". **That is the wrong feature
   to look for** and would produce a false negative.* A periodic phase term gives an envelope
   falling as ~1/τ punctuated by **local minima at `τ ≈ n/f_m`**, dropping to an **exact null**
   wherever `n/f_m` lands on a sampled τ. Computed on the staircase above:

   | | `n/f_m` (s) | ADEV minima at integer τ |
   |---|---|---|
   | clkPoC3, `f_m` = 0.375 Hz | 2.67, 5.33, **8.00**, 10.67 | dips at τ = 3, 5, **exact null at 8** |
   | PiFace, `f_m` = 0.125 Hz | **8.00**, **16.0**, **24.0** | **exact nulls at 8, 16, 24** |

   **Noise does not make minima.** The null *positions* are the test, and they are computable in
   advance — a far stronger signature than any peak, because a peak can be matched by a
   coincidence and a set of nulls at predicted τ cannot.
3. **It is a ZERO-parameter prediction, not the one-parameter fit claimed above.** `e_k` depends
   only on `k` and `T`, and both are logged — `T` from `adjfine`, `k` from the cycle count. In
   practice reserve one phase parameter to absorb the counter origin / arming epoch, and accumulate
   `φ` over the log rather than assuming it constant, since `adj` moves.

## For a different estimator, the boundary is different

Everything above is for a **time-domain** estimator — a counter, a TDC, an average of edge
positions. A **frequency-domain** estimator behaves differently, and BBG hit the other case:

The sawtooth puts **discrete sidebands** at `±k·f_m` on every harmonic of the output. A spectral
fitter does not average them away — it *competes* with them, and whichever line is strongest wins.
BBG measured the sideband/carrier ratio climbing 0.23 → 2.79 from 30 to 90 MHz, so above ~62 MHz
the fitter locks onto a sideband and returns a confidently wrong frequency. **Longer integration
does not help at all**; a stronger sideband stays stronger.

> **Time-domain: the enemy is `f_m` being too SLOW. Frequency-domain: the enemy is the sideband
> being too STRONG, and `f_m` only sets where it sits.** Same artefact, opposite remedies —
> do not carry a boundary from one to the other.

### The null is in ONE COMPONENT — which makes it a measurement, not just a flag

*PePPAR-Fix's caveat, and it governs whether the test can succeed at all:* in real data the
staircase is one term among several (oscillator noise, measurement noise, servo residual).
Variances add, so `σ²_total(τ) = σ²_stair(τ) + σ²_other(τ)`, and what is observable is a **local
minimum in the total curve** — visible only where the staircase is a meaningful fraction of the
total at that τ. **Absence of a visible dip therefore bounds the staircase's size; it does not
disprove the mechanism.** Worth stating loudly, because a flat curve read as a refutation would
retire a real effect.

But the same arithmetic turns that limitation into a method. **The staircase contributes exactly
zero at the nulls, so the curve reads off `σ_other` there directly.** Interpolate that baseline
across the nulls (in log–log — a linear interpolation biases high, since `σ_other` falls steeply)
and subtract in quadrature at the intervening τ:

```
σ_stair(τ) = sqrt( σ²_total(τ) − σ²_other,interpolated(τ) )
```

**⚠ The precision is governed by a RATIO, not by an amplitude in nanoseconds.** An earlier version
of this section gave a table of errors against staircase amplitude (1.3% at 8 ns pk-pk, 13% at
2.4 ns, 77% at 0.8 ns). Those numbers are correct *for the noise background they were computed
under* and silently wrong outside it — PePPAR-Fix reproduced them almost exactly at that
background and got **ten times worse** under one 3× heavier. Kept here as the instance, since a
figure that is right in its own frame is this project's most repeated failure.

The frame-free statement. Let `r = σ_stair(τ)/σ_other(τ)` — the staircase-to-background ratio at
the τ being recovered. Propagating a fractional error `ε` in the interpolated baseline through
`σ_stair = √(σ²_total − σ²_other)` gives

```
fractional error in the recovered amplitude  ≈  ε / r²
```

Verified across a 155× span in `r` (5 backgrounds × 5 amplitudes): `err · r²` holds at
**10.4%**, spread 7.7–12.4%. The collapse is the point — amplitude and background do not enter
separately.

### ⚠ The prefactor is not universal either — and the reason is EXTRAPOLATION, not the background

PePPAR-Fix reproduced the `r²` scaling independently (77× span in `r`, raw error spanning 2000×
collapsing to 3.3×) but got a prefactor of **29.7%** against my **10.4%**. Chasing that difference
found the real variable, and it is not the noise background at all.

Both of our τ sets put roughly half their points **below the first null**, where the baseline is
*extrapolated* rather than interpolated. Separating the two regimes:

| τ placement | `err · r²` | spread | error at `r ≈ 1.3` |
|---|---|---|---|
| **below the first null (extrapolated)** | **18.4%** | 13.1–20.4% (**factor 1.6**) | 15% |
| **strictly between two nulls (interpolated)** | not constant — error is dominated by something else | — | **0.4%** |

So the `ε/r²` law is really a law about an **extrapolated** baseline, where it is tight; and in
the interpolated regime the error is simply *~25× smaller at the same `r`* and the scaling stops
mattering. Our two prefactors were different mixtures of the two regimes.

*(A cross-validation idea — estimate `ε` by leave-one-null-out and normalise by it — was tried and
**failed**: `err·r²/ε` spread by a factor of 144. Recorded so nobody re-tries it. The prefactor is
not simply the baseline's own fractional error.)*

### The rule this produces, which removes the problem instead of calibrating it

> **Recover only at τ strictly between two measured nulls. Never below the first or above the
> last.**

With that, interior-only recovery against a known staircase:

| `r` | error | verdict |
|---|---|---|
| ≥ 1 | **< 0.5%** | a measurement |
| ~0.5 | ~3% | a good estimate |
| ~0.15 | ~11% | an estimate |
| < 0.1 | > 50% | **bound only** |

**This moves the bound threshold from `r ≈ 1` down to `r ≈ 0.1`.** A PHC on a plain XO sitting
near `r ≈ 1` is therefore in the *measurement* branch, not the estimate branch — provided the
recovery stays interior. That materially improves the conclusion both projects had converged on.

Two practical notes: the measured nulls are only those τ where `n/f_m` lands on a sampled τ (for
`f_m` = 0.375 Hz that is 8, 16, 24 — not 2.67 or 5.33), so the interior is 9…23 in both worked
cases; and within that span `σ_stair` still dips at the *unsampled* nulls, so choose recovery τ
away from them, where `r` is largest.

So the test has three outcomes rather than two: **r ≳ 1** → measure the term; **r ≈ 0.1–0.5** →
estimate it; **no visible dip** → quote an *upper bound*, which is a result. There is no
"inconclusive" branch.

## ⚠ Using this on ARCHIVED data: `f_m` must come from that run's own `adj`

`f_m = frac(125×10⁶ · adj)` and `d f_m/d adj = 125×10⁶`, so **1 ppb of servo motion sweeps `f_m`
by 0.125 Hz and moves every null.** Two consequences for retrospective testing:

- **Compute `f_m` from the `adjfine` logged during that run, never from the current value.** A
  null at the τ predicted by today's `adj` in a run taken at a different `adj` is a coincidence,
  not a confirmation; and a null at the "wrong" τ is not a refutation.
- **If `adj` moved appreciably *within* a run, `f_m` swept and the nulls smear.** The signature
  then presents as elevated broadband TDEV across a decade rather than as sharp minima — so a
  smeared curve is consistent with the mechanism, not evidence against it. Segment long runs by
  `adj` before looking.

This is the ordinary form of a mistake this project has named before: *a number generalised past
the case computed is a new claim.* The τ values here belong to one `adj` each.

## Credit

PePPAR-Fix (`peppar-fix-30`) supplied the counter-vs-phase-interpolator criterion and found the
`r = 0` case in their own 1 PPS output; the amplification, the aliasing consequence for 1 Hz, and
the four-regime boundary are BBG's. Both projects had half of it written down for months in
different contexts — PePPAR-Fix for **EXTINT input** quantisation, BBG for **PEROUT output** — and
neither asked whether it applied to the other direction of signal flow.
