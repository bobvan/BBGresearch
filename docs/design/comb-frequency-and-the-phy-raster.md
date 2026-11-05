# Choosing a comb frequency that cannot collide with the node's own Ethernet PHY

> # ⛔ RETRACTED 2026-09-17 — the parity argument is wrong, and its recommendation is the worst option
>
> **Measured by Caleb: the comb's line spacing is 32 kHz, not 64 kHz. Both odd and even
> harmonics are present at the source.** The whole document below rests on "a 50% square emits
> odd harmonics only", which is false of the real signal.
>
> **My bound was wrong for a reason worth stating.** I derived `even/odd = |cos(πd)|` and called
> it bounded by unity. That is the ratio of harmonic **2** to harmonic **1**. I applied it at
> **n = 17 031** (545 MHz on a 32 kHz comb). The correct form for duty `0.5 + e` is
> `|sin(πk(0.5+e))|/k`, whose even/odd ratio goes as `|tan(πne)|` and is **unbounded**:
>
> | duty error | even/odd at 80 MHz (n=2500) | at 545 MHz (n=17030) |
> |---|---|---|
> | 1×10⁻⁵ | −22.1 dB | **−4.5 dB** |
> | 1×10⁻⁴ | 0.0 dB | **+2.6 dB** |
>
> A duty error of one part in 10⁵ is enough. Right for n = 2, wrong everywhere we measure —
> the same "correct within its case, used outside it" failure this project keeps finding.
>
> **With all harmonics present the ranking inverts, and the recommendation below is the worst
> available choice.** Collisions fall at `lcm(f_c, 156250)`:
>
> | f_c | reach vs 32 kHz | collision every |
> |---|---|---|
> | 32 000 *(current)* | — | 20 MHz |
> | **64 000** | +6.0 dB | **40 MHz** |
> | **78 125** ← *recommended below* | +7.8 dB | **0.156 MHz — every raster line** |
> | 200 000 | +15.9 dB | 5 MHz |
> | **320 000** | **+20.0 dB** | **40 MHz** |
> | 390 625 | +21.7 dB | 0.78 MHz |
>
> **The corrected recommendation is 320 kHz** — +20 dB of reach with collisions only every
> 40 MHz, strictly better than 200 kHz on both axes and better than the current 32 kHz on both.
> 64 kHz is the conservative step at +6 dB.
>
> **What also dies with it:** the odd/even detection control. Use **on-grid vs mid-grid**
> instead — midpoints are empty for *any* duty cycle, and the same captures give 24.9 dB of
> separation against 1.1 dB. And the 2026-09-08 attribution of even-above-odd to path ripple
> loses the argument that supported it; a duty error explains it without invoking the path.
>
> **Two things survive.** The 156.25 kHz raster is real, it is a gigabit PHY clock tree, and
> every BBG node will contain one. And the layout finding stands: 18.9 dB from re-routing one
> cable. Everything below about parity does not.
>
> Kept rather than deleted because the reasoning is the instructive part.

> ## ✅ CONVERGED 2026-09-17: **64 kHz**, chosen on raster collisions, not reach
>
> Caleb measured the fitter's real floor (**20 lines**, not the 40 its threshold asserted — that
> was set alongside a residual criterion and never derived) and the acquisition headroom. With
> 30–50 dB of headroom and acquisition rather than SNR binding, **per-line gain buys nothing
> anyone can spend**, so the frequency should be picked on `lcm(f_c, 156250)` alone:
>
> | f_c | lines in 2.4 MHz | fitter viable | after combination | **collision every** |
> |---|---|---|---|---|
> | 32 000 *(today)* | 75 | yes | — | 20.0 MHz |
> | 50 000 | 48 | yes | +1.9 dB | **1.25 MHz — worse than today** |
> | **64 000** | **37.5** | **yes** | **+3.0 dB** | **40.0 MHz — best available** |
> | 78 125 | 31 | yes | +3.9 dB | 0.156 MHz — every raster line |
> | 100 000 | 24 | yes | +4.9 dB | **2.5 MHz — worse than today** |
> | 200 000 | 12 | marginal | +8.0 dB | 5.0 MHz |
> | 320 000 | 7.5 | **no** | +10.0 dB | 40.0 MHz |
>
> **The axis is NOT monotonic.** 50 kHz and 100 kHz are both *worse* than what we run today.
> Any choice made on reach alone lands badly, which is how this document reached three wrong
> answers in a day.
>
> **64 kHz is the only frequency that is fitter-viable AND beats 32 kHz on raster clearance** —
> 40 MHz against 20 MHz. The +3 dB after coherent combination is a bonus, not the reason.
>
> **320 kHz is unavailable**, and that part is the problem rather than a threshold: 7.5 lines in
> a 2.4 MHz window is not a comb you can fit, and the dongle window is not negotiable because
> **the dongle is the product**. The X310 would hold 40 lines to 312 kHz and is not what ships.
>
> **Carry this caveat into the spec:** 37.5 lines is comfortably above the measured floor of 20
> but half what we run now, so the grid residual will be looser than the 0.6 Hz seen at 32 kHz.
> Fine for detection and for the on-grid/mid-grid control; **re-check before relying on 64 kHz
> for phase measurement at the nanosecond level.**

