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

Solving the two points gives an intercept of **−35.4 ns**. A negative *path* delay is
impossible, and here it is not one: the intercept is **(comb epoch offset + path delay) modulo
10 µs**, and a negative value is perfectly ordinary. **The conclusion stands; the reason given
for it originally does not.** It said the epoch is *arbitrary* because the output takes whatever
phase it has at arming. Arming is in fact deterministic, so the comb epoch offset is a fixed
constant rather than a random one — still unknown, still folded into the intercept, but
reproducible. *(Mechanism corrected 2026-09-14: arming a frequency-mode PEROUT whose period divides one second is **deterministic**, not arbitrary — 15 interleaved armings span 6.8 ns of 15625, KS rejects uniformity at p = 1.8e-5. See [the divisor rule](../design/phc-phase-vs-syntonization.md).)*

This is a clean confirmation of the division of labour the architecture assumes, seen from
the other side:

- **The comb** gives a precise delay *difference* — ±1.0 ns here — but cannot give an
  absolute delay, because its own epoch is arbitrary.
- **The pulse**, in target-time mode, is aligned to the second, so *its* intercept is a real
  path delay. That is how the +19 ± 20 ns figure was obtained through the WBX.

Neither is sufficient alone, which is the whole argument for combining them.

## Why BasicRX is the better instrument for this

Removing the tuner improves the fringe markedly. Against the RTL-SDR's top/second-peak ratio
of about 2.1, BasicRX gives **7.4 at 6.25 MS/s and 11.8 at 12.5 MS/s** — the wider aperture
yields more comb lines (60 and 124 against 22) and therefore a sharper fringe. Coherence is
0.996–0.999 throughout.

One caveat worth carrying: BasicRX is passive with only 0–6 dB of gain, and peak |x| sits at
about 0.0025 of full scale. There is roughly 50 dB of unused ADC headroom, so these numbers
are not limited by the converter and could improve with more drive.
