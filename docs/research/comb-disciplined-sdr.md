# Comb-disciplined commodity SDRs: a research agenda

*Opened 2026-09-09. The question is narrow enough to answer and general enough to be worth
answering: **can a commodity software-defined radio with a free-running oscillator be
disciplined to instrument-grade timing by injecting a traceable frequency comb and a
pulse-per-second into its antenna path — and what sets the limit?***

The comparison that frames it is a properly referenced instrument (external
GPS-disciplined 10 MHz and pulse-per-second) against an eight-bit dongle with a
temperature-compensated crystal and an injected comb. The expectation is that the dongle is
worse. The interest is in *how much* worse, and in *which mechanism* is responsible.

## Prior art this sits against

Injecting a calibration comb into a receiver's own signal path is established practice in
**very-long-baseline interferometry**, where phase calibration uses a comb at roughly 1 MHz
spacing held below the noise floor and extracted by folding. The idea is not new. What
appears unexamined is applying it to **commodity receivers for positioning and timing**, and
quantifying where such a receiver stops being limited by the injection and starts being
limited by itself.

## Established so far

All measured on this bench, with conditions in the linked records.

| | result | where |
|---|---|---|
| Measurement floor, single-clock two-channel instrument | **1.18 ns at τ=15 s**, falling as τ^−0.61 to 0.14 ns at 525 s | [tdev](../measurements/2026-09-09-comb-equalisation-overnight.md) |
| Dongle pair, splitter beside the processor | flat **~51 ns**, 15–90 s | same |
| Dongle pair, splitter moved, host idle | **falls 57 → 28.6 ns**, 15–90 s | [pickup](../measurements/2026-09-09-pickup-vs-oscillator.md) |
| Cost of processor activity | **2.3–2.8×**, switching within one sample of the load edge | same |
| Comb reach | lines 19–61 dB above the comb-off floor to **1.2 GHz** | [reach](../measurements/2026-09-08-comb-reach.md) |
| Comb timing optimum | **~200 MHz**, not UHF — SNR falls faster than frequency rises | same |
| Comb source tracks steering | commanded +10,000 ppb gave **+9948 ns/s** against GPS | [clock](../design/adc-clock-and-comb.md) |

**The gap between the two receivers is presently ~200× at τ = 500 s**, and the dongle's
curve is still falling — so its limit has not yet been reached.

## Open questions

**RQ1 — What is the achievable accuracy, and what sets it?**
Partly answered: 28.6 ns at 90 s and still improving. The floor has not been found because
every run so far has hit an environmental limit first.

**RQ2 — Is the gap to a referenced instrument irreducible?**
Requires attributing the difference to specific mechanisms rather than observing it.

**RQ3 — Which receiver imperfections does the comb remove, and which does it not?**
It should remove anything common to the comb and the signal — clock offset, clock wander.
It cannot remove anything that treats them differently: differential group delay between
the comb's frequency and the signal's, frequency-dependent gain, or non-common noise.
**Testable directly** by correcting a signal at one frequency using a comb line at another,
and varying the separation.

**RQ4 — What isolation does the injection network need?**
One point measured (2.9× for an unshielded splitter beside a processor). What is wanted is
a degradation-versus-isolation curve, because the production design puts the injector and a
single-board computer in one small enclosure by construction.

**RQ5 — What is the temperature coefficient?**
Now known to exist — the mean differential tracks temperature on a minutes timescale with
no step at load edges — but not quantified. Needs deliberate thermal cycling, not the
incidental heating that comes with processor load.

**RQ6 — How does performance scale with comb frequency and level?**
The frequency optimum is found (~200 MHz). The level dependence is not: at what injected
level does performance stop improving, and is the receiver then limited by its own
oscillator or by the comb?

**RQ7 — Is any of this reproducible across units?**
Everything so far is n = 1: one pair of dongles, one instrument, one bench.

**RQ8 — Do two independently disciplined receivers agree about a real signal?**
The end-to-end question, and the one that decides whether the technique works. Designed,
not yet run: two dongles, one splitter, a VHF broadcast pilot plus comb plus
pulse-per-second in a single capture. Transmitter and propagation cancel by construction,
so the differential is pure receive-chain error.

## Method, which may be the more transferable contribution

Four techniques earned their place here by overturning a result that looked solid:

**Establish the measurement floor before believing any measurement.** A two-channel
instrument on a *single* clock has a structurally zero clock difference, so its differential
is pure measurement noise. This is what showed that a 51 ns "floor" was not the estimator —
the same code on the same comb reached 1.18 ns.

**Embed a common-mode step in any differential measurement.** Stepping the source by
+10 ppm must appear in the common mode and not in the difference. Without it, a differential
null has no validity check. It passed: +354.5 Hz common against +355 predicted, and
+0.0065 ppm differential against 0.0101 ppm of neighbouring scatter.

**Separate confounded causes by time constant, not by correlation.** Load and temperature
cannot be varied independently, and a passive correlation against temperature returned
r = −0.013 — which was mistaken for evidence of no pickup. Driving a *square wave* in load
separated them immediately: scatter stepped 2.9× within one sample (radiated), while the
mean drifted over minutes (thermal).

**Switch the injected signal off.** Every comb line must be measured with the comb on and
off, because injected and off-air signals are otherwise indistinguishable — an early
"54% duty-cycle error" was entirely broadcast pickup on integer-MHz harmonics.

## Programme, in priority order

1. **RQ8, the end-to-end pilot test.** The headline experiment; everything else is
   supporting.
2. **RQ1, a clean-floor run** — shielded splitter, quiescent host, long enough to find
   where the dongle curve stops falling.
3. **RQ2, the comb's own floor** — a long single-clock run to separate the comb and
   injection path from the receiver.
4. **RQ5, temperature coefficient** — deliberate thermal cycling of the receivers alone.
5. **RQ6, comb level sweep.**
6. **RQ7, more units.** n = 1 is not a result.
7. **RQ3, two-frequency transfer.**

## Standing rules for data taken under this agenda

Record conditions with every number — instrument, antenna, gain, rate, duration, and
environment. Keep retractions and index them; several results here have been overturned and
a record of only the survivors would misrepresent how much confidence the survivors deserve.
State the measurement floor before stating a measurement. And prefer an active test over a
passive correlation whenever the suspected cause can be driven.