**2026-09-16.** Survey identified a 156,249.2039 Hz comb — **125 MHz / 800**, the clock tree of a
gigabit Ethernet PHY — radiating into the receiver's coax at **37–45 dB over local median**
across the VHF TV band, and localised it by elimination and by an 18.9 dB improvement from
re-routing the cable.

**That makes it a BBG design problem, not a bench artifact.** Every BBG node is an
Ethernet-connected box with an antenna feed, and the digital board carries a NIC by design. Each
node will contain this emitter, inches from its own coax, and **a node cannot switch off its own
PHY** — the link is load-bearing.

## The node case differs from the bench case, and it is worse

On the bench the emitter is an X310 copper SFP with a free-running crystal, measured at −5.095 ppm
against the lab references. Its lines drift relative to ours.

**On a BBG node they will not drift, because they share a crystal.** The i210 derives both its
PHY clocking and SYSTIM from **one 25 MHz crystal**: 125 MHz is
25 × 5, and the comb is 125 MHz / 800. Our own comb is a PEROUT divided from the same SYSTIM. So
the ratio between the interfering raster and our comb is an **exact rational number, independent
of crystal error, temperature and discipline**.

Every consequence of that is unfavourable except one:

- a collision is **permanent**, not a transient overlap that averages away;
- it cannot be escaped by waiting, re-observing, or steering the PHC;
- **but it is exactly predictable at design time**, which is what the rest of this document uses.

## The parity argument

A 50% square emits **odd** harmonics only, so our comb's lines sit at `odd × f_c`.

The PHY raster sits at `m × 156250`, and

```
156250 = 2 × 5⁷        — an EVEN number of hertz
```

so **every raster line is an even integer number of hertz**, for every `m`.

> **If `f_c` is an ODD number of hertz, then `odd × f_c` is odd, and an odd integer can never
> equal an even one. The two combs cannot share a line. Ever.**

No margin, no probability, no dependence on how well anything is disciplined — it is parity.

### Which frequencies are available

`f_c` must have an integer-nanosecond period dividing one second ([the comb/PPS alignment rule](phc-phase-vs-syntonization.md)),
so `f_c` divides `10⁹ = 2⁹ × 5⁹`. The **odd** divisors are exactly the powers of five.

| f_c (Hz) | per_ns | SYSTIM ticks | reach vs 32 kHz | ambiguity | pulse window | collisions |
|---|---|---|---|---|---|---|
| 15 625 | 64 000 | 8000 | −6.2 dB | 32 µs | ±16 µs | **none** |
| 32 000 *(current)* | 31 250 | 3906.25 | — | 15.6 µs | ±7.8 µs | every 40 MHz |
| 64 000 | 15 625 | 1953.12 | +6.0 dB | 7.8 µs | ±3.9 µs | every 80 MHz |
| **78 125** | **12 800** | **1600** | **+7.8 dB** | **6.4 µs** | **±3.2 µs** | **none** |
| 200 000 | 5 000 | 625 | +15.9 dB | 2.5 µs | ±1.25 µs | every 10 MHz |
| **390 625** | **2 560** | **320** | **+21.7 dB** | **1.28 µs** | **±640 ns** | **none** |
| 500 000 | 2 000 | 250 | +23.9 dB | 1.0 µs | ±500 ns | every 5 MHz |

**Both odd candidates beat their nearest even neighbour on every axis at once:**

