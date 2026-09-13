# One dongle is probably enough, and the second one is not the purchase that matters

**2026-09-13.** Bob asked whether **two RTL-SDRs** could cover enough of a 6 MHz ATSC channel to
recover PN511, since one cannot hold more than ~2.4 MHz. Answered by taking two **disjoint**
2.4 MHz sub-bands from a single wideband ch22 capture — exactly the two-dongle geometry, with
the dongles' own noise figure deliberately excluded.

The answer turned out to require **retracting** the bandwidth cliff reported earlier the same
day. See [the rung measurement](2026-09-13-pn511-atsc-rung.md) for the withdrawn numbers.

## First: there is no cliff, and my earlier one was a filter artifact

The original sweep used a **brick-wall** spectral mask and reported zero detections at 3.0 MHz.
Re-measured identically but with a **Tukey taper** (0.25 MHz raised-cosine edges), on 82 field
syncs in a 2 s capture:

| window | fields > 8σ (of 82) | median σ | robust timing |
|---|---|---|---|
| 5.8 MHz | 82 | 29.2 | 18.9 ns |
| 4.8 MHz | 82 | 25.4 | 18.5 ns |
| 3.6 MHz | 82 | 19.5 | 20.3 ns |
| 2.8 MHz | 82 | 14.6 | 22.4 ns |
| **2.4 MHz** (one dongle) | **81** | **12.0** | 30.3 ns |
| 2.0 MHz | 76 | 10.9 | 32.8 ns |
| 1.6 MHz | 31 | 9.4 | 65.0 ns |
| 1.2 MHz | 31 | 9.3 | 72.4 ns |
| 0.8 / 0.6 MHz | 1 | 8.9 | — |

**Detection degrades smoothly and survives to 2.0 MHz.** The brick wall's sinc ringing was
suppressing the peak; the apparent cliff was the ringing crossing threshold, not the signal.
Wrong by a factor of two in bandwidth, and the conclusion drawn from it — that an RTL-SDR
cannot carry this rung — was wrong outright.

## The two-dongle cases

Reproduced across two independent captures (figures from the second; the first agreed to
within 0.5σ on every row).

| case | fields > 8σ | median σ | robust timing |
|---|---|---|---|
| A alone — lower 2.4 MHz, **contains the pilot** | 81 | 12.0 | 30.3 ns |
| B alone — upper 2.4 MHz | 82 | **21.1** | 18.6 ns |
| A+B **coherent** (perfect stitching) | 82 | 24.3 | 19.0 ns |
| A+B **non-coherent** (magnitudes summed) | 82 | 24.1 | 19.0 ns |
| full channel (X310) | 82 | 29.1 | 18.9 ns |

Three findings, and two of them argue *against* the second dongle.

**1. Coherent stitching buys almost nothing, so the comb is not needed for it.**
Non-coherent (24.1σ) matches coherent (24.3σ). The delay-error sweep confirms it:

| injected delay between sub-bands | 0 | 1 | 3 | 10 | 30 | 100 | 300 ns |
|---|---|---|---|---|---|---|---|
| median σ | 24.3 | 20.1 | 20.9 | 21.9 | 21.5 | 23.7 | 22.3 |

Essentially flat. At large delay you simply fall back to the stronger band alone (~21σ), so
the whole coherent gain at stake is ~1.12× — which is what theory predicts when one band is
much weaker than the other. **The elegant argument that the comb spans both sub-bands and can
stitch them is true but not load-bearing.**

**2. Bandwidth does not buy timing.** Robust timing sits at ~19 ns from 5.8 MHz down to
3.6 MHz and only degrades below that. It is the same **multipath** wall found in
[the differential](2026-09-13-pn511-two-transmitter-differential.md), here at ~19 ns ≈ 5.7 m.
Adding a receiver cannot move a limit set by the environment.

**3. Which 2.4 MHz you choose matters far more than how many you have.** The upper sub-band
beats the lower by **21.1σ against 12.0σ** — a 9σ gap between two windows of identical width on
the same signal, larger than anything a second dongle provides.

> **Caveat, and it needs one more measurement.** A is the half containing the 8-VSB **pilot**, a
> strong CW line that inflates the MAD noise estimate the σ is measured against. So part of
> that 9σ may be a normalisation artifact rather than real SNR. **Notch the pilot in A and
> re-compare before acting on it.** If it survives, tuning a dongle deliberately *off* the
> pilot is a free improvement worth more than a second receiver.

## The answer

**Two dongles are not the interesting purchase.** A second receiver buys ~1.1× in detection σ
and nothing in timing, and does not even need the comb to stitch it. One dongle at 2.4 MS/s
gets 81 of 82 fields at 12.0σ.

**What remains genuinely unknown is the R820T2's noise figure at UHF**, which this simulation
excludes by construction and which no amount of bandwidth fixes — we know the part is
NF-limited at VHF and UHF is worse. **That is the measurement that decides the cheap-node
question**, and it needs one dongle, not two: point it at ch22, apply the deficit metric, and
see how far under the noise the payload sits.

**And the directional antenna outranks both**, because timing here is multipath-limited and a
receiver cannot fix that.

## Method note

This is the second result in one day overturned by a rectangular mask — the first
[destabilised peak position](2026-09-13-pn511-two-transmitter-differential.md), this one
suppressed peak height and manufactured a cliff. **A brick-wall spectral mask should be treated
as a bug in this work, not a simplification.**
