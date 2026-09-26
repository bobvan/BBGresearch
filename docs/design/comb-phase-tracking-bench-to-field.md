# Comb phase and PPS phase: what tracks what, and what changes in the field

*2026-09-14, answering Bob directly after the overnight work settled the mechanism. Short
version: **there is nothing to build.** The comb already tracks the PHC second by construction,
it costs no interrupts because nothing is scheduled per cycle, and the relationship is
**invariant** between bench and field. What changes between bench and field is how the PHC
tracks GPS — a different question with different open risks.*

## First, a premise worth correcting

The natural reading of the overnight result is *"we now know how to make the comb phase track
the PPS without an impossible interrupt load."* That is better news than it sounds, because
**there is no mechanism to implement.**

The interrupt worry was real but attached to the wrong thing. It applies to **target-time mode**,
where the hardware fires once and software must reprogram for the next event — which is why the
1 Hz pulse uses it and a 32 kHz comb structurally cannot. The comb runs in **frequency mode**,
where the i226 toggles the pin autonomously. `--align` never selected target-time mode; it only
ever set a `start` field, and on the comb it is a **measured no-op**.

The tracking comes from two facts, neither of which costs anything:

1. **Both PEROUTs are SYSTIM-referenced in hardware**, so a PHC phase change carries both
   together. Measured: a deliberate −5265 ns step moved `pps−gps` by −5330 ns and left
   `comb−pps` unchanged within ±10 ns.
2. **`1e9 % per_ns == 0`** puts a comb edge on *every* whole PHC second, re-establishing the
   relationship each second regardless of what happened in between.

## Does it need to track?

**For the ambiguity ladder: no, and not by a little.** The pulse only has to land inside half
the comb ambiguity to select the right cell.

| | |
|---|---|
| comb ambiguity (32 kHz, odd harmonics) | 15625 ns |
| cell selection requires | \|comb−PPS\| < 7812.5 ns |
| measured `comb−pps` | **~1.9 ns** |
| **margin** | **4112× — 3.6 orders of magnitude** |

We could be four thousand times sloppier and the ladder would still work.

**For absolute delay: yes, and this is the part that earns it.** Because the comb's grid zero
*is* the PHC second, a comb fringe intercept is a **real path delay** rather than path delay plus
an unknown constant. That is what corrected the two-rate BasicRX result from "uninterpretable"
to "quotable and cross-checkable against the pulse". Lose the divisor property and every comb
intercept silently stops being a path delay — the number still computes and still looks
reasonable.

So the honest statement is: **tracking is nearly free insurance for the ladder and load-bearing
for absolute delay.**

## Is life simpler if it tracks? Yes, and it costs one assertion

| what tracking buys | |
|---|---|
| comb intercept is a path delay | not path + unknown constant |
| cell selection | 3.6 orders of margin instead of a design constraint |
| `comb−pps` becomes a free diagnostic | structurally 0, so every departure self-classifies |
| re-arming discipline | unnecessary — re-arming is harmless |
| `--align` on the comb | unnecessary — measured no-op |

The self-classifying diagnostic is worth more than it looks. Because `comb−pps` is pinned at
zero, a departure tells you *which* fault you have: an **integer multiple** of the ambiguity is a
cell slip (fix the pulse drive), a **fraction** means something moved the grid, and a **steady
slope** means the divisor assertion should have refused the arming.

The whole thing costs exactly one startup check: `assert 1e9 % per_ns == 0`. 32, 50, 64 and
500 kHz qualify. **450 kHz does not** — `per_ns = 2222`, remainder 10, so it walks 10 ns/s, which
we measured on a control pair (25000 Hz: −0.004 ± 0.004 ns/s; 25005 Hz: −40.011 ± 0.005 ns/s).