- **78 125 Hz vs 64 kHz** — more reach (+7.8 vs +6.0 dB) *and* no collisions instead of one per 80 MHz.
- **390 625 Hz vs 500 kHz** — 2.2 dB less reach, but no collisions instead of one every 5 MHz
  (i.e. one inside nearly every 6 MHz television channel), *and* a 28% wider pulse window.

**And both land on exact SYSTIM tick boundaries**, which the current 32 kHz does not: `per_ns/8`
is 1600 and 320 against 3906.25. Not a requirement — the i210 carries a fractional residue
register — but it removes a deterministic edge-placement jitter term for free.

## ⚠ The same parity that protects the signal destroys the control

**Found by Survey immediately after the above, and it is structural rather than a coincidence
to work around.**

Our detection control is the **even** harmonic positions — odd lines lift, even lines do not —
which is what makes a detection self-validating without an ON/OFF toggle. For an odd `f_c`,
`even × odd` is **even**, so the control set is not parity-protected. It is worse than
unprotected:

```
2 × 78 125  = 156 250   = the raster fundamental itself
2 × 390 625 = 781 250   = 5 × the raster fundamental
```

In general `2 × 5^a` is a multiple of `2 × 5⁷` for every `a ≥ 7` — and every odd divisor of 10⁹
that beats 32 kHz for reach is a power of five with `a ≥ 7`. Verified by direct enumeration:

| f_c | even harmonics landing exactly on a raster line |
|---|---|
| 32 000 *(current)* | **0 of the first 39** |
| 78 125 | **39 of 39** |
| 390 625 | **39 of 39** |

So the property that makes a frequency parity-safe for the **signal** makes it maximally unsafe
for the **control**. The control positions would carry raster lines at 37–45 dB over local
median, the odd-minus-even discriminant would go meaningless or strongly negative, and **a real
comb would read as absent** — the failure mode this project has already met twice from the other
direction.

### The fix: put the control at half-odd multiples

Use **`(2j + 1.5) × f_c`**. That is a half-integer number of hertz, so it cannot equal an integer
raster line, and it is not a harmonic of our own square either — immune to both combs at once,
by the same parity reasoning.

> **The parity guarantee is 0.5 Hz; the actual separations are tens of kilohertz.** Worth
> stating explicitly, because a 0.5 Hz guarantee would be *useless* at our bin widths (1526 Hz
> for an 8192-point FFT at 12.5 MS/s) and a reader checking the guarantee against the instrument
> would discard the fix.

| | to nearest **raster** line | to nearest **own** harmonic |
|---|---|---|
| f_c = 78 125 | 39,062.5 Hz | 39,062.5 Hz |
| **f_c = 390 625** | 39,062.5 Hz | **195,312.5 Hz** |

**The two columns have different origins and only one of them is constant.**

- **Raster separation is constant at 39,062.5 Hz for every odd candidate**, and it is exactly
  a quarter of the raster spacing: `(2j+1.5)·5^a / 156250 = (4j+3)·5^(a−7) / 4`, whose numerator
  is odd, so it is a quarter-integer and never nearer than `156250/4`. That constancy is the
  parity structure again, not a coincidence of the construction.
- **Own-harmonic separation is `f_c/2`** and therefore **scales with the comb frequency**. It is
  five times larger for 390 625 than for 78 125.

> *Corrected 2026-09-16: this table previously reported 39,062.5 Hz in both columns for both
> candidates. That figure was computed for `f_c = 78 125` only and asserted for both — and it
> made the lower-frequency candidate look as safe as the higher one on an axis where it is not.
> Caught by Survey.*

At the coarsest resolution we use, 39 kHz is **25.6 bins**; on a 2²¹-point dongle FFT it is
about 34,000. Resolved comfortably by anything we run.

It is also a **better** control on its own merits, because it assumes nothing about duty cycle.
That matters here: our even positions are **not empty anyway** — measured 19–20 dB below the odd
lines on two independent receivers — and that is precisely the quantity 2026-09-08 prohibited
from being read quantitatively in this fixture.

**Adopting an odd `f_c` therefore REQUIRES moving the control off the even harmonics.** The two
changes go together and must be written down together, or a later agent meets a comb that reads
as absent and has no way to know why.

## Recommendation, and what it is gated on

