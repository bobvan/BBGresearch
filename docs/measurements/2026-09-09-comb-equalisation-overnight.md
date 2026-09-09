# How well a shared comb equalises two free-running receivers

> **PROVISIONAL — the 51 ns floor is probably a limit of the measurement method, not of
> the hardware.** Two checks, added 2026-09-09:
>
> 1. **It is ~1100× worse than the estimator's own thermal limit.** The Cramér–Rao bound
>    for a tone's frequency at 74 dB SNR in a 2 s capture is 5.5e-5 Hz — 1.55e-12
>    fractional, or **0.046 ns at τ = 30 s**. Nothing about the signal-to-noise ratio
>    requires a 51 ns floor.
> 2. **The shape is wrong for an oscillator.** TDEV flat with τ is white or flicker
>    *phase* noise; a drifting oscillator gives TDEV *rising* with τ. The flat region from
>    15 to 60 s therefore looks like a measurement artefact, and only the rise past 120 s
>    looks like real wander.
>
> The prime suspect is per-capture frequency estimation: an interpolation bias of 1–2% of
> an FFT bin reproduces the observed floor almost exactly (1% → 8.3 ns, 2% → 16.5 ns at
> τ = 30 s). A second suspect is pickup — the resistive splitter was unshielded and sitting
> close to the host processor.
>
> **Treat the ladder and null-depth tables below as lower bounds on performance, not as
> settled limits.** If the floor is method-limited, every conclusion drawn from it improves.
> Two follow-ups are in progress: a two-channel run on a single-clock instrument, where the
> clock contribution to the differential is structurally zero and the residual *is* the
> measurement floor; and a repeat with the splitter moved away from the host.

*2026-09-08/09, 7.5 hours, 1800 points at 15 s cadence, zero failed. Two RTL-SDR Blog V3s
fed the same comb line at 35.5 MHz through a resistive splitter, so the source's own drift
is common-mode and cancels in the difference. What remains is the two temperature-
compensated oscillators disagreeing — the error the comb has to remove.*

This closes a question that had been open since the crossed-rod design was proposed, and
which was explicitly recorded as "treat the achievable depth as unknown."

## The measurement is valid — the embedded control passed

Four hours in, the source frequency was stepped **+10 ppm for ten minutes**. That is a
common-mode change, so it must appear in the common mode and *not* in the difference:

| | measured | required |
|---|---|---|
| common mode during the step | **+354.5 Hz** | +355 Hz predicted |
| **differential** during the step | **+0.0065 ppm** | must not move; neighbouring scatter is 0.0101 ppm |

The common mode followed to within 0.5 Hz and the differential moved by less than its own
noise. Without this the run would have been a set of numbers with no way to tell whether
the difference was really rejecting the source.

## Result: a floor of about 51 ns, and re-measuring faster does not help

| τ | ADEV | TDEV |
|---|---|---|
| 15 s | 3.97e-9 | 52.7 ns |
| **30 s** | 4.11e-9 | **51.3 ns** |
| 60 s | 5.06e-9 | 53.0 ns |
| 120 s | 7.80e-9 | 69.6 ns |
| 300 s | 1.22e-8 | 103.7 ns |
| 600 s | 1.67e-8 | 124.7 ns |
| 6000 s | 3.16e-8 | 468.3 ns |

The differential wandered from **0.835 ppm to 0.478 ppm** across the night, 0.443 ppm
peak to peak — the disagreement between the two oscillators changed by half its own size.

**TDEV is flat from 15 to 60 s.** That matters more than the number: it means the floor is
*not* correction latency. Measuring the comb more often buys nothing below about 51 ns, so
"re-measure faster" is not a route to improvement — which is the opposite of the
correction-latency budgets recorded for the broadcast rungs, where τ is the whole story.

Above 120 s the curve rises as real oscillator wander takes over, and there the usual
latency logic applies: **holding 100 ns needs re-measurement at least every ~225 s.**

## What that floor costs, by band

The 51 ns is a timing error between the two receivers. Its consequence depends entirely on
what you ask of it.

**For the ambiguity ladder — can the comb carry a rung across two receivers?**

| rung | half-cycle | 51 ns is | verdict |
|---|---|---|---|
| LF 60 kHz | 8333 ns | 0.01× | **safe** |
| LF eLoran 100 kHz | 5000 ns | 0.01× | **safe** |
| AM 600 kHz | 833 ns | 0.06× | **safe** |
| AM top 1.6 MHz | 312 ns | 0.16× | **safe** |
| FM 100 MHz | 5.0 ns | 10× | fails |
| VHF 162 MHz | 3.1 ns | 17× | fails |
| UHF 600 MHz | 0.8 ns | 61× | fails |

**The comb carries the LF and AM rungs across a receiver pair with margin, and cannot carry
FM or above.** Above about 1.6 MHz the ladder has to be climbed *within* one receiver, not
across a pair. That is a real architectural constraint and it was not previously known.

**For steering a null with crossed antennas**, where the achievable depth is set by the
residual phase error:

| | phase error | best null depth |
|---|---|---|
| LF 60 kHz | 1.1° | **34 dB** |
| LF eLoran 100 kHz | 1.8° | **30 dB** |
| MF 530 kHz | 9.7° | 15 dB |
| AM 1 MHz | 18.4° | 10 dB |
| MF 1.7 MHz | 31.2° | 5 dB |

**The crossed LF loopsticks work** — 30–34 dB of steerable null is genuinely useful against
local interference, which is what that pair was for. Crossed rods at AM are marginal at
10 dB, so the AM pair should not be designed around null steering.

## And against the timing budget

Generation 1 targets 10 ns. **The comb cannot equalise two free-running receivers to that**
— it is 5× short, with a floor that faster correction does not move. This does not affect
time transfer over the wire, which is PTP's job, but it does mean **two receivers in one
node cannot be treated as one coherent instrument at the 10 ns level.** Anything needing
that must share a receiver, or share a clock.

## Conditions and housekeeping

- 35.5 MHz comb line, receivers tuned 700 kHz off it (see the trap below), 2 s captures,
  fixed manual gain, comb SNR 72.4–74.3 dB throughout, no ADC clipping.
- CPU temperature spanned 46.3–51.2 °C and correlates with the differential at
  **r = −0.013** — essentially zero. The wander is not tracking the host's temperature, so
  it is the receivers' own thermal environment or intrinsic drift.
- **Zero timing-hardware wedge events in 7.5 hours**, monitored every 15 s by checking for
  all-ones register reads.
- **One frozen-buffer reopen**, caught automatically. Worth its place: see below.

## Two traps that cost real time, both now guarded

**A receiver spur sits at a fixed +300.664 kHz baseband offset, independent of tuning.**
Every earlier measurement in this session used a −300 kHz local-oscillator offset, which
parked the comb line exactly on that spur. It did not matter while the comb was strong, but
once a splitter cost 6 dB the spur won — and produced *bit-identical* frequency readings
from two independent oscillators, which is the tell. Tune so the line of interest is not at
+300.664 kHz baseband.

**A dongle can enumerate, accept every command, and return a frozen buffer.** Writing EEPROM
serial numbers left both in this state: identical data regardless of frequency, gain or
time, including with the local oscillator moved into the middle of the FM broadcast band.
Neither a USB device reset nor a driver unbind/rebind cleared it; **disabling and
re-enabling the hub port did.** The run therefore checksums each capture against the
previous one and reopens the device if they match — which fired once overnight.
