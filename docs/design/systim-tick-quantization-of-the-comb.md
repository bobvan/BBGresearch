# The comb's edges are quantized to the SYSTIM tick, and it shows

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**2026-09-18.** Caleb measured the injected comb to be **phase-modulated at ~4394 Hz with depth
τ ≈ 2.45 ns**, found on the X310's LO-free BasicRX by folding modulo the comb spacing over 100
comb periods. Every comb line carries sidebands at ±4394, ±8788, ±13181 Hz, and the
sideband/carrier ratio rises with RF as `β = 2πfτ`, which makes it phase modulation rather than
amplitude.

**A single mechanism predicts both numbers, with no free parameters.**

## The mechanism

SYSTIM increments in **8 ns** steps (125 MHz). The comb period is 31250 ns = **3906.25 ticks** —
*not an integer*. So the ideal edge walks against the tick grid and the placement error is a
**sawtooth**:

```
f_m   = f_comb × frac( per_ns / (8 × (1 + adj)) )
depth = one tick peak-to-peak  →  rms = 8/√12 = 2.31 ns
```

| | predicted | measured | agreement |
|---|---|---|---|
| depth | **2.31 ns** rms | 2.45 ns | 6% |
| f_m | 4394 Hz needs **adj = 28.85 ppm** | `ts2phc` correction **~29.17 ppm** | 1.1% |

At zero correction the nominal fraction is 0.25 and `f_m` would be exactly 8000 Hz; the servo's
29 ppm pulls it to 4394. **The only input is a frequency correction measured independently by a
different instrument.** Frequency alone would be weak; frequency *and* depth from one mechanism
is not easy to get by accident.

## The prediction that tests it

| f_comb | per_ns | ticks/period | f_m at 0 ppm | f_m at 29.17 ppm |
|---|---|---|---|---|
| **32 000** | 31250 | **3906.2500** | 8000 | **4354** |
| **50 000** | 20000 | **2500.0000** | **0** | **3646** |
| 64 000 | 15625 | 1953.1250 | 8000 | 4354 |
| 100 000 | 10000 | 1250.0000 | 0 | 3646 |
| 200 000 | 5000 | 625.0000 | 0 | 3646 |

At 50 kHz `f_m` should **drop to ~3646 Hz** — not merely move. And because `per_ns/8 = 2500`
exactly, the nominal fraction is **zero**, so `f_m` is set by the servo correction alone and
should **drift as `ts2phc` steers**. Logging `f_m` against the correction for a few minutes is a
stronger result than either number alone.

## The counterintuitive consequence for comb frequency

**A comb frequency whose `per_ns` is a multiple of 8 is WORSE**, because `f_m → 0` as the
discipline improves. A perfectly disciplined clock at 50 kHz gets a **static ~4 ns offset**
instead of a fast dither that averages away. *Better discipline, worse artefact.*

32 kHz and 64 kHz have nominal fractions of 0.25 and 0.125, and cancelling those needs **64 ppm**
of correction. **CORRECTED 2026-09-19: `max_adj` is 62,500 ppm, not 62.5 — a 1000× unit error,
measured by applying 1,000,000 ppb and observing exactly the 1e-3 rate change it implies.** So
the null IS reachable and is not structurally excluded; what keeps us out of it is that the
applied correction equals the crystal error (~28 ppm measured), not the steering limit. `f_m`
reaches zero only if a crystal sits near 64 ppm
within the steering range and the dither stays fast enough to average.

> **That margin is 2.4% and should be stated in the spec rather than relied on.** A part with a
> wider `max_adj`, or a deliberate crystal offset ([steering the PHY spurs](steering-the-phy-spurs.md))
> eating into the same range, could reach the null. The two levers share a budget.

**This agrees with the raster-collision answer rather than fighting it**: 64 kHz is preferred on
both criteria, and 50/100/200 kHz all carry the static-offset hazard.

## What this does NOT explain

**It is not the 2.8 ns TDEV floor**, despite matching its magnitude. Both are one SYSTIM tick's
worth of quantization, so both land near `8/√12` — the agreement is *expected* and is not
evidence of identity. And the timescales argue against it: a 4394 Hz dither averages down by
`√1920 = 44×` inside a 0.437 s capture, to about **53 ps**, so it should be invisible at the τ
where the floor lives.

## CONFIRMED 2026-09-18, and the sideband family is sinc

