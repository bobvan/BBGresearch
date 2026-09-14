# Quantization in a closed timing loop: why dither is the only fix

**Design note, 2026-09-14.** Arising from a bench measurement
([the floor is quantization](../measurements/2026-09-14-the-floor-is-quantization.md)) that turns
out to constrain the **field** design harder than the bench one. This is the first result that
bears directly on whether the gen-1 10 ns target closes.

## The mechanism, stated generally

Any servo that disciplines a clock from a **quantized** measurement of its own output faces this.
The loop drives the measured error to zero; the measurement can only resolve one tick; so the
loop stops as soon as the *measured* error reads zero — which is true for any true error inside
that bin. Where in the bin it stops is set by the path it took getting there.

The single question that decides the character of the result:

```
does the RESIDUAL WANDER AT THE QUANTIZER exceed one tick?

    residual >> tick    arrival sweeps the grid, errors decorrelate, averages as 1/√N
    residual << tick    the same error every time: a STANDING BIAS, up to ±½ tick
```

**A tighter loop makes it worse.** This is the counter-intuitive part and the one most likely to
be got wrong: the instinct on meeting a floor is to tighten the servo, and tightening drives the
residual further below the tick and locks the bias in harder.

It is also why "independent oscillators" is not a defence. A closed loop that succeeds *is* a
loop that drives the arrival to a fixed position against its own quantizer — the coupling is the
loop, not the hardware. Reasoning about the oscillators while ignoring the feedback path gets
this backwards.

### The wrong turn, recorded

The first reading of this was that field BBG escapes the problem by topology: the PHC becomes its
own GPSDO, disciplined from EXTINT timestamps against the TCXO *inside* the GNSS module rather
than from the PPS it is itself timestamping, so the two oscillators are independent and the
module's free wander supplies the dither the bench lacks.

**That is wrong, and the way it is wrong is the reason this note exists.** The field loop is not
open. Our servo drives the PHC's pulse to a target *as measured by the module*, and a closed loop
that succeeds is precisely one that drives its arrival to a fixed position against its own
quantizer — that is what "locked" means. Independence of the two oscillators does not survive the
feedback path that couples them. Swapping `ts2phc` for our own code changes the implementation
and not the structure.

The error was reasoning about the hardware while ignoring the feedback path, and it is the same
shape as reading a servo's correction series as though it were oscillator noise. Both forget that
a loop is in the picture. What replaces it is not a statement about topology at all: **does the
residual wander at the quantizer exceed one tick?**