**78 125 Hz is a strictly-better drop-in for 32 kHz**: +7.8 dB of reach, no raster collisions, an
exact tick boundary, and a ±3.2 µs pulse window that is still **13× the worst quoted pulse-edge
noise** (~±250 ns, [the AtomiChron reference swap](../measurements/2026-09-13-atomichron-reference-swap.md)).

**390 625 Hz is the UHF-reach option**, and it is the one to compare against 500 kHz rather than
500 kHz against 200 kHz. Its ±640 ns window is only ~2.6× the worst pulse noise, so it inherits
the caveat recorded above: the **pulse** is the binding constraint, not the comb,
and slips run 20.6% in the lowest pulse-σ decile.

**Neither should be adopted on reach grounds yet.** The reach measurement motivating a change is
still confounded — see the gain caveat in
[the end-to-end run](../measurements/2026-09-14-i210-injector-end-to-end.md) — and the terminated-
antenna-port test settles that for the price of one 50 Ω terminator. **The collision argument,
however, is not confounded by anything**, because it is arithmetic. It stands on its own and is a
reason to prefer an odd frequency whatever the reach turns out to be.

## ⚠ The pulse-margin threshold used throughout this project is unsound

**Every comb-frequency argument here compares the pulse window
against "±250 ns, the worst quoted pulse-edge location noise". That number does not survive
contact with our own slip data, and the ratios built on it are meaningless.**

Treat 250 ns as a Gaussian σ and the predicted slip rates are:

| f_c | window | ratio | predicted slip rate |
|---|---|---|---|
| 32 000 | ±7812 ns | 31.3× | **2 × 10⁻²¹⁴** |
| 78 125 | ±3200 ns | 12.8× | 2 × 10⁻³⁷ |
| 200 000 | ±1250 ns | 5.0× | 6 × 10⁻⁷ |
| 390 625 | ±640 ns | 2.6× | 1.0 × 10⁻² |
| 500 000 | ±500 ns | 2.0× | 4.6 × 10⁻² |

**2 × 10⁻²¹⁴ is not a rate, it is a sign the model is wrong.** We have **16 slips in 751
measurements** at exactly that window ([the reference swap](../measurements/2026-09-13-atomichron-reference-swap.md)).

Inverting the observed rates at the same window gives the σ that would explain them:

| observed | condition | implied σ |
|---|---|---|
| 20.6% | lowest pulse-σ decile | **6177 ns** |
| 0.3% | after gating | **2632 ns** |

Microseconds — while the bench comb-pulse offset scatter is about **5 ns**. So the pulse-error
distribution is a **tight core plus a rare heavy tail**: ordinary scatter of a few nanoseconds,
punctuated by discrete failures (missed detection, wrong peak, multipath) landing microseconds
out. **250 ns describes neither part**, and no single σ describes both.

### What the real question is

Not "how many σ of margin", but: **what fraction of the tail lies between ±640 ns and
±7812 ns?** If the tail is genuinely discrete microsecond-scale failures, narrowing the window
costs little and 390 625 is viable. If it is continuous, it costs a great deal.

**The core contributes nothing, so this is a pure tail CDF — three numbers, no model.** With a
~5 ns core, ±640 ns is 128 core-σ and ±3200 ns is 640 core-σ; the core's contribution underflows
floating point at every candidate window. So `slip(W) = P(|pulse error| > W)` is **entirely tail
mass**, and the analysis needs no distributional assumption, no fit, and no σ:

| window | f_c | what we need |
|---|---|---|
| ±7812 ns | 32 000 | **known: 0.3%** after gating |
| ±3200 ns | 78 125 | empirical fraction beyond |
| ±640 ns | 390 625 | empirical fraction beyond |

Three points on one empirical CDF. Falsifiable in a way a fitted σ is not. *(Sharpening due to
Survey.)*

### ⚠ CORRECTED — the data does not exist, and this needs a run

This document previously claimed the three points were recoverable from the existing
751-measurement run "with no bench time at all". **That is wrong**, checked against the files:

| | header |
|---|---|
| the 751-measurement run, 2026-09-13 12:10 | `# t epoch_ns jitter_ns pilot_hz psig coh …` |
| `refbase.py` as it now stands, 2026-09-14 11:27 | `# t epoch_ns `**`pps_gps_ns comb_pps_ns`**` latch_age_s …` |
| any run file carrying the new columns | **none** |

