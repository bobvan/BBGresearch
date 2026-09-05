# Design record

Decisions and the reasoning behind them. A decision without its reasoning cannot be
revisited safely later, so each entry records *why*, and what would have to change for the
answer to change.

| Document | Covers |
|---|---|
| [flight-procedure.md](flight-procedure.md) | Calibrating a clock outdoors and carrying it into a building without sky view |

## Decisions settled so far

**Generation 1 targets 10 ns, over PTP.** It is hard to do better than 10 ns with PTP, so
10 ns is the target, and the oscillator class should track the wire-transfer technology
rather than being chosen independently. White Rabbit gives well sub-nanosecond transfer but
needs fibre and an FPGA, so it is explicitly out of scope for the first generation.

**The oscillator is chosen by the AM rung, and only by the AM rung.** Allowed average
fractional frequency error over a flight is simply tolerance ÷ duration. At 60 minutes the
VHF rung needs 8.6e−13 — unreachable by any oven that could be carried — while the AM rung
needs 2.3e−10, which an OCXO meets and a TCXO misses by about 100×. So: **oven on any clock
that will be carried, temperature-compensated crystal on one that will not.** This does not
contradict the 10 ns target above; holdover during a flight and accuracy while locked are
different requirements.

**The comb is local metrology, not a time source.** Its job is to tie a receiver's sample
stream to the node's timebase. It is free-running by design, and nothing about it needs to
be traceable.

**Sky view and network contribution are independent properties.** Whether a clock is sited
expecting sky view is a consequence of location and fitted hardware; whether it contributes
observations is a policy choice by its owner. Every combination is legitimate, and
conflating the two produced a design error early on.

**Untuned, not resonant, at low frequency.** Group delay through a second-order bandpass is
2Q/ω₀, so a fractional resonance shift ε produces 2Qε radians of phase. A Q of 200 turns
ordinary component drift into roughly 106 ns of timing error — which would consume the whole
budget of a rung whose purpose is a ~100 ns bootstrap. See
[../reference/vlf-loopstick-guide.md](../reference/vlf-loopstick-guide.md).

**Weak signals carry the positioning value.** Co-sited high-power transmitters give
singular geometry no matter how strong they are; the dilution of precision comes entirely
from scattered low-power sites.
