# The RTL-SDR's antenna port is ~10 Ω at UHF, and that costs ~2 dB we had not counted

**Date:** 2026-09-16 · **Confidence:** measured

## Conditions

| | |
|---|---|
| DUT | RTL-SDR (2026 unit, serial BBG1), antenna port, **powered and tuned** |
| Tuner | R820T2, manual gain mode, tuned to 545 MHz throughout |
| Bias tee | forced OFF in software and confirmed before the cable was connected |
| Instrument | NanoVNA-F V3, fw 0.5.8, one-port S11 |
| Calibration | full SOLT, 1–900 MHz, 801 points, in RAM (never saved — `save` wedges this unit) |
| Cal session | one calibration for all five sweeps, so gain-to-gain differences are not cal differences |
| Gains | 0.0, 12.5, 25.4, 37.2, 49.6 dB — real R820T2 steps, applied values verified by readback |

The dongle was held open by one process for the whole run, because closing the handle
reverts the tuner. A first attempt produced five sweeps at an unprogrammed tuner and is
retracted below.

## The control: we are measuring the receiver

`|S11| ≈ 0 dB` is what a genuine high-impedance input looks like *and* what an unplugged
cable looks like; a VNA cannot tell them apart. The R820T2's input impedance moves with
its LNA gain, so movement is the discriminator.

| f (MHz) | 0.0 dB | 12.5 dB | 25.4 dB | 37.2 dB | 49.6 dB | spread |
|---:|---:|---:|---:|---:|---:|---:|
| 80 | −12.64 | −18.17 | −12.42 | −8.88 | −3.35 | **14.82** |
| 190 | −10.55 | −11.94 | −10.43 | −9.28 | −3.98 | **7.96** |
| 330 | −5.49 | −6.12 | −5.18 | −4.91 | −2.75 | 3.36 |
| 521 | −3.50 | −3.70 | −3.19 | −3.12 | −2.37 | 1.33 |
| 545 | −3.41 | −3.57 | −3.10 | −3.03 | −2.38 | 1.19 |
| 850 | −3.48 | −3.91 | −3.37 | −2.79 | −2.39 | 1.52 |

Up to 14.8 dB of movement. This is the receiver's own input, not a cable or a termination.

Separately, **no point at any gain exceeded |S11| = 1**. A passive port cannot reflect more
than it receives, so this is both a calibration sanity check and a null result on LO
leakage back out of the antenna port — worth recording, because anything escaping there is
something a deployed node would radiate.

## Result 1 — the input is nowhere near high impedance

Real part of Z, across the five gains:

| f (MHz) | R min (Ω) | R max (Ω) |
|---:|---:|---:|
| 80 | 56.7 | 246.2 |
| 190 | 11.7 | 38.2 |
| 330 | 111.6 | 267.5 |
| 440 | 9.2 | 15.4 |
| 545 | 7.3 | 11.2 |
| 700 | 155.1 | 200.3 |
| 850 | 10.6 | 15.7 |

**An SMA tee splitting one injector across two receivers is not viable.** The proposal
rested on receiver inputs being high-impedance the way a scope probe is. At the UHF
frequencies the comb has to reach, this input is 7–16 Ω — lower than 50 Ω, not higher. Two
of them on a tee would load each other hard and the level into each would depend on the
*other* one's gain setting. Use a resistive divider, which preserves the deployed chain's
impedance and loss.

Note also that R is not a smooth function of frequency: it swings between roughly 10 Ω and
260 Ω across the band. Any matching attempt has to be narrowband and deliberate.

## Result 2 — UHF loses ~2 dB more than VHF, and this was uncounted

Mismatch loss, −10·log₁₀(1−|S11|²), is power that never enters the receiver at all.
Band-averaged:

| gain (dB) | VHF 170–230 | UHF 450–600 | UHF − VHF |
|---:|---:|---:|---:|
| 0.0 | 0.47 dB | 2.56 dB | **+2.09 dB** |
| 12.5 | 0.35 dB | 2.41 dB | **+2.06 dB** |
| 25.4 | 0.49 dB | 2.82 dB | **+2.33 dB** |
| 37.2 | 0.62 dB | 2.90 dB | **+2.28 dB** |
| 49.6 | 2.29 dB | 3.76 dB | +1.48 dB |

So of the comb's difficulty reaching UHF, about **2.1–2.3 dB is the receiver refusing to
accept the power** — a term we had not been counting, and one that is free to recover with
a matching network rather than more drive.

**But keep it in proportion.** `three-levers-for-comb-reach-at-uhf.md` puts the available
levers at +29.7 dB (high-pass), +15.9 dB (comb 32 k → 200 k) and +29.5 dB (edge 9 ns →
0.3 ns). A 2.1 dB term is real and now measured, but it is **not** the explanation for the
UHF deficit and should not be promoted to one. It is a third contributor, and the smallest
of the three.

## Result 3 — maximum gain is badly matched, in every band

Best and worst gain setting by band-averaged mismatch loss:

| band | best | worst |
|---|---|---|
| VHF 170–230 | 12.5 dB → 0.35 dB lost | 49.6 dB → 2.29 dB lost |
| UHF 450–600 | 12.5 dB → 2.41 dB lost | 49.6 dB → 3.76 dB lost |

At 49.6 dB the VHF match degrades by 1.9 dB against its best. Running the tuner wide open
costs input match on top of whatever it costs in linearity — a reason to prefer moderate
gain that is independent of the compression argument.

## Retraction: the first attempt's gain sweep

An earlier run on the same day produced five sweeps that are **withdrawn**. The powered hub
disconnected and re-enumerated while the SMA connector was being mated (`usb 1-2` device
7 → 12, taking the dongle from 10 to 13), so the handle went stale and every register
access returned −4 (`NO_DEVICE`). The tuner was never programmed; all five sweeps reported
"applied 0.0 dB" and all five wrote the same filename, each destroying the last. The script
then printed a verdict — "not distinguishable from a passive termination" — from a control
that had not run.

The single surviving sweep is kept as `NOTES/suspect/`. Its numbers at 545 MHz
(−3.41 dB, 10.5 + j13.8 Ω) agree closely with the properly-conducted 0.0 dB sweep, which is
reassuring but not evidence: it was taken at an unknown tuner state and must not be quoted.

`donglez.py` now reads the tuner's step list at open so the expected applied gain is known
in advance and checked, checks the set call's return code, verifies liveness after every
sweep, names files so they cannot collide, and refuses to print a verdict when the applied
gains do not span as many distinct steps as the requested ones.

## What this does not settle

- Only one unit (BBG1). BBG0 is the same model and is assumed to match, but that is
  **assumed**, not measured. BBG2 is a different generation and was not measured.
- The VNA drives the input with its own test signal, so at high gain the LNA may be
  compressed and the impedance is at that operating point, not the small-signal one.
- Whether a matching network at 450–600 MHz recovers the 2.4–2.9 dB in practice.
