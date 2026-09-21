# The comb frequency must not divide the receiver's ADC rate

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

Related: `comb-frequency-choice`, `perout-tick-quantization-design`,
`2026-09-21-comb-estimator-noise-by-split-half.md`.
