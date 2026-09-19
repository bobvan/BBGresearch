# Logic levels at every interface in the timing chain

**2026-09-19.** Every digital timing interface in a BBG clock runs at **3.3 V**, and at least two
of them are **not 5 V tolerant**. A 5 V source on either is not a marginal design choice — it is
the root cause of a measured artefact that cost another project days of misattribution.

## The case that made this a rule

PePPAR-Fix measured, on a u-blox F9P:

| | F9P | F9T |
|---|---|---|
| EXTINT fixed delay | **~425 ns** | ~21 ns |
| spurious late edge | **+180–400 ns** | none |
| anomaly rate | **24.8% of edges**, 29 µs excursion | 0.00% |
| excursion when EXTINT was the sole observer | **308 µs** | — |

They root-caused it by hardware swap — same oscillator, same driver, same cable, F9P → F9T,
ringing gone — and concluded the hazard lived in the **receiver's input-shaping network**.

> **That conclusion was half right, and the missing half is the one that matters.**
> **Bob, 2026-09-19: the ringing was a 5 V logic signal driven into the module's 3V3 EXTINT
> input. Level shifters fixed it in hardware.**

Overdriving a 3V3 input with 5 V forward-biases the input protection diodes. Once they conduct
the node is no longer a clean logic transition — it clamps, overshoots and rings, and the ring
re-crossing logic-low *is* the spurious second edge. **The receivers differ only in how much
overdrive they tolerate.** The swap held the driver constant, so it could not distinguish "this
input network rings" from "this part tolerates a violation worse", and the variable that mattered
was never in the experiment.

**This converts a receiver-selection criterion into a schematic requirement**, which is both
cheaper and more reliable: you can level-shift any receiver; you cannot make a 5 V driver safe by
choosing one.

## What this explains on our own bench

Our chain measured **clean** — 0 late and 0 early beyond ±50 ns in 184 predictions, with a raw
per-edge drift of 6.2 ns. **Not luck: an i210 SDP drives 3.3 V CMOS, which matches the
receiver's input.** Same receiver family as the bad case, correct drive, no artefact.

Had we reported that as "the ZED-X20P is a clean receiver" it would have been filed under the
wrong heading and would have looked like evidence for the receiver-side theory.

## The interfaces, and which are hazardous

| interface | level | 5 V tolerant? | note |
|---|---|---|---|
| **i210 SDP** (PPS/comb out, GNSS PPS in) | 3.3 V CMOS, **6 mA** | **NO** | jclark's I210-T1 guide is explicit: *"expect a 3.3V TTL-level signal not a 5V signal"* |
| **u-blox EXTINT** (our PPS into the receiver) | **3V3** | **NO** | the case above |
| u-blox PPS out | 3V3 | — | safe into an i210 SDP |
| GNSSDO PPS out (M600 and similar) | often **5 V TTL** into high-Z | — | **the usual source of the violation** |

> **The recurring shape:** an instrument-grade GNSSDO emits 5 V TTL because that is what bench
> equipment has always done, and every modern part downstream of it is 3V3. **Assume any
> lab-grade pulse source is 5 V until measured.**

## Rules for the board

1. **Level-shift anything entering a 3V3 input from an unknown or instrument-grade source.**
   Not a pad, not a series resistor — a shifter.
2. **A 50 Ω terminator is a partial mitigation and not a fix.** It halves an unterminated 5 V
   source to ~2.5 V, which is *safe* and above 3V3 V_IH — which is why our early bench work
   survived. It is not a substitute for a shifter when the source impedance is unknown.
3. **Measure the amplitude at the pin, not at the source.** Ours read 2.36 V at a pin with a
   1 kΩ pull-down against a predicted 2.38 V — that agreement is what made the level trustworthy.
4. **Keep the software safeguard anyway.** Bob: *"Still good to have the software safeguards."*
   A late-edge filter catches an interface fault nobody has found yet. But **check levels first**,
   because a shifter removes the artefact at source and no filter can.

## Related

- [hardware self-tests](../reference/hardware-self-tests.md) — a level check belongs in Tier 1,
  and does not currently exist there.
- [test points](test-points-and-bodge-provisions.md) — the u.FL at each block boundary is where
  you would measure an amplitude rather than infer it.
