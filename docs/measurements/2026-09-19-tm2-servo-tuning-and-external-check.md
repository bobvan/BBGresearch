# Tuning the TM2 servo to 10 ns, and checking it from outside the loop

**Date:** 2026-09-19 · **Host:** clkPoC3 · **Tool:** `tools/tm2servo.py`
**Steered clock:** Intel i210 PHC (`/dev/ptp1`), PPS on SDP0
**Error signal:** UBX-TIM-TM2 from a ZED-X20P whose EXTINT is fed by that same SDP0 edge
**External instrument:** TAPR TICC #4 (`/dev/ticc4`), chA = a second copy of the SDP0 edge,
chB = lab GNSSDO+ 1 PPS, reference = Geppetto GPSDO OCXO (warming)

## Result

`kp = 0.352, ki = 0.064` holds the PHC to **10.2 ns RMS** as measured in-loop and
**9.9 ns detrended sd** as measured by an instrument that shares no hardware and no
code with the loop. The target was 15 ns.

Both columns are **detrended sd**, so they are the same statistic. An in-loop RMS is
not comparable to an external one: the servo drives the in-loop mean to zero by
construction, while the external series carries a fixed cable offset.

| arm | kp | ki | τ | TM2 detrended sd | TICC A−B detrended sd | A−B mean |
|---|---|---|---|---|---|---|
| baseline¹ | 0.044 | 0.001 | 45 s | 39.2 ns | 36.9 ns | −138.3 ns² |
| x2 | 0.088 | 0.004 | 22 s | 63.4 ns | 49.8 ns | −57.1 ns² |
| x4 | 0.176 | 0.016 | 11 s | 27.1 ns | 28.3 ns | −46.2 ns |
| **x8** | **0.352** | **0.064** | **5.6 s** | **10.1 ns** | **9.9 ns** | −47.7 ns |

¹ a control re-run from an already-converged PHC; the baseline's *sweep* arm is not a
measurement at all — see Pitfalls.
² the A−B mean is the fixed cable delay only where the arm is well locked. The two
loose arms were still drifting (−0.81 and +1.47 ns/s), which walks their mean. The
delay is **≈ −47 ns**, recoverable from x4 and x8, whose means agree to 1.5 ns across
disjoint windows.

**Only x4 and x8 separate cleanly.** Baseline and x2 are not distinguishable from each
other — the *slower* arm reads better (39 vs 63 ns), which cannot be a real ordering and
is the window-sampling scatter described in Pitfalls. The x8 result is the solid one,
and it is solid in both instruments.

Arms scale at constant damping: a loop *f* times faster is `kp·f`, `ki·f²`
(ωₙ = √ki, ζ = kp/2√ki = 0.7 throughout).

Conditions: 300 s per arm, statistics over t ≥ 120 s (180 samples at 1 Hz).
TICC windows are the matching 150 s, paired by PePPAR-Fix `load_pairs`.

## Why the external check was the point

The servo's only error signal was also its only performance metric. A loop measured
by the signal it steers on cannot be contradicted by its own measurement, and the
specific way that goes wrong here is not subtle: past some bandwidth the servo stops
tracking GNSS and starts copying the **receiver's own** TCXO wander and quantisation
into our PHC — and TM2 reports that as *improvement*.

So the test is not whether the number falls. It is whether the two instruments
**diverge** as the loop tightens. They do not — and they agree across all four arms,
including the two that are individually unreliable:

```
base TM2 39.2   external 36.9     agree to  6%
x2   TM2 63.4   external 49.8     differ by 24%
x4   TM2 27.1   external 28.3     agree to  4%
x8   TM2 10.1   external  9.9     agree to  2%
```

The A−B mean sits at −46 to −48 ns across both windows. That is the fixed cable
delay between the two PPS feeds — a calibration constant, not an error — and its
stability across disjoint windows is what identifies it as such. Percentiles of
|Δ| are dominated by it and are **not** comparable to an in-loop RMS whose mean the
servo drives to zero by construction; only the detrended sd belongs in that column.

## What limits it

The disturbance is external to the loop and is plausibly our own i210 crystal.

