# The comb's edge asymmetry is slaved to SDP0's logic level (2026-09-24)

**Status: measured, one capture, driven→driven, 68 σ. Supersedes three explanations offered
earlier the same day, all of mine, all wrong.**

## What was actually going on

Every δ (edge-asymmetry) figure this bench has produced — 246, 261, 273, 313, 329, 334, 356,
362, 372 ps — is a **window-average of a quantity that alternates between two values at 1 Hz**.
δ is not a property of the comb, the combiner, the load, the receiver gain, or the hour. It is a
two-state quantity, and the state is **SDP0's logic level**.

| SDP0 | even/odd split, 2.0–5.0 MHz | δ implied at 3.5 MHz | ODD level |
|---|---|---|---|
| **HIGH** | +45.93 dB | **437 ps** | −65.408 dBFS |
| **LOW** | +52.07 dB | **212 ps** | −65.452 dBFS |
| difference | **6.18 dB (68.4 σ)** | ~2.06× | **0.044 dB (70.3 σ)** |

`SDP1 ──[13 dB]──► combiner port A`, `SDP0 ──[3 dB]──► combiner port B`, out to LFRX RX A,
gain 0, 12.5 MS/s tuned to **DC**, 4 s, 25 ms windows, n = 63..156.

## Why this is a clean control and the earlier ones were not

**SDP0 drives throughout.** It supplies both arms of the comparison itself, 500 ms at a time, so
the two arms differ in SDP0's logic level and in *nothing else* — not its output impedance being
undefined (the `func=NONE` latch that killed the first attempt), not the wiring, not the gain,
not the receiver, not the temperature, not the hour. Both arms are interleaved 8 times inside one
4-second capture.

**SDP0's level is not in the samples, but its edges are — with their sign.** The LFRX's 30.36 Hz
high-pass removes the 500 ms plateau, so a first attempt that read the state from the mean of the
real part got r = −0.081, i.e. nothing. The edges survive as ±0.585 signed transients, 8 of them
500.0 ms apart and alternating, so the level is *reconstructable* even though it is not
measurable. A fact already measured (the high-pass corner) had to be applied, not just known.

## The effect has TWO components, and only one of them is duty

Fitting log(even/odd) against log(f) separately in each state, over 2.0–5.0 MHz:

| | log-log slope | interpretation |
|---|---|---|
| SDP0 **LOW** | **+1.045** | pure duty: even/odd = \|tan(πδf)\| ∝ f has slope exactly +1 |
| SDP0 **HIGH** | **+0.525** | a mixture |
| **the state-dependent part alone** (ratio_HIGH − ratio_LOW) | **+0.068** | **flat — not duty** |

So:

1. **There is a real edge asymmetry, and it is the SDP0-LOW state**: slope +1.045 is the
   fixed-time signature, and δ ≈ 212 ps. The "fixed time, not fixed fraction" correction stands
   and is if anything strengthened — this is the cleanest slope +1 measured here.
2. **On top of it, when SDP0 is HIGH, a frequency-FLAT even-harmonic contribution appears.** A
   flat even/odd ratio cannot be duty, which must rise as f.

**A flat ratio is what a second-order nonlinearity predicts.** Two ODD harmonics sum to an EVEN
one, so any second-order term populates exactly the even family; with the comb's 1/f envelope the
sum over pairs gives an even amplitude ∝ ln(n)/n against an odd ∝ 1/n, i.e. a ratio that is
nearly flat. This rival survives the argument that killed the combiner as a suspect — a linear
passive network cannot be parity-selective, but a *nonlinear* element can.

**Hypothesis for the nonlinear element (NOT established): SDP0's own output transistor.** It is
part of the comb's load through the resistive combiner, it is a nonlinear resistance, and the
device that is on differs between the two states — PMOS when high, NMOS when low, with different
on-resistance *and* different nonlinearity. That is Bob's mechanism (*"it can certainly change
rise times, which I'd think would show up in asymmetry"*) promoted from a linear-load story to a
nonlinear one. The 0.044 dB step in the **odd** family is the corroborating detail: a duty change
cannot move the odd family (its amplitude goes as cos(πδf) ≈ 1, insensitive to first order), so
that 0.044 dB is the combining node's loss genuinely differing between SDP0's two states.

## PRE-REGISTERED PREDICTION for the port-B OUT arm

Replacing SDP0 + 3 dB on port B with a **50 Ω resistor** replaces a nonlinear, state-switching
termination with a linear, fixed one. So, written down before the measurement:

1. The even/odd slope over 2.0–5.0 MHz will be **+1.0 ± 0.1** (pure duty), not +0.5.
2. **No 1 Hz modulation of the even level** — the peak-to-peak will fall from 4.78 dB to within
   the window-to-window scatter (≈0.3 dB).
3. δ will match the **SDP0-LOW** value, ≈ 212 ps at 3.5 MHz, not the 1 s average ≈ 310 ps.
4. The odd family will not move more than 0.05 dB from the SDP0-LOW level.

If (2) fails — the modulation persists with SDP0 physically disconnected from the combiner — then
the coupling is **inside the i210** rather than at the combining node, which is a materially
different design problem and would be the more important result.

## Supporting measurement: the modulation is a 1 Hz square wave

One 3 s capture at 6.25 MHz centre, 59 windows of 50 ms:

- EVEN level range **6.95 dB** (sd 2.47); ODD range **0.109 dB** (sd 0.036)
- best 50 % square fit: period **0.9865 s**, **4.78 dB** peak-to-peak, **94.8 % of variance
  explained**
- transitions at 425 / 925 / 1425 / 1925 / 2425 / 2925 ms — **500.0 ms apart**
- DFT of the sequence: **1.017, 3.051, 5.085, 9.153 Hz** — a square wave's odd-harmonic comb
- δ alternates between ≈250 and ≈390 ps at that band

and the scatter does **not** fall as the window lengthens (67 → 69 → 64 ps over a 4× range),
which rules out averaging down a white dither and forces a structured modulation.

## Three retractions, all from earlier the same day

1. **"The PPS raises the even harmonics 4.06 dB when a transient is in the window."** Retracted.
   That rested on absolute-time gating, and `rep['t0_secs']` came back as ≈1.624 s on *every*
   run — it is time since **device creation**, not GPS time, so the "PPS-containing" and
   "PPS-free" segments were not what they claimed. Seven repeats gave the difference a random
   sign. *A timestamp that exists is not a timestamp that is referenced.*
2. **"δ depends on load" (334 → 362 ps).** Retracted for a second reason: both numbers are
   window-averages over an unknown mixture of the two states.
3. **"The comb's even harmonics are contaminated by the PPS's 1 Hz harmonic grid landing on
   64000·k Hz."** The arithmetic is right and the effect is not what is being seen; the observed
   modulation is a *level* effect gated by SDP0's logic state, not energy deposited by its edges.

## Tooling

- `tools/deltaperiod.py` — period and duty of the modulation, by square-wave least squares and
  by DFT, two independent readings.
- `tools/combstate.py` — state reconstruction from SDP0's signed edges, and the log-log slope
  test that separates duty from second order.

Both refuse to reconstruct a state unless SDP0's edges form a clean alternating 500.0 ms
sequence, and that guard **fired twice on things it was written for**: a stream-**start**
settling transient at t = 0 with amplitude 0.100 against the real edges' 0.585, and a
stream-**stop** transient 42 ms after the last real edge. Either one, taken as a PPS edge, puts
every state boundary in the wrong place. They are excluded by time at both ends, with the
amplitude gap recorded as corroboration rather than as the test.
