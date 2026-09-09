# The comb reaches 1.2 GHz — measured

*2026-09-08. A periodic output from the network controller's hardware clock, running at
500 kHz, taken through 40 dB of commercial in-line attenuators into an RTL-SDR Blog V3 on
the same host. The 500 kHz square is itself a comb — odd harmonics every 1 MHz — so the
whole chain downstream of the divider is testable before the divider exists.*

## Closed loop verified first

Before measuring anything, the link was proved end to end by changing the source and
watching the receiver:

| clock offset | measured line at 100.5 MHz | error vs nominal |
|---|---|---|
| 0 ppb | 100.500985 MHz | +984.6 Hz |
| +100 ppm | 100.511034 MHz | +11034.3 Hz |

**Shift 10049.7 Hz against 10050.0 Hz predicted** — 0.3 Hz agreement. (The +985 Hz residual
at nominal is the receiver's own ~9.8 ppm clock error, not the source.)

## Result: the comb is strong past UHF

Each line was measured twice — comb **on** and comb **off** — and only the difference is
reported. That control is not optional: even harmonics fall on integer MHz, which is exactly
where FM broadcast and VHF television live, and the first pass without it produced a
"duty-cycle error" of 54% that was simply off-air pickup.

| frequency | harmonic | comb above the comb-off floor |
|---|---|---|
| 35.5 MHz | 71 | 61.1 dB |
| 100.5 MHz | 201 | 51.9 dB |
| 300.5 MHz | 601 | 42.2 dB |
| 600.5 MHz | 1201 | 27.8 dB |
| 700.5 MHz | 1401 | 28.4 dB |
| 1000.5 MHz | 2001 | 19.6 dB |
| **1200.5 MHz** | **2401** | **18.8 dB** |

**Every line is real comb**, by 19 to 61 dB. The design's stated ceiling is 700 MHz; the comb
is still 19 dB up at 1.2 GHz.

## Implied edge rate ≈ 1 ns, and what that changes

Excess loss beyond the 1/n envelope gives the effective rise time. The individual points
scatter — 0.65 to 1.6 ns, and one point is *negative* — because the fine structure is
dominated by the measurement path rather than the source (below). The trend nonetheless
clusters around **0.9–1.0 ns**.

That matters for a decision taken earlier the same day. A 1 ns edge costs about 6 dB at
600 MHz where a 2 ns edge would cost 16 dB, so the argument that "a fast edge buffer is worth
more than the divider choice" was made against a pessimistic assumption. **At the measured
edge rate the comb already covers the design's frequency range with margin, and the fast-edge
buffer drops from necessary to merely nice.** The divider-ratio decision stands on its own.

## What could NOT be measured here, and why

**Duty cycle.** The plan was to read it from even-harmonic suppression, which is a very
sensitive method — 1% duty error gives a −30 dBc even harmonic. It does not work in this
fixture. The even-to-odd ratio measured **−13.4 to −15.4 dB at 100 MHz but +4.7 to +7.0 dB at
400 MHz** — that is, at 400 MHz the even harmonic is *stronger* than its odd neighbour, which
duty error alone cannot produce, since it can only make evens weaker.

It is not receiver nonlinearity: the ratio was checked across 30 dB of receiver gain and is
**gain-invariant** at both frequencies, so compression and harmonic mixing are excluded. The
remaining explanation is the measurement path — a CMOS logic output driving coax through
attenuators is badly mismatched, and standing waves put frequency-dependent ripple on the
comb envelope. That also explains the scatter in the implied rise times and the one negative
excess-loss point.

**To measure duty cycle this way the path has to be matched.** Until then the even-harmonic
method should not be used, and no duty figure should be quoted from this setup.

## Conditions

- Receiver: RTL-SDR Blog V3, R820T tuner, 2.048 MS/s, fixed manual gain (swept 0–29.7 dB for
  the linearity check), digital AGC off, no ADC clipping at any setting.
- Levels are line-above-local-median with the median taken more than 150 kHz from the line
  and more than 25 kHz from DC.
- Tuning is always offset from the line by 300 kHz so the receiver's DC spike can never be
  mistaken for a comb line.
- The 25.5 MHz point was discarded: it is below the tuner's usable range and read 62 dB low.
