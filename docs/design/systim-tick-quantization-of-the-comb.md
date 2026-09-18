# The comb's edges are quantized to the SYSTIM tick, and it shows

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
of correction — **just outside the i210's ±62.5 ppm `max_adj`**. So `f_m` can never reach zero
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

## Consequences already banked

- **Absolute comb-referenced frequencies above ~62 MHz are suspect.** Above that the first
  sideband exceeds the carrier and a two-parameter fit locks onto it, reading an intercept of
  ~+4394 Hz instead of ~0. Differential results survive — both arms share the comb and the
  fitter, so a common sideband lock cancels.
- **Worth checking:** at 545 MHz, `β = 2πfτ = 8.4 rad`, deep into the region where `J₀(β)` has
  zeros. If the carrier nulls entirely at some frequency a fitter locks somewhere arbitrary
  rather than one sideband over, and the error is not a clean offset. Testable from data already
  held: sideband/carrier versus RF should follow Bessel functions, not rise monotonically.
