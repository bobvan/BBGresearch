# The comb correction wins at long τ — measured, 8 hours, two receivers

**Date:** 2026-09-18 · **Confidence:** measured

## Conditions

| | |
|---|---|
| Host / receivers | NewHat; **BBG0** and **BBG1**, both RTL-SDR, one antenna |
| Chain | comb → **13 dB pad**; PPS → 3 dB pad; **Wilkinson injector**; antenna fitted |
| Split | Wilkinson, 25.6 dB output isolation at 519 MHz |
| Schedule | BBG0 on ch22 for 8 h; BBG1 on **ch19** for hours 0–4, **ch22** for hours 4–8 |
| Cadence | one pass per 30 s; **never concurrent** (two simultaneous librtlsdr reads hang here), so the two arms are a few seconds apart, not simultaneous |
| Health | **1920 rows, 1920 usable (100%), 0 unclean, 0 clipped** |

Schedule and channel choice are Survey's, and both were improvements on my proposal:
cross-transmitter first because BBG1 is coldest at the start and the two-receiver run is a
*floor* measurement that contamination inflates; ch19 over ch26 because a differential is
limited by its weaker arm and ch19's pilot is 51.5 dB against ch26's 43–44.

## The headline: the crossover, and the comb winning by 5.45×

BBG0, ch22, 960 blocks over 8 h. Overlapping ADEV of fractional frequency:

| τ (s) | uncorrected | comb-corrected | gain |
|---:|---|---|---|
| 30 | 4.260e−10 | 3.140e−08 | 0.01× |
| 240 | 1.415e−09 | 1.102e−08 | 0.13× |
| 960 | 2.329e−09 | 5.714e−09 | 0.41× |
| **1920** | **3.727e−09** | **3.991e−09** | **0.93× — crossover** |
| 3840 | 5.821e−09 | 3.735e−09 | **1.56×** |
| 7680 | 9.236e−09 | 1.694e−09 | **5.45×** |

**Crossover at τ ≈ 2000 s; by τ = 7680 s the comb improves stability 5.45×.**

This is the shape Survey predicted before any of it ran, and for the reason they gave: the
comb's clock ratio carries ~0.029 ppm of block-to-block scatter while the dongle's
short-term stability is ~0.0025 ppm, so correcting *adds* noise until the oscillator has
drifted past the comb's own noise. Every previous run was too short to reach that point,
which is why every previous run showed the correction only hurting.

**This is the end-to-end demonstration the calibration argument needs**: a $25 receiver's
own oscillator removed from a real on-air measurement, on the frequency the payload lives on.

## PN511 availability: 100%, all night, every channel

| | PN511 | detecting |
|---|---|---|
| BBG0 ch22 | 18.3 σ | **960/960** |
| BBG1 ch19 | 16.6 σ | **480/480** |
| BBG1 ch22 | 18.2 σ | **480/480** |

ch19 never dropped out, against ch26's 168/446 the previous day — Survey's channel choice
vindicated on the availability axis as well as the SNR one.

## The two dongles' crystals track each other to 0.01 ppm

Both referenced to the same comb, so directly comparable:

| hour | BBG0 (ppm) | BBG1 (ppm) | difference |
|---:|---|---|---|
| 0 | −0.0478 | +0.8934 | +0.9413 |
| 3 | −0.0834 | +0.8605 | +0.9439 |
| 7 | −0.1004 | +0.8517 | +0.9521 |

**No warm-up transient is visible** — BBG1 had settled before the run began. What the data
shows instead is that both crystals drift ~0.05 ppm over 8 h *in the same direction*, with
their difference constant to ~0.01 ppm. They share a thermal environment and track.

**That matters for the architecture**: two co-located receivers can remove most of their
oscillator error by differencing alone, without a comb. Field nodes distributed across a
metro area do not share a thermal environment, so the comb remains necessary there — but
any bench measurement using two co-located dongles will understate what the comb buys.

## ⚠ The calibration floor is NOT established, and one number is backwards

The two-receiver test (hours 4–8, both on ch22) should give the calibration's own floor: one
antenna, one signal, so the transmitter cancels and only receiver+comb remain.

| τ (s) | two-receiver, corrected | cross-transmitter, corrected |
|---:|---|---|
| 240 | 1.516e−08 | 1.247e−08 |
| 960 | 6.283e−09 | 6.518e−09 |
| 3840 | **5.994e−09** | **2.449e−09** |

**The cross-transmitter differential is BETTER than the two-receiver one, which is
backwards** — two different transmitters should be worse than two receivers on one signal.

Checking the arms rather than guessing: per-arm corrected stability at 3840 s is 4.154e−09
(BBG0) and 2.220e−09 (BBG1), with comb noise 0.029 and 0.027 ppm — neither arm dominates.
The two-receiver differential (5.99e−9) sits close to the quadrature sum of its arms
(4.71e−9), which is what *independent* arms give. But the cross-transmitter differential
(2.449e−9) is **below either arm**, and independent arms cannot do that. Something common is
cancelling in it.

**So neither number should be quoted yet.** The cross-transmitter figure is not a clean
transmitter-versus-transmitter measurement, and until the common term is identified the
two-receiver figure cannot be called a calibration floor either.

**A schedule limitation blocks the obvious test**: the two windows are disjoint in time
(hours 0–4 against 4–8) *and* differ in configuration, so they cannot be compared
like-for-like. A future run should interleave the two configurations rather than splitting
the night, so conditions are shared.

## What is established

- The crossover, and 5.45× at τ = 7680 s — single-channel, single-receiver, no differential
  needed, and therefore untouched by the issue above.
- 100% block yield over 8 h on two dongles through a Wilkinson split.
- PN511 availability at 100% on all three channel-dongle pairings.
- The two crystals' common-mode thermal tracking.
- The second comb seen at 543 MHz was **absent all night** at 500 and 519 MHz (0/1920
  blocks), so it is channel- or time-specific rather than a persistent lab source.
