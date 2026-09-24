# Phase 1: what the X310 + LFRX produces into a 50 Ω terminator

**Date:** 2026-09-24 · **Receiver:** X310 serial F4A668, FW 6.1, FPGA 39.3 (`8e780be`), **LFRX
on RF B**, `ID: LF RX (0x630f)` · **Input:** 50 Ω terminator, antenna A · **Rate:** 12.5 MS/s,
tiled · **Reference:** `clock_source` and `time_source` **asserted** `external`,
`ref_locked=true` · **Confidence:** measured

This is Phase 1 of the formal bottom-up calibration — the baseline that makes every later
feature attributable. It immediately earned its place: it found a modulated carrier 47 Hz from
10 MHz that would otherwise have been attributed to the watermark.

## Phase 0 gate: passed, with two corrections to the protocol

`ID: LF RX (0x630f)` — the genuine Ettus identifier, neither blank nor mismatched, which
settles the MicroEmbedded provenance question the protocol raised. Captures are clean with no
overflows, no timestamp gaps, and `t0` present, so the timestamped path works.

| protocol said | hardware says |
|---|---|
| "~30 MHz analog LPF" | **±32 MHz, bandwidth 64 MHz** — corner is 32 |
| "the LFRX has NO gain" | **`gain 6.0 of 6.0 dB`**, contradicting the probe's `Gain Elements: None` |

The reference is **asserted, not inferred** — `x310cap` refuses on a silent clock-source
failure rather than trusting `ref_locked`, which reads `true` on the internal TCXO too
(`x310-clock-source-not-set`, the +1.35 ppm trap).

## Phase 0 step 3 answered: no LNA is required

The protocol flagged this as a genuine unknown — "if the terminator scan floor is
ADC-quantisation-limited, an LNA is required and that is itself a finding."

**The floor moves −145.7 → −151.5 dBFS/bin across a 6 dB gain step**, i.e. it *tracks the
gain*. A quantisation-limited floor would not move at all. So the receiver is
**input-noise-limited**, and by the protocol's own criterion **no LNA is needed.**

Every catalogued feature tracks the gain too (median **+6.10 dB** for a 6 dB step, n=15), so
all of them enter **at or before the gain stage**. Note this does *not* mean "external": with a
terminator fitted there is no outside, so it means they couple into the front end rather than
being generated in the ADC or DDC.

## The catalogue

| absolute frequency | level | note |
|---|---|---|
| 24.993893 MHz | −95.3 dBFS | strongest; non-integer; reproduces across tiles |
| 0.599498 MHz | −97.1 | |
| 30.000005 MHz | −98.7 | |
| **9.999999 MHz** | −100.4 | **exact to 33 mHz** — coherent with the X310's own reference |
| 19.999992 MHz | −101.1 | **−7.7 Hz**, stable and real across three independent tile centres |
| 32.000000 MHz | −108.0 | **exact to 0.006 Hz** |
| 23.999998 MHz | −109.1 | **exact to 0.03 Hz** |
| 12.4947, 15.0028, 10.9897, 24.0058 MHz | −111 to −116 | |

24 and 32 MHz being exact to hundredths of a hertz means they are **coherent with the
reference** — internal clock harmonics. 20 MHz at a stable −7.7 Hz is *not* coherent, and is
therefore a separate source.

**The 0–8 MHz tile remains CAPPED at both gains** — more than 200 features above floor+20 dB.
That region is dense and needs a higher margin; the catalogue there is incomplete.

## The 10 MHz neighbourhood: a modulated carrier, and an attributed confound

10 MHz matters more than the rest: it is where WWV sits and where most comb work has been done.

**Two independent 10 MHz sources exist on this bench** (Bob): the GNSSDO+ that the X310 locks
to, and a **Geppetto Electronics GPSDO** feeding TICC #4's reference, wired deliberately
independent. A leak from the source the X310 is *locked to* must appear at exactly zero offset
by construction; a leak from the independent one appears at its own offset.