> ### ⚠ CORRECTION 2026-09-20 — one check is not enough, and **64 kHz is the counter-example**
>
> The sentence above lists 64 kHz as qualifying. It does qualify *on this rule* — `per_ns` is
> 15625 and `1e9 % 15625 == 0` — and it is still **unemittable**, because a PEROUT is programmed
> as a **half**-period in integer nanoseconds and 15625/2 = 7812.5 ns. The part programs 7812 and
> emits **64004.096 Hz, +64.00 ppm**, which `comb-frequency-choice` records as invisible: the
> error is linear in harmonic number, as is every line's baseband position, so it is absorbed
> completely into the fitted frequency scale. The line-fit residual stayed at 0.3 mHz while the
> answer was 64 ppm wrong.
>
> **The arming guard therefore needs two assertions, not one:**
> ```python
> assert per_ns % 2 == 0        # half-period is programmable   <- NEW, catches 64 kHz
> assert 1e9 % per_ns == 0      # epoch is pinned               <- the rule above, unchanged
> ```
> They are independent: 64 kHz passes the second and fails the first; 450 kHz passes the first
> and fails the second. Together they give the realisable set `f = 2^c·5^d, c ≤ 8`.
> Implemented with its own self-test in `tools/comb_arm_guard.py`.

## Does the PTP port-offset trick survive? No, and its rationale weakened further

Under **design A** — phase-lock the PHC via frequency-only steering — the injected PPS marks true
GPS seconds and PTP clients read correctly with no bias applied. The
`egressLatency`/`ingressLatency` trick belongs to **design B**, which lets the PHC's phase drift
and corrects PTP for it.

Design B was retained for one case: a deployed clock whose GNSS drops and recovers, where the
servo may want to **step hard** — because design A was charged with "a phase step breaks
comb↔PPS alignment."

**That cost has been measured and does not exist.** A step moves both PEROUTs together. So under
design A a hard step does exactly what is wanted — the PHC returns to GPS phase, the injected
pulse marks true seconds again, and `comb−pps` is untouched. **The reason to prefer B in the
drop-and-recover case has evaporated.** B remains proven and documented; what has gone is the
argument for needing it.

## Bench → field: the comb↔PPS relationship does not change

This is the cleanest part of the answer.

| | bench | field |
|---|---|---|
| who disciplines the PHC | `ts2phc`, stock linuxptp | **our own code** |
| error signal | EXTTS timestamp of an external PPS | **EXTINT** against the GNSS module's TCXO |
| quantizer | i226, 125 MHz → 8.00 ns | u-blox, 48 MHz → **20.83 ns** |
| **comb ↔ PPS** | **hardware: SYSTIM + divisor** | **identical — unchanged** |

Both outputs come from the same PHC's SYSTIM and follow whatever it does. **Changing who
disciplines the PHC does not touch how the comb tracks the pulse.** The field inherits this
property for free.

What *does* change is the PHC↔GPS loop, and that is where the open risk lives — a 2.6× coarser
quantizer, no `qErr` available in `UBX-TIM-TM2`, and a per-lock standing bias if the loop holds
its residual below its own tick. See
[quantization in a closed timing loop](quantization-in-a-closed-timing-loop.md).

## The plan

**Bench — nothing to do.** The property holds, is verified, and is monitored by logging
`comb−pps` separately from `epoch`, which `refbase.py` now does.

**Field — carry three things across and nothing else:**

1. **The divisor assertion at startup.** It is not hygiene; it is what makes a comb intercept a
   path delay. Treat a violation as a refusal, not a warning.
2. **Log `comb−pps` separately**, as the assertion's continuous monitor and a self-classifying
   fault indicator.
3. **Do not re-derive the comb↔PPS relationship in the new servo.** It is a hardware property of
   the i226, independent of the disciplining code. The new servo's job is PHC↔GPS only.

**Still open, and not about comb phase:** everything in the quantization note — the flown
module's EXTINT granularity, whether the field loop sits in the dithering or standing-bias
regime, and loop speed as the lever (10× slower at constant damping gives N ≈ 17).

## One hazard that does not generalise

**The 1 Hz pulse on pin 0 is a different case, and `--align` does something real there.** A 1 Hz
PEROUT was once observed sitting 395 ms off the second until re-armed with an aligned start —
despite `1e9 mod 1e9 = 0`, which the divisor rule alone says should have locked it. The likely
explanation is that the driver uses the divider path for short periods and target-time for long
ones, where the start time *is* the phase. That is a hypothesis and the pin-0 case has never been
tested. **Do not strip `--align` from the PPS arming on the strength of the comb result.**
