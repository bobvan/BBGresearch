# i226 PHC frequency control is POSIX-correct; the crystal wanders ~10 ppb (2026-09-10)

**Conditions.** i226 PHC on MadHat, realised drift measured against the M600 PPS on EXTTS0 over 90 s
windows. Graduated from memory 2026-09-25.

## The sign is CORRECT — do not "fix" it

Park the frequency, measure realised drift, step frequency by a known amount, measure again:

| | |
|---|---|
| baseline realised drift | **+13.09 ppb** at freq −10.995392 ppm |
| after applying **+1.000 ppm** | **+1017.62 ppb** |
| **ratio (realised / applied)** | **+1.005** |

So a positive `ADJ_FREQUENCY` **speeds the clock, exactly POSIX**, and the scale factor is unity to 0.5 %.

**Why this needed measuring.** A control loop built on this looked inverted and was nearly sign-flipped:
its frequency changes kept producing drift changes of the *opposite* sign, which is a textbook inversion
signature. **It was not inverted.** The cause is in the next section.

**This does not contradict the `ADJ_SETOFFSET` finding**, which was *phase* stepping coming back
sign-inverted (100 ns requested → −1724 ns observed). **Frequency control is a different path and is
clean. Keep the two separate.**

## What actually limits the loop: the crystal wanders ~10 ppb over minutes

The apparent inversion was **the crystal moving underneath a loop that updated only every 120 s.**
Evidence: at its last update the loop measured **+1.63 ppb**; ~2 minutes later, with **no frequency change
applied**, the measured drift was **+13.09 ppb.** An **11.5 ppb shift with nothing applied.**

CPU temperature cycled **45.2–46.3 °C** over the same period (fan and load cycling). **~10 ppb per ~1 °C**
is entirely ordinary for the plain 25 MHz crystal this part uses — one crystal, not a TCXO.

## Consequences

- **A syntonizer must update faster than the wander, not merely accurately.** 120 s updates chase and lag,
  and the loop then *looks unstable when it is only late.*
- This is the quantitative form of the point that **a steady frequency reading means a steady
  temperature** — a frequency measurement is also a thermometer here.
