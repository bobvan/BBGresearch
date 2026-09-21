# The i210 injector, end to end on both receivers

**2026-09-14.** First confirmation that the comb and pulse from a **reworked I210-T1** reach
both receivers. This is the measurement the stock card could not support at all: it exposes
two SDPs, and this needs three — PPS out, comb out, and the GNSS PPS in for `ts2phc`.

## Conditions

| | |
|---|---|
| source | Intel **i210** (`igb`), SDP0 = 1 PPS, SDP1 = 32 kHz comb, SDP2 = GNSS PPS in |
| discipline | `ts2phc` 4.2, `-s generic`, both-edge EXTTS, holding **±1 to ±20 ns** at `s2` |
| PHC | GNSS-locked; frequency correction **−29,170 ppb** |
| injector | 3 dB pad on the PPS path, 30 dB on the comb path |
| X310 | serial F4BF0A, **WBX-120** RF A, RX2, 12.5 MS/s |
| dongle | RTL-SDR, **direct sampling** (no tuner), 2.4 MS/s |

Every number is a **difference between armed and disarmed**. An injected line and an off-air
carrier are indistinguishable in a single capture.

## Results

| receiver | signal | metric | result |
|---|---|---|---|
| X310 @ 40 MHz | **PPS** | fold σ | **41.7 σ**, 20 µs peak width |
| X310 @ 80 MHz | **comb** | odd-vs-even discriminant | **+7.08 dB** (odd +7.35, even +0.27 — see the 2026-09-15 correction: the even figure is a sensitivity floor, not an absence) |
| dongle | **comb** | lines detected | **14 of 14**, median **+25.4 dB** |
| dongle | **PPS** | fold σ, ON − OFF | **+99.7 σ** (106.1 armed, 6.5 disarmed) |

## Two traps, one of them new

**Gain, not frequency, was the lever on the X310 comb.** At the hardcoded 18 dB the comb was
undetectable at 60, 100 and 200 MHz. At 31.5 dB it appeared at 80 MHz immediately. The comb
path carries 30 dB of pad against the PPS path's 3 dB, so the two are not comparable and the
PPS arriving says nothing about whether the comb will.

**`combx310.py` was sampling the frequencies a square wave cannot produce.** Its own comment
said "square wave -> odd harmonics only" and the next line generated multiples of `2*COMB`:

```python
spacing = 2*COMB                      # square wave -> odd harmonics only
lines = np.arange(np.ceil((LO-0.4*RATE)/spacing)*spacing, LO+0.4*RATE, spacing)
```

Odd harmonics of 32 kHz are 32, 96, 160 kHz — spaced 64 kHz apart but **offset from DC by
32 kHz**. Multiples of 64 kHz are the *even* harmonics, which a 50% square suppresses. The
detector was looking exactly at the nulls.

> **It had never returned a positive detection, and nobody noticed.** It was written the same
> day, during the i210 debugging, and every run it had ever made said "no comb" — which was
> also the expected answer while the pins were misconfigured. A detector that has only ever
> said no is indistinguishable from a broken one. This is the **third** instance in two days,
> after the EXTTS listener and the PEROUT nulls.
>
> The fix keeps the even positions as a **built-in control**: odd lines should lift and even
> lines should not. At 80 MHz they read +7.35 dB and +0.27 dB, which is the signature a 50%
> square is *required* to produce — so the detection is self-validating rather than resting on
> an ON/OFF difference that a gain change could fake.

The older `combsee.py` had it right — `np.arange(COMB, 0.45*RATE, 2*COMB)` — so the knowledge
existed in the project and was lost when the newer script was written.

## ⚠ CORRECTED 2026-09-15 — the even-harmonic "control" had no sensitivity

Survey measured the same comb the next day with a within-capture metric and found **even
harmonics present on BOTH receivers, 19–20 dB below the odd ones**. That appears to contradict
the table above, which reports even lines at **+0.27 dB** and calls them absent.

**It does not contradict it. The two agree quantitatively, and the error is mine.**

Work out what a 19.4 dB-down even harmonic should produce in an ON−OFF measurement whose odd
lines only reached +7.35 dB:

| step | value |
|---|---|
| odd ON−OFF = +7.35 dB → line/noise | 10^0.735 − 1 = **4.43** |
| even line at −19.4 dB relative | 4.43 × 10^(−1.94) = **0.0509** |
| predicted even ON−OFF | 10·log₁₀(1.0509) = **+0.22 dB** |
| **measured even ON−OFF** | **+0.27 dB** |

Agreement to 0.05 dB. **The even harmonics were in this data the whole time**, at exactly the
predicted level, and were reported as absent.

### The reasoning error, which is the point worth keeping

The original text called the even positions a **"built-in control"** and said a detection was
"self-validating rather than resting on an ON/OFF difference that a gain change could fake."
That claim is only true if the control has the **sensitivity** to see the thing it is
controlling for. With the odd lines a mere 7 dB above the floor, anything 19 dB below them sat
13 dB *under* the noise and could not have appeared whatever the truth was.

So the control could only ever return "absent". **A control that cannot fail is not a control**
— it is the same defect as the never-validated detectors this document criticises, committed in
the act of criticising them, in the sentence claiming the fix.

**What survives:** the comb detection itself. Odd lines rose 7.35 dB on arming and that is real.
**What does not:** the claim that the even positions validated anything, and the claim that the
even harmonics were absent.

**The rule this earns:** a control needs a stated detection floor. "Even lines did not move"
means nothing until you can say what movement you could have resolved.

### Why the even harmonics exist

Open, with a leading candidate. A 50% square produces none, so either the duty is not 50% or
the path is asymmetric. Duty is the *less* likely of the two: `igb` writes FREQOUT as an exact
half-period, and `PTP_PEROUT_DUTY_CYCLE` is rejected on this part so nothing can perturb it —
yet the ratio implies **~3.4% duty error** (`even/odd = |cos(πd)| ≈ π·δ`), which is far more
than a register-exact half-period should give.

The **injector path** is the better suspect. It is high-passed, so what reaches the receiver is
an impulse at each *edge*; any difference between the rising and falling edge — rate, amplitude,
or the driver's asymmetric source impedance — puts energy on the even harmonics directly,
without the duty cycle being wrong at all. A few percent of edge asymmetry is unremarkable.

Distinguishing them is a scope measurement at the injector, not a spectrum one: **compare the
rise and fall edges of the 32 kHz square at the pad.** Recorded as an open loose end rather than
resolved.

## Comb reach: ~25 dB of excess roll-off by 545 MHz (2026-09-15)

Survey reported the comb undetectable at 545 MHz and flagged it as provisional, since the RF
distribution may have been rewired. A candidate explanation — a directional UHF antenna raising
the noise floor and so depressing an ON−OFF ratio — is **refuted by the absolute levels**:

| FC | OFF floor | comb ON−OFF | odd-vs-even discriminant |
|---|---|---|---|
| 80 MHz | **+13.3 dB** | +5.73 dB | +5.55 dB |
| 545 MHz | **−11.1 dB** | +0.19 dB | −0.07 dB |

The 545 MHz floor is **24 dB LOWER**. The detector is therefore *more* sensitive there, and the
null is not a floor artifact. (The floor is set by antenna and front-end noise; the comb arrives
through the injector. The two are independent, which is what lets this comparison work.)

Inverting for comb power, in the same arbitrary FFT scale at matched gain and rate:

| | |
|---|---|
| 80 MHz: +5.73 dB over floor | line/noise = 10^0.573 − 1 = **2.74** → line ≈ **+17.7 dB** |
| 545 MHz: < +0.19 dB over floor | line/noise < 0.045 → line **< −24.6 dB** |
| **implied roll-off** | **> 42 dB** |
| 1/f envelope of an ideal square over 80 → 545 MHz | 20·log₁₀(545/80) = **16.7 dB** |
| **excess** | **≈ 25 dB** |

So there is a real low-pass between the PEROUT pin and the receiver, beyond the harmonic
envelope. **Cause unresolved.**

