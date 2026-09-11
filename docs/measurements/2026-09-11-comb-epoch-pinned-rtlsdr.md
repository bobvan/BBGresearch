# Pinning the comb's epoch on a receiver that has no clock of its own

**2026-09-11, RTL-SDR "BBG2" in direct sampling at 10 MHz.** The same experiment as on the
BasicRX, but on the receiver the architecture actually targets — one with no hardware
timestamps, no GPS discipline, and a sample clock several ppm off.

## Why no timestamps are needed

On the X310 both signals were referred to the GPS second. Here there is no such reference,
and none is required: both are measured relative to the **same capture start**, and it is
their *difference* that matters. Because the comb and the pulse traverse the same receive
chain, that difference **cancels the DDC group delay exactly**, leaving the offset between
the comb's phase and the pulse's edge at the injector — a property of the two signals, not
of the receiver.

Which supplies the test: it must come out the same at two sample rates. Nothing is referred
to an external clock, so a rate-independent answer cannot be an artefact of one.

## Result

Four-second contiguous captures over the direct `librtlsdr` path, all loss checks passing;
comb notched out before forming the envelope; comb fringe taken from an un-notched sub-block.

| rate | n | comb − PPS | stacked edge | fringe coherence | recovered rate |
|---|---|---|---|---|---|
| 2.4 MS/s | 5 | **+248.0 ± 609.1 ns** | 35–155 σ | 0.9973 | −3.25 … −3.80 ppm |
| 1.2 MS/s | 5 | **+387.5 ± 299.8 ns** | 31–101 σ | 0.9994 | −3.30 … −3.90 ppm |

> **Difference between rates: +139.5 ± 303 ns — consistent with zero, inside a 10 µs
> ambiguity.** Chance agreement at that level is about 6 %.

A free cross-check falls out: the sample rate recovered from the pulse's own repetition
period is **−3.25 to −3.90 ppm**, against the **−3.48 ± 0.37 ppm** measured independently
from comb line spacing. The pulse and the comb agree about the dongle's clock without either
being told the answer.

**The architecture works on the target hardware.** It is about 13× coarser than the X310,
where the same test agreed to 23.2 ns — but that comparison is the point: the expensive
receiver is the reference, and the cheap one now produces the same kind of answer.

## Two method failures worth recording, because both looked reasonable

**Locating each pulse edge separately does not work.** The natural approach — find each edge,
fit `position = p₀ + k·P`, average the estimates — gave a fit residual of **2.4 to 4.0 µs**
and a useless result. The reason is visible in the numbers: the fold reaches 40–60 σ only by
averaging eight edges, so *individually* each is weak and `argmax` finds noise. Averaging
estimates throws away exactly the gain that made the detection possible. Stacking the
**waveforms** instead, resampled by the fractional part of each predicted centre to avoid
sub-sample smear, recovers it — the stacked edge reaches 30–155 σ.

**Sample offsets must be converted to time with the receiver's true rate, not its nominal
one.** The comb sub-block sits 0.1 s into the capture and the pulse up to 0.5 s in. At this
dongle's −3.5 ppm those become **380 ns and 1.75 µs** of error — which is precisely the
scatter seen while the nominal rate was in use (±700–840 ns). The fold's own period already
measures the true rate, since it *is* the half-second in samples. Using it cut the scatter to
±300–600 ns.

This is a general hazard for timestamp-less receivers: every sample-count-to-time conversion
carries the clock error, and the further into the capture the feature sits, the worse it is.

## What now limits it

Not the comb (coherence 0.997–0.999) and not the pulse (30–155 σ), but **the sample-rate
estimate**. The recovered rate varies by about 0.65 ppm between captures, and over the ~0.5 s
lever arm to the pulse that is ±325 ns — matching the observed scatter almost exactly.

The obvious improvement is to estimate the rate from the comb across the **whole** four-second
capture rather than from the fold period, which should be far more precise than either. That
would attack the dominant term directly and is cheap to try.

## Status of the architecture

| claim | X310 + BasicRX | RTL-SDR, no timestamps |
|---|---|---|
| comb fringe clean | 0.996–0.999 | **0.997–0.999** |
| pulse detectable with comb running | 1067 σ | **30–155 σ** |
| epoch pin rate-independent | **23.2 ns** | **139.5 ± 303 ns** |

Both halves, on both receivers, used together. The remaining gap is no longer a question of
whether it works but of how well — and the limiting term is now identified and addressable.
