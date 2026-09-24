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

# Phase 2: the asymmetry is a fixed TIME, not a fixed duty fraction

**Date:** 2026-09-24 · **Chain:** SDP1 → 13 dB pad → LFRX RX A, no combiner, no antenna, no
PPS · **Receiver:** X310/LFRX, reference asserted external, 12.5 MS/s (decimation 16, three
halfbands) · **Confidence:** measured

## The correction that makes everything else fall into place

Every earlier statement of the model here and in the Cloud-IQ work read *"a duty error requires
the even/odd ratio to scale with harmonic number n."* **That is the wrong variable.** Writing the
duty error as `e = δ/T` for an absolute edge offset δ and period T:

```
tan(pi * n * e) = tan(pi * n * delta / T) = tan(pi * delta * f_n)
```

The ratio depends on the harmonic's **frequency** and on the **absolute edge offset in seconds**
— not on n independently. At a single comb frequency f ∝ n, so the two parametrisations are
identical and nothing earlier is invalidated by this. **Across comb frequencies they separate**,
and that separation is the measurement.

## Two comb frequencies, same band, same pad, same receiver

The 32 kHz baseline first reproduced across a disconnect and reconnect of the cable — ADC peak
0.57282 → 0.57308, split +43.44 → +43.27 dB. **0.17 dB**, so the reconnection is not a confound.
(Worth contrasting with the earlier pad result: swapping *different pad units* of nominally the
same value moved things 1.3–2.5 dB, while re-mating *the same part* reproduces to 0.17 dB.)

| comb | harmonics | ODD median | EVEN median | split |
|---|---|---|---|---|
| 32 kHz | n = 40…351 | −57.88 dBFS | −101.14 | +43.27 dB |
| 8 kHz | n = 157…1406 | −69.95 | −113.93 | +43.98 dB |

**Four times the harmonic number and the split does not move.** A fixed duty *fraction* requires
it to fall 20log10(4) = 12.04 dB. Pooled across both settings, the split fits **frequency** with
a 1.28 dB residual and **harmonic number** with 3.82 dB — so frequency is the variable, which is
what the corrected model says.

## δ, and it is constant

| comb | band MHz | δ (ps) | sd | e (ppm) |
|---|---|---|---|---|
| 32 | 1.2–3.0 | **609.0** | 109.6 | 19.49 |
| 32 | 3.0–6.0 | 397.0 | 38.6 | 12.71 |
| 32 | 6.0–9.0 | 335.4 | 16.1 | 10.73 |
| 32 | 9.0–11.3 | 319.1 | 12.8 | 10.21 |
| 8 | 1.2–3.0 | 323.1 | 22.5 | 2.59 |
| 8 | 3.0–6.0 | 319.1 | 20.4 | 2.55 |
| 8 | 6.0–9.0 | 324.5 | 23.3 | 2.60 |
| 8 | 9.0–11.3 | 338.0 | 79.5 | 2.70 |

**At 8 kHz: δ = 325.7 ± 43.0 ps (13%), δ ~ f^+0.014 across a 9× frequency range.** Essentially
constant. Cross-comb median ratio **0.89**, where a fixed *time* requires 1.00 and a fixed *duty
fraction* requires 0.25.

So the generator has a **fixed absolute edge asymmetry of ≈ 320 ps** — physically sensible, since
a propagation-delay difference between rising and falling edges is a time, not a fraction of a
period.

### Consequence: "duty error in ppm" was never a comparable quantity

`e = δ · f_comb`, so the *same* physical defect reports a different ppm at every comb frequency —
2.6 ppm at 8 kHz and 10.2 ppm at 32 kHz for one 320 ps offset. **Report picoseconds.** The
14 / 238 / 8.9 ppm figures that generated a day of argument were only comparable to the extent
they shared a comb frequency, and none of them recorded δ.

## The residual, and it tracks harmonic number after all

Both settings agree on δ ≈ 320 ps **above ~6 MHz**. The 32 kHz excess is confined to 1.2–3 MHz,
which is n = 40–90 *there*; 8 kHz never samples n below 157 and shows no excess at the same
frequencies. So the excess follows **low harmonic number, not low frequency** — the same shape as
the Cloud-IQ's 2 MHz / n=63 anomaly, which is now placed rather than merely repeated.

Tested directly by moving low n to *high* frequency with a 100 kHz comb (n = 13…112 in the same
band). Result recorded in the commit that follows.

## What the comb is, measured

- **Line positions exact** — odd family offsets sd 0.0196 Hz, fitted slope −0.00322 ppm across
  the band. The PHC comb (ts2phc-steered) and the GNSSDO+ reference (via the X310) agree to
  **3.2 ppb through entirely separate GNSS paths.**
