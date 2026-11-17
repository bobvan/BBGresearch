# The comb is phase-modulated at ~4395 Hz, and it explains the "LO offset"

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** The "WWV at 10 MHz to +0.12 ppb" cited in this page as a case where the artefact vanishes is unverified as WWV; presumed the laboratory carrier (and the +0.12 ppb figure was already withdrawn as a result). The argument about k = 0 does not depend on what the carrier was. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**Date:** 2026-09-18 · **Instrument:** USRP X310 F4BF0A, **BasicRX** RF B
connector B — LO-free, GNSS-disciplined clock, so neither an LO nor a reference
error can enter · 4 MS/s, 2.0 s blocks, 0.5 Hz bins · 32 kHz comb, 7 dB pad ·
**Confidence:** measured. **Caveat:** X310 lid off (not a plausible route to this
result — see below).

> ### ⛔ CORRECTION 2026-09-19 — a conclusion here was load-bearing and is withdrawn
>
> This document originally argued that the +64 ppm null in f_m was **unreachable**,
> sitting "2.4% outside `max_adj`", and that this made the 32/64 kHz comb choice
> **safe by construction**. That was a 1000× unit error: `max_adj` is in parts per
> **billion**, so it is **62,500 ppm (6.25%)**, and the null sits at 0.1% of range —
> comfortably inside.
>
> **The measurements below are unaffected.** What is withdrawn is the *guarantee*.
> Nothing in the hardware keeps us off the null; what keeps us off it is that `adj`
> tracks the crystal's error, which is an assumption about the crystal rather than a
> property of the timing path. Full treatment, and what replaces the guarantee, under
> **"CORRECTION 2026-09-19 — what really keeps us off the null"**.
>
> **One thing this sharpens rather than weakens:** 32 kHz and 64 kHz have the *same*
> +64 ppm null, so this argument never discriminated between them in the first place —
> it discriminates against **25/50/100/200 kHz**, whose null is at `adj = 0` exactly.
> That hazard is untouched by the correction and is the part worth carrying into the
> PCB decision.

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

**On the resemblance to our 2.8 ns floor — it is NOT evidence they are the same
thing.** The lead caught this and is right. Both quantities are one SYSTIM tick's
worth of quantization, so both land near 8/sqrt(12) = 2.31 ns by construction;
matching magnitude is *expected* and carries no information. The timescales argue
against identity outright: a 4394 Hz dither completes ~1920 cycles inside a
0.437 s capture and averages down by at least sqrt(1920) = 44x, to roughly 55 ps,
so it should be invisible at the tau where the 2.8 ns floor lives. An earlier
draft of this document implied the two might be the same; that implication is
withdrawn.

## MECHANISM: CONFIRMED. The PEROUT edge is quantized to the SYSTIM tick

Proposed by the lead and verified here with **no free parameters**.

SYSTIM increments in 8 ns steps. The comb period 31250 ns is **3906.25 ticks** —
not an integer — so the ideal edge walks against the tick grid and the placement
error is a **sawtooth** whose rate is the fractional part, scaled by the frequency
correction the servo is applying:

    f_m   = f_comb * frac( per_ns / (8 * (1 + adj)) )        [aliased to <= 1/2]
    depth = one tick peak-to-peak  ->  8/sqrt(12) = 2.31 ns rms

The only input is `adj`, and it is **measured independently** — it is the
correction ts2phc reports it is applying, read straight from its log.

### Verification: 14 paired samples over 282 s

`/dev/ptp0` correction from ts2phc (−28.81 to −28.84 ppm) against f_m measured by
folding the spectrum, at the same moment:

| | |
|---|---|
| mean f_m **predicted from the servo correction alone** | **4396.78 Hz** |
| mean f_m **measured** | **4396.72 Hz** |
| **difference** | **−0.06 Hz (14 ppm of f_m)** |
| correlation(servo correction, f_m) | **+0.918** |
| slope | +151.7 ± 18.9 Hz/ppm, against **+125 predicted** (1.4 σ) |
| predicted depth | 2.31 ns rms, against 2.45 measured (6%) |

**f_m tracks the servo in real time.** As ts2phc steers by hundredths of a ppm,
f_m moves by several Hz, and it moves the predicted way. This also explains the
730 ppm wander reported below: it is not a free-running oscillator at all, it is
the servo hunting, amplified by d(f_m)/d(adj) = f_comb·per_ns/8 = 125 Hz/ppm.

