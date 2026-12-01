# The comb as a ruler: frequency comb → time comb

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

*Written 2026-09-13 as a briefing for a collaborator strong on timing and mathematics but
light on radio. Rendered version:
https://claude.ai/code/artifact/6a379540-f119-4332-9786-236df0fcbc42 — **that page is a
convenience; this file is the record.** Also the right first read for any agent joining this
project.*

## The one-paragraph version

We inject a periodic signal into a receiver's antenna port. Being periodic, it appears in the
receiver's spectrum as equally spaced lines — a **frequency comb**. Each line arrives with a
phase, and those phases are not independent: a delay through the receiver imposes a common
linear ramp across them. Summing the lines back coherently reconstructs a pulse train in time
— a **time comb** — whose peak sits at the delay we want. That delay is the receiver's own
internal latency, measured *in situ*, through the same path the real signal takes.

## Why a PTP person should care

In IEEE 1588, `egressLatency` and `ingressLatency` account for the gap between the timestamp
point and the wire. They are **configured** — from a datasheet or a one-time lab calibration —
and any error in them lands directly on the offset.

This technique **measures** that same quantity for a radio receiver, on the deployed unit,
including antenna cable, filter, LNA, mixer, ADC and digital down-converter. For an SDR it
*cannot* be a configured constant (§5). That is the point.

## 1. A comb is its own Fourier transform

The Dirac comb at spacing `T`:

    Ш_T(t) = Σ_{n∈ℤ} δ(t − nT)

transforms to another Dirac comb with reciprocal spacing:

    ℱ{Ш_T}(f) = (1/T) Σ_{k∈ℤ} δ(f − k/T) = (1/T) Ш_{1/T}(f)

For `T = 1` it is an eigenfunction of ℱ — literally its own transform. This is the same
statement as Poisson summation, `Σ_n g(t − nT) = (1/T) Σ_k G(k/T) e^{i2πkt/T}`.

**That duality is the whole engineering idea:** sharp in time ⇔ sparse in frequency. We build
it in the time domain where a clock can make it exactly, and read it in the frequency domain
where an FFT pulls it out of noise far below the signal it rides on.

**What we actually emit** is not an ideal impulse train but a **square wave at f₀ = 32 kHz**
from a PEROUT pin on the i226's PHC. A square wave carries only *odd* harmonics, so the
observed line spacing is

    Δf = 2f₀ = 64 kHz   ⟹   1/Δf = 15.625 µs

That 15.625 µs is the technique's ambiguity interval; everything downstream resolves it.

## 2. Delay is a slope

A delay τ multiplies every component by `e^{−i2πfτ}`, so across the comb lines:

    φ_k = φ_k⁰ − 2π f_k τ

One tone gives one phase, ambiguous modulo a cycle. A comb gives many phases sharing one
slope, converting a **phase** measurement into a **group delay** measurement — ambiguous
modulo `1/Δf` instead of `1/f`. Radio astronomy calls this bandwidth synthesis; VLBI has used
an injected comb for phase calibration for decades.

## 3. Frequency comb → time comb

Rather than fitting a slope, sum the lines coherently and ask where they agree:

    S(t) = | Σ_k A_k · exp( i(φ_k + 2π f_k t) ) |

A partial inverse Fourier sum. Terms add in phase only at the comb's epoch and cancel
elsewhere, so the peak of `S(t)` is τ. Two consequences follow from the duality:

- **The reconstruction is periodic.** All lines are harmonics of Δf, so `S(t)` repeats every
  15.625 µs. You recover delay *within a cell*, never which cell.
- **Peak width goes as 1/(comb span), not 1/(spacing).** Spacing sets ambiguity, span sets
  precision — two independent design knobs.

**Never unwrap the phases across lines.** They are known mod 2π by construction, and
unwrapping presupposes you already know the delay to better than half a cycle at the line
spacing — the thing being measured. Searching `S(t)` is unbiased and, being a coherent sum,
maximum-likelihood.

## 4. The ambiguity ladder

| rung | unambiguous over | precision | resolves |
|---|---|---|---|
| pulse per second | 1 s | ~300 ns | which comb cell |
| comb fringe | 15.625 µs | 1.2–2.4 ns | which carrier cycle |
| carrier phase | 1/f | sub-ns | — |

Margins are generous at the top and tight at the bottom. The PPS needs only to land inside
±7.8 µs and beats that by four orders of magnitude. The comb at ~2 ns resolves a carrier cycle
below roughly 250 MHz and **fails above it** — at 192 MHz the period is 5.20 ns and the ladder
breaks, which is a measured result, not a worry.

## 5. Why an SDR's latency cannot be a datasheet constant

**The DDC's group delay depends on sample rate.** The decimation chain's delay is a fixed
number of *output* samples — measured 22.78 — so in seconds it changes whenever the rate does.
One configured constant cannot cover an instrument that retunes.

**The tuner's LO phase is arbitrary on every capture.** Any receiver mixing to baseband starts
each capture with an unknown LO phase. It is not drift and does not average away; it is
re-randomised at every stream start. The comb removes it — the LO phase is *common* to all
lines while a delay is a *slope* across them — and removing it took a cross-receiver
comparison from **347 ns to 11 ns**.

## 6. Measured so far

| comparison | result |
|---|---|
| RTL-SDR comb+PPS vs GNSS-disciplined X310, 10 MHz | **5.43 ns** *(5.69 as first computed on an incomplete log; corrected 2026-11-05, `2026-09-12-overnight-three-way-multifrequency.md`)* |
| the same at 720 kHz | 11.1 ns |
| X310 vs its own GPS reference, identical samples | 2.0–2.9 ns |
| external truth: WWV 10 MHz, caesium | **+0.12 ppb** |
| external truth: GNSS-locked ATSC pilot, 192 MHz | +0.0002 Hz |

An eight-bit dongle with a free-running crystal, disciplined only by an injected comb, agrees
with a referenced instrument to single-digit nanoseconds — and that residual matches the two
receivers' comb epochs added in quadrature, so at 10 MHz the dongle is no longer limited by
being a dongle.

## 7. Where the argument is weakest

- **No externally verified absolute delay.** Self-consistent across four sample rates and two
  receivers, but tied to no external standard. A TICC differential cable test closes it. First
  thing a calibration reviewer will ask.
- **Peak height is trustworthy; peak position is not.** A rectangular spectral window
  overturned two separate results in one day — destabilising peak position in one, suppressing
  peak height in another and manufacturing a bandwidth cliff that did not exist.
- **One site, one antenna, often the wrong antenna.** The dominant error in recent work is
  multipath at ~75 m of excess path, not anything in the receiver.
- **The servo sets the floor beyond milliseconds.** The fringe measures 0.8 ns in a 5 ms window
  and degrades to 9 ns over 1.5 s; what degrades it is the PHC servo on stock linuxptp
  defaults, visibly under-damped (lag-1 +0.57).

## 8. Open questions worth outside help

- **What is the right estimator?** Given per-line amplitudes and phases with known noise, what
  is the Cramér–Rao bound and how far off are we? We do not currently weight lines by SNR.
- **How should the servo be designed?** Disciplining a hardware clock whose observable is a
  comb epoch is not the loop PTP assumes.
- **Is there a cleverer comb?** Spacing sets ambiguity, span sets precision, both free.
  Non-uniform spacing, or two interleaved combs at incommensurate rates, might resolve the cell
  without needing the pulse at all.
