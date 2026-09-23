# What night-time skywave does to AM *carrier* stability — for broadcast engineers

**2026-09-21/22, 808 comb-free blocks of 2.0 s over 2.25 h spanning sunset.** One fixed site,
Wheaton IL. RTL-SDR direct-sampling the whole MF band in one 2.4 MS/s window centred 1115 kHz,
so all 118 channels are measured **simultaneously through one signal path** — no retuning, and
nothing can drift between channels. Pre-sunset window 23:13–23:46 UTC (198 blocks), post-sunset
00:37–01:13 (216 blocks); local sunset ≈ 23:45 UTC. Statistic: the standard deviation of the
measured **carrier frequency** across blocks. *Confidence: measured.*

## The band gets louder and less usable at the same time

Median SNR across the band rises **22.4 → 24.7 dB** as skywave arrives. Over the same window the
number of channels holding a stable carrier *falls* at every threshold:

| carrier sd below | pre-sunset | post-sunset |
|---|---|---|
| 0.1 Hz | 31 | **20** |
| 1.0 Hz | 44 | **27** |
| 5.0 Hz | 62 | **46** |

More signal, fewer usable carriers. Anyone ranking the night-time band by received power gets
the sign of the stability answer backwards.

## It reaches the strong locals, which is the part worth knowing

The obvious guess is that this is a weak-signal effect. It is not. Among the nine channels above
35 dB the **median carrier scatter roughly doubles (×1.91)** across sunset, and the clearest case
is the strongest station in the band:

| kHz | SNR pre → post | carrier sd pre → post | ratio |
|---|---|---|---|
| 720 | 49.4 → 49.5 dB | 0.008 → 0.014 Hz | 1.69 |
| 1160 | 47.6 → 46.0 | 0.020 → 0.030 | 1.55 |
| 1000 | 43.0 → **44.8** | 0.010 → 0.020 | 2.09 |
| 780 | 44.1 → 43.2 | 0.019 → 0.017 | 0.88 |

**720 kHz holds its level to a tenth of a dB and still increases its carrier scatter by 70 %.
1000 kHz gets *stronger* and doubles its scatter.** Level tells you nothing about whether the
carrier is being corrupted, because a co-channel arrival adds power while destroying coherence.

Note the daytime numbers in that column: **0.008 Hz at 720 kHz is 11 ppb, about 2500× tighter
than the FCC's ±20 Hz** carrier tolerance. Modern AM exciters hold frequency far better than
they are required to, and that headroom is exactly why the degradation is measurable at all.

## The mechanism, and it runs both ways

A distant co-channel station arrives on the *same* 10 kHz raster point. Both transmitters can be
comfortably inside ±20 Hz and still be tens of Hz apart, so the two phasors rotate past one
another and the composite's apparent carrier frequency wanders. Energy up, coherence down.

The same mechanism improves channels that had nothing on them. A slot with no local carrier has
a peak-finder chasing noise; a distant arrival gives it something to lock to:

| kHz | SNR pre → post | carrier sd pre → post |
|---|---|---|
| 680 | 17.2 → **34.0** dB | 97.1 → **0.036** Hz |
| 660 | 15.6 → 33.7 | 18.9 → 0.025 |
| 1150 | 19.5 → 32.9 | 199.6 → 0.548 |

So both populations move, in opposite directions: **occupied channels lose coherence to
co-channel beating; empty channels acquire a carrier and gain it.** The net across the 0.1 Hz
bar is negative because the strong slots pushed up cross it while the newly-arrived weak ones do
not improve enough to reach it.

## ⚠ How to read the large numbers — they are detection failures, not frequency excursions

The worst-degraded channels read carrier sd in the hundreds of Hz (1110 kHz: 47.4 → 20.0 dB with
sd 0.049 → 615 Hz). **That is not a claim the carrier moved 615 Hz.** The search window here is
**±3000 Hz**, and an argmax over a window containing no locatable carrier is uniform over it,
giving `sd = W/√3 = 1732 Hz`. A reading of 615 Hz sits between "located" and "not located": the
carrier is being found in some blocks and not others, and the statistic is partly a property of
the window rather than of the transmitter.

Read those rows as **"no longer usable as a frequency reference"**, not as a measured excursion.
The small numbers — the milli-Hz column on the strong locals — are genuine carrier measurements,
and they are where the quantitative claims belong. 91 % of all channel-blocks locate within
±250 Hz, so the bulk of the band is well-behaved even at night.

## Limits

Relative levels only — dB over a local spectral median, not dBµV/m, with no calibrated antenna
factor. The antenna is a **directional TV antenna at ~λ/300 for this band, aimed at the TV
towers**, with a pattern the vendor does not publish and we have not measured; cross-channel
comparisons share one path and hold, anything directional does not. One site, one receiver, one
sunset. The pre-sunset window is ~30 minutes before local sunset rather than midday, so the true
day/night contrast is probably **larger** than what is tabulated here, not smaller.