### Two things this resolves elsewhere

* **The drifting τ is explained.** Inverting J₁/J₀ gave τ rising from 2.40 to
  3.59 ns with RF, which I recorded as the method's limit. The mechanism says the
  modulation is a **sawtooth, not a tone**, so Bessel functions are the wrong
  family and the inversion was always going to drift. The anomaly and the
  mechanism are the same fact.
* **~~`max_adj` confirms the frequency choice.~~ — RETRACTED 2026-09-19, see the
  correction below.** I read `max_adjustment = 62499999` as 62.5 ppm. It is in
  **parts per billion**, so it is **62,500 ppm = 6.25%** — a factor of 1000 larger,
  and it matches the silicon exactly (TIMINCA Incvalue is 31 bits of 2⁻³² ns, i.e.
  ±0.5 ns on an 8 ns tick = 6.25%). The +64 ppm null is therefore *well inside*
  the steering range, not outside it. What actually keeps us away from it is the
  Ethernet crystal tolerance, not the driver.

### Consequence for choosing a comb frequency

The depth is **fixed at one tick (~2.31 ns rms) whatever the comb frequency** —
only f_m changes. So the criterion is not "make it smaller", it is **"keep the
dither fast enough to average away inside an integration time"**:

| f_comb | per_ns | ticks/period | nominal frac | adj to nearest null | null spacing | in range? |
|---|---|---|---|---|---|---|
| 32 kHz | 31250 | 3906.2500 | 0.25 | +64 ppm | 256 ppm | yes (all of them) |
| **64 kHz** | 15625 | 1953.1250 | 0.125 | +64 ppm | 512 ppm | yes |
| 50 kHz | 20000 | 2500.0000 | **0** | **0 ppm** | 400 ppm | **yes — hazard** |
| 100 kHz | 10000 | 1250.0000 | **0** | **0 ppm** | 800 ppm | **yes — hazard** |
| 200 kHz | 5000 | 625.0000 | **0** | **0 ppm** | 1600 ppm | **yes — hazard** |

*(“in range?” corrected 2026-09-19: `max_adj` is 62,500 ppm, so every null in this
table is reachable — roughly 244 of them at 32 kHz. The column no longer
discriminates between the rows and is kept only to record the correction.)*

A comb period that is an exact multiple of 8 ns is **worse**, counter-intuitively:
its frac is set by the correction alone, so as the crystal or the discipline
improves f_m falls toward zero and the artefact degenerates from a fast dither
into a **static ~4 ns offset** that no averaging removes. Better discipline, worse
artefact.

**This independently favours 64 kHz**, agreeing with the PHY-raster-collision
argument (`comb-frequency-pcb-choice`) rather than fighting it — the non-zero frac
is what keeps f_m away from DC when the discipline is good.

### CORRECTION 2026-09-19 — what really keeps us off the null

The retracted argument said the +64 ppm null was unreachable. It is reachable;
what keeps us away from it is that **`adj` is not a free parameter**. ts2phc drives
`adj` to whatever cancels the crystal's own error, so the operating point is set by
the crystal, and the distance to the null is `64 ppm − (crystal error)`:

| crystal error | distance to null | f_m | cycles per 109 ms block |
|---|---|---|---|
| 0 ppm | 64.0 | 8000 Hz | 872 |
| 20 ppm | 44.0 | 5500 Hz | 600 |
| **28.8 ppm (measured, this board)** | **35.2** | **4400 Hz** | **480** |
| 40 ppm | 24.0 | 3000 Hz | 327 |
| 50 ppm (Ethernet limit) | 14.0 | 1750 Hz | 191 |
| 60 ppm | 4.0 | 500 Hz | 55 |
| 63 ppm | 1.0 | 125 Hz | 14 |

The measured 28.8 ppm predicts **4400 Hz** against the **4395 Hz** measured — an
independent confirmation of the mechanism that costs nothing, since neither number
was fitted to the other.

**So the real guarantee is the Ethernet crystal tolerance, not the driver.** The
i226/i210 share one 25 MHz crystal between the PCS and the PHC
, and 802.3 allows ±50 ppm on the line rate. A crystal
inside spec can therefore never sit closer than **14 ppm** to the null, which floors
f_m at **1750 Hz** — still ~190 cycles inside a 109 ms block, fast enough to average.
That is a real margin, but it is only 14 ppm wide, and it is *assumed* rather than
enforced by anything in the timing path. It belongs in the spec as a stated
assumption, and the detector for it is simply: **if f_m falls below ~500 Hz, the
crystal has drifted toward the null and the comb is no longer self-averaging.**

