# The comb frequency must not divide the receiver's ADC rate

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**Date:** 2026-09-21 · **Confidence:** derived, with one measured corroboration; the
discriminating experiment is not yet run. · Credit: Survey proposed the fold mechanism
after observing parity structure; the arithmetic and the constraint below are the
consequence.

## The trap

An RTL-SDR in direct sampling has **no anti-alias filter** and its ADC runs at
**28.8 MHz**. Content above 14.4 MHz folds down. A comb is broadband by construction, so
its harmonics above Nyquist fold too — and if the comb frequency **divides** the ADC rate,
they fold **exactly onto other comb lines**.

```
  28 800 000 / 32 000 = 900   exactly
  harmonic m  and  harmonic (900 − m)  land on the SAME baseband bin
```

At our tune, harmonic 312 (9.984 MHz) shares its bin with harmonic 588 (18.816 MHz). The
comb envelope is 1/f, so the intruder is only ~5.5 dB down — not a small perturbation.

**900 is even, so the fold preserves parity**: even harmonics pair with even, odd with odd.
That is why the contamination shows up as a *parity* effect rather than as scatter.

## What it does to the measurement

With a dongle clock error `a`, the two contributors are displaced **relative to each other**
by a constant, independent of which line you look at:

```
  separation = f_ADC · a/(1+a)     = 31.05 Hz at a = 1.078 ppm
```

**Constant in m** — this is the testable signature, and it matches the ~30 Hz parity split
measured on `combcurve.npy` (even-k residual rms 1.44 Hz against odd-k 9.09 Hz, with the
two parities reporting clocks **14 ppm apart**).

The measured peak sits at the amplitude-weighted mean of the pair. Under a 1/f envelope the
folded partner's weight is exactly

```
  w_folded = [1/(900−m)] / [1/m + 1/(900−m)] = m/900
```

and substituting gives `p_m = m·C` **exactly**: the fold cancels the clock error completely
and the estimator reads **0 ppm**. Verified numerically. So the fold does not merely add
noise — **it biases the clock estimate toward zero by an amount of order `a` itself.**

Real weights depart from 1/f (duty error, band rolloff, parity), so the cancellation is
partial and the residual bias can take either sign. **It does not explain the measured
+280 ppb, which is the wrong sign for a pure 1/f fold** — but it operates at the right
scale (~1 ppm), which is why it must be ruled in or out rather than dismissed.

## Why retuning does not fix it

**The fold happens at the ADC, before the DDC.** Retuning translates both contributors
together. The tune frequency is not a lever — only the comb frequency or the ADC rate is.

## ⛔ THE CONSTRAINT, AND IT CONFLICTS WITH NULL-SAFETY

Breaking the degeneracy needs `f_ADC / f_comb` non-integer. With
`28.8 MHz = 2^10 · 3^2 · 5^5` and a realisable comb `f = 2^c · 5^d` (c ≤ 8, so the PEROUT
half-period is an integer ns), that requires **d ≥ 6**.

But `per_ns = 1e9/f = 2^(9−c) · 5^(9−d)`, and null-safety requires `per_ns` **not** be a
multiple of 8 ns — otherwise the comb sits on a tick-quantization null whenever the
discipline is good. With d = 6 that forces **c ≥ 7**, i.e. **f ≥ 2 MHz** — a spacing wider
than the whole 2.4 MS/s capture.

| f | 28.8e6 / f | per_ns | null-safe? |
|---|---|---|---|
| 6.4 / 12.8 / 16 / 25 / 32 / 50 / 64 / 80 / 160 kHz | **integer — degenerate** | various | 32 kHz yes |
| **31.25 kHz** | 921.6 — **breaks the fold** | 32000 | **NO** — multiple of 8 ns |
| 2 MHz, 4 MHz | non-integer | 500, 250 | yes, but unusable spacing |

**So with this dongle there is no comb frequency that is realisable, null-safe, and
fold-free at once.** `tools/combnull.py` flags 31.25 kHz correctly: *"per_ns is a multiple
of 8 ns: this comb sits ON the null whenever the discipline is good. Structurally unsafe."*

**Consequences for the PCB:** the receiver's ADC rate is now a first-class input to the comb
frequency choice, alongside realisability, null-safety and PHY-raster collisions. A
direct-sampling front end wants either an anti-alias filter below `f_ADC/2` — which the
dongle lacks and our board could supply — or an ADC rate that is not an integer multiple of
the comb. **The filter is the better lever**, because it removes the folded energy instead
of relocating the collision.

## The experiment that decides it — and it is already queued

Tuning is not a lever and no safe comb frequency is, but **carrier frequency is**, because
the folded partner's weight is `m/900`:

| WWV | harmonic m | partner | w_folded |
|---|---|---|---|
| 5 MHz | 156 | 744 | **0.173** |
| 10 MHz | 312 | 588 | **0.347** |

**The fold's influence doubles from 5 to 10 MHz.** This is the same two-frequency run
already queued to discriminate the +280 ppb, so one measurement answers both — and it now
carries a quantitative prediction rather than a qualitative one.

## ✅ THE AM RUNG IS NEARLY FOLD-FREE — and that needs no front-end assumption

How badly a carrier is contaminated depends on where its partner lands. Using **only the
measured 1/f comb envelope** (`comb-envelope-one-over-f`), the folded weight is
`w = (m/p)/(1 + m/p)` with `p = 900 − m`:

| carrier | m | partner | partner freq | w |
|---|---|---|---|---|
| **AM 720 kHz** | 22 | 878 | 28.096 MHz | **0.024** |
| **AM 1 MHz** | 31 | 869 | 27.808 MHz | **0.034** |
| **AM 1.6 MHz** | 50 | 850 | 27.200 MHz | **0.056** |
| WWV 5 MHz | 156 | 744 | 23.808 MHz | 0.173 |
| WWV 10 MHz | 312 | 588 | 18.816 MHz | 0.347 |
| Nyquist | 450 | 450 | 14.400 MHz | 0.500 |

**An AM carrier's fold partner sits just below the sample rate**, where the comb envelope
has already fallen ~32 dB. So `w` is a few percent and the reading is within a few percent
of truth. **HF is where this bites; the AM rung is not materially affected** — which matters
because AM is the cold-start rung in `datacenter-timing-case`, and "every direct-sampled
result is suspect" would have been the wrong conclusion to draw from the 10 MHz work.
Credit: Survey.

## ⚠ The exclusion argument, and what it actually rests on

The fold's effect on a **slope** estimator depends on the weight's **gradient**, not its
level:

```
  reported ≈ a · (1 − 900 · dw/dm)
```

| w(m) | dw/dm | reported |
|---|---|---|
| 0 (no fold) | 0 | +0.798 = truth |
| m/900 (pure 1/f) | +1.11e−3 | 0.000 |
| **any constant, including 1.0** | **0** | **+0.798 = truth** |
| ~1/m (decreasing) | −1.14e−3 | **+1.609 — ABOVE truth** |

**A constant w reports truth whatever its level**, because a uniform displacement is an
intercept and the estimator fits a slope. This is why "the fold always reads low" is false.

Since `w = R(p·C)/[R(m·C) + R(p·C)]`, a **monotonically decreasing** response R gives
`dw/dm > 0` and therefore reported < truth. So:

> **The fold cannot explain the +280 ppb IF the front-end response is monotonic across
> 8.9–11.2 MHz and 17.6–19.9 MHz — and nobody has measured that.**

The measured +1.090 against truth +0.798 corresponds to a **mildly decreasing** w, which a
resonance in the dongle's uncharacterised direct-sampling LC network at 18–20 MHz would
produce. That is the default expectation for an uncharacterised passive network, not an
exotic one. **The fold stays on the candidate list.**

**Falsifiable prediction for the queued 5/10 MHz run:** 5 MHz's partner (23.8 MHz) is
further up the rolloff than 10 MHz's (18.8 MHz), so **5 MHz should read closer to truth**.
If 5 MHz comes back *worse*, the response is non-monotonic and the resonance is
demonstrated without sweeping anything.

## A second receiver-clock input, 2026-10-02: the OFFSET of the sampling clock, not just its RATE

The fold above is about the ADC rate's **ratio** to the comb. A separate hazard is the sampling
clock's **offset** from the node reference, through the two-clock beat (claim register row J,
measured): `f_beat = 28.8 MHz · |adj + ε_XO − ε_d|`, a sideband on every comb line that a
disciplined node parks at `28.8 MHz · ε_d` — 10–22 Hz for our sub-ppm TCXO dongles, and *through
zero* when a crystal's offset crosses it (BBG0: +0.355 ppm indoors, −0.110 outdoors). Near zero the
beat stops averaging within a capture and becomes a wandering per-line phase, up to several ns at
LF/MF. **Design rule: park the SDR clock a few ppm from the reference by construction — never on
it, never near it.** Mechanism, regimes, the heater's limited authority on a TCXO, and the ranked
levers (a deliberately offset on-board 28.8 MHz first) are in
`board-outline-and-enclosure.md`, field requirement item 3. The common-clock temptation (`Δ = 0`
exactly) is called out there as the worst choice: it makes the artefact unobservable rather than
absent.

Related: `comb-frequency-choice`, `perout-tick-quantization-design`,
`comb-envelope-one-over-f`, `2026-09-21-comb-estimator-noise-by-split-half.md`.
