# End-to-end floor: two channels, one clock, a real broadcast pilot

*2026-09-09. Signal path built and proven before introducing the cheaper receivers, on the
suggestion that the instrument should be trusted first. Antenna (VHF dipole in a window),
comb and pulse-per-second combined through three Wilkinson dividers into both ports of a
single X310 locked to a GPS-disciplined 10 MHz.*

Because both channels share one clock, the true differential is **zero by construction**.
Whatever is measured is the floor the technique imposes — the penalty of the comb correction
itself, in a case where the right answer is known.

## Result

Target: **ATSC RF 33**, 8VSB pilot at 584.309428 MHz. Nearest comb line 584.506448 MHz.
Eight 4-second captures.

| quantity, ch0 − ch1 | RMS | as timing at 584 MHz over 30 s |
|---|---|---|
| ATSC pilot alone | 11.35 mHz | 0.58 ns |
| comb alone | 6.69 mHz | 0.34 ns |
| **(pilot − comb)** | **12.49 mHz** | **0.64 ns** |

Pilot SNR 53–57 dB, comb SNR 40–46 dB. The pilot is now the dominant term, which is the
right way round: the comb is a clean tone from a local generator, the pilot is a real
broadcast signal.

**0.64 ns is the reference floor** against which the dongle pair will be measured.

## Choosing the channel

With comb and pulse-per-second off, both ports were surveyed across the VHF and UHF pilots:

| RF ch | pilot | ch0 | ch1 | Δ |
|---|---|---|---|---|
| **33** | 584.309 MHz | **51.8 dB** | **52.1 dB** | −0.3 |
| 20 | 506.309 | 45.4 | 47.1 | −1.7 |
| 26 | 542.309 | 31.3 | 30.9 | +0.4 |
| 10 (VHF) | 192.309 | 35.3 | 35.9 | −0.5 |

RF 33 is strongest by 6 dB and sits comfortably inside the Wilkinson passband rather than at
its 500 MHz edge. The two channels agree to 0.3 dB, which says the split is balanced.

Worth noting: **the VHF dipole delivers more at UHF than at VHF** — third-harmonic
resonance, plus dividers that only work above 500 MHz.

## The network has a hole at 200–300 MHz

Comb on/off through the assembled path:

| comb line | ch0 | ch1 | |
|---|---|---|---|
| 60.5 MHz | +33.3 dB | +33.6 dB | passes |
| 100.5 MHz | +34.7 | +36.6 | passes |
| **200.5 MHz** | **+0.9** | **+0.4** | **blocked** |
| 300.5 MHz | −3.0 | −8.5 | **blocked** |
| 400.5 MHz | +36.0 | +34.9 | passes |
| 584.5 MHz | +24.8 | +26.9 | passes |

Presumably an out-of-band artefact of the dividers' quarter-wave sections. Irrelevant at the
chosen frequency, but it would have silently ruined a VHF measurement — which is the
argument for proving the path before trusting any result taken through it.

## Three traps, all of which produced plausible wrong numbers

**The comb line is not at its nominal frequency.** The timing hardware's oscillator was
free-running at **+11 ppm**, putting the 584.5 MHz line 6.4 kHz off nominal. A ±5 kHz search
window missed it entirely and locked onto noise, reporting a comb signal-to-noise of 18 dB
where the truth was 45 dB. The first conclusion drawn — "the comb is not getting through the
network, reduce its attenuation" — was wrong, and reducing the attenuation by 20 dB changed
nothing because the search was in the wrong place.

**A multi-channel stream must be started on a timestamp, not immediately.** Building a fresh
streamer per capture and starting it with `stream_now` gives data that looks fine for a
strong signal but is not sample-aligned across channels. The library refuses this
outright once asked properly, which is how it was found.

**Window width is a measurement parameter, not a detail.** Widening the search to ±20 kHz to
catch the offset comb also widened it for the pilot, where ATSC data sidebands sit
immediately above the pilot. That alone moved the result from 1.63 ns to 0.64 ns. The
windows now differ per signal: ±2 kHz for the pilot, ±20 kHz for the comb.

## Open

- **The comb desenses the pilot by 4.4 dB** at 20 dB of attenuation (pilot 39.0 dB with the
  comb off, 34.6 dB with it on). 25–30 dB is probably the optimum; not yet swept.
- **The instrument's control path is unreliable** — repeated `poke32` timeouts, firmware
  communication failures, and one `OpTimeout` that killed a run. Workable only by keeping
  control operations sparse: read the device clock once and extrapolate locally rather than
  polling per capture.
- The pulse-per-second contributes nothing at this frequency — its edges roll off far below
  584 MHz. It is not needed for a differential measurement, only for absolute anchoring, and
  should be checked in a separate capture at low frequency.