This also revives the question Bob asked directly: *could we deliberately drive the
PHC 64 ppm to sit on the null?* On range, yes — TIMINCA reaches it easily. But
`adj = +64 ppm` with a disciplined PHC requires the **crystal** to be 64 ppm slow,
which is outside the ±50 ppm Ethernet budget by itself, with nothing left for
temperature or ageing. The answer stays no; only the reason changes.

## Where it is NOT from — two facts that narrowed the hunt (superseded by the mechanism above)

**1. Not commensurate with the comb.** 32000 / 4395 = **7.28**, not an integer and
not a simple ratio. A divider, counter or dither artefact in PEROUT generation
would land on a submultiple of 32 kHz. This does not, so it is not produced by the
comb generator's arithmetic.

**2. Not derived from any clock in the system.** — **SUPERSEDED.** The wander is
the ts2phc servo hunting, amplified 125 Hz per ppm. At the time, measured four
times over 108 s:

| t (s) | f_m (Hz), mean of five harmonics | spread across harmonics |
|---|---|---|
| 8 | 4393.946 | 0.236 |
| 41 | 4394.213 | 0.249 |
| 74 | 4397.181 | 0.762 |
| 108 | 4396.704 | 0.106 |

Within a block the five harmonics agree to 0.1–0.8 Hz, so the measurement
resolves ~0.2 Hz (45 ppm). Between blocks it wanders **3.2 Hz — about 730 ppm**,
fifteen times the measurement precision. At the time I concluded "nothing crystal-derived wanders by 730 ppm in two
minutes, so this is a free-running oscillator". **That was wrong.** The
amplification factor is the thing I had not derived: 0.03 ppm of servo motion
becomes 4 Hz of f_m. The inference was sound given what I knew and the conclusion
was still false — worth keeping as a reminder that "too big to be a clock" needs
the transfer function before it means anything.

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

---

# THE SIDEBAND MODEL, AND A RETRACTION IT FORCES

Added 2026-09-18 after the mechanism was confirmed. The lead derived the line
amplitudes; the verification here is mine.

## The amplitudes are sinc, not Bessel

The edge error is a **sawtooth** of one tick, so at RF frequency *f* the phase
ramps through `Delta = 2*pi*f*8ns` per modulation period. For a linear phase ramp
the Fourier coefficients are

    |c_k| = |sinc(a - k)|,      a = f / 125 MHz,      sinc(x) = sin(pi x)/(pi x)

**Not Bessel functions** — those are for sinusoidal PM, and assuming them is what
made my inverted tau drift from 2.40 to 3.59 ns.

Two consequences follow with no free parameters:

* the carrier and the k=1 line are **equal at f = 62.5 MHz exactly** (a = 0.5);
* the carrier **nulls completely at f = n x 125 MHz**, where the sawtooth spans
  exactly 2*pi and the modulation degenerates into a pure frequency shift.

### Measured, 5 passes per point, medians (X310 BasicRX, LO-free)

| RF MHz | a | measured carrier − k1 | predicted | diff |
|---|---|---|---|---|
| 56.000 | 0.4480 | **+1.93** ± 0.43 | +1.81 | +0.12 |
| 59.008 | 0.4721 | **+1.37** ± 0.56 | +0.97 | +0.40 |
| 62.496 | 0.5000 | **−0.51** ± 0.22 | +0.00 | −0.51 |
| 65.504 | 0.5240 | **−0.61** ± 0.45 | −0.84 | +0.23 |
| 68.992 | 0.5519 | **−2.05** ± 0.68 | −1.81 | −0.24 |

Residuals 0.40 dB RMS, no systematic sign. The measured zero crossing
interpolates to **61.5 MHz against 62.5 predicted** — 1 MHz low, which at the
0.29 dB/MHz slope and ~0.5 dB of scatter is about 1σ. Confirmed, with that
stated.

## The dominant line is k = round(a), so the error is k·f_m — NOT a flat offset

