# The comb is phase-modulated at ~4395 Hz, and it explains the "LO offset"

**Date:** 2026-09-18 · **Instrument:** USRP X310 F4BF0A, **BasicRX** RF B
connector B — LO-free, GNSS-disciplined clock, so neither an LO nor a reference
error can enter · 4 MS/s, 2.0 s blocks, 0.5 Hz bins · 32 kHz comb, 7 dB pad ·
**Confidence:** measured. **Caveat:** X310 lid off (not a plausible route to this
result — see below).

## What was found

Every comb line carries **sidebands at ±4395 Hz, ±8790, ±13185** — a decaying
harmonic series. Folding the spectrum modulo the 32 kHz comb spacing and averaging
100 comb periods (no peak detection, no grid assumed, every harmonic used at once):

```
  59.008 MHz   -8800: 36.07   -4400: 47.91    0: 52.50   +4400: 51.18   +8800: 43.31 dB
  63.008 MHz   -4400: 44.60              0: 48.94              +4400: 49.06
  65.984 MHz   -8800: 34.66   -4400: 39.16    0: 46.85   +4400: 47.60   +8800: 36.27 dB
```

## This explains the entire "LO offset" anomaly

The two-parameter fit locks onto whichever line is strongest. Below ~62 MHz that
is the carrier, so the fitted intercept reads **0**. Above ~64 MHz the first
sideband is stronger, so it reads **+4395**. Between them they are within 0.1 dB
and the fit draws one line through both, giving intermediate intercepts (176,
1014, 2019 Hz) and a residual of **470 Hz against 0.002 Hz on either plateau**.

There was never a band edge, a second comb, or a synthesiser raster. The 62–64 MHz
"step" is simply **where a sideband overtakes its carrier**.

It also retires the earlier chain of elimination in one stroke: not a raster
(`d(lo_err)/d(request) = +0.0098`), not a reference (a GNSS-locked receiver showed
+0.024 ppm/min of it), not an LO (present on a receiver with none), not the
analysis (the same code returns 0.00 Hz at 50 MHz).

## It is PHASE modulation, and the depth is ~2.45 ns

The sideband-to-carrier ratio climbs with RF. Amplitude modulation gives a *flat*
ratio; phase modulation gives β = 2πfτ, proportional to carrier frequency:

| RF (MHz) | carrier dB | sb+ dB | J₁/J₀ | β | implied τ (ns) |
|---|---|---|---|---|---|
| 30.016 | 66.13 | 55.43 | 0.232 | 0.453 | **2.401** |
| 40.000 | 66.96 | 59.24 | 0.327 | 0.622 | **2.475** |
| 49.984 | 63.51 | 58.70 | 0.425 | 0.783 | **2.494** |
| 59.008 | 58.02 | 57.20 | 0.652 | 1.097 | 2.959 |
| 65.984 | 51.92 | 52.72 | 0.851 | 1.309 | 3.156 |
| 75.008 | 48.68 | 52.12 | 1.216 | 1.580 | 3.351 |
| 89.984 | 26.78 | 35.06 | 2.790 | 2.031 | 3.593 |

**τ ≈ 2.45 ns**, from the three low-β rows where inverting J₁/J₀ is well
conditioned. The upper rows drift to 3.6 ns because β approaches J₀'s first zero
(2.405), where the inversion is violently sensitive, and because three visible
modulation harmonics mean the waveform is not sinusoidal and the single-tone
inversion is biased. Quote 2.4–2.5 ns; treat the trend as the method's limit, not
a real dependence.

**For scale: the project's corrected baseline floor is TDEV 2.8 ns flat**
(`corrected-baseline-floor`). A 2.45 ns periodic timing modulation on the comb
itself is the same size as the floor we have been quoting.

## Where it is NOT from — two facts that narrow the hunt

**1. Not commensurate with the comb.** 32000 / 4395 = **7.28**, not an integer and
not a simple ratio. A divider, counter or dither artefact in PEROUT generation
would land on a submultiple of 32 kHz. This does not, so it is not produced by the
comb generator's arithmetic.

**2. Not derived from any clock in the system.** Measured four times over 108 s:

| t (s) | f_m (Hz), mean of five harmonics | spread across harmonics |
|---|---|---|
| 8 | 4393.946 | 0.236 |
| 41 | 4394.213 | 0.249 |
| 74 | 4397.181 | 0.762 |
| 108 | 4396.704 | 0.106 |

Within a block the five harmonics agree to 0.1–0.8 Hz, so the measurement
resolves ~0.2 Hz (45 ppm). Between blocks it wanders **3.2 Hz — about 730 ppm**,
fifteen times the measurement precision. **Nothing crystal-derived wanders by
730 ppm in two minutes.** This is a free-running oscillator: a switching supply, a
fan controller, a PWM loop.

The lid being off is not a plausible route to this: the modulation is on the comb
itself, seen identically at 30–90 MHz, and the RSPduo saw the same effect hours
earlier with the X310 not yet installed.

## Consequences

* **Every `lo_err` quoted at UHF is the sideband, not an LO offset.** Today's
  RSPduo table (+4406 Hz at 80 MHz, +8820 at 190, −14355 at 521) must be re-read
  in this light — those are fits locked onto a sideband, and the underlying LO
  offsets are unknown.
* **Differential results stand**, including the pre-registered known-bad-reference
  test: both arms share the comb and the fitter.
* **Absolute comb-referenced frequencies are affected wherever a sideband wins**,
  which above ~62 MHz is most of the time.
* **This is a candidate for the timing floor itself**, and it is a systematic that
  belongs in the PTTI writeup whether or not it can be removed.

## Next

1. **Scope SDP1 directly** — look for ~2.4 ns of periodic edge movement with a
   ~227.5 µs period. A TIE or jitter-spectrum function would show the 4.4 kHz spur
   outright. **This localises it**: present at SDP1 means the whole RF chain is
   innocent and the cause is upstream; absent means it is downstream. Check SDP0
   (PPS) too — if the pulse carries it as well, the disturbance is common to the
   PHC rather than to one output.
2. **TinySA at ~59 MHz**, RBW well under 4400 Hz — independent confirmation from a
   different instrument. At 59 MHz carrier and upper sideband are within 1 dB, so
   it should be unmissable.
3. **Re-measure with the comb off** to confirm the sidebands vanish with it.

## Conditions

X310 F4BF0A · BasicRX RF B connector B, antenna `B`, ADC-digital gain 6.0 dB ·
`clock_source`/`time_source` external, asserted · 4.000 MS/s · nfft 8,000,000
(2.00 s, 0.5 Hz bins) chosen so 32 kHz is exactly 64000 bins and the fold needs no
interpolation · centre snapped to a multiple of 32 kHz so the fold aligns with the
n·32000 grid · 100 comb periods averaged · 32 kHz GNSS-disciplined comb, 7 dB pad ·
NewHat.