*(The wrong turn was mine; the diagnosis and this paragraph are the lead agent's.)*

## Two quantizers, and the field one is worse

| | clock | tick | uniform RMS | standing bias |
|---|---|---|---|---|
| **bench** — i226 EXTTS, `ts2phc` from an external GPSDO | 125 MHz | 8.00 ns | 2.31 ns | ±4.00 ns |
| **field** — u-blox EXTINT time mark, our own servo | 48 MHz | **20.83 ns** | **6.01 ns** | **±10.42 ns** |

The field quantizer is **2.6× coarser**, and against the 10 ns gen-1 target
([accuracy goals](../../docs/design/README.md)) a ±10.42 ns standing bias is **104% of the
budget** on its own.

*Confidence: **derived**, both rows.* They come from clock rates — the i226's 125 MHz SYSTIM
(PePPAR-Fix measured 8 ns directly on this part family) and u-blox's stated 48 MHz internal clock
— **not** from timestamps we have taken. Neither has been confirmed by a GCD test on raw
timestamps here.

The 48 MHz figure is from `Timing_AppNote_(GPS.G6-X-11007)`, which is **u-blox 6 era**. The module
actually flown must be measured.

## Why calibration cannot fix it — the step that closes the argument

A standing bias is constant *while the loop holds one bin*, which makes it look exactly like the
thing this project already measures for a living: a fixed receiver delay. **That is the wrong
reach.**

**The constant is re-drawn on every lock.** A reboot, a GNSS outage, any reacquisition — the loop
settles in a different bin, and the bias is a fresh draw each time. A deployed clock restarts.
**A calibration cannot remove a constant that changes every time the unit power-cycles.**

That makes the options exhaustive, and leaves one:

| option | verdict |
|---|---|
| **calibration** | cannot track a per-lock reroll |
| **averaging** | cannot touch a standing bias — true by definition of a standing bias, and independent of whether our bench floor is one |
| **dither** | converts the per-lock constant into zero-mean noise that *does* average |

**So dither is not the best option; it is the only one.** It must be a *designed input*, sized
against the quantizer (~21 ns in the field), not a fallback.

There is a real advantage to the field design here, and it is worth naming: on the bench,
`ts2phc` is stock and dither is **not injectable at all**. In the field the servo is ours, so it
is a few lines.

## Open, and worth resolving before the design is committed

1. **The flown module's EXTINT time-mark granularity.** Gating. It sets both the standing bias if
   the loop is tight and the required dither amplitude if it is not. This is now a product
   parameter, not a curiosity.
2. **Is the approach direction repeatable across power cycles?** This replaces the narrower
   question "is the draw uniform", and it is the one that matters, because **the two candidate
   answers pull in opposite directions and one of them partly rescues calibration:**

   | approach direction | bias magnitude | across locks | calibratable? |
   |---|---|---|---|
   | consistent | larger | **repeatable** | **partly yes** |
   | random | smaller | **rerolls** | no |

   So the fallback above is not quite empty: if the approach is repeatable, a per-unit
   calibration recovers some of it. Dither fixes both cases, so the requirement stands — but the
   doc should not imply calibration is categorically dead until this is measured.

   A toy PI loop (lead agent, **crude model, not evidence**) suggests the settling point is
   neither uniform nor edge-seeking but a deterministic function of loop gains — with the sign
   *opposite* the approach direction, from integrator overshoot — and that the
   standing-bias/dither boundary is sharp. It also predicted our bench should dither where we
   measure flat TDEV, which is why it is labelled a model and not a result.

   **The upshot is the negative one: this cannot be settled by argument.** The settling
   behaviour depends on gains and residual drift in a way that neither "uniform" nor
   "edge-seeking" captured, and small differences in residual flip the regime.
3. **The loop is under-damped and provides no noise averaging — derived, 2026-09-14.**
   `ts2phc.conf` sets no servo constants, so linuxptp 4.2 defaults apply: at a 1 s sync interval
   `kp = 0.700`, `ki = 0.300`, giving **ζ = 0.639**. That is under-damped, and it confirms from
   the constants what the design note had inferred from an autocorrelation. A simulation of that
   loop gives an effective averaging of measurement noise into clock phase of **N ≈ 0.9** — no
   averaging, slight amplification.

   Two consequences. For the field design, **do not assume the loop will average the quantizer
   away**; on the bench it demonstrably would not. And for priority 7, the servo is
   under-damped by default and nobody chose that.

   **The lever, quantified.** Scaling `kp` alone is the obvious reach and it is **wrong** — it
   changes damping, barely moves bandwidth, and is non-monotonic in N:

   | `kp` | 0.70 | 0.40 | 0.10 | 0.05 |
   |---|---|---|---|---|
   | ζ | 0.639 | 0.365 | 0.091 | 0.046 |
   | N | 0.90 | 1.12 | 0.54 | 0.29 |

   Scaling **both** gains — `kp`×f and `ki`×f² — leaves ζ exactly invariant (the f cancels in
   `kp/2√ki`) and lowers only the bandwidth. That averages properly:

   | scale f | 1.00 | 0.30 | **0.10** | 0.05 | 0.03 |
   |---|---|---|---|---|---|
   | ωₙ (rad/s) | 0.548 | 0.164 | **0.055** | 0.027 | 0.016 |
   | N | 0.9 | 5.0 | **16.9** | 34.6 | 58.2 |

   **A loop 10× slower at the same damping reaches N ≈ 17.** So the lever is *loop speed at
   constant damping*, and the required factor is about ten.

   That also sharpens the field trade into a genuine optimum rather than a direction: slower
   averages the quantizer away but tracks oscillator wander worse, so the answer sits between
   "tight enough to hold the TCXO" and "slow enough to average a 20.83 ns tick".
   *(Lever found by the lead agent; independently reproduced here.)*
4. **Confirm both ticks by measurement**, not from clock rates — a GCD over random subsets of raw
   timestamps (not one GCD over everything: a single non-conforming sample collapses it to 1).
5. **UBX-TIM-TM2 carries no qErr.** The app note's compensation path is TIM-**TP**, and is "only
   valid if a 1 Hz time pulse is used", so per-sample subtraction is unavailable on the time-mark
   path. Filtering only — which works *only if it dithers*, i.e. only if item 1 is handled.

## The diagnostic — necessary, not confirmatory

The **fraction of identical adjacent timestamps** (PePPAR-Fix). Near 0% means healthy dither;
high means a dead zone. It works unchanged on an EXTTS series and an EXTINT series, and it is a
few lines. On our bench, computed indirectly from `ts2phc`'s own per-second offsets, it is
**14.5% and 15.4%** across two independent windows — i.e. the reading **moves 85% of the time**,
which is *not* a dead zone.

That sits awkwardly with our flat TDEV rather than confirming it, and chasing the discrepancy is
what downgraded the bench attribution
([see the banner](../measurements/2026-09-14-the-floor-is-quantization.md)). A quantizer crossing
bins 85% of the time should contribute white PM, and white PM at 2.31 ns would force a visible
fall in TDEV that we do not see.

**Nothing in this design note depends on resolving that.** The argument here is mechanism plus
clock-rate arithmetic: *if* a loop holds its residual below its own tick, *then* it manufactures
a per-lock standing bias, and at 20.83 ns that bias exceeds the gen-1 budget. Whether our
particular bench is currently in that regime is a separate question — and an unresolved one.
