# Choosing the fixed pads ahead of the digital step attenuators

*2026-09-11. The injector board carries a PE4312 DSA (0–31.5 dB in 0.5 dB steps) on each of
the comb and PPS paths. A DSA only shifts a window; the fixed series pad in front of it
decides where that window sits. This is what the measurements say the window should cover.*

## What the comb actually needs

Measured by taking a real capture and adding white noise to simulate a weaker injected
comb — the reported SNR is line-to-noise-floor from the degraded data itself, so the axis is
honest even though the degradation is synthetic. BBG2, direct sampling at 10 MHz, 50 kHz
comb, 22 lines:

| median line SNR | fringe coherence | delay shift from baseline |
|---|---|---|
| 58.1 dB (as installed, 20 dB pad) | 0.9929 | — |
| 34.8 dB | 0.9921 | +1.5 ns |
| 27.8 dB | 0.9854 | +3.0 ns |
| 21.7 dB | 0.9688 | +17.0 ns |
| 16.6 dB | 0.9401 | +30.0 ns |
| below ~16 dB | lines lost | — |

So the comb is **usable down to roughly 20 dB per line**, and for delay error under about
5 ns it wants **≳28 dB**. As installed it runs at 58 dB. **There is 30 dB of headroom.**

That matters because the comb is not merely over-provisioned, it is actively harmful in that
excess: with the comb running, PPS detection falls from 92 σ to 24 σ, and on an 8-bit
receiver the comb also eats dynamic range that the wanted broadcast signal needs.

## The frequency dependence sets the DSA range, not the pad

Both injected signals fall off as **1/f** at a fixed RF — a square wave's harmonic amplitude
at frequency *f* goes as `f0/f`, and a step edge's spectral envelope goes as `1/f`. Two
consequences, and the second is the useful one:

- **From 10 MHz to 250 MHz is about 28 dB** of variation. The DSA's 31.5 dB range covers
  that almost exactly, which is a comfortable fit rather than a coincidence to rely on.
- **The comb-to-PPS ratio is frequency-independent**, because both scale the same way. So
  the balance chosen between them is a single number that holds across every band we care
  about. It is set by the fixed pads, and the DSAs then track frequency together.

Measured support for the 1/f figure: comb median 42 dB at 50 MHz against 31 dB at 180 MHz on
the same dongle — 11 dB over a 3.6× frequency ratio, against 11.1 dB predicted.

## Recommendation

**Choose the fixed pads for the weakest case — the highest frequency — and let the DSAs
absorb the HF excess.** Sizing them for HF would leave nothing in reserve at UHF, where the
comb is ~28 dB down and the headroom is genuinely needed.

Today's 20 dB on the comb already satisfies that: at 250 MHz it would sit near 30 dB SNR,
still clear of the ~20 dB floor. The change worth making is **relative**, shifting level from
the comb to the pulse:

| path | fixed pad today | suggested | reasoning |
|---|---|---|---|
| comb | 20 dB | **30 dB** | 30 dB of headroom measured; still ~48 dB at HF, ~20 dB at UHF |
| PPS | 10 dB | **3 dB** | the pulse is the marginal signal in every measurement so far |

That is a **~17 dB swing in the pulse's favour**, which is close to the ~12 dB needed to
bring PPS-with-comb back toward the 92 σ seen with the comb off, and it costs the comb
nothing it cannot spare. With those pads the DSAs still reach ~30 dB below each, which
covers the band-to-band variation and leaves room to deliberately starve either signal when
characterising the other.

## Caveats worth respecting

- **One frequency, one dongle.** The degradation curve is from BBG2 at 10 MHz. The 1/f
  scaling is sound in theory and matched at 50 vs 180 MHz, but the curve itself has not been
  repeated at VHF or on the X310.
- **The PPS headroom is not measured the same way.** The comb's curve above came from
  synthetic degradation; the pulse's margin is inferred from detection σ (92 with the comb
  off, 24 with it on). Doing the same noise-injection sweep on the pulse would firm up the
  3 dB suggestion, and is cheap.
- **Do not take the PPS pad to 0 dB.** The edge is a fast transient at 2.2 V into 50 Ω, and
  the value of the remaining few dB is protecting the front end, not the measurement.
