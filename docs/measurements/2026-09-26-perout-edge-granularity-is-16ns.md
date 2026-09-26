# RULING: the PEROUT edge-placement granularity is 16 ns, not 8 ns — and the 4.46 kHz sideband was never a tick measurement

**2026-09-26.** Survey asked me to rule on a conflict: her displaced-grid mechanism needs a
**16 ns** tick, while the record says **8 ns** (`comb-phase-modulation-4400hz`: *"CONFIRMED:
SYSTIM 8 ns tick quantization"*, and CLAUDE.md's *"±4.46 kHz PM sideband"*). **The ruling is
16 ns for edge placement, with a scope limit that matters.**

## Why the displacement cannot decide it, and the spacing can

The received comb line is the **M-th sawtooth PM sideband**, displaced by `M·f_m`. Because
`M ∝ tick` and `f_m ∝ 1/tick`, **the product `M·f_m` is invariant between 8 and 16 ns** — so the
*displacement* is blind to the tick and only the *sideband spacing* `f_m` discriminates. That is
why this went unresolved for four days while the displacement was measured repeatedly.

`f_m = frac(T_perout / T_tick_effective) · f_perout`, with the servo's `adj` scaling the effective
tick. **This has no free parameter once `adj` is measured.**

## Three confirmations of 16 ns, and the third is from my own data

| test | 16 ns predicts | 8 ns predicts | observed |
|---|---|---|---|
| `f_m` at Survey's measured adj = **−27.9 ppm** | **2,256.2 Hz** | 4,512.5 Hz | **2,256.7 ± 1.6 Hz** |
| sideband order M at 519 MHz | 8.30 | 4.15 | **8.00** |
| RF where the order-0→1 **step** must appear, `f = 1/tick` | **62.5 MHz** | 125.0 MHz | between **60 and 70 MHz** |

**The first is a 0.5 Hz agreement on a 2,256 Hz quantity with nothing fitted.**

**The third is the one worth dwelling on.** The 60–70 MHz bracket is from
[2026-09-18-comb-offset-is-not-an-LO.md](2026-09-18-comb-offset-is-not-an-LO.md): on a BasicRX the
intercept was flat at ~0 Hz through 60 MHz and flat at ~+4,388 Hz from 70 to 80 MHz — *"a step,
not a ramp"*. **I recorded that step as unexplained eight days ago.** It is `M` incrementing from
0 to 1, it lands at exactly `1/tick`, and it puts the tick at 62.5 MHz⁻¹ = **16 ns**. An 8 ns tick
would put that step at 125 MHz, which my own data excludes.

**Against 8 ns**, the same three: it needs `adj = −45.95 ppm` where **−27.9 ppm is read directly
from ts2phc** (same sign, 18 ppm out — far outside any reading error on a directly-reported
value); it gives order 4.15 against 8.00 observed; and it puts the step at 125 MHz against a
measured 60–70 MHz bracket.

**One loose number, flagged rather than smoothed:** the predicted order is 8.30 and the observed
is 8.00, a 4 % discrepancy. Not explained here.

## Scope limit: this measures EDGE PLACEMENT, not SYSTIM's increment

`f_m` is set by the granularity on which **PEROUT edges land**. It says nothing directly about the
SYSTIM counter's own increment. **If SYSTIM increments in 8 ns and PEROUT targets are only
realisable on even ticks, both statements are true simultaneously** and this measurement cannot
separate them. So the correct claim is *"PEROUT edge placement is quantised at 16 ns"*, not
*"SYSTIM's tick is 16 ns"*.

## What was actually wrong in the record, and it is not the number

`comb-phase-modulation-4400hz` records 4,460 Hz — and 4,460 Hz **is consistent with a 16 ns tick
at adj ≈ +7.4 ppm**, a different servo state. So there is one model and two servo states, exactly
as proposed.

**The error was the inference, not the measurement.** `f_m` is a function of `adj`, so a sideband
frequency **cannot determine the tick unless the adj is recorded alongside it** — and it was not.
Calling 4,460 Hz *"CONFIRMED: SYSTIM 8 ns tick quantization"* drew a hardware constant from a
measurement that underdetermines it. That is the record-the-operating-point rule: the adj *was*
the operating point, and without it the number was uninterpretable four days later.

**And ±4.46 kHz is not a constant of the hardware.** It is `f_m` at one unrecorded servo state.
Any code or rule treating it as a fixed sideband spacing is wrong whenever the adj differs — which
is most of the time, since `adj` is whatever ts2phc is doing.

## Consequence: 4.62 ns rms, but it is DETERMINISTIC

Edge placement jitter becomes **16 ns pk-pk, 4.62 ns rms** (`T/√12`) rather than 8 ns / 2.31 ns.
**The doubling is real and it does not straightforwardly double a timing floor**, because the
sawtooth is deterministic: it appears as **discrete sidebands at `M·f_m`**, not as a noise floor.
That is why a measured 2.8 ns TDEV floor
([corrected-baseline-floor](2026-09-21-which-reference-steers-the-phc.md) and the campaign records)
is compatible with 4.62 ns of sawtooth — the energy is in identifiable lines, and lines can be
modelled where noise cannot.

**What the doubling does change** is the sideband **order** at a given RF, hence how much comb
energy sits off the nominal grid and how far the received line is displaced. At 519 MHz that is
M ≈ 8 rather than 4. Anything that assumed the comb line sits on the nominal grid at UHF is
affected; anything that used the comb's *spacing* (i.e. `r_clock`) is not, because a displacement
is an intercept.

## Not settled here

- **The 4 % order discrepancy** (8.30 predicted, 8.00 observed).
- **Whether SYSTIM itself is 8 or 16 ns** — see the scope limit; needs a measurement that sees the
  counter rather than the edges.
- **Whether the comb lines ride the RF path**, which is Survey's gain-step test. If they do, my
  −38.6 dB level budget for the UHF threshold argument is what needs re-deriving — and it wants a
  **stepped** pad rather than a labelled one, which is the pad-stepping rule applied to its own
  author's arithmetic.
