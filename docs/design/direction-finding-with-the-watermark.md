# Direction finding with the watermark (PARKED until after PTTI)

**Status: ideas and reasoning, nothing built or measured.** Bob, 2026-12-13: *"the direction finding ideas should wait
until after PTTI. We should write them up so we don't lose them, but set them aside nonetheless."* The ideas are Bob's
(2026-12-11 and 12-12); the reasoning is the lead's replies of those days, collected here by Hardy on 2026-12-17 with two
hardware notes added. Marks: **[M]** measured elsewhere in the record, **[D]** derived, **[A]** assumed.

*The technique itself is introduced in [`watermark-timestamping-introduction.md`](../reference/watermark-timestamping-introduction.md).*

## The question

Can the watermark make several cheap, independently clocked receivers (RTL-SDR dongles) **coherent** enough to measure
the direction a signal arrives from, at a fraction of the cost of single-clock multichannel receivers (KrakenSDR, the
Dragon Labs CR-8)? And with eight dongles streaming, how quickly could a heading be computed? Bob noted that direction
finding is the dominant intended use of such hardware.

## Three forms of the idea

1. **Cable injection (12-11).** One comb injected into every receiver through a harness of carefully matched lengths.
2. **A radiated watermark on a car roof (12-12).** Four whips near the corners of a roof, at roughly known positions and
   on feedlines of different lengths, and a central whip **radiating** the watermark. A calibration phase uses the
   watermark heard at each antenna, plus broadcast signals, to learn the array; after that, tune to a signal and compute
   a heading in real time.
3. **The comb from a Pi's own pins (12-12).** Direction finding needs no GNSS time, so a free-running square wave from a
   Pi clock pin could serve as the reference.

## Why it could work [D]

- Direction finding needs each antenna's **carrier phase relative to the others**, to a few degrees. Each dongle adds its
  own drifting oscillator phase and sample timing.
- Single-clock designs remove that by construction and calibrate the rest with a switched noise source. The watermark
  leaves each dongle on its own crystal and puts one comb into all of them: in each capture the comb line nearest the
  signal carries that dongle's oscillator phase and timing at that instant. Subtract it, and the channel-to-channel
  phase that remains is the signal's. Calibration is continuous, in band, and survives retuning.
- The watermark proofs' DISCRIMINANT (on-grid median minus mid-grid median, a contrast, not a line's SNR) runs +22 to
  +42 dB [M, MadHat, 2026-12-16]. The per-line SNR in a direction-finding integration window is not measured [A]; IF it
  is 30 dB or more, a line's phase is good to about a degree [D]. The comb's own flaws (edge asymmetry, sidebands) are
  common to every channel and cancel.
- **The radiated form cancels more:** each dongle hears the watermark through its own antenna, feedline and tuner, the
  path the wanted signal takes, so oscillator, feedline length and receiver delay cancel together. What remains per
  antenna is one fixed geometric term, the path from the central whip to that antenna.
- **The Pi-pin form is easier than BBG timing:** no discipline, no PPS, no known timing; the comb only has to be the same
  signal in every channel, so frequency error and slow drift cancel.

## What would have to be shown

- **Independent crystals rotate the channels' phases against each other at hundreds of hertz.** Whether the comb tracks
  that through the tuners' phase noise is **the main unknown**.
- **Cable form:** the harness must be equal and stable to about 10 ps, about 2 mm of cable, at 400 MHz.
- **Radiated form, calibration:** the watermark alone cannot give distances (feedline, receiver and path lump together);
  it does not need to, since only the whip-to-antenna term matters. One transmitter in one direction gives position only
  along that bearing: use three or more transmitters in different directions, or **one transmitter while driving a slow
  circle** with GPS heading. Better still, skip the geometry model: with whips in each other's near field and a roof
  that is not an ideal ground plane, measure each antenna's total phase offset against bearing directly in that circle.
- **Pi-pin form:** it must be a hardware clock output (GPCLK, PWM, or the RP1 PIO), never a software-toggled pin, and its
  edge jitter must stay well under the RF period. Line strength lost at 400 MHz [D]: 100 ps rms → 0.3 dB, 300 ps → about
  2.5 dB, 1 ns → about 27 dB. Use integer division (fractional modes dither the edges deliberately). No jitter figure for
  a Pi 5 clock pin is in our record.

## Limits

- **Radiating a comb is an intentional emission in every band.** The power needed at under a meter is tiny, but it needs
  a regulatory look before anyone builds it; injecting at each antenna's base by cable avoids it and loses the
  feedline cancellation. *Hardy, 2026-12-17:* the record now holds a measured example of how far a small radiator
  reaches. The X310's own broadband noise, leaving through its receive port and out along the 1.14 m VHF dipole's feed
  (radiated by the dipole is the likely mechanism [D]; conduction along the coax shield gives the same A/B), raised
  the floor of a dongle on a separate antenna system at FoB0 near 162 MHz: about 72 % of a 7 dB rise came by that route [M, Survey,
  2026-12-16/17, `madhat-research-host`]. A deliberately radiated comb will reach neighboring receivers the same way.
- **Ambiguity at UHF.** A roof is about a meter across: fine at VHF (3 m wavelength), but above about 150 MHz four
  antennas more than half a wavelength apart leave ambiguous bearings.
- **Multipath off the vehicle** typically limits vehicle direction finders to several degrees, whatever the electronics.
- **A strong comb beside 8-bit converters can desensitize them.** Measured at FoB0: below about 3 MHz the comb is about
  87 % of a dongle's floor power, so its level sets the receiver's sensitivity there (CLAUDE.md, the "set the comb
  LEVEL" row).
- **The output is relative to the vehicle;** absolute bearing needs its heading.

## Latency, eight dongles streaming [D]

Roughly **30 to 150 ms** from arrival to heading looks achievable: USB buffering 3 to 55 ms per dongle; an integration
window of 10 to 100 ms set by signal strength (the comb phase comes from the same window); a few ms of computation on a
Pi 5. Our current pipeline is file-based and nowhere near this: it would need streaming through shared memory. Eight
dongles need about 2.4 A, more than a Pi 5's 1.6 A USB budget, so a powered hub [D from `pi5-usb-current-budget`].

## Two bench tests for FoB0, after PTTI

1. **Phase through two dongles:** two dongles, one comb, one signal generator through a splitter with a **known cable
   difference** on one arm. If the recovered phase difference matches the cable at several tunes, the core idea holds.
2. **A Pi clock pin as the comb:** one Pi clock pin at 32 kHz through a V1 RC tap into a dongle; run the standard comb
   check at 100 and 400 MHz and compare line strength with the network card's comb. *Hardy:* the PIO program in
   `tools/pio_watermark/` already makes a free-running 32 kHz comb on a 5 ns grid (simulated only), so it can stand in
   for, or be compared against, a GPCLK pin in the same afternoon.

## Where it fits

This is the positioning side of BBG, not timing, and it is parked. Related: `watermark-experiments-beyond-the-i210.md`
(the FoB0 plan), `tools/pio_watermark/README.md`.