> ### ⚠ CAVEAT 2026-09-15 — the excess is APPARENT, uncalibrated in receiver gain
>
> The figures above compare the comb line at 80 MHz against 545 MHz **in arbitrary FFT units**,
> and the measured noise floors at those two frequencies differ by **24.4 dB** (+13.3 vs −11.1).
> That difference is antenna noise plus the WBX's own conversion gain versus frequency.
> Converting an arbitrary-unit level into a roll-off assumes that gain is **flat** from 80 to
> 545 MHz. It is not.
>
> This is the trap already recorded in [ATSC 3.0 RF12 search](../../README.md): *wideband power
> comparison measures **antenna response**, not occupancy — RF10 read lowest despite a 37.5 dB
> pilot.* Same error, different band, committed in this document while citing the memory that
> warns about it.
>
> **Read every excess figure here as "apparent, ±the receiver's gain slope."** If the WBX has
> 10 dB less conversion gain at 545 MHz, then 10 dB of the excess is receiver response and never
> reached the injector. The number is large enough that something is probably still there, but
> it is not a measurement of the injector until the gain is calibrated.
>
> **Consequence: no candidate should be ranked on this number.** The size of what any mechanism
> has to explain is currently unknown.
>
> **And it promotes the scope trace from decisive to the only clean route.** A scope at the pad
> measures rise time and amplitude directly — no receiver response, no antenna noise, no
> arbitrary units anywhere in the chain. Every spectral route we have is confounded by something
> the scope does not have.

### Slow edges and weak drive are different failures

Worth separating, because they have different fixes and the 6 mA IOL/IOH rating on the i210's
SDPs is a **drive** limit as much as an edge-rate one:

| | signature | fixed by |
|---|---|---|
| **slow edges** | deficit **grows** with frequency | buffer, or a faster driver |
| **weak drive** | deficit **flat** across frequency | buffer, or less pad |

Which dominates decides whether raising the comb frequency is sufficient or merely helps: a
frequency-independent deficit is **not** fixed by moving the comb up, whereas a knee-limited one
partly is. Separating them needs the receiver gain calibrated at both frequencies — the same
blocker as the caveat above.

### ⚠ CORRECTED SAME DAY — the i226 comparison that motivated this was invalid

The original text ranked "the i210's SDP edge rate" first, on the grounds that *"the comb on the
i226 bench was previously measured reaching 1.2 GHz at 19–61 dB above floor."*

**That run used a 500 kHz comb, not 32 kHz** ([2026-09-08](2026-09-08-comb-reach.md)), through
40 dB of in-line attenuators into an RTL-SDR V3 — a different comb frequency, a different
receiver, a different path and a different NIC. A square's line amplitude goes as `f_comb/f_RF`,
so at equal RF a 500 kHz comb sits `20·log₁₀(500/32) = 23.9 dB` above a 32 kHz one. Propagating
it: **+18.8 dB at 1.2 GHz becomes −5.1 dB** for the comb we actually run. Undetectable.

The two measurements never overlapped in comb frequency, receiver, or path, so the comparison
was never evidence about the i210's edges. **Candidate 2 is unmotivated — not refuted, but it
has no support and should not have been ranked first.** *(Caught by Survey.)*

> **Do not let these two numbers merge.** The 23.9 dB comb-frequency correction and the ~25 dB
> excess roll-off are **unrelated, and their closeness is a coincidence.** The excess is measured
> **within one comb at two RF frequencies**, where `f_comb` cancels exactly. A reader who sees
> 23.9 and 25 side by side will assume one explains the other. It does not.

### The candidate the existing record already supports: an unmatched path

The same 2026-09-08 document records even-to-odd ratios of **−13.4 to −15.4 dB at 100 MHz but
+4.7 to +7.0 dB at 400 MHz** — the even harmonic *stronger* than its odd neighbour — and
attributes it to **path mismatch**: a CMOS output driving coax through attenuators, with standing
waves putting frequency-dependent ripple on the comb envelope. Receiver nonlinearity was excluded
by gain-invariance across 30 dB. The same ripple explains that run's rise-time scatter and its one
**negative** excess-loss point, i.e. a line *above* the 1/f envelope.

Ripple of that depth is exactly what a 42 dB reading against a 16.7 dB envelope looks like, so
**an unmatched path is a fourth candidate and the only one with prior evidence behind it.**

### This also kills BOTH of the even-harmonic hypotheses above

An even harmonic **stronger** than its odd neighbour cannot come from duty error, and cannot come
from edge asymmetry either:

| mechanism | even/odd ratio | bound |
|---|---|---|
| duty error `d` | `\|cos πd\|` | **≤ 1** |
| rising/falling amplitude `A₊`, `A₋` | `\|A₊−A₋\| / (A₊+A₋)` | **≤ 1** |

