# Two-rate τ separation on the BasicRX — the measurement that needed both properties

**2026-09-11.** Every earlier attempt at this failed for one of two reasons, and no single
receiver had both fixes until now.

| receiver | fringe | epoch | outcome |
|---|---|---|---|
| X310 + WBX | clean (no tuner dispersion at 50 MHz) | GPS-locked timestamps | worked |
| RTL-SDR, direct sampling | clean (coherence 0.999) | **none — no timestamps** | delay uniformly random across captures |
| **X310 + BasicRX** | **clean — no mixer at all** | **GPS-locked timestamps** | **worked, and better** |

## Conditions

| | |
|---|---|
| receiver | X310 RF B, **BasicRX**, antenna A, gain 6 dB, LO 10 MHz |
| source | i226 PHC, PEROUT SDP1, 50 kHz comb (PPS off for this run) |
| rates | 12.5 and 6.25 MS/s — decimations **16 and 32**, both powers of two |
| per point | 30 captures of 20 ms, three interleaved cycles |
| reference | `ts2phc` verified healthy before starting (40 offset lines / 20 s) |

Decimation 20 was deliberately avoided: it has a different filter chain (16.96 output
samples against 23.2) and mixing it in forces a physically impossible negative path delay.

## Result

| rate | n | coherence | top/2nd peak | lines | epoch-corrected delay |
|---|---|---|---|---|---|
| 6.25 MS/s | 30 | 0.9993 | 7.40 | 60 | **+3702.4 ± 3.2 ns** |
| 12.5 MS/s | 30 | 0.9962 | 11.80 | 124 | **+1833.5 ± 4.5 ns** |

> **τ(6.25 MS/s) − τ(12.5 MS/s) = +1868.9 ± 1.0 ns**
> **implied DDC group delay = 23.361 output samples**

**The epoch correction is what makes this work.** Using the X310's GPS-locked timestamp —
exact, because one second is a whole number of the comb's 10 µs ambiguities, so only the
fractional second contributes — the per-capture delay is stable to **3–5 ns**. On the
RTL-SDR the same quantity scattered by ±2158 ns against 2887 ns for a uniform distribution,
i.e. it carried no information at all.

## Three independent determinations of the same number

| method | receiver | observable | DDC group delay |
|---|---|---|---|
| rate fit over three rates | WBX | pulse envelope | **23.212 samples** |
| two-rate difference | WBX | comb fringe | 23.44 samples |
| two-rate difference | **BasicRX** | comb fringe | **23.361 samples** |
| Ettus, from filter structure | — | — | "approximately 23" |

Two different daughterboards — one with a mixer, one without — and two different observables
agree within about 1 %. That is the strongest evidence yet that the number is a property of
the X310's DDC rather than of any particular front end or estimator.

## What the intercept is, and is not

**Corrected twice. The current reading is that the intercept is a real path delay.**

Solving the two points gives an intercept of **−35.4 ns**.

*Original claim (withdrawn):* the epoch is *arbitrary* because a frequency-mode output takes
whatever phase it has at arming, so the intercept is only meaningful modulo the ambiguity.
**Arming is deterministic** — 15 interleaved armings span 6.8 ns of the cell, KS rejecting
uniformity at p = 1.8×10⁻⁵.

*Second version (also withdrawn):* deterministic but *unknown* — a fixed constant still folded
into the intercept.

**What the evidence actually supports.** The comb's epoch is not merely reproducible, it is
**structurally zero**: the comb grid's zero *is* the PHC second.

- A 50% square carries only odd harmonics, so the coherent line sum has half-wave symmetry and
  |fringe| peaks at **both** edges — which is why the ambiguity is half the period, not the
  period.
- `phcout` starts the output on a whole PHC second, and `1e9 mod per_ns = 0` (here `= 0` for the
  50 kHz comb's 20000 ns period) reproduces that alignment every second thereafter.

So what remains in the intercept is **injector path + receiver delay** — physical, shared with
the pulse, and exactly the quantity wanted.

**Measured, 2026-09-14.** Comb fringe minus pulse edge, in the same capture, over two
independent 10-minute blocks: **−1.86 ± 4.73 ns** (n=150) and **−1.19 ± 3.90 ns** (n=151).
Nothing constrains that difference to zero — it is a difference of two independently located
features, and an arbitrary comb phase would make it uniform over the ambiguity. It is not.

**And this doc's own numbers corroborate it.** Comb intercept −35.4 ns against a pulse intercept
of +19 ± 20 ns through the WBX: **54 ns apart.** If the comb epoch were an unknown constant
anywhere in the 10 µs ambiguity, landing that close is a **1.08%** coincidence. *The original
text reported the agreement and then explained it away* — which is the tell worth keeping, since
an explanation that makes its own corroborating evidence a coincidence is usually the wrong
explanation.

### The division of labour, corrected

- **The comb** gives a precise delay — ±1.0 ns here — and **its intercept is a real path delay**,
  ambiguous only modulo the cell.
- **The pulse** supplies **which cell**, not the absolute reference.

*The original text promoted the pulse from cell-picker to sole source of absolute time, which
also contradicted [the comb explainer](../reference/frequency-comb-to-time-comb.md), whose
ladder lists the pulse's job as "which comb cell".* **"Neither is sufficient alone" survives** —
but because the comb is ambiguous modulo the cell, not because its epoch is unknown.

### What this does NOT do

**It does not close the absolute-delay gap and does not reduce the need for the TICC.** There is
still no external standard here: the comb and the pulse traverse the **same injector**, so their
agreement is a consistency check between two of our own observables, not truth. What changed is
narrower — the two-rate intercept goes from *uninterpretable* to *a path delay we can quote and
cross-check against the pulse*, a cross-check the original text forbade.

*Argument and measurement: Caleb, 2026-09-14.*

## Why BasicRX is the better instrument for this

Removing the tuner improves the fringe markedly. Against the RTL-SDR's top/second-peak ratio
of about 2.1, BasicRX gives **7.4 at 6.25 MS/s and 11.8 at 12.5 MS/s** — the wider aperture
yields more comb lines (60 and 124 against 22) and therefore a sharper fringe. Coherence is
0.996–0.999 throughout.

One caveat worth carrying: BasicRX is passive with only 0–6 dB of gain, and peak |x| sits at
about 0.0025 of full scale. There is roughly 50 dB of unused ADC headroom, so these numbers
are not limited by the converter and could improve with more drive.
