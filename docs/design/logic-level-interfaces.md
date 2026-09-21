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

> **That conclusion was half right, and the authoritative account has TWO independent defects
> rather than one.** Bob, 2026-09-19:

### Defect 1 — an RC "pulse-shaping" network in the path, costing microseconds

The ArduSimple carrier board places an **RC network between its breakout pin and the module's
EXTINT pin**. Its documentation describes this as pulse shaping. **It delays the pulse by
microseconds.** The board was not designed by someone thinking about precision timing, and a
network that is harmless for a logic input is catastrophic for a timestamp input.

**Cure: bypass it.**

### Defect 2 — 5 V drive into a 3V3 input, causing the double-trigger

The PPS source is a **TADD-2 Mini**, whose PIC *can* run at a range of supply voltages but
**defaults to 5 V** — so it emits a 5 V PPS. Driven into the module's 3V3 EXTINT, this rings,
and the ring re-crossing logic-low **double-triggers EXTINT**.

**Cure: an external 5 V → 3V3 level shifter.**

> **There was NO on-board level shifter.** My earlier reconciliation — that the cure removed an
> *onboard* shifter while Bob added an *external* one — was **wrong in its specifics** and right
> only in shape: two distinct components, two distinct cures. The removed component was an RC
> network, not a shifter.

### The decomposition explains PePPAR's two symptoms separately

| their measurement | which defect |
|---|---|
| **~425 ns fixed delay** | **the RC network** — a fixed, calculable lag |
| **+180–400 ns spurious LATE edges, 24.8% of them** | **the 5 V overdrive** — ringing, double-triggering |

Two mechanisms, two signatures, two fixes — and attributing both to "the input-shaping network"
explained the delay while leaving the intermittency unaccounted for. **A fixed delay and an
intermittent extra edge are different kinds of symptom and should not have shared one cause.**

> **The source is configurable, which is the cheapest fix available.** The TADD-2's PIC defaults
> to 5 V but is not limited to it. **Running the source at 3.3 V removes defect 2 for every
> downstream device at once**, with no per-receiver shifter and nothing to forget when a board is
> redeployed.

## What this explains on our own bench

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
| **carrier-board networks in a PPS path** | — | — | **an RC "shaping" network cost MICROSECONDS.** Check the schematic between breakout pin and module pin |
| u-blox PPS out | 3V3 | — | safe into an i210 SDP |
| GNSSDO / divider PPS out (M600, **TADD-2 Mini**) | **5 V by default** | — | **the usual source of the violation.** The TADD-2's PIC is configurable — run it at 3.3 V |

> **The recurring shape:** an instrument-grade GNSSDO emits 5 V TTL because that is what bench
> equipment has always done, and every modern part downstream of it is 3V3. **Assume any
> lab-grade pulse source is 5 V until measured.**

## Rules for the board

1. **Fix the source first if you can.** A configurable driver run at 3.3 V removes the hazard for
   every downstream device at once and leaves nothing to forget on redeployment. Failing that,
   level-shift anything entering a 3V3 input from an unknown or instrument-grade source — not a
   pad, not a series resistor, a shifter.
2. **Audit the path between connector and chip pin.** A carrier board may place a network there
   that its documentation calls pulse shaping and that costs microseconds. Neither a level check
   nor a filter catches this; only the schematic does.
3. **A 50 Ω terminator is a partial mitigation and not a fix.** It halves an unterminated 5 V
   source to ~2.5 V, which is *safe* and above 3V3 V_IH — which is why our early bench work
   survived. It is not a substitute for a shifter when the source impedance is unknown.
4. **Measure the amplitude at the pin, not at the source.** Ours read 2.36 V at a pin with a
   1 kΩ pull-down against a predicted 2.38 V — that agreement is what made the level trustworthy.
5. **Keep the software safeguard anyway.** Bob: *"Still good to have the software safeguards."*
   A late-edge filter catches an interface fault nobody has found yet. But **check levels first**,
   because a shifter removes the artefact at source and no filter can.

## Related

- [hardware self-tests](../reference/hardware-self-tests.md) — a level check belongs in Tier 1,
  and does not currently exist there.
- [test points](test-points-and-bodge-provisions.md) — the u.FL at each block boundary is where
  you would measure an amplitude rather than infer it.
