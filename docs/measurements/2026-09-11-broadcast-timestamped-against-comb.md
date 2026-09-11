# A broadcast carrier timestamped in the PHC's timescale, on a $30 dongle

**2026-09-11, RTL-SDR "BBG2" in direct sampling, comb + PPS injected, 720 kHz AM carrier.**
Every earlier step had the injector measuring itself. This is the first measurement of an
*external* signal referred to the local disciplined clock through the comb — the end-to-end
claim the architecture exists to make.

## The result

| quantity | value |
|---|---|
| comb tracks PHC time across a 4 s capture | **5.9 ns rms** |
| broadcast carrier phase referred to PHC time | **10.5 ns rms, best 6.3 ns** |
| carrier frequency, PHC-referred | **720001.0924 Hz** (+1.09 Hz off nominal) |
| agreement between 2.4 and 2.0 MS/s | **+0.0090 ± 0.0091 Hz — 1.0 σ** |
| comb line fit residual (2.4 MS/s, 2.2 MHz span) | **0.2–0.8 mHz** (~1e-10 fractional) |

The two sample rates are interleaved, not run in blocks — otherwise a drifting transmitter
and a rate-dependent systematic are indistinguishable, and an earlier version of this test
confounded exactly those.

The +1.09 Hz carrier offset is a real property of the transmitter, sitting comfortably inside
the FCC's ±20 Hz tolerance, and it is now measured against a GNSS-disciplined PHC rather than
against the dongle's own crystal.

## Why two parameters, not one

The dongle's LO **and** its sample clock come from one cheap crystal, so its frequency axis is
both offset and stretched:

    f_true = A + B * f_baseband        A = the LO it ACTUALLY mixed by
                                       B = R_true / R_reported

Fitting only `B` — a pure scale through the origin, which assumes the DDC mixed by exactly the
frequency requested — leaves a **3.7 Hz** residual on lines the PHC defines exactly. The
RTL2832U programs its LO as a fraction of the crystal, and the measured LO came out
**1199991.26 Hz against 1200000 requested, an error of −8.7 Hz**. No scale factor can absorb a
constant offset.

With both fitted, `B` gives R_true = 2399991.7 Hz, i.e. **−3.48 ppm** — matching this dongle's
independently measured −3.48 ± 0.37 ppm, and the −3.3 ppm the PPS fold recovered in the epoch
work. Three unrelated methods, one crystal.

## Four ways the fit went wrong first, all instructive

**A pure-scale model (3.7 Hz residual).** Covered above: the LO is its own unknown.

**Aliasing at the low Nyquist edge (2.0 Hz residual).** The window is exactly 24 comb spacings
wide, so the line at 2450 kHz aliases onto the bin holding the 50 kHz line. Normally that would
not matter — a 49th harmonic is far weaker than a fundamental — except the **injector's
high-pass inverts the ratio**, leaving the harmonic stronger. Dropping the two lowest lines
took the residual from **2.02 Hz to 0.041 Hz**, a 50× improvement from discarding 2 of 24
points. The band edges are where a comb stops being trustworthy.

**Over-correcting for AM stations (2.6 Hz residual).** Every odd multiple of 50 kHz between 530
and 1700 kHz is *also* a US AM channel, so I excluded the whole broadcast band on the theory
that the stations were contaminating the comb lines. That made the fit 60× worse. The on/off
test had already answered it: the comb sits **40–55 dB above** the station sharing its bin, so
the station is negligible. The lines I threw away were the good ones.

**Jacobsen's interpolator on a Hanning window (a rate-dependent systematic).** Jacobsen's
three-point estimator is derived for a *rectangular* window. Applied to a Hanning-windowed
spectrum it leaves a bias depending on each line's fractional bin offset — and since that
offset pattern differs between sample rates, it appeared as a **+63 mHz disagreement between
rates that no averaging removed** (28 σ). Switching to the Hanning-matched estimator took the
line residual from 41–65 mHz to **0.2–6.8 mHz** and the rate disagreement from 63 mHz to 9 mHz.
A window-mismatched interpolator is invisible in any single-rate measurement; only the
two-rate test exposed it.

## Choosing the station: most of the AM dial is unusable here

An on/off test (comb keyed, 53 dB control) sorted the band:

- **Odd multiples of 50 kHz** (550, 650, 750 …) — buried by the comb's own lines, 41–55 dB.
- **×00 channels** (600, 700, 800, 900, 1100, 1300 …) — the 50 kHz PEROUT's *even* harmonics
  are suppressed only as far as the duty cycle is truly 50%, and they leak **10–23 dB** onto
  exactly these channels. They looked like strong stations until the comb was keyed off.
- Everything else is clean.

That leaves 720 kHz as the strongest genuinely independent carrier (43 dB, on/off drop
−0.1 dB). **A comb and a broadcast band on a harmonically related grid interfere by
construction** — worth choosing the comb spacing against the band plan rather than for
arithmetic convenience.

## Where the 10.5 ns sits in the ladder

The comb contributes 5.9 ns of the 10.5 ns total, so the carrier itself contributes about
**8.7 ns** — transmitter phase noise, propagation, and SNR together. Both terms matter; neither
dominates.

For the ambiguity ladder the margins are wide: the PPS resolves the comb's 10 µs ambiguity with
16× margin, and the comb at 5.9 ns resolves the 720 kHz carrier's 1.389 µs ambiguity with 235×
margin. The ladder closes with room to spare.

But note what the last rung does **not** buy. At 720 kHz, 10.5 ns is 0.0076 of a cycle — the AM
carrier's phase is no more precise than the comb that resolved it. **AM is a rung for
ambiguity resolution, not for final precision**, which is consistent with its role in the
existing design as the cold-start rung. Final precision has to come from a higher-frequency
observable.

## Status

Gen-1 targets 10 ns because PTP is the wire transfer. A broadcast signal is now timestamped
against a GNSS-disciplined PHC, on a receiver with no clock of its own, at **5.9 ns for the
time transfer and 10.5 ns end-to-end** — at the target, using the cheapest receiver in the
programme. The remaining gap to the X310 is no longer about whether the method works.