Switching the Geppetto off separates them:

| | Geppetto ON | Geppetto OFF |
|---|---|---|
| line near 10 MHz | −7.56 / +2.84 / +2.67 Hz, **spread 10.40 Hz** | +0.007 / −0.026 / −0.015 Hz, **spread 0.033 Hz** |

**So the wanderer was the Geppetto.** With it running there were two lines within a few Hz of
10 MHz — unresolvable in a 0.5 s capture, so the estimator returned a wandering blend. With it
off, one line remains at **exactly 10.000000 MHz to 33 mHz**: the GNSSDO+ path, coherent with
the X310's own clock.

**And a modulated carrier survives, which is not the Geppetto:**

```
carrier   9 999 953 Hz          = 10 MHz - 47 Hz
sidebands +-2818 Hz (3rd order), +-3757 Hz (4th), +1831 Hz (2nd, one pass)
       => modulation ~939 Hz, visible to at least 4th order
```

Both sideband pairs give the same centre independently: (−3804.1 + 3710.1)/2 = **−46.96 Hz**
and (−2864.7 + 2770.9)/2 = **−47.04 Hz**. Unexplained. With the Geppetto off the individual
sidebands wander ~8 Hz while their midpoint holds to 0.1 Hz, so the *modulation frequency*
drifts ~0.2% — also unexplained, and stated rather than theorised.

**This is what a baseline is for.** A −100 dBFS modulated carrier 47 Hz from 10 MHz, on a
terminated input, would sit underneath every 10 MHz comb or WWV measurement on this receiver
and would previously have been attributed to the watermark.

## Two errors of mine in the measurement, both in the instrument rather than the bench

1. **The first "10 MHz is 10 Hz low" was my estimator.** `combrun.peak_at` was given a ±6 kHz
   search window, and the neighbourhood contains features 3.8 kHz apart — so it locked onto
   whichever was momentarily stronger and the absolute frequency jumped 14 Hz between tile
   centres. Caught by measuring the same feature from three centres: 24 MHz agreed to 0.038 Hz
   and 20 MHz to 0.31 Hz, while 10 MHz spread 14.44 Hz. **Consistency across tile centres is
   the test for whether an absolute frequency is real or a tuning artefact**, and it costs
   nothing.
2. **A neighbourhood scan returned ZERO features from a neighbourhood that demonstrably has
   several**, because `zp_spectrum` returns **magnitude** (`P = np.abs(X)`) and a power-law
   threshold was applied to it. `10**(25/10)` on a magnitude is a **50 dB** gate, which
   silently excluded a 41 dB line. A threshold that is wrong by a factor of two in dB produces
   an empty result that looks like a clean negative.

## Four faults in `tools/rxbaseline.py` found by its own first run

* the DC spike's skirt was catalogued as **176 separate features** and saturated the
  200-feature cap on the lowest tile, so that tile returned incomplete while looking busy;
* features were accepted to **0.48× the rate**, inside the decimation rolloff, where the level
  is attenuated by an unrecorded amount and is not comparable with the same feature seen
  mid-band in the neighbouring tile;
* the gain verdict printed "EXTERNAL", meaningless with a terminator fitted;
* a real-input board gives a **Hermitian** spectrum, so negative absolute frequencies are
  images of their positive twins, not separate features.

The rate is **hard-capped at 12.5 MS/s** in the tool, which refuses above it — not for packet
loss, but because MadHat's `macb` driver kills the link and the documented recovery is an
`ip link` bounce, which silently kills `ts2phc` for every agent. The failure path forces the
prohibited action, so it is a safety rule.

## Open

- The **24.9939 MHz** feature — strongest in the catalogue, non-integer, unidentified.
- The **939 Hz modulation** on the 9,999,953 Hz carrier, and why its rate drifts 0.2%.
- The **0–8 MHz tile**, still capped.
- **Antenna B**, which showed a 26 dB higher ADC peak than A in the Phase 0 check, so the two
  inputs are not equivalent and B needs its own catalogue.