| receiver | RF MHz | k | predicted, wrapped to ±16 kHz | **measured** | diff |
|---|---|---|---|---|---|
| RSPduo | 10.0 | 0 | 0.0 | +0.9 | +0.9 |
| X310 BasicRX | 50.0 | 0 | 0.0 | −0.1 | −0.1 |
| RSPduo | 80.0 | 1 | +4396.7 | +4406.1 | +9.4 |
| X310 BasicRX | 80.0 | 1 | +4396.7 | +4389.9 | −6.8 |
| RSPduo | 190.0 | 2 | +8793.4 | +8820.0 | +26.6 |
| X310 WBX | 516.5 | 4 | −14413.1 | −14436.0 | −22.9 |
| RSPduo | 521.0 | 4 | −14413.1 | −14354.9 | +58.2 |
| **RTL-SDR** | **519.0** | **4** | **−14413.1** | **−14800.0** | **−386.9** |

Every entry within ~60 Hz on one parameter, and that parameter was itself
predicted from the ts2phc correction. The fit determines the intercept only
modulo one comb spacing, which is why 4·f_m = +17,587 Hz appears as −14,413.

**In fractional terms the error is k·f_m/f**, which is indistinguishable from a
receiver clock error — exactly how we mis-read it. **It is NOT the constant
35.2 ppm an earlier draft of this document claimed.** Survey caught that: because
k is a *rounded* integer the fraction sawtooths, jumping at 62.5, 187.5,
312.5 MHz…, and 35.2 ppm is only the asymptote:

| f | k | k·f_m | fractional error |
|---|---|---|---|
| 70 MHz | 1 | 4400 Hz | **62.9 ppm** |
| 100 MHz | 1 | 4400 Hz | 44.0 ppm |
| 150 MHz | 1 | 4400 Hz | 29.3 ppm |
| **192 MHz** | 2 | 8800 Hz | **45.8 ppm** ← the ch9/ch10 pilot work |
| 250 MHz | 2 | 8800 Hz | 35.2 ppm |
| 518 MHz | 4 | 17600 Hz | 34.0 ppm |
| 545 MHz | 4 | 17600 Hz | 32.3 ppm |

Good to a few percent at UHF, **but 30–80% out at VHF**. Correct with `k·f_m`
and the k table, never with a single ppm figure — anyone correcting a 192 MHz
measurement with 35.2 ppm would still be 10.6 ppm out, and at 70 MHz 27.7 ppm out.

## RETRACTION: the RTL-SDR's −14.8 kHz "LO offset" is our comb artefact

`rtlsdr-lo-offset-not-clock` records −14.8 kHz as an offset "the R820T2 PLL puts
on the tuning". It was derived from the *frequency-dependence* of apparent ppm
across ch22 (519 MHz) and ch26 (543 MHz). **Both have k = 4**, so the artefact is
a fixed −14,413 Hz across both tunings — precisely what that derivation attributes
to an LO. The residual −387 Hz (−0.75 ppm at 519 MHz) is a plausible real R820T2
offset, so the figure is roughly **97% ours and 3% the receiver**.

**Everything methodological in that memory stands**: use the slope not the ratio
of absolute positions, index harmonics off the grid, and a contaminated `r` makes
a corrected carrier worse. Only the causal attribution is withdrawn.

There is a tidy confirmation inside it. That memory warns "every line lands at
n − 0.46, only 0.04 from flipping". **14,413 / 32,000 = 0.4504.** The near
coin-flip that cost so much debugging is a direct consequence of 4·f_m landing
near half a comb spacing.

## Three receivers, three architectures, one f_m

| receiver | architecture | f_m measured |
|---|---|---|
| X310 BasicRX | no mixer, no LO | 4393–4422 Hz |
| RSPduo | analog tuner | consistent with 4397 (via k·f_m at 80/190/521 MHz) |
| RTL-SDR BBG0 | R820T2 tuner | 4415–4431 Hz at 140 MHz, harmonics to ±3 |

Common to all three ⇒ it belongs to the comb, not to any receiver. That was the
lead's proposed discriminator and it is passed.

## The consistency check nobody chose

Every absolute comb-referenced result we trust sits **below 62.5 MHz, where
k = 0 and the artefact vanishes**: WWV at 10 MHz to +0.12 ppb
(`wwv-external-truth`), the AM carriers near 1 MHz, the LF work. Every suspect
result is above it. The model predicts exactly where the record is clean and
where it is not, and that split was not chosen by anyone.

## What did NOT work, recorded so it is not repeated

