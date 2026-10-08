# A cheap broadband noise source: one of its two outcomes is uninformative

**Date:** 2026-09-24 · **Instrument:** BG7TBL-style broadband noise source (diode + amplifier,
switchable), the common AliExpress unit · **Chain:** source → 13 dB pad → tinySA Ultra ·
**Confidence:** measured, with the attribution limit stated

A flat broadband input is the textbook way to measure a receiver's or a chain's frequency
response. This note records what an **uncalibrated** source can and cannot establish, because
the distinction decides whether the measurement is worth making before you make it.

## The asymmetry: only one outcome tells you anything

The measurement is not the chain's response. It is

```
(source flatness) x (pad) x (cable) x (analyser response)
```

A resistive pad is flat to GHz and the analyser is internally level-calibrated, so the shape is
dominated by **the source's own flatness**, which for these units is not specified and not
calibrated. Therefore:

| outcome | what it establishes |
|---|---|
| **FLAT** | the chain's contribution is bounded — it cannot be responsible for more than the observed flatness |
| **SLOPED** | **nothing** — the slope is unattributable between the source and the chain |

**Register which outcome you are hoping for before running it.** The informative branch is the
null one, which is the opposite of the usual intuition, and a sloped result invites the reader
to attribute it to the chain because that is the thing they were trying to measure.

## Measured, 1–200 MHz through a 13 dB pad

| band | median | sd |
|---|---|---|
| 1–10 MHz | −26.8 dBm | **6.09 dB** |
| 10–25 | −41.7 | 2.57 |
| 25–50 | −46.1 | 1.26 |
| 50–100 | −48.6 | 1.34 |
| 100–150 | −50.3 | 1.14 |
| 150–200 | −51.1 | 1.34 |

**Slope 6–100 MHz: −12.8 dB/decade** (repeated at a different analyser attenuation: −12.7, so
not an analyser compression artefact). That is **sloped**, hence uninformative for attribution —
and it is large: three times the 4 dB/decade effect it was brought in to resolve. An
uncalibrated source's own rolloff can therefore *exceed* the quantity under test, which is the
practical reason the null branch is the only useful one.

## What it does establish, and it is worth having

**No notches or suckouts.** Above 25 MHz the within-band scatter is 1.1–1.7 dB, so the chain has
no resonance or trap that could fake a slope in a comb measurement. That is a real negative
result with a real bound, and it needed a broadband input — no comb measurement can give it,
because a comb only samples its own harmonics.

**Where the band is rough, it says so.** The 1–10 MHz scatter of 6.09 dB is 4× the rest.
Plausibly AM-broadcast pickup on the cable rather than source structure, but either way it flags
the decade where a response measurement on this chain is least trustworthy.

## Two practical cautions

**It is a continuum, so it cannot attribute a discrete feature.** A birdie, a reference leak or a
modulated carrier has line structure; broadband noise has none. Anything hunting a specific
carrier needs a different instrument — for us, the receiver itself against a terminator.

**Source ≠ bridge.** A noise *source* is a broadband generator and is the instrument described
here. A noise *bridge* is an impedance-nulling instrument for antenna/network R+jX; the noise
generator inside one can be tapped as a rough source, but its bridge function is not a
response-calibration tool. Confirm from the unit's markings — they are easy to conflate by name.

## The cheaper alternative that answered the same question

The question this was brought in for — is a comb's 24 dB/decade envelope the comb or the
chain? — was settled without it, by **measuring the same comb on two receivers with different
front ends**: an X310/LFRX gave −24.9 dB/decade over n = 195–351 and a tinySA Ultra gave −24.0
over n = 195–3125. Two instruments sharing nothing downstream of the pad, agreeing to
0.9 dB/decade, puts the slope in the signal rather than in either receiver.

**So prefer two instruments over one uncalibrated reference where the quantity is a ratio or a
slope.** A slope measured the same way by two different front ends is attributable; a slope
measured once against an uncalibrated source is not. The noise source remains the right tool for
the notch question, which no comb can answer.

## 2026-10-06: the source's own spectrum, now separable (TimeHat, tinySA characterised the day before)

Source → pad A (30.00 dB) → 10 dB (10.11) → tinySA, RBW 100 kHz, attenuator 0, 1–1000 MHz in 50 MHz × 401-point chunks; read source
ON and OFF (`~/combprove/noisescan-*.json`, TimeHat). ON sits **20–36 dB above the tinySA's own floor** at every band, so floor
subtraction changes nothing. Corrected for the tinySA's response (the clean 1.25 MHz PEROUT ladder,
`2026-10-05-tinysa-shape-from-a-1mhz-perout-square.md`), relative to 1–50 MHz:

| MHz | 75 | 125 | 175 | 275 | 375 | 475 | 575 | 675 | 775 | 875 | 975 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| source (dB) | −4.4 | −5.9 | −7.4 | −8.5 | −10.7 | −11.1 | −11.9 | −11.2 | −11.0 | −8.2 | −5.2 |

- **≈ −9 dB/decade from 75 to 425 MHz** (where the tinySA is flat to ~±1 dB) — gentler than the −12.8 dB/decade of 09-24 through a
  different chain. Density at the tinySA ≈ −122 dBm/Hz at 300 MHz (±2 dB detector convention), i.e. ≈ −82 dBm/Hz at the source.
- **A discrete −37 dBm tone at 2.25 MHz** (29 dB over that chunk's median; −93 dBm with the source OFF) — the source's own,
  plausibly its switching regulator. Matters for HF receivers only.
- **The apparent RISE above 700 MHz is not the source.** A noise diode does not rise; the likelier reading is that part of the
  PEROUT ladder's roll-off above 450 MHz was the PEROUT's edge rate, not the tinySA, so correcting for it over-corrects. Two sources
  now bound the tinySA's roll-off at 1 GHz between ≈ −3 dB (source flat above 500 MHz) and −9 dB (all of it the tinySA). **Working
  trust: tinySA absolute ±1 dB below 450 MHz, ±3 dB from 450 MHz to 1 GHz.**
- The "uncalibrated, notch check only" verdict above is relaxed: below 450 MHz the source's shape is now KNOWN to ~±1 dB. Within any
  2 MHz capture its slope is < 0.1 dB, so it is a flat source for an SDR's passband shape.
