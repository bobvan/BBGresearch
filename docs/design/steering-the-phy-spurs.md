# Running the PHY deliberately off-frequency to steer its spurs

**2026-09-16, Bob's question.** Ethernet permits ±100 ppm. If a node's own gigabit PHY radiates
a 156.25 kHz comb into its own antenna feed, can we **deliberately** offset the crystal to move
those spurs out of our way — and steer both the PHC and the division rate to do it dynamically?

**Yes, and the reason it works is that `ts2phc` already decouples the two.**

## The decoupling

| | derived from | moved by a crystal offset? |
|---|---|---|
| **PHY comb** (125 MHz / 800) | the **raw crystal**, via the PCS PLL | **yes, fully** |
| **our comb** (PEROUT off SYSTIM) | SYSTIM, whose increment `ts2phc` steers | **no** — the servo absorbs it |

`ADJ_FREQUENCY` changes `TIMINCA`, the SYSTIM increment per crystal tick. It does not touch the
PHY's clock tree. So once the servo is locked, **our comb sits at its nominal real frequency
while the PHY's comb sits at nominal × (1 + ε)** — and ε is ours to choose.

Measured confirmation that PEROUT follows the discipline: a +10,000 ppb steer moved the output by
**+9948 ns/s** ([the first hardware PEROUT test](adc-clock-and-comb.md)).

> ### ⚠ This corrects a claim made earlier the same day
>
> I told Survey that on a node the PHY comb and our comb would be *"phase-coherent, an exact
> rational independent of crystal error"*, and used it to argue a collision would be permanent.
> **That is true of the nominal division ratios and false of the real frequencies.** The servo
> steers SYSTIM and cannot steer the PHY, so the two combs differ in real frequency by exactly
> the crystal error the servo is correcting. A "collision" is separated by `ε × f`.
>
> The parity conclusion survives, but its motivation changes — see below.

## What an offset actually buys

Shift of a PHY line, which grows with frequency:

| offset | 80 MHz | 200 MHz | 545 MHz | 700 MHz |
|---|---|---|---|---|
| ±10 ppm | 0.8 kHz | 2.0 kHz | 5.4 kHz | 7.0 kHz |
| ±25 ppm | 2.0 kHz | 5.0 kHz | 13.6 kHz | 17.5 kHz |
| **±50 ppm** | **4.0 kHz** | **10.0 kHz** | **27.2 kHz** | **35.0 kHz** |
| ±100 ppm | 8.0 kHz | 20.0 kHz | 54.5 kHz | 70.0 kHz |

**It is a nudge, not a rearrangement.** To slide the raster by half a cell (78.125 kHz) takes:

| at | offset required |
|---|---|
| 80 MHz | 977 ppm — **10× the Ethernet budget** |
| 200 MHz | 391 ppm — out of spec |
| 545 MHz | 143 ppm — out of spec |
| 1 GHz | 78 ppm — *just* within spec |

So below about 800 MHz **you cannot reposition the comb by a whole cell within spec.** What you
*can* do is move a line by tens of kilohertz, which is ample to clear a **narrow victim** — an
ATSC pilot, one of our own comb lines, a WWV carrier — and useless for clearing a channel of the
~38 raster lines that cross it.

**That is the honest scope of the idea: a targeted dodge, not a cleanup.**

## The budget that binds is not the Ethernet spec

`max_adj` on the i210 is **±62,499,999 ppb = ±62,500 ppm (6.25%)** — *corrected 2026-09-19; this
document previously said ±62.5 ppm, a 1000× unit error.* **The steering range is therefore not
the binding budget at all** — the Ethernet ±100 ppm spec binds first, which reverses this
section's conclusion. The deliberate offset **shares that
range with the crystal's own error**, because the servo must absorb both.

| oscillator | its own error | offset still available |
|---|---|---|
| plain crystal | ±30 ppm | ±32.5 ppm |
| cheap TCXO | ±5 ppm | ±57.5 ppm |
| good TCXO | ±2.5 ppm | ±60 ppm |
| OCXO | ±0.1 ppm | ±62.4 ppm |

> **This is a new argument for a better oscillator, and it is independent of the accuracy one.**
> The accuracy-goals section of `CLAUDE.md` concluded a TCXO is adequate for a 10 ns PTP product
> and is *not* the
> binding constraint. That still holds — but if the crystal offset becomes a *control input*,
> the oscillator's error is no longer just noise to be corrected, it is **budget consumed from a
> steering range we want to spend elsewhere.** A plain crystal leaves half the range; a TCXO
> leaves nearly all of it.

Note also that the Ethernet ±100 ppm limit never binds first: 62.5 ppm of servo range is reached
well before it, so **the PHY stays comfortably in spec by construction** — which answers the "I'd
rather not run right up to the limit" concern without needing a policy about it.

## Can it be dynamic?

Yes, if the 25 MHz source is programmable rather than a fixed crystal — a VCXO with a DAC, or a
programmable oscillator. Then the offset becomes a runtime control:

1. Survey the band; find the PHY line nearest the signal of interest.
2. Compute the offset that moves it clear: `Δppm = required_Hz / f_RF × 10⁶`.
3. Apply it; the servo re-converges and **our comb does not move**.

**The cost is that it is not free to change.** A step in the crystal is a step in the servo's
input, and ts2phc will track it as a frequency transient — during which the PHC's phase wanders
by the integral of the error. That argues for changing it rarely, at block boundaries, and
logging it as a first-class event, not sliding it continuously under a running measurement.

## Where this leaves the two levers together

They are complementary, not alternatives, and both are cheap:

- **Odd comb frequency (parity)** removes the collision in the **index** domain — nominal lines
  that can never coincide, whatever ε does. See [comb frequency and the PHY raster](comb-frequency-and-the-phy-raster.md).
- **Crystal offset** removes it in the **frequency** domain, and reaches victims parity cannot
  protect — anything not on our own comb, i.e. every signal we actually want to measure.

Parity matters *most* in the case the offset is absent and the oscillator is excellent, because
then `ε → 0` and a nominal collision becomes a real one. Offset matters most where parity does
not reach. **Adopt both.**

## What would make this decisive rather than speculative

Nothing here is measured. Two checks, both cheap:

1. **Does a crystal offset actually move the PHY comb by `ε × f`, and leave our comb where it
   is?** Directly testable with the existing setup by stepping `ADJ_FREQUENCY` and watching the
   two combs separately — a steer is not the same as a crystal change, but it is the same
   decoupling and would confirm the mechanism.
2. **How much of the contamination is the raster at all?** Survey measured 37–45 dB over local
   median across the VHF TV band. If most of the damage is broadband rather than line spectra, a
   spur dodge is the wrong tool and the 18.9 dB available from cable routing is the right one.
