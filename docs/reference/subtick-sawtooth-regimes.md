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
| **noisy** | `N_run ≫ 1 ≫ N_obs` | parked within an observation, different each time → white noise of ~2.3 ns rms, no bias | tolerable; averages over the run |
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

## Credit

PePPAR-Fix (`peppar-fix-30`) supplied the counter-vs-phase-interpolator criterion and found the
`r = 0` case in their own 1 PPS output; the amplification, the aliasing consequence for 1 Hz, and
the four-regime boundary are BBG's. Both projects had half of it written down for months in
different contexts — PePPAR-Fix for **EXTINT input** quantisation, BBG for **PEROUT output** — and
neither asked whether it applied to the other direction of signal flow.
