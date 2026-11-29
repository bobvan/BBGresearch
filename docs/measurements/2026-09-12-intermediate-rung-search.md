# Looking for a rung between the comb and a VHF carrier — and not finding one

**2026-09-12.** The VHF three-way failed because the comb's epoch jitter (~8 ns through a
tuner) exceeds one period of the 192 MHz ATSC pilot (5.20 ns). A rung between them needs a
**stable carrier whose period is comfortably longer than 8 ns**, i.e. below roughly 60 MHz,
and above the comb. Two candidates were available in this market. Neither works.

## FM: a carrier exists, but it is not a line

The FM band does carry residual carriers — 47 channels with signal, strongest **99.9 MHz at
39.5 dB**, period 10.01 ns. That already qualifies our earlier note that the FM residual
carrier is unusable, which was single-receiver absolute work; a differential across one
splitter is a different question because the transmitter's wander is common-mode.

It still fails, for a sharper reason. Running the three-way on it, the two receivers —
looking at **the same signal, in the same 100 ms window** — disagreed about where the carrier
was by 500 Hz to 2.5 kHz:

```
rep0  X310 -763.5 Hz   RTL  -263.7 Hz
rep1  X310 +906.3 Hz   RTL +3441.0 Hz
rep3  X310 -1802.2 Hz  RTL +1113.0 Hz
```

An FM carrier's instantaneous frequency **is** the programme audio. The "residual carrier" is
an artefact of momentarily light modulation, not a continuous line, so its apparent position
moves and two receivers pick different spectral features. A 2.5 kHz disagreement over a
100 ms window is ~785 radians — the phase comparison is meaningless, and no amount of
averaging repairs it.

**A rung must be a genuine continuous carrier, not merely a peak in a spectrum.**

## Low-VHF ATSC: the right kind of signal, but not on the air here

An 8VSB pilot *is* a continuous carrier, and on RF 2–6 (54–88 MHz) its period is 12–18 ns —
exactly the range wanted. Surveyed all five:

| RF | pilot | SNR | offset from nominal | verdict |
|---|---|---|---|---|
| 2 | 54.309441 MHz | 24.5 dB | −3793 Hz | not a pilot |
| 3 | 60.309441 MHz | 13.1 dB | +1237 Hz | not a pilot |
| 4 | 66.309441 MHz | 10.8 dB | −1541 Hz | not a pilot |
| 5 | 76.309441 MHz | 13.7 dB | +2017 Hz | not a pilot |
| 6 | 82.309441 MHz | 18.1 dB | +1302 Hz | not a pilot |

Offsets of 1.2–3.8 kHz are tens of ppm, far outside what an ATSC transmitter is permitted,
and RF 2's reading moved from −2116 Hz to −3793 Hz between two runs. These are noise peaks
inside the search window, not pilots. That is what the US repack left behind: RF 2–6 are
largely vacated.

## Consequence

**There is no local broadcast rung between the comb and 192 MHz.** The gap has to be closed
another way:

1. **Improve the comb's epoch** — 4.4 ns in direct sampling against 8.1 ns through a tuner
   says most of the loss is the tuner, and that is our own signal path to attack. Getting
   below 2.6 ns would resolve the ATSC pilot directly and remove the need for a rung at all.
2. **Stay where the periods are long.** At 10 MHz the period is 100 ns against 5.43 ns *(5.69 as first computed on an incomplete log; corrected 2026-11-05, `2026-09-12-overnight-three-way-multifrequency.md`)* of
   agreement — twenty times the margin. Absolute-time work belongs down there; VHF is for
   frequency, where it already closes to +0.0002 Hz.
3. **A rung we generate ourselves.** Nothing requires the middle rung to be a broadcast
   signal; a second injected tone at a chosen frequency would do the same job with none of
   the availability risk.

Option 1 is the one worth attacking first, because it is entirely within our own hardware.