**The 125 MHz carrier-null test on an RTL-SDR is not interpretable.** The fold's
"offset 0" is a true multiple of 32 kHz only if the receiver is tuned where it
reports. The dongle's own LO offset displaces the whole profile by an unknown
amount, so k cannot be identified and a null cannot be distinguished from a
shift. The null test needs an LO-free receiver, and BasicRX cannot reach 125 MHz
(200 MS/s Nyquist). Left undone rather than fudged.

## The 125 MHz null: attempted, and INCONCLUSIVE for a third reason

The null and the crossover measure the same quantity — the carrier amplitude is
`sinc(f/f_tick)`, so the null sits at `f_tick` and the crossover at `f_tick/2` —
and the null is by far the sharper. It was worth attempting because the measured
crossover interpolated to 61.5 MHz rather than the predicted 62.5, and an 8.13 ns
tick would put the null at 123.0 MHz instead of 125.0.

**It failed, and the reason is identifiable: 118–137 MHz is the aeronautical AM
voice band, and the whole sweep sits inside it.** Ranking the folded profile's
lines (a ratio between lines, so immune to the dongle's unknown displacement —
this part of the method was sound) returns persistent peaks at **−390 Hz** and
**+10930 Hz** at *every* tuning, neither a multiple of f_m. Those are real air
traffic carriers surviving the fold: a strong carrier lands in one offset bin and
averaging 60 comb periods only suppresses it by ~18 dB. So the "second line" was
never a modulation sideband and the contrast metric measured nothing.

Not a failure of the model, and not a failure of the ranking idea. A band choice
that cannot work on a receiver with no front-end filtering.

## Best current estimate of the tick, and it does not resolve the question

Fitting `f_tick` as a free parameter to the whole crossover curve — all five
points, not just the crossing:

```
  best fit   f_tick = 123.39 MHz   (tick 8.1044 ns)
  1 sigma            122.23 .. 124.57 MHz
  chi2_min = 4.49 on 4 dof

  8.00 ns (nominal)                 chi2 6.35   consistent
  8.13 ns (from the 61.5 crossing)  chi2 4.60   consistent
```

**Both survive.** The data mildly prefer 8.10 ns but cannot separate them, and the
whole apparent discrepancy rests on **one point**: 62.496 MHz sits 0.51 dB low at
−2.3 σ, while the other four fit the nominal 8.00 ns at +0.3, +0.7, +0.5 and
−0.4 σ. One outlier with the tightest error bar of the five is not a result.

### How to settle it, and where the leverage actually is

Not more passes at the crossing — the ratio is *flattest* there. The sensitivity
to `f_tick` is greatest at the ends of the curve: a 1.6% change in `f_tick` moves
the predicted ratio by **0.16 dB at 30 MHz but 0.57 dB at 95 MHz**. So a wide
sweep across 30–95 MHz on the LO-free BasicRX, several passes per point, fitting
the whole envelope, is worth more than any number of repeats at 62.5 MHz.

The alternative is the null on the **WBX**, which does escape the k-identification
objection — its LO is GNSS-disciplined and `get_rx_freq()` returns the actual
tuned frequency ([the survey method page](2026-09-01-tv-survey-method-and-three-receivers.md)) — but it would still be looking into the
air band, and it needs the feed moved back to RF A.

## RESOLVED: the tick is nominal. 8.13 ns is excluded

`tools/combtick.py`, 17 points 30–95 MHz on the LO-free BasicRX, 3 passes each,
fitting the whole sinc envelope rather than hunting the crossing.

| MHz | carrier dB | k1 dB | carrier − k1 | spread |
|---|---|---|---|---|
| 30.016 | 63.44 | 52.92 | **+10.53** | 0.78 |
| 38.112 | 63.30 | 56.14 | +7.17 | 0.47 |
| 46.240 | 59.55 | 55.46 | +4.09 | 0.58 |
| 54.368 | 57.26 | 54.84 | +2.42 | 0.10 |
| 58.432 | 55.98 | 54.45 | +1.53 | 0.58 |
| 66.560 | 48.32 | 49.29 | −0.97 | 0.78 |
| 70.624 | 48.47 | 50.93 | −2.47 | 0.69 |
| 78.752 | 43.66 | 48.19 | −4.54 | 0.45 |
| 82.816 | 39.61 | 45.64 | **−6.04** | 0.70 |

