# LF/MF survey from Hanoi — no Loran detected, and the band is sferic-dominated

*2026-09-08 (local), remote measurement through the single public KiwiSDR in Hanoi
(21.04 N, 105.81 E, 30 m ASL, long wire, 0–30 MHz). Local time 05:00–06:00,
i.e. pre-dawn. Receiver's own GPS was **not locked** (`gps_good=0`), so no frequency
or phase result is possible from this site — amplitude only.*

## Why Hanoi is interesting

Vietnam has no LF transmitter of its own, but it sits inside China's **South China Sea
Loran-C chain, GRI 6780**:

| station | role | distance from Hanoi |
|---|---|---|
| Chongzuo (Guangxi) | 6780-Y | **220 km** |
| Hexian | 6780-M master, 1200 kW | 685 km |
| Raoping (Guangdong) | 6780-X | 1174 km |

All three are inside solid 100 kHz groundwave range. For scale, Chongzuo is closer to
Hanoi than Anthorn is to London, and Anthorn's GRI 6731 was measured at 41 dB on a London
receiver. BPL (100 kHz, 800 kW, Pucheng, 1589 km) also covers the area but transmits only
05:30–13:30 UTC and was **off air throughout this session**.

## Result: no chain detected

Epoch folding at 100 kHz, blanked against sferics, folded in 10 s blocks (short enough that
the free-running receiver clock cannot smear the fold), with the trial period searched over
±80 ppm to absorb that clock error. Ten group-repetition intervals at which **no chain
exists** were run through the identical search to build the null distribution.

Final run, **1505 s of IQ**:

| GRI | chain | contrast | z | verdict |
|---|---|---|---|---|
| 9970 | NW Pacific Japan | 4.05 | +2.0 | not detected |
| 6780 | China South Sea | 3.66 | +1.1 | **not detected** |
| 7950 | Russia Chayka E | 3.40 | +0.5 | not detected |
| 7430 | China North Sea | 3.30 | +0.3 | not detected |
| 9930 | Korea Pohang | 3.30 | +0.3 | not detected |
| 8390 | China East Sea | 2.98 | −0.5 | not detected |
| 6000 | BPL (off air) | 2.93 | −0.6 | not detected |

*Null distribution from 10 non-existent GRIs: mean 3.18, sd 0.44, so the 5σ threshold is
5.39.* Nothing reaches it.

### The √T test, which is the part worth keeping

An intermediate 421 s run put GRI 6780 at **z = +2.7** — the largest of the seven, and the
chain geography predicts. It was tempting. It was also exactly the shape of finding this
project has had to retract before, so it was recorded as an open question with a falsifiable
test attached rather than as a result: **a real signal grows as √T, noise does not.**

| integration | z at GRI 6780 | prediction if real |
|---|---|---|
| 60 s | 0.0 | — |
| 421 s | +2.7 | — |
| **1505 s** (3.6× more) | **+1.1** | ~5.1 |

It fell. The excess was a trials artifact, and the top slot moved to a different chain
(9970) — which is what noise does and what a signal does not. **No Loran chain is detectable
at this site with this antenna under these conditions.**

## The finding that changed the interpretation: this band is sferic-dominated

The first band scan (40–160 kHz, 10 kHz steps) looked *empty* — peak-to-median never
exceeded 5.6 dB, and the LF noise floor was indistinguishable from the MF floor. The
obvious reading was that the receiver is deaf at LF.

That reading was wrong, and a distribution test overturned it:

| capture | kurtosis (I) | kurtosis (Q) | peak/rms | p99.9 / median |
|---|---|---|---|---|
| 100 kHz | **684** | **317** | 18.9 | 96.6 |
| 131 kHz | **187** | **152** | 17.5 | 94.5 |
| complex Gaussian, same length | 3.00 | 3.01 | 3.8 | 3.2 |

Kurtosis of several hundred against 3.0 for Gaussian noise is the signature of **atmospheric
noise — sferics from tropical thunderstorms**. Hanoi in September, before dawn, is close to
the worst case for this. The receiver is fully antenna-connected and hearing the band; the
band is simply full of lightning.

**Two methodological lessons, both general:**

1. **A median-based band scan is blind to impulsive noise**, because the median is designed
   to reject exactly the spikes that carry the energy. A flat median floor is not evidence
   of an empty band. Report a distribution statistic alongside any LF noise floor.
2. **A plain mean is the wrong fold estimator in an impulsive band.** Loran receivers have
   hard-limited since the 1960s for this reason. Switching to a blanked, median-across-periods
   fold changed the numbers materially.

## What was discarded

A hard-limiting estimator was tried alongside the blanker and **produced a spurious 8.77σ
"detection" at GRI 9930**. It was degenerate: limiting produces a binary array whose
median-across-periods is almost everywhere zero, so the robust scale estimate collapses and
the contrast ratio becomes meaningless. Discarded, not reported as a result. Noted here
because the failure mode is attractive — it returned a large number at a plausible GRI.

## MF: the band is populated

Full 531–1602 kHz sweep, 120 slices, centres deliberately offset by half a channel so the
receiver's DC spike can never land on a carrier. Each 9 kHz channel tested against its own
local floor.

| channel | dB over local floor |
|---|---|
| 549 | **49.4** |
| 558 | 42.5 |
| 540 | 42.0 |
| 891 | 27.2 |
| 675 | 25.8 |
| 855 | 25.7 |
| 684 | 22.4 |
| 918 | 20.4 |

The 540/549/558 group is one dominant transmitter with its skirts in the adjacent channels
rather than three independent stations. Everything listed is on the 9 kHz raster, which is
the discriminator: noise peaks are not.

*Dwell was only 1.6 s per slice, giving ~2 FFT averages, so single-slice levels are noisy;
the raster test is what makes the list trustworthy, not the per-slice SNR.*

## Conditions and caveats

- Single long-wire E-field antenna, urban site, receiver's self-reported SNR metric 12 dB
  (good sites report 25–35), ADC overloads present.
- The IQ passband was ±5–6 kHz against a Loran pulse spectrum of roughly ±10 kHz, so the
  pulse is stretched. This does not prevent envelope folding but does cost sensitivity.
- The receiver stops sending audio after ~60 s without a keepalive. The first captures were
  silently truncated to 60 s of a 240 s request. **Check delivered duration against
  requested duration** on any KiwiSDR capture.
- GRI 6780 is described in current sources as active infrastructure, and China's eLoran
  extension is stated as completing in 2026, so "off air" is not a likely explanation.

## What would settle it

1. A daytime run, when sferic activity is lower and groundwave is undisturbed.
2. A receiver with a magnetic (loop or loopstick) antenna rather than a long wire, which is
   the standard LF answer to local E-field noise — the same argument as
   [../reference/lf-loopstick-guide.md](../reference/lf-loopstick-guide.md).
3. Any GPS-locked receiver in the region, which would make phase work possible at all.
