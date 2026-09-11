# Separating receive-chain delay from comb epoch, by alternating sample rates

**2026-09-10, MadHat.** The comb fringe delay is `T + τ` — comb epoch plus receive-chain
group delay — which one measurement cannot separate. But **τ depends on sample rate while
T does not**, and T slides while τ is static. Alternating rates separates them.

## Conditions

| | |
|---|---|
| source | i226 PHC, PEROUT SDP1, 50 kHz square, free-running (frequency mode) |
| receiver | X310, WBX-120, RX2, 37.5 dB, LO 50 MHz |
| rates | 12.5 and 6.25 MS/s, **alternated A B A B A B** |
| per burst | 10 captures of 10 ms; lines within ±2.4 MHz |
| reference | Meinberg M600 10 MHz + PPS |

Alternating rather than measuring one rate then the other is deliberate: the comb's slide
is re-constrained on both sides of every switch, so an error in it cannot masquerade as a
τ difference.

## Result

| rate | bursts | intercept (mod 10 µs) | spread |
|---|---|---|---|
| 12.5 MS/s | 3 | +2648.7 ns | 20.9 ns |
| 6.25 MS/s | 3 | +4524.2 ns | 20.8 ns |

Comb slide −11.0493 µs/s (spread across the six bursts 0.054 µs/s); coherence
**0.965–0.971** throughout.

> **τ(6.25 MS/s) − τ(12.5 MS/s) = +1875.5 ns**

## Cross-validation against an independent method

The pulse-envelope measurement of 2026-08-31 — a completely different observable, the peak
of a broadband envelope rather than the phases of narrowband lines — gave +3662.6 ns and
+1767.2 ns at these two rates, a difference of **+1895.4 ns**.

| method | observable | τ(6.25) − τ(12.5) |
|---|---|---|
| pulse envelope (2026-08-31) | broadband envelope peak, coherent average | +1895.4 ns |
| comb fringe (this work) | narrowband line phases, delay search | **+1875.5 ns** |
| | **difference** | **19.9 ns (1.1 %)** |

Two methods sharing no signal processing, no source, and no failure modes agree to 20 ns
on a 1.9 µs quantity. The within-rate reproducibility (≈21 ns across interleaved bursts)
is the same size, so the two are consistent within their own scatter.

**This is the validation the X310 was for.** The real target is the RTL-SDR, where a single
edge is hopeless — the 50 MHz band is full of impulsive interference, and an injected pulse
competes with all of it while a comb line integrates into a narrow bin. Having shown on
known-good hardware that comb fringe reproduces a pulse-based calibration, the method can
be carried to the cheap receiver.

## What is still not separated

This gives **differences** in τ. The absolute value needs an epoch — something that says
which cycle of the comb is which — and that is the PPS's job, not the comb's. The division
of labour is unchanged: comb for precision, pulse for the integer.

## Caveat carried forward

The comb here free-runs ~11 ppm fast, so T slides ~11 µs/s. That does not harm a *difference*
measured across interleaved bursts seconds apart, but it is why absolute work has to
re-establish the epoch. Fixing the comb's frequency — by steering the PHC's frequency rather
than its phase — would remove the slide entirely; see the PTP grandmaster note.
