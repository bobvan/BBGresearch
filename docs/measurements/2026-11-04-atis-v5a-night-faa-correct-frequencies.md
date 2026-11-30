# Airport ATIS on FAA-correct frequencies, one night on BBG1's horizontal dipole: carriers present on all seven, voice modulation detected on none

**MEASURED** 2026-11-04, about 04:53Z to 12:30Z (457 one-minute cycles), FoB0. Author: Survey. Registered: the analysis
`tools/airbandcarriers5.py` ("v5a", 12b7c2cf) and its prediction were frozen at 03:28:57Z, before the night. Files and
hashes are available from the author.

## Why

The three earlier airband campaigns (10-29, 10-31, 11-01) used a channel list in which four of eleven frequencies were
wrong; it had never been checked against FAA data. So several airports were never tested on their own frequencies. This
night re-tests on the corrected list. Bob named the target stations.

## Setup

| | |
|---|---|
| frequencies | AirNav, FAA information effective 2026-10-29: DPA 132.075, ARR 125.850, LOT 126.675, ORD 135.400, GYY 134.575, MDW 132.750, UGN 132.400 MHz |
| receiver | BBG1 (RTL-SDR Blog V3) on TimeHat, tuner mode, **fixed gain 29.7 dB**, 2.048 MS/s, 2²² samples (2.05 s) per capture |
| tunes | 126.3, 132.6 and 135.0 MHz, plus the ATSC ch22 pilot (518.8 MHz) as the control; 60 s cycle |
| antenna | the 1.14 m VHF dipole, horizontal, direct to the receiver; no pad, no injector |
| captures | 1,828 raw captures in 457 cycles; 76 raw files kept as a checksummed sample |

The night started when the NOAA 90-minute record ([same date](2026-11-04-noaa-90min-pauses-and-cycle.md)) released the
receiver.

## Method (as frozen)

v5a is the v4 detector unchanged, on the corrected channels. A channel is **OBSERVED**, meaning a voice-modulated carrier
is detected, only if all of these hold:

- a line ≥ 15 dB over the local median in ≥ 50 % of cycles;
- one dominant frequency cluster (within ±50 Hz, ≥ 60 % of captures), with member sd < 50 Hz;
- the rotation-invariant modulation statistic D², over one-hour cells, has p ≤ 1e-4.

The night is void unless the ch22 control reads ≥ 20 dB in ≥ 95 % of cycles.

With a single gain, v4's two "arms" are the even and odd cycles. v4's gain-step origin test therefore reports VOID by its
own gate. That was expected and stated before the night; it is not a result.

**Registered prediction:** DPA OBSERVED. No prediction for the other six.

## Results

**Control:** ch22 alive in 457 of 457 cycles, median 61.3 dB. The night is valid.

| ATIS | line present (cycles) | median line | dominant cluster | member sd | modulation p | verdict |
|---|---|---|---|---|---|---|
| DPA 132.075 | 99.8 % | 24.9 dB | **no** | 1.7 Hz | 0.095 | NOT OBSERVED |
| ARR 125.850 | 100 % | 28.4 dB | yes | 2.0 Hz | 0.097 | NOT OBSERVED |
| LOT 126.675 | 100 % | 21.9 dB | yes | 1.5 Hz | 0.20 | NOT OBSERVED |
| ORD 135.400 | 100 % | 28.4 dB | yes | 1.5 Hz | **1.7e-4** | NOT OBSERVED |
| GYY 134.575 | 74.6 % | 16.5 dB | yes | 2.5 Hz | 0.55 | NOT OBSERVED |
| MDW 132.750 | 98.7 % | 22.3 dB | yes | 2.3 Hz | 0.61 | NOT OBSERVED |
| UGN 132.400 | 87.7 % | 18.6 dB | yes | 5.3 Hz | 0.65 | NOT OBSERVED |

- **The registered prediction failed:** DPA was NOT OBSERVED. It failed both the dominant-cluster gate and the modulation
  test.
- **ORD came closest:** p 1.7e-4 against the 1e-4 bar. It is NOT OBSERVED by the rule, and that is the verdict.

## Reading

- **A steady line sits on every one of the seven frequencies**, 16–28 dB over the local median, with a frequency scatter of
  a few hertz. None carries detectable voice modulation at this gain on this antenna.
- **"NOT OBSERVED" is a statement about voice modulation, not about the line.** The detector cannot tell a weak ATIS
  carrier whose modulation is below its sensitivity from an unmodulated line of another origin, such as a receiver spur.
  This night does not separate the two.
- **Bound:** one night, one receiver, one horizontal dipole at one site, one gain.

## What followed

On the vertical dipole of the same length, the same frozen detector observed ARR and MDW on 2026-11-11 and again on
2026-11-12 ([vertical dipole page](2026-11-10-vertical-vhf-dipole-noaa-airband-vor-atsc3.md),
[two-site page](2026-11-12-two-site-noaa-and-atis-reception.md)). This night is the horizontal baseline for that
comparison: same receiver, tunes, gain and detector, with the antenna's polarisation the one known change. The nights
differ, so the comparison is not a simultaneous A/B.