**Evidence it is external.** Frequency command range is nearly identical across arms —
34.0, 32.6, 30.9 ppb p2p for x2/x4/x8 — while phase error falls 75 → 27 → 10 ns. To
hold phase against a frequency disturbance the actuator must cancel that disturbance's
actual excursion, which is a property of the plant, not of the gains; phase error is a
property of the loop. Materially different frequency ranges between arms would instead
suggest the servo generating its own excursions.

**Evidence it is ours, not the receiver's.** Free-run detrended residual is 135 ns sd
over 100 s. First-order suppression τ/T against that predicts:

| arm | τ | predicted | observed (external) | obs/pred |
|---|---|---|---|---|
| baseline | 45 s | 60.8 ns | 36.9 | 0.61 |
| x2 | 22 s | 29.7 ns | 49.8 | 1.68 |
| x4 | 11 s | 14.8 ns | 28.3 | 1.91 |
| x8 | 5.6 s | 7.6 ns | 9.9 | 1.31 |

Right order of magnitude, but **the ratio scatters 0.61–1.91 with no systematic
direction** — the baseline over-predicts while the middle arms under-predict. The model
is worth about a factor of two and no more, and should not be used for a point
prediction. This is where our bench differs from PePPAR-Fix's. They
chased a visually identical mid-τ wander and found it was **not** their oscillator —
an OCXO at ADEV(1 s) ≈ 1e-11 free-runs only ~0.1–0.2 ns per 20 s, 15–50× short of what
they saw, which is how they identified the receiver's clock instead. Our crystal is
nowhere near that good, so the same symptom has a different cause here and their
finding does not transfer.

## The short-term floor, measured externally

TDEV(1 s) on our PPS, from the TICC, on two disjoint slices: **2.541 ns** and
**2.504 ns** (1.5% apart). The lab GNSSDO+ reads 0.042–0.046 ns on the same slices.

We had two derived floor figures: SYSTIM tick quantisation **2.31 ns** rms and TM2
measurement noise **2.19 ns**/sample. A single number agreeing with both would be
luck, and stating it that way was sloppy. The correct reading is due to
`peppar-fix-30`: if both terms were present in the signal you would see their RSS,
√(2.31² + 2.19²) = **3.18 ns**. We see 2.54 ns because **TM2 noise lives in the
observer, not in the edge** — it is the receiver's error in *reading* the pulse and
never reaches the pulse. An instrument watching the physical PPS should see the
quantisation, which is genuinely in the edge, and should *not* see the TM2 term.
Backing out leaves √(2.54² − 2.31²) ≈ 1.06 ns for DO wander plus the TICC's own 60 ps.

The term that should be absent is absent. That is a confirmation of the
*decomposition*, which is much harder to obtain by coincidence than a number matching.

## Pitfalls

**The baseline arm is not a measurement.** It ran first, from 6.9 µs out — accumulated
while the PHC free-ran between sessions — and spent 240 of its 300 s pulling in:

```
t=  0- 59s  RMS 19364 ns
t= 60-119s  RMS  8159
t=120-179s  RMS  1837
t=180-239s  RMS   340
t=240-299s  RMS    26.2   <- the only honest minute
```

Its `t ≥ 120 s` figure is 1079 ns. Reported beside the fast arms' tens of nanoseconds
it would have "demonstrated" a 30× improvement manufactured entirely by running it
first. A control re-run from an already-converged PHC is the only comparable number.

**The first sweep could not rank anything.** The disturbance period (~150–250 s), the
x2 arm's natural period (139 s, ωₙ = √ki = 0.0632 rad/s) and the 300 s measurement
window are all the same timescale. At ~1.5 disturbance cycles per arm, each RMS is set
largely by which part of a cycle its window caught — which is why x2 reads *worse* than
both its neighbours rather than fitting a monotonic trend. The durable output of that
sweep is therefore a **lower bound on run length**: about ten cycles per arm, so ~1800 s,
to resolve tens-of-percent differences.

All three of these are one hazard: **a measurement whose window is defined by the thing
being measured.** It has now appeared three times on this project — a late-edge predictor
fitted against accepted-sample index, an arm measured across its own pull-in, and a sweep
windowed at the disturbance's own period.

**The commanded-vs-wander discriminator is circular if applied in-loop.** Correlating
commanded Δfreq against the TM2 error gives 0.92–0.97 and means nothing: a PI controller
computes that command *from* that error, so Δfreq ≈ kp·Δphase by construction. Against
*externally measured* Δphase it gives **0.808 (x4), 0.787 (x8)** — the output moves
because we command it, i.e. plant-following rather than limit-cycling.

