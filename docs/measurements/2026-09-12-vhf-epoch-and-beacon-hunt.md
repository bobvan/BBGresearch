# Why VHF sits exactly at the edge, and a beacon hunt that mostly found our own comb

**2026-09-12, unattended session.** Three things were tried: the VHF three-way with the
short matched windows that the comb-scaling work suggested, a hunt for beacons with stable
carriers, and a test of whether receiver gain is hurting us.

## VHF still does not resolve, and now we know why

Re-ran the three-way with the comb and the carrier measured over the same 10 ms window, so
the PHC servo's wander is common-mode:

| | |
|---|---|
| RTL vs X310-GNSS | −0.91 ± **1.34 ns** (n=15) |
| scatter pure chance would give over a 5.20 ns period | 1.50 ns |

1.34 against 1.50 is **0.6 σ** — no better than before. The test has almost no power at this
carrier period, and more samples barely help: even n=100 would leave it under 2 σ.

The reason emerged from the gain work below. **The comb's epoch at VHF is sometimes about
1 ns and sometimes about 5 ns**, varying on a timescale of tens of seconds. The ladder needs
under 2.6 ns to resolve a 5.20 ns cycle, so VHF is not marginal-on-average — it is *sometimes
fine and sometimes not*, which is exactly what produces a result sitting on the chance line.

## Gain: compression is real, but it is not what limits us

Comb-line SNR against WBX gain, with ADC rms only 2 % of full scale throughout — so this is
analog compression in the WBX, not converter clipping:

| gain | 6 | 12 | 18 | 24 | 28 | 31.5 dB |
|---|---|---|---|---|---|---|
| comb line SNR | 38.2 | 38.9 | 39.7 | **40.3** | 40.1 | **32.9** |

Every VHF run so far used 28 dB, just below the collapse. But a **paired, interleaved** test
of epoch jitter at 12 versus 28 dB — interleaved because consecutive captures are confounded
by servo wander — gives a paired difference of **+0.82 ± 0.75 ns, not significant**.

The structure of the data is the finding: pairs 0–2 were good at *both* gains (≈1 ns), pairs
3–5 poor at *both* (2–6 ns). **The variation is temporal and common to both gains.** Gain
costs comb-line SNR; it does not reach the epoch. What reaches the epoch is the PHC servo.

## The beacon hunt: mostly our own comb

Looking for what FM lacked — a *stable discrete* carrier. Each candidate's frequency was
measured in ten consecutive 100 ms windows; a real AM carrier holds to millihertz, an
FM-modulated one wanders by kilohertz.

Most of the apparent winners were the injector. **Aviation and weather channels sit on a
25 kHz grid, and against a 32 kHz comb every 32nd channel — each 800 kHz — coincides
exactly.** 120.000, 120.800, 122.400, 125.600, 127.200 and 162.400 MHz all read offset
≈ 0.0 Hz with sub-Hz scatter, and the on/off test confirmed 162.400 as ours (+24.2 dB drop).

The general rule, matching what the AM band taught: with comb frequency `f` and channel
spacing `s`, coincidences repeat every `f / gcd(f, s)` channels. For 32 kHz against 25 kHz
that is every 32 channels; moving the comb to 160 kHz would push it to every 160 channels
(4 MHz), at the cost of a coarser 3.125 µs ambiguity and fewer lines per window.

What survived:

| signal | verdict |
|---|---|
| 113.000 MHz | mostly a comb artefact 558 Hz away; the real signal beneath is only 14.4 dB |
| **118.225 MHz** | a **real** transmission — 25.3 dB comb-off — but **intermittent** ATC voice, not a beacon. It vanished mid-sweep and the search wandered to −545 Hz |
| NOAA 162.425–162.550 | present but narrowband FM: frequency scatter 180–600 Hz, unusable as a phase reference for the same reason FM is |

**No continuous stable-carrier beacon was found in these bands.** VOR should be exactly the
right thing — continuous AM, constant carrier — and is worth another look with the comb off
and more gain, since the one candidate here was swamped.

## One incidental finding worth keeping

At 31.5 dB gain the comb **desensed a real 3 MHz-distant signal by about 15 dB** (118.225 MHz
read 25.3 dB comb-off against 10.4 dB comb-on). The comb's total power, not any individual
line, is doing that. It does not affect comb-derived quantities, but it will matter for any
measurement of a weak broadcast signal made with the comb running.

## Where this leaves the ladder

The path to VHF is not a rung and not more gain. **It is the servo.** The epoch is already
good enough roughly half the time; making the PHC's frequency steering tighter would take it
below 2.6 ns consistently, and the VHF pilot would then resolve without an intermediate rung
at all. That is the same conclusion the design note reached from the other direction.
