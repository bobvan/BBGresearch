# Watermark timestamping: an introduction

*The lead, 2026-12-17. A summary of what this repository already records, written as a starting point for readers and as
a link target for design notes. Nothing here is new: every number below is quoted from a measurement page linked beside
it, with its conditions there. Two papers on this work were submitted to the ION PTTI 2027 meeting and are the full
account; the repository as they cite it is tagged
[`ptti2027-submission`](https://github.com/bobvan/BBGresearch/tree/ptti2027-submission). Marks: **[M]** measured (page
linked), **[D]** derived.*

## The problem

To use a broadcast signal for time, a clock has to say **when** a feature of that signal (a TV field sync, a seconds tick,
a frame edge) reached its antenna, against GNSS time, to nanoseconds.

An inexpensive software-defined radio cannot do that by itself. A consumer RTL-SDR (a USB dongle, about $40) has no
input for a reference frequency or a pulse per second, does not label its samples with a time, and runs from its own
free-running crystal. Its delay is also not a constant you could look up once: the digital down-converter's delay is a
fixed number of output samples, so it changes with the sample rate, and a receiver that mixes to baseband starts every
capture with a new, arbitrary local-oscillator phase
([`frequency-comb-to-time-comb.md`](frequency-comb-to-time-comb.md) §5).

The conventional answer is **hardware timestamping** in our sense: a receiver such as the Ettus X310 counts samples on an
external 10 MHz and labels them from an external pulse per second, in an FPGA. That works, and costs a receiver with
reference inputs. (In PTP the same words mean a network card stamping packets at the wire. The two are the same idea, a
timestamp taken as close as possible to where the signal arrives, which is why we keep the phrase and define it.)

## The idea

**Put the time reference into the signal instead of into the receiver.** A clock disciplined to GNSS generates a
**timing watermark** and injects it into the antenna cable, just ahead of the receiver. The receiver digitizes the
watermark and the broadcast signal together, in the same samples. Afterwards, software recovers the watermark from those
samples and uses it to give every sample a time.

Two things follow:

- **The receiver needs no reference input, no sample counter and no FPGA.** A $40 dongle will do.
- **Whatever delay the receiver adds after the injection point is common to the signal and the watermark,** so it drops
  out of the signal's timestamp, whatever the sample rate, tune or local-oscillator phase of that capture.

We call this **watermark timestamping**, and we say a signal is *measured* by watermark timestamping, never *corrected* by
the watermark: the watermark is the measurement's reference ([`GLOSSARY.md`](../../GLOSSARY.md), *Watermark
timestamping*; the name is explained in [`timing-watermark-term.md`](../design/timing-watermark-term.md)).

## What the watermark is

Two signals, both from one GNSS-disciplined clock: the PTP hardware clock (PHC) of a network card such as the Intel i210
or i226, driving two of its programmable pins.

| part | what it is | what it gives |
|---|---|---|
| **comb** | a 32 kHz square wave. In the spectrum it is a row of lines every 64 kHz, usable from HF through UHF; in time it has a sharp edge every 15.625 µs | **fine time**: where a comb edge falls among the samples, to a small fraction of a sample, ambiguous by a whole number of edges |
| **PPS** | one pulse per second | **coarse time**: which comb edge is the whole second. It only has to be placed to within half an edge spacing, 7.8 µs |
| **host clock** | the computer's ordinary clock | which second it is |

Fine and coarse time together give the time of one sample; every other sample follows by counting at the rate the comb's
line spacing gives [D]. The method needs the PPS and the comb to keep a fixed, known relationship (one clock makes both),
not to coincide.

**How fine time is read.** A delay shifts the phase of every comb line in proportion to its frequency, so the delay is
the *slope* of line phase against frequency. Summing the lines coherently rebuilds the comb as a train of sharp peaks in
time, and the peak's position is the edge's time; the spacing of the lines sets the ambiguity (15.625 µs) and their span
sets the precision ([`frequency-comb-to-time-comb.md`](frequency-comb-to-time-comb.md) §§2–4, written for a timing
reader new to radio). The same comb lines also give the receiver's sample-rate error, from the straight-line fit of line
frequency against harmonic number (GLOSSARY, *Harmonic fit*).