- **Odd harmonics only**, split +43 dB, so 50% duty gives 64 kHz spacing — verified, not assumed.
- **Odd envelope 1/f to 0.41 dB/decade** below n≈200, steepening to ~24 dB/decade above. The
  steepening is in the *signal*: a tinySA Ultra gives −24.0 dB/decade over n = 195…3125 against
  the X310's −24.9 over n = 195…351, two front ends sharing nothing downstream of the pad.

# Phase 3: the PPS, and the LFRX does not reach DC

**Date:** 2026-09-24 · **Chain:** SDP0 → 13 dB pad → LFRX RX A, SDP1 physically disconnected,
RX B terminated · **Confidence:** measured

## The LFRX is 30 Hz – 32 MHz, not DC – 30 MHz

A 500 ms level from SDP0 arrives as a ~5.9 ms pulse whose two edges are exactly **500.000000 ms**
apart. The 500 ms spacing is SDP0's own 50/50 signature, so this is the injected PPS, not
something else — and only a high-pass turns a level into a pulse. Neither a 13 dB resistive pad
nor short coax can produce milliseconds, so it is the board.

Fitting `A·exp(−t/τ)` to the decay after each edge, over the 80%→5% region:

```
tau = 5.242 +- 0.001 ms   (n = 12 edges)      high-pass corner 30.36 Hz
fit residual 0.0011 (positive edges) / 0.0130 (negative edges), in log space
```

**So the LFRX's usable range is 30 Hz – 32 MHz.** Ettus specify "DC – 30 MHz"; it does not reach
DC. For a 50 Ω source that τ would need 105 µF, so the coupling is into a high impedance —
~0.1 µF into ~50 kΩ, consistent with the board's differential-amplifier input.

### What this changes about Phase 3

**The LFRX is the wrong receiver for the PPS's low-frequency SPECTRUM and the right one for its
TIMING.** A 1 Hz pulse's first ten harmonics are all below 30 Hz and therefore attenuated, so
`pps_parity_db` — which scores the odd/even split of the first ~12 harmonics of 1 Hz — is
measuring suppressed content on this board. A 30 Hz high-pass leaves **edge timing untouched**
(it removes the plateau, not the transition), which is why the temporal measurement below is
clean to sub-sample repeatability.

Nothing in the comb work is affected: every comb measurement is above 1 MHz, five decades clear
of the corner.

One asymmetry left unexplained: positive and negative transients share τ to 0.001 ms but their
fit residuals differ 12-fold (0.0011 vs 0.0130). Noted, not interpreted.

## Absolute edge timing, and the 24 µs was the DDC

The X310's time was aligned with `set_time_next_pps` and **verified** —
`get_time_last_pps() = 0.000000000` — because `stale-time-latch` records an 8.6 µs error from an
alignment that was latched once and then trusted. `x310cap` sets the time *source* but never the
*time*, so an unaligned run's "position in the second" is meaningless; only its repeatability is.

The edge then sits **24.2–24.9 µs** into the second at 1 MS/s. That is not a delay:

| rate | decimation | offset | in output samples |
|---|---|---|---|
| 1.0 MS/s | 200 | +24.24 µs | 24.24 |
| 12.5 MS/s | 16 | +1.99 µs | 24.94 |
| 12.5 MS/s, gain 0 | 16 | +1.98 µs | 24.81 |

**A fixed number of output samples, not a fixed time** — so it is the DDC's group delay, which
UHD's timestamps do not correct for. Consistent with the record's 23.212 output samples
(`rf-path-delay-measured`) and 23.361 (`basicrx-two-rate`). Level-independent: halving the gain
moved it 0.13 samples.

## The tee made no difference

SDP0 was tee'd three ways as used on the bench — X20P EXTINT, TICC #4 chA, and the pad. Removing
the two stubs:

| quantity | with tee | tee off | change |
|---|---|---|---|
| offset @ 1 MS/s | 24.87 samples | 24.24 | 0.63 µs |
| offset @ 12.5 MS/s | 25.00 | 24.94 | **5 ns** |
| events/second | 2.00 | 2.00 | none |
| pulse width | 6.02 ms | 5.94 ms | 0.08 ms |

**5 ns at 12.5 MS/s.** The X20P's capacitive load was not delaying the PPS measurably. A
reasonable worry, cleanly excluded.

## Two of my own suspicions, both wrong

**"An impulsive population on the SDP0 node"** — retracted. A 12σ threshold on a robust sigma of
0.000362 sat inside the noise and reported 605 transients. The rate-versus-threshold table is
what caught it: **2.00 events/s at every threshold from 1% to 60% of peak** means one population,
with nothing between. The node is clean.

**"The pulse is clipping"** — retracted. 0.0000% of samples above 0.95 full scale at every
setting. The flat-bottomed pulse was never saturation; it is the high-pass above.