## Provenance

TICC handling is entirely PePPAR-Fix's (`scripts/ticc_capture.py`, `scripts/ticc.py`,
`scripts/compare_clocks.py`, `tools/plot_tch.py`) at `4e2b63b`, per Bob's instruction not
to write our own — opening the port drops DTR on close so the *next* open reboots the
Arduino, `dsrdtr=False` does not prevent it, and only clearing `HUPCL` does. Our code
filters CSV rows by timestamp; every timestamp parse and chA/chB pairing stays in theirs.

**The TICC steered nothing.** EXTINT remained the sole input to the PHC throughout.

## Not yet established

- Whether x16 (kp 0.704, ki 0.256, τ_loop 2.8 s) improves on x8.
  **Prediction registered before the run: 3.4 ns.**

  This supersedes two earlier registered predictions in this file, both now withdrawn:
  a bias-corrected point of 6.6 ns (retracted when the control arm showed the obs/pred
  ratio was scatter, not bias) and a range of 2.3–7.2 ns from a τ^0.64 power-law fit.
  Both rested on `135 ns sd over 100 s` — one disturbance figure whose value was set by
  the window it was measured in.

  **That number has now been replaced by a measurement.** An aborted run left the PHC
  free-running open-loop for 62 minutes while the TICC kept capturing, which is exactly
  the free-run characterisation this file said was needed. TDEV of the open-loop PHC
  against the lab GNSSDO+:

  | τ | 1 | 2 | 4 | 8 | 16 | 32 | 64 | 128 | 256 | 512 |
  |---|---|---|---|---|---|---|---|---|---|---|
  | TDEV ns | 3.11 | 2.02 | 5.84 | 18.1 | 52.8 | 136 | 301 | 717 | 1717 | 3434 |

  Rising as roughly τ^1.2 above τ=8 s — between flicker FM and random-walk FM, which is
  what a plain crystal looks like. Parked frequency offset was +0.520 ppb.

  **The predictor is the free-run TDEV read off at each loop's own time constant**, since
  a loop tracks out disturbance slower than τ_loop and passes what is faster:

  | arm | τ_loop | free-run TDEV | observed | obs/pred | window/τ_loop |
  |---|---|---|---|---|---|
  | base | 45 s | 201 ns | 36.9 | 0.18 | 3.3 |
  | x2 | 22 s | 81.6 ns | 49.8 | 0.61 | 6.8 |
  | x4 | 11 s | 29.6 ns | 28.3 | **0.96** | 13.6 |
  | x8 | 5.6 s | 10.1 ns | 9.9 | **0.98** | 26.8 |

  x4 and x8 match to 4%. This is a real model, not a factor-of-two one.

  **And it explains the two arms that could not be ranked.** obs/pred rises monotonically
  with window/τ_loop and saturates at 1.0 past ~13 τ_loop. base and x2 read *low* because
  a 150 s window cannot express the residual of a 45 s or 22 s loop — the window hazard a
  fifth time, now quantified rather than merely named. It is **not** resonance: at ζ=0.7
  there is no resonant amplification to invoke (|S| at ω_n is 1/2ζ = 0.71, a suppression,
  and |S| does not reach 1 until ω = 5ω_n).

  **This is falsifiable against the resonance hypothesis** (`peppar-fix-30`): re-run base
  and x2 with a 900 s window. Under-sampling predicts they read **worse** — approaching
  201 and 82 ns — and lose the anomaly. Resonance predicts the anomaly **reproduces** in
  the same direction. The two accounts differ in sign of the change, so one run settles it.

  For x16 the free-run curve gives TDEV(2.8 s) = 3.38 ns. No RSS against the 2.31 ns
  quantisation figure: the free-run curve was measured on the real edge and **already
  contains** the quantisation, so adding it again would double-count.

- A three-cornered hat over {PHC, GNSSDO+, Geppetto} is **not** trustworthy here: all
  three corners are GNSS-disciplined, so they share the GPS ensemble at long τ.
  `plot_tch.py --groslambert` guarded 10 τ points with negative variances and NaN'd
  chB on the first attempt, which is the estimator declaring the model violated.
  Informative at short τ only.