Both are bounded by unity. The measured +4.7 to +7.0 dB exceeds it, so **neither duty nor edge
asymmetry can be the general explanation** — and that includes the edge-asymmetry candidate this
document proposed as "the better suspect" a few hours earlier. Ripple on an unmatched path can
produce any ratio, because it suppresses one line and lifts another independently.

> **The instruction was already written down.** 2026-09-08 closes: *"To measure duty cycle this
> way the path has to be matched. Until then the even-harmonic method should not be used, and no
> duty figure should be quoted from this setup."* Two agents then spent an evening proposing
> mechanisms for a quantity this project had declared uninterpretable in this fixture, and
> reconciled to 0.05 dB on it. **A rule filed under the conditions that taught it does not fire
> under conditions that look different** — the same failure as the interleaving rule in
> [the reference swap](2026-09-13-atomichron-reference-swap.md).

### What the scope test now has to be

Still one trace answering both questions, but **the path must be matched first**, or it
characterises the fixture exactly as the 2026-09-08 duty attempt did. The fixture is part of the
measurement, not a detail of it.

### What the odd/even ratio is still good for — and the condition that makes my figures lower bounds

The **quantitative** reading is prohibited in this fixture, but the **detection** control
survives, with a validity condition worth stating because this document violated it.

A ratio *below* 0 dB diagnoses nothing: duty error and edge asymmetry are both bounded in
[0, 1] and ripple is unbounded, so any sub-unity value is consistent with all three. Only a
ratio **above** 0 dB is informative, and then only by excluding the first two.

As a **detector**, though, "odd lines exceed even lines by ~19 dB, consistently across 32 lines"
is strong evidence of a square-wave comb, because no off-air signal preferentially lands on odd
multiples of 32 kHz. That still works.

> **The condition: both line sets must be above the noise floor.** If the even lines are below
> it, the "even" number is a *floor*, not a measurement, and the difference is a **lower bound on
> the ratio rather than the ratio**.

**This document's own discriminants violate that**, and they are therefore understated:

| | reported here | actual |
|---|---|---|
| 80 MHz discriminant | **+7.08 dB**, later +5.55 dB | **≥** that — even lines were 13 dB *under* the floor |
| true odd/even ratio | — | **~19.4 dB** (Survey, both sets above floor) |

So the figures are not wrong as *bounds*, and they were never the ratio. Same root cause as the
sensitivity correction above: a control quoted without its detection floor. The number to carry
forward is Survey's ~19.4 dB, not either of this document's.

### The comb-frequency lever, and what it costs

`f_comb/f_RF` cuts both ways: a **higher comb frequency buys reach at UHF**, and every candidate
divides 1 s exactly, so the `1e9 % per_ns == 0` rule is satisfied throughout. What it spends is
**ambiguity**, since a 50% square's ambiguity is the *half* period:

| comb | gain vs 32 kHz | ambiguity | pulse must land within |
|---|---|---|---|
| 32 kHz | — | 15.625 µs | ±7.81 µs |
| 100 kHz | **+9.9 dB** | 5 µs | ±2.5 µs |
| 200 kHz | **+15.9 dB** | 2.5 µs | ±1.25 µs |
| 500 kHz | **+23.9 dB** | 1 µs | **±500 ns** |

**This is not free, and the binding number is the pulse, not the comb.** Comb fringe slips are
caused by a *weak pulse* — 20.6% slip rate when pulse σ is in the lowest decile against 0.3%
otherwise ([reference swap](2026-09-13-atomichron-reference-swap.md)) — and pulse-edge location
noise has been quoted around ±250 ns under unfavourable conditions. At 500 kHz that leaves about
2× margin instead of the present 30×, which would convert a rare failure into a common one.

**200 kHz looks like the interesting point** — 15.9 dB of reach for ±1.25 µs of margin, still 5×
the worst quoted pulse noise. Flagged as a design question for the HAT, not a decision, and it is
worth settling against a *matched* path since the reach measurement that motivates it is currently
confounded by the fixture.

## What this does not show

Nothing here measures *timing*. These are detection and level results only: they establish
that both signals traverse the injector to both receivers on the reworked card. The comb
epoch, the comb-to-pulse offset, and absolute path delay are all untouched, and the X310
figures are single short captures, not a characterisation.