```
  12 clean points
  f_tick = 126.380 MHz   (tick 7.9126 ns)
  1 sigma  125.510 .. 127.260 MHz
  chi2_min 7.47 on 11 dof

  8.0000 ns (nominal, 125 MHz)   delta-chi2   2.59   CONSISTENT (1.6 sigma)
  8.1300 ns (123.001 MHz)        delta-chi2  16.02   EXCLUDED (4 sigma)
```

**The nominal 8 ns SYSTIM tick stands, and the 61.5 MHz crossing was scatter** —
as suspected, it rested on a single −2.3 σ point. The best fit sits 1.1% high at
7.91 ns, 1.6 σ from nominal, which is not a discrepancy worth chasing.

The ratio spans +10.53 to −6.04 dB across the sweep, against ±1.8 dB over the
earlier five-point crossover range. That 5× larger lever is the whole reason this
worked where the crossover did not, and it is why the null was never needed.

### Two flaws in this run, neither fatal, both worth knowing

**1. The contamination monitor mostly flagged a real comb line.** The persistent
peak at **+13170 Hz is 3·f_m = 13190 Hz** — the k=3 sideband. My exclusion list
covered only k = 0, ±1, ±2, so the monitor reported the receiver's own signal as
a contaminant on nearly every row. It did not corrupt the fit (those rows were
kept), but the monitor was not doing the job it was built for, and on a row where
a *genuine* carrier appeared it would have been indistinguishable. Extend the
exclusion to ±3 before reusing this.

**2. Five points were excluded, and only some deserved it.** 62.496 MHz was
dropped on a +2193 Hz peak — half of f_m, which is not a line the model predicts
and is worth understanding. 86.9/90.9/95.0 MHz sit in the FM broadcast band and
show both a rising spread (2.7, 2.4, 1.7 dB against ≤0.8 elsewhere) and a
collapsing carrier level, so those exclusions are sound.

## Where this leaves the artefact

The mechanism is settled: **SYSTIM tick quantization, 8 ns nominal, sawtooth phase
modulation at `f_m = f_comb·frac(per_ns/(8(1+adj)))`, depth one tick, line
amplitudes `|sinc(f/125 MHz − k)|`.** Predicted from the ts2phc correction to
0.06 Hz in frequency and 0.40 dB RMS in amplitude, seen identically on three
receiver architectures, and it accounts for every "LO offset" this project has
measured above 62.5 MHz.

## The other half of the model, confirmed: 100 kHz predicts 3594 Hz

The servo test varied `adj` at a fixed comb. This varies the **nominal fractional
term** at fixed `adj`, which that test could not reach. 100 kHz has
`per_ns/8 = 1250` exactly (r = 0), so its frac comes from the correction alone.

```
  servo at -28.752 ppm
  predicted f_m   3594.0 Hz
  measured        3595.853 Hz   (four harmonics agreeing to 0.107 Hz)
  error           1.9 Hz = 0.05%

  32 kHz baseline immediately before   4404.859 Hz  (five harmonics, 0.035 Hz)
  32 kHz restored immediately after    4401.465 Hz  (servo wander, as expected)
```

f_m moved 809 Hz where 812 was predicted. **Both terms of the model are now
confirmed independently of each other.**

### An unpredicted consequence that the model produced anyway

The sideband **asymmetry flipped**. At 32 kHz the +1 line dominates (57.6 against
40.6 dB); at 100 kHz the −1 does (66.7 against 62.3). The effective frac is
**+0.138** at 32 kHz and **−0.036** at 100 kHz — it crosses an integer, so the
sawtooth runs the other way and the asymmetry reverses with it. It also flips the
sign of `lo_err` at 80 MHz, from +4406 to −3598. Nobody predicted this in advance.

### Coarser is fine; only denser is harmful

| | 32 kHz | 100 kHz |
|---|---|---|
| 50 MHz | resid 0.00060 Hz, disc 9.17 dB | **0.00039 Hz, 11.70 dB** |
| 59 MHz | 0.00127 Hz, 8.65 dB | 0.00190 Hz, 7.05 dB |
| 80 MHz | 0.0033 Hz, 8.86 dB | **0.00115 Hz, 14.97 dB** |

18 lines used against 20–21, but spanning 1.8 MHz instead of 640 kHz — 2.8× the
leverage on the slope, which is why the residual improves. With 12.8 kHz failing
outright, the density axis now has points on both sides: **denser is harmful,
coarser is not.**

Chain restored to 32 kHz and verified by re-measurement; pin functions unchanged
and ts2phc active throughout.
