# Steering a PHC from the GNSS receiver's own timestamp of our PPS

**2026-09-19. Proof of concept: can we close a loop on UBX-TIM-TM2?** Yes. Not yet to target.

## The loop

An i210 SDP0 emits a 1 Hz PEROUT into a **u-blox ZED-X20P**'s EXTINT. The receiver time-marks
that edge against GNSS and reports it as **TIM-TM2**. Phase error = tow-of-rising-edge mod 1 s,
signed. A PI servo drives `ADJ_FREQUENCY` on the PHC to hold it at zero.

| | |
|---|---|
| host | Raspberry Pi, Intel i210 (`igb`), `ptp1`, SDP0 |
| receiver | ZED-X20P, FWVER HPG 2.02, PROTVER 50.10, **TIM-TM2 already enabled** |
| servo | PI, kp 0.044, ki 0.001 (ζ ≈ 0.7, ωₙ = √ki, ~45 s) |
| squelch | `timeBase == UTC and valid` |
| tools | `tools/tm2servo.py`, `tools/ubx.py` |

## Result

| window | n | mean | **RMS** | sd |
|---|---|---|---|---|
| t = 0–59 s | 15 | +1099.6 | 2057.7 | 1739.3 |
| t = 60–119 s | 12 | −713.8 | 725.7 | 131.1 |
| t = 120–179 s | 45 | −45.5 | 97.9 | 86.7 |
| **t = 180–239 s** | **60** | **+9.9** | **28.5** | **26.7** |
| t = 240–299 s | 44 | −18.1 | 65.2 | 62.7 |
| t ≥ 120 s | 174 | −28.8 | **92.2** | 87.6 |

**`adjfine` over the last two minutes: +27,820.3 to +27,848.4 ppb — a range of 28 ppb.** The
frequency is well controlled; the phase is not as tight as that implies.

**Verdict: the loop closes and holds, at 30–90 ns RMS. The target is <15 ns. Not met.**

## What limits it — and it is none of the obvious things

| candidate | magnitude | limiting? |
|---|---|---|
| TM2 measurement noise | **2.19 ns** per sample (2nd differences / √6) | no |
| SYSTIM tick quantisation of our edge | **2.31 ns** rms (8/√12) | no |
| receiver `accEst` claim | 30 ns | no — conservative by ~10× |
| **PHC frequency wander vs loop bandwidth** | free-run detrended residual **135 ns sd over 100 s** | **yes** |

The measurement is ~30× better than the result, so **the limit is loop bandwidth**: a ~45 s time
constant cannot track crystal wander faster than that. **Tightening should help**, and there is
room — the floors below are 2.2 and 2.3 ns, so roughly an order of magnitude of headroom before
quantisation binds.

> **Note this runs opposite to the quantisation warning.** [Quantisation in a closed timing
> loop](../design/quantization-in-a-closed-timing-loop.md) says a loop tight enough to hold its
> residual *below its own tick* manufactures a standing bias and tighter is worse. That regime
> starts near 2–8 ns. **We are at 30–90 ns, an order of magnitude above it**, so the two are not
> in conflict — but they will meet, and the approach to 15 ns is where to start watching for it.

## Three hardware facts, measured because each would have corrupted the loop silently

1. **`ADJ_SETOFFSET` is sign-inverted on the i210.** Asked −57.7 ms, got +58.1 ms — a clean
   doubling. Our own memory had recorded this for the i226 only; it is an Intel property across
   `igb` and `igc`. Compensated, a step goes **+116.676 ms → +0.363 ms**.
2. **`max_adj` is 62,500 ppm, not 62.5.** `62499999` is **ppb**. Demonstrated by applying
   1,000,000 ppb and observing exactly the 10⁻³ rate change it implies.
3. **`ADJ_FREQUENCY` gain measured −0.9945 ns/s per ppb** — a positive adjustment speeds the PHC
   so the edge arrives earlier and phase *decreases*. Confirms the servo's sign empirically
   rather than by argument.

## Two failures of ours worth more than the result

**The late-edge filter rejected 31% of edges — and the receiver was clean.** Raw TM2 with the
servo *disconnected*: **0 late, 0 early** beyond ±50 ns in 184 predictions. Inside the loop, the
same filter rejected a third of them, because **a PI changes frequency every sample and a linear
predictor cannot track a drift the servo is actively bending**. It was rejecting the servo's own
control action. PePPAR-Fix reproduced this independently and gave the threshold in closed form:
rejection begins at `2·reject_ns/window` = **6.25 ppb/s**. *A predictor of order N cannot track a
signal of order N+1, and the threshold is set by how far back the estimator looks.*

**And I built the filter before characterising what it filters** — the same ordering error this
project keeps finding in its own work. The 200 s raw run that settled it took twenty minutes.

**Lifting a self-contained class without its call site.** `PIServo` came from PePPAR-Fix verbatim
— 47 lines, zero imports, exactly the shape that looks safe to copy. Its pre-load is
`integral = -initial_freq/ki`, correct for a caller whose actuator **negates** the servo output.
Ours does not. That commanded −28,069 ppb where +28,069 was needed: a **56,000 ppb discontinuity
at t=0**, and every "steady state" figure before the fix was that transient decaying.

> **The sign of a pre-load is part of the interface between a controller and its actuator, and it
> is invisible inside the class.** A file with no imports advertises no dependencies; this one had
> an undocumented one.

## Next

- **Tune kp/ki.** The limit is bandwidth and there is ~10× of headroom. This is where <15 ns
  should come from.
- **Run the antenna-pull test.** The squelch gates on `timeBase == UTC and valid`; nobody has
  measured whether the X20P drops those promptly on GNSS loss or coasts with `valid` set. PePPAR
  does not decode these flags at all and has asked for the result.
- **Do not build an LQR.** PePPAR measured a 10× change in LQR phase gain moving TDEV(100 s) from
  187 ps to 172 ps. The control law was not the lever; EKF process noise, innovation gating and
  anti-windup slew were.
