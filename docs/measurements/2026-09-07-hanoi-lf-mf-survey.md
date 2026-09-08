# RETRACTED — LF/MF survey from Hanoi

> **RETRACTED 2026-09-08.** The capture code parsed the KiwiSDR audio stream at the wrong
> byte offset. In IQ mode the receiver prepends a **20-byte** header (an extra GPS timestamp
> block); this code skipped **10**. Every conclusion below that depends on sample values is
> therefore unsound, and the two headline findings are withdrawn:
>
> 1. **"The LF band is sferic-dominated (kurtosis 684 against 3.0 for Gaussian)" — WRONG.**
>    The 10-byte misalignment injected five header words — sequence counters and GPS
>    nanoseconds, which are large numbers — into the sample stream once per 512-sample
>    frame. That is the entire source of the impulsiveness. It also explains the otherwise
>    odd signature that should have caught my attention at the time: 62–72% of the large
>    excursions were spaced exactly one packet apart (42.67 ms = 512/12000), which no
>    atmospheric process produces.
> 2. **The Loran non-detections are not supported.** They were computed on mis-parsed data,
>    with a detector that was never validated against a known signal.
>
> A further consequence: the misalignment is an odd number of samples, so I and Q were
> swapped, mirroring the spectrum about DC. **The MF carrier frequencies below may be
> reflected to the wrong side of each slice centre** and should not be relied on either.
>
> Separately, the detector itself does not work and is not merely mis-fed. Tested against
> synthetic Loran injected into real receiver noise:
> - the **median-across-periods** estimator used below fails at 0 dB pulse-to-noise
>   (z = 3.5 against a 4.8 threshold) — far too insensitive to say anything about a weak
>   signal;
> - switching to a **mean-across-periods** estimator returns z ≈ 18 at −40 dB, *higher*
>   than at 0 dB, i.e. it is dominated by periodic structure in the stream rather than by
>   the signal.
>
> **Nothing here should be cited.** What survives is not measurement: the receiver
> inventory, the station geometry, and the literature (see below). What is needed before
> any retry is a detector validated end-to-end against an injected signal of known
> amplitude, and a positive control — a transmitter known to be on air — in the same
> capture.

---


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

## Daylight repeat — same null, and the sferics do not care about local sunrise

Repeated at **06:10–06:35 Hanoi local**, identical in every other respect: same receiver,
same 100 kHz, same 1505 s, same analysis.

| GRI | chain | z (night) | z (daylight) |
|---|---|---|---|
| 6780 | China South Sea | +1.1 | **−0.7** |
| 7430 | China North Sea | +0.3 | +2.1 |
| 9930 | Korea Pohang | +0.3 | +2.1 |
| 9970 | NW Pacific Japan | +2.0 | +1.1 |
| 7950 | Russia Chayka E | +0.5 | +1.1 |
| 8390 | China East Sea | −0.5 | +0.4 |
| 6000 | BPL (off air both runs) | −0.6 | −4.2 |

Null distribution mean 3.10, sd 0.34, 5σ threshold 4.81. **Nothing detected**, and 6780 is
now below the control mean. The chain ranking reshuffles between runs, which is what
uncorrelated noise does.

The noise statistics are the more interesting half of this result — they are **unchanged**:

| run | mean \|x\| | kurtosis (I) | peak/rms | p99.9/median | samples > 3× median |
|---|---|---|---|---|---|
| night, 05:30 local | 471.2 | 685.7 | 27.9 | 90.3 | 6.75% |
| daylight, 06:10 local | 466.5 | 692.4 | 26.5 | 91.1 | 6.44% |

**Caveat, and it is a real one: this is first light, not daylight.** The run began about 25
minutes after local sunrise. The D layer takes hours to build, and — more to the point —
sferics arrive from thunderstorms spread over thousands of kilometres, most of which were
still in darkness. Local sunrise is close to irrelevant to the impulsive noise floor, which
is exactly what the table shows.

**The proper test is local midday, 12:30–15:00 Hanoi = 05:30–08:00 UTC**, which has the
further advantage of overlapping BPL's transmit window (05:30–13:30 UTC), so a midday run
would test a known-on-air 100 kHz transmitter as a positive control. Both runs so far have
had BPL off air, meaning **no positive control has ever been present** — worth stating
plainly, because a null with no positive control cannot separate "no signal" from "no
sensitivity."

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

1. A true midday run — the first-light repeat showed the sferic floor is unchanged by local sunrise.
2. A receiver with a magnetic (loop or loopstick) antenna rather than a long wire, which is
   the standard LF answer to local E-field noise — the same argument as
   [../reference/lf-loopstick-guide.md](../reference/lf-loopstick-guide.md).
3. Any GPS-locked receiver in the region, which would make phase work possible at all.
4. **A midday run, for the positive control.** BPL transmits 05:30–13:30 UTC and has never
   been on air during a run so far. Until a known-on-air 100 kHz transmitter has been
   detected through this path, the null is not fully diagnostic.