Caleb read the servo correction directly (−28.79 to −28.84 ppm) and logged it against `f_m` 14
times over 282 s:

| | |
|---|---|
| predicted from the servo alone | 4396.78 Hz |
| **measured** | **4396.72 Hz** — 14 ppm of `f_m` |
| correlation with the servo | **+0.918** |
| slope | +151.7 ± 18.9 Hz/ppm vs **125 predicted** (1.4σ) |

**`f_m` tracks the servo in real time.** And the slope has a prettier form than either of us first
wrote: `d(f_m)/d(adj) = f_comb × per_ns/8`, and `per_ns = 10⁹/f_comb`, so **`f_comb` cancels** —
it is `10⁹/8 = 125 Hz/ppm` **for any comb frequency**. The nominal fraction sets the *offset*;
nothing sets the *slope*. (My earlier claim that 32 kHz "hides" the servo dependence was wrong:
it displaces it, and the servo test needed no comb change at all.)

### The sidebands follow sinc, not Bessel

The modulation is a **sawtooth**, so Bessel functions do not apply. For a phase ramp of
peak-to-peak excursion `Δ = 2πf·8 ns`, the line amplitudes are **`sinc(f/125 MHz − k)`**. Two
predictions fall out, and the first lands on a decimal place Caleb had already measured:

- **carrier and first sideband are EQUAL at exactly 62.5 MHz** (= 125 MHz ÷ 2) — measured as
  "above ~62 MHz the first sideband is stronger than the carrier";
- **the carrier NULLS at `f = n × 125 MHz`**, where the sawtooth spans exactly 2π and the
  modulation degenerates into a pure frequency shift.

| f_RF | f/125 MHz | carrier | k=1 | dominant k | apparent offset |
|---|---|---|---|---|---|
| 30 MHz | 0.240 | −0.8 dB | −10.9 | 0 | 0 |
| **62.5 MHz** | 0.500 | −3.9 dB | −3.9 | 0 | **crossover** |
| 125 MHz | 1.000 | **null** | 0.0 | 1 | 4.40 kHz |
| 521 MHz | 4.168 | −28.3 dB | −25.9 | **4** | **17.59 kHz** |
| 545 MHz | 4.360 | −23.6 dB | −21.3 | **4** | **17.59 kHz** |

### The artefact looks exactly like a receiver clock error

The dominant line is `k = round(f/125 MHz)`, so the apparent frequency error is **`k·f_m`** — not
a flat 4394 Hz. And since `k ≈ f/125 MHz`,

```
k·f_m / f  ≈  f_m / 125 MHz  =  35.2 ppm,  constant in fractional terms
```

**A constant fractional frequency error is indistinguishable from a receiver clock error**, which
raises a question worth settling before any of it is published: is the RTL-SDR's "−14.8 kHz LO
offset that its driver misreports" this artefact rather than a receiver quirk? The model gives
17.59 kHz at 500 MHz and 13.19 kHz at ~420 MHz, and −14.8 kHz sits between them.

> **The test needs no new work.** The artefact is a property of the **comb**, not of any
> receiver, so at the same RF it must appear **identically on the X310, the RSPduo and the
> RTL-SDR**. Receiver-specific → a real quirk. Common to all three → ours. A simultaneous
> multi-SDR capture settles it.

### A consistency check nobody chose

Every absolute comb-referenced result this project trusts sits **below 62.5 MHz**, where `k = 0`
and the artefact vanishes — WWV at 10 MHz to +0.12 ppb, the AM carriers near 1 MHz, the LF work.
Every suspect one is above. **The model predicts exactly where our record is clean**, and that
split was not chosen by anyone.

## Consequences already banked

- **Absolute comb-referenced frequencies above ~62 MHz are suspect.** Above that the first
  sideband exceeds the carrier and a two-parameter fit locks onto it, reading an intercept of
  ~+4394 Hz instead of ~0. Differential results survive — both arms share the comb and the
  fitter, so a common sideband lock cancels.
- **Worth checking:** at 545 MHz, `β = 2πfτ = 8.4 rad`, deep into the region where `J₀(β)` has
  zeros. If the carrier nulls entirely at some frequency a fitter locks somewhere arbitrary
  rather than one sideband over, and the error is not a clean offset. Testable from data already
  held: sideband/carrier versus RF should follow Bessel functions, not rise monotonically.