**The run logged only the sum**, and the sum is exactly where the pulse error disappears:
`epoch = pps_gps + comb_pps`, and the pulse's own error enters those two terms with **opposite
signs**, so it cancels. Slips remain visible — a wrong *cell* is a discrete whole-ambiguity jump
that does not cancel — which is why the 0.3% figure exists at all. The continuous sub-ambiguity
distribution does not, and no analysis recovers it.

> This is precisely the failure the logging schema was written to correct — *"Never log only the
> sum"* — and `refbase.py` was fixed **23 hours after** the run that needed it. The rule and the
> tool are both right now; what is missing is a run made with them.

**So the measurement that decides the comb frequency is a bench run, not an afternoon of
analysis.** The good news is that no new tooling is required: the current `refbase.py` already
logs `pps_gps_ns`, `comb_pps_ns` and `psig` per measurement, which is exactly the three-point CDF
above. At the 751-run's cadence (~3.3 measurements/minute) an overnight run yields a few thousand
samples — enough to resolve a tail fraction to a few tenths of a percent, which is the scale that
separates "390 625 is fine" from "390 625 slips 1% of the time".

**And Survey's framing should be kept:** we currently hold **no measurement of pulse-error tail
mass on any path**. The 0.3% beyond ±7812 ns is a single point; every MAD figure in the record is
blind to tails by construction; the per-field residuals are not logged anywhere. The three-point
CDF is not a refinement of existing evidence — **it is the first evidence**.

### The gate is a third lever, and it is paid for in availability

The 20.6% → 0.3% split **is** pulse-σ gating. So a narrower window can be bought back with a
stricter gate, and the design surface is three-dimensional — **comb frequency × gate threshold ×
availability** — not the two-dimensional reach-versus-margin trade this document has been arguing
inside. A reader shown only reach-versus-window will not think to spend availability.

**And availability has a price already characterised elsewhere.** Gated-out measurements are
measurements you do not have, so a gate rejecting a fraction `g` stretches the effective
re-observation interval by `1/(1−g)`. That feeds straight into the holdover requirement, where
sub-ns holdover needs re-observation about every ~~130 s~~ ~150 s (⚠ *corrected 2026-11-05: from the recomputed ch26 TDEV (`2026-09-02-ch26-ch27-overnight-recomputed.md`) the 1 ns crossing is ~150 s and the 10 ns crossing ~1,700 s, log-interpolated; DERIVED, and TDEV rather than holdover error, so orders of magnitude only*) ([the carrier viability ledger](../carrier-viability-ledger.md)), and thence
into the oscillator class (the accuracy-goals section of `CLAUDE.md`):

| gate rejects | cadence stretch | verdict |
|---|---|---|
| 10% | ×1.11 | cheap |
| 25% | ×1.33 | tolerable |
| 50% | ×2.00 | pushes the oscillator requirement |

So the third axis is not free, but it is **priceable**, and at high measurement availability there
may be a good deal of it to spend. *(Axis identified by Survey.)*

### The recommendation, on grounds that do not depend on it

**78 125 Hz**, argued from **evidence coverage** rather than from a margin ratio:

- It wins on reach, collisions, tick alignment and raster-control isolation — all exact arithmetic,
  none of it dependent on the pulse distribution.
- Its ±3200 ns window is within a factor of 2.4 of the **current** ±7812 ns, where we hold 751
  measurements of real behaviour.
- **390 625 Hz moves the window 12× into a regime we have never operated in and cannot presently
  characterise.**

390 625 is **not refuted** — if the tail analysis shows little mass between 640 ns and 7812 ns it
returns with 13.9 dB in hand. It is deferred for want of evidence, which is a different status and
should not be recorded as a rejection.

## What this does not cover

Only the **156.25 kHz raster**. A PHY radiates other spurs — 25 MHz and 125 MHz themselves, and
whatever the switching supply contributes — and parity says nothing about those. It also assumes
the node's PHY is a gigabit part clocked at 125 MHz; a different link rate moves the raster and
the argument must be redone, though the *method* transfers unchanged.

Nor does it remove the need for layout work. The 18.9 dB Survey recovered by re-routing one cable
says the coupling is a layout problem with a layout fix, and that belongs in the board and
enclosure notes alongside the per-frequency isolation treatment.
**Avoiding the collision and reducing the coupling are complementary, not alternatives** — parity
protects our comb's lines, not the 38 raster lines per television channel that land on everything
else.