**Where the PPS can be read.** A single pulse is weak against a broadcast band. It is read at a quiet tune, and at a VHF
or UHF tune it is not resolvable as a time mark, so a clock watching UHF takes coarse time by retuning to a quiet low
frequency every few minutes (GLOSSARY, *Coarse time*).

**The injector.** The hardware that adds the watermark to the antenna path. The current design is passive: a resistor and
capacitor tap per line, values chosen for the band the line observes, joined to the antenna cable at an SMA tee
([`watermark-v1-passive-board.md`](../design/watermark-v1-passive-board.md)).

## What has been measured

The test that matters is whether watermark timestamping recovers the same time as hardware timestamping **on the same
samples**. The X310 allows exactly that: it hardware-timestamps its samples from the GNSS reference, and its samples also
carry the watermark.

- **Fed directly** (comb and PPS through pads straight into the X310, no splitter): **1.91 ns per capture** and **0.62 ns
  in ten-capture means over 90 minutes** at 10 MHz; retuning across 5 to 40 MHz, repeat visits agreed within 1.42 ns;
  three sample rates agreed within 2.8 ns after the receiver's delay model [M]
  ([`2026-11-22`](../measurements/2026-11-22-watermark-against-x310-hardware-timestamps-direct-feed.md)).
- **Through a shared resistive splitter:** about **2 ns within a block** of captures, but **steps of 8 to 16 ns between
  blocks** in the comb's timestamp (the PPS's block means ranged about 3 ns), which fell to about 1 ns with 6 dB of
  padding ahead of the splitter and the second receiver idle [M]
  ([`2026-11-16`](../measurements/2026-11-16-watermark-against-x310-hardware-timestamps.md)). That page also shows a
  100 ns step that was the X310's own time slipping one 10 MHz cycle, from reference connectors later found loose; it is
  not counted in the 8 to 16 ns. So the agreement between
  blocks depends on the network that carries the watermark, and the two must be quoted with their conditions; the
  results do **not** say that watermark timestamping works as well as hardware timestamping in general.
- **On a dongle, through its tuner:** the comb proven present from the RF at 50 to 519 MHz [M]
  ([`2026-10-04`](../measurements/2026-10-04-nano1-watermark-proven-through-the-tuner.md)).
- **A broadcast feature timed against it:** WWV's seconds tick, 0.13 ms per tick at 10 MHz [M]
  ([`2026-11-19`](../measurements/2026-11-19-wwv-seconds-tick-against-the-watermark.md)).

## What can go wrong

The record holds many failures, kept beside the results ([`docs/measurements/README.md`](../measurements/README.md)
indexes the retractions). The ones a newcomer meets first:

- **An armed pin is not a watermark.** The clock can report its pins armed while nothing reaches the receiver; prove the
  comb and the PPS from the received signal before trusting a capture (CLAUDE.md, *RULE 1*).
- **The PPS can pick the wrong comb edge** where it is weak: at 50 MHz on the X310, 3 captures of 30 picked an edge 17
  cells away [M] (2026-11-22 page). Read coarse time where the pulse stands clear.
- **The injection network matters:** splitters and echoes moved the between-block result by 8 to 16 ns (2026-11-16).
- **The comb is a strong signal in every band:** its level has to suit the receiver, and its lines can sit on a wanted
  carrier.
- **The generator is not perfect:** the i210 places its edges on an 8 ns grid, which puts sidebands on the comb lines;
  what that costs is in [`i210-watermark-compromises.md`](../design/i210-watermark-compromises.md).

## Where it is used

- **BBG clocks** timestamp broadcast signals this way, so that clocks with GNSS can measure each transmitter's clock and
  clocks without it can use what was measured ([`README.md`](../../README.md)).
- **Design notes** that build on it: [`direction-finding-with-the-watermark.md`](../design/direction-finding-with-the-watermark.md)
  (parked), [`watermark-generator-renesas-alternative.md`](../design/watermark-generator-renesas-alternative.md) (another
  generator).

## Vocabulary

The terms above are defined in [`GLOSSARY.md`](../../GLOSSARY.md): *timing watermark*, *watermark timestamping*,
*hardware timestamping*, *comb*, *comb edge*, *fine time*, *coarse time*, *PPS*, *injector*, *harmonic fit*.
