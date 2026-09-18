# The "LO offset" is not an LO offset: measured on a receiver that has no LO

**Date:** 2026-09-18 · **Instrument:** USRP X310 F4BF0A, **BasicRX** on RF B,
connector B, real input, `clock_source`/`time_source` external and asserted ·
4 MS/s, 524 ms analysed · 32 kHz comb, 7 dB pad, Wilkinson divider 3 ·
**Confidence:** measured. **Caveat:** the X310 lid was OFF (see below).

## What was in doubt

The two-parameter comb fit reports an intercept we have been calling the **LO
offset** — RTL-SDR −14.8 kHz, RSPduo +0.9 Hz at 10 MHz rising to −14.4 kHz at
521 MHz, X310/WBX −14.4 kHz. On a GNSS-disciplined X310 that would be −28 ppm,
which is impossible, so either the receivers are not tuned where they report or
the quantity is not an LO offset at all.

Already eliminated: a synthesiser tuning raster (`d(lo_err)/d(request) = +0.0098`
over ±1 Hz to ±100 kHz, shuffled), and the receiver's reference (the same
GNSS-locked X310 showed +0.024 ppm/min of drift in it).

## The test: a receiver with no LO

**BasicRX has no mixer and no synthesiser** — the signal goes to the ADC and all
tuning is a digital DDC whose frequency is an exact ratio of the sample clock. An
LO-offset term therefore **cannot exist**. Whatever the fit reports there is not
an LO offset, by construction.

| tuning | lo_err, two blocks | clock ppm | fit residual | discriminant |
|---|---|---|---|---|
| 50.000 MHz | **−0.09, −0.17 Hz** | +0.0019 | **0.0006 Hz** | 9.5 dB |
| 55.000 MHz | **−0.04, −0.13 Hz** | −0.0002 | 0.0011 Hz | 9.8 dB |
| 55.500 MHz | **−0.22, −0.11 Hz** | +0.0029 | 0.0014 Hz | 10.9 dB |
| 60.000 MHz | **−0.32 Hz** | −0.0001 | 0.0020 Hz | 8.9 dB |
| 64.000 MHz | +4387.17, **+2193.49** | +0.0179 | 0.0133 Hz | 12.0 dB |
| 70.000 MHz | **+4388.02 Hz** | +0.0004 | 0.0024 Hz | 8.1 dB |
| 75.000 MHz | +4389.00, +4389.46 | +0.0043 | 0.0033 Hz | 11.6 dB |
| 80.000 MHz | +4389.89, +4390.24 | +0.0005 | 0.0039 Hz | 14.0 dB |

## Two results, and the first is the more important

**1. THE ANALYSIS IS VALIDATED.** Handed a receiver where the answer must be zero,
the fit returns **zero** — −0.09 to −0.32 Hz across four tunings, with a residual
of **0.0006 Hz**, forty times better than any other fit measured today. The clock
ratio simultaneously reads −0.0002 to +0.0029 ppm on a GNSS-locked receiver, which
is also right. This is the strongest end-to-end check the method has: it was given
a case with a known answer and produced it, on both parameters at once.

**2. THE OFFSET IS REAL AND IS NOT AN LO.** Above ~62 MHz the same LO-free
receiver reports **+4388 Hz**, repeatable to 0.09 Hz within a tuning. It is a
**step**, not a ramp: flat at ~0 through 60 MHz, flat at ~+4388 from 70 to
80 MHz, drifting only +0.9 Hz per 5 MHz within the upper plateau.

**It is not this X310's leakage.** The RSPduo measured **+4406 Hz at 80 MHz**
hours earlier, with the X310 not yet installed and its lid irrelevant. Two
architectures — one with a mixer, one without — agree to 21 Hz on a 4.4 kHz
offset. The quantity belongs to the comb or the injector path.

### The 64 MHz block is the clue

At 64.000 MHz one block read **+4387.17** and the other **+2193.49 Hz** — almost
exactly half. That is the signature of **two line families present at once**, one
at n·32000 and one displaced by ~+4388, with the fit averaging whatever mix it
finds. Below 62 MHz only the first is visible; above, only the second. The
elevated fit residual there (0.0133 Hz against 0.0006–0.0039 elsewhere) says the
same thing.

## Consequences

* **`lo_err` is mislabelled.** It is the fitted intercept, which is an LO offset
  only where the receiver has an LO *and* nothing else displaces the comb. Every
  place that figure has been quoted as an LO offset needs re-reading — including
  today's RSPduo table.
* **Differential results are unaffected**, including the pre-registered
  known-bad-reference test: both arms share the fitter and the comb.
* **Absolute comb-referenced frequencies above ~62 MHz are suspect** until the
  second family is identified.

## Next, in order

1. **Bisect the step** between 60 and 64 MHz, shuffled order, as for the band
   edge at 419.92 MHz. A sharp edge and a gradual crossover mean different things.
2. **Dump the line positions at 64 MHz** and test the two-family hypothesis
   directly rather than inferring it from a halved intercept.
3. **The lid-off leakage control** — terminate the BasicRX input and capture. The
   RSPduo agreement above makes leakage an unlikely explanation for the *effect*,
   but it is still an uncontrolled path in these particular numbers.

## Conditions

X310 F4BF0A · BasicRX RF B connector B, antenna `B`, ADC-digital gain 6.0 dB ·
`clock_source`/`time_source` external, asserted · 4.000 MS/s · 524 ms analysed ·
blocks rejected below a 6 dB discriminant (10 MHz returned −21 dB — the grid on
the midpoints — and is excluded) · 32 kHz GNSS-disciplined comb, 7 dB pad ·
**X310 lid OFF** · NewHat.
