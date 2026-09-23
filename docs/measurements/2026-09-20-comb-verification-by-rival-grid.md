# Verifying an armed comb from the RF: rival grids, and the carrier that fakes one

**Date:** 2026-09-20 · RTL-SDR BBG0 direct sampling, 2.4 MS/s, 2^19 samples, MadHat ·
**Confidence:** measured, with simulated negative controls.

## Why this exists

**A PEROUT period cannot be read back from the hardware.** The pin function says
"PEROUT"; the declared constant in a script says "32000"; neither is evidence about
what is being emitted. Arming proves only that the driver obeyed.

And the failure is silent *in the direction that produces a number*: an unarmed or
disconnected comb does not error — the fit lands on noise and returns a plausible
spacing (28–29.9 kHz against a declared 32.0, measured 2026-09-20).

## The method

Score the **on-grid minus mid-grid** discriminant on rival candidate spacings; the grid
matching reality wins. It works **below the noise floor**, which is the comb's whole
point, so it does not need detectable individual lines.

**Take a MEDIAN over the grid points (81 here, n = −40…40), never a mean.** This is the
load-bearing detail — see the failure mode below.

## Measured, at 1024 kHz with lines only 6–8 dB over the floor

| grid | score |
|---|---|
| **32000 Hz** | **+10.54 dB** ← declared, and it wins |
| 16000 | +5.10 |
| 25000 | +3.13 |
| 12800 | −2.83 |
| 50000 | +0.40 |
| 64000 | +0.00 |
| 80000 | +0.00 |

**The 16 k and 64 k scores are the diagnostic part.** A 32 kHz comb puts *every* 64 kHz
grid point on a line **and** every 64 kHz midpoint on a line, so 64 k must score exactly
0. On a 16 kHz grid, on-grid points alternate line/gap while midpoints never land on a
line, giving an intermediate positive. **That pattern is a signature a lone carrier
cannot generate.**

## The failure mode: a strong carrier scores like a comb, on every grid alike

Survey, same day at 519 MHz: what read as "+31 to +36 dB at every frequency tried" was
the **ATSC pilot**. Notching eight carriers dropped it to +1.6…+2.6 dB. There was no comb
to fit, and the "positive control" at 80 MHz was itself a carrier (TV ch5 occupies
76–82 MHz).

A single strong carrier lands in one phase bin of *every* candidate fold, so it scores
like a comb and scores every rival alike.

### Simulated negative controls

| case | spread | best grid | 32 k score |
|---|---|---|---|
| lone carrier, no comb | 2.51 dB | 25000 (**wrong**) | +0.64 |
| **AM 10 kHz raster, no comb** | **0.75 dB** | 25000 (**wrong**) | **−0.47** |
| measured, real comb | **13.37 dB** | **32000** | **+10.54** |

The AM case matters because the measurement above was taken at 1024 kHz — **inside the
AM band**, dense with carriers on a 10 kHz raster. This was the regime the failure
describes, not a safe distance from it.

## Two reasons the measurement survives

**1. The median is the immunity, and it is a property of the estimator.** A handful of
carriers cannot move a median over 81 samples. The same code with a **mean** is moved by
a single carrier — verified. Spread-structure is a symptom; the median is the cause, so
it holds in cases nobody has looked at. **Do not replace it with a mean.**

**2. The structure runs opposite to contamination.** On a 10 kHz raster, AM carriers
coincide with the 25 k and 50 k grids every 50 kHz — more often than any other rival —
and with the 32 k grid only every 160 kHz. If carriers drove the score, 25 k and 50 k
would top the table. They scored +3.13 and +0.40 against 32 k's +10.54.

## The gate, as implemented (`b00c6a3`)

`wwvrun` arms SDP1 through the guarded `sdpout.py`, then verifies from the RF, and
refuses on either:

* **the declared spacing does not win**, or
* **the spread falls below 6 dB** — a flat spread means every grid scored alike, so
  nothing comb-shaped is present.

The spread test is what catches *"the pin toggles but the injector is not cabled"* — a
state arming cannot detect and a peak-only test reads as success.

## What this establishes about MadHat, and what it does not

**A 32 kHz comb IS present at 1 MHz on MadHat**, with 13.4 dB of spread — so the injector
is connected at HF. Survey finds nothing at 519 MHz. The comb's 1/f envelope predicts
that ordering, **and so would a connected cable behind an attenuator 23 dB too large.**

Those are separated by a **comb ON/OFF bracket**, and it should be run at **1 MHz where
there is positive detection**, not only at UHF where the answer is "nothing either way".
The discriminating information is at the end where the signal exists.
