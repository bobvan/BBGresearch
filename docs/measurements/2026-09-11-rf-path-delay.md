# The injector's RF path delay, separated from the receiver's group delay

**2026-09-11, MadHat.** With the injected PPS finally detectable, its arrival time can be
measured — but that time is dominated by the X310's own DDC group delay, which is ~50 times
larger than the path delay being sought. The two separate cleanly because only one of them
depends on sample rate.

## Method

```
position(rate) = DDC_group_delay(rate) + path_delay
```

The DDC's delay is approximately a fixed number of *output samples*, so in time it scales as
1/rate. The RF path delay does not scale at all. Fitting measured position against the
sample period therefore gives the DDC delay as the slope and the path delay as the
intercept — without leaning on the 2026-08-31 figures, which were taken through a different
injection path and so are not a pure DDC delay either.

The intercept also absorbs the PHC's own offset from the GPS second (`ts2phc` holds that at
0–5 ns) and the EXTTS path. So it is properly read as **"delay from the GPS second to the RF
arriving at the X310's input"**, which is the quantity the injector design wants.

| | |
|---|---|
| source | i226 PHC, PEROUT SDP0, 1 PPS, target-time mode, `--align` |
| path | SDP0 → 10 dB pad → combiner → X310 RX2 |
| receiver | X310, WBX-120, 50 MHz, gain 22 dB |
| per point | 30 pulses ON + 30 OFF per cycle, 2 cycles, 200 µs timed window |
| estimator | ON−OFF envelope difference, parabolic sub-bin interpolation |
| comb | **off** — it buries a single edge |

## Result

| rate | decimation | position | sd | σ | in output samples |
|---|---|---|---|---|---|
| 25 MS/s | 8 | +942.2 ns | 15.4 | 94 | 23.555 |
| 12.5 MS/s | 16 | +1884.0 ns | 24.4 | 143 | 23.550 |
| **10 MS/s** | **20 = 2²·5** | **+1696.0 ns** | 1.8 | 152 | **16.960** |
| 6.25 MS/s | 32 | +3730.3 ns | 25.8 | 83 | 23.314 |

Fitting only the power-of-two decimations:

> **DDC group delay = 23.212 output samples**
> **RF path delay = +19.0 ns**
> residuals −5.3, +8.0, −2.7 ns (rms **5.8 ns**)

## The 10 MS/s point is not an outlier, it is a different filter chain

Decimation 20 factors as 2²·5. The half-band filters that do the work are powers of two, so
an odd factor forces a different chain — and its group delay is **16.96 samples** against
23.2 for decimations 8, 16 and 32. Fitting all four together forces a 278 ns rms residual
and drags the intercept to −101 ns, which is physically impossible (a negative path delay).
Dropping the one rate whose filter chain differs brings the residual to 5.8 ns and the
intercept to a sensible +19 ns.

This is exactly what Ettus describe. Martin Braun on `usrp-users`: the DDC uses half-band
filters of "approximately 23 samples" group delay plus CIC filters whose delay varies with
decimation, and "different filters are switched-in depending on the commanded sample rate".

> **Measured here: 23.212 samples.** Against his "approximately 23", from an independent
> direction — he reasoned from the filter structure, this is an injected pulse timed against
> GPS.

**Practical consequence: prefer power-of-two decimations.** Rates with an odd factor have
their own group delay and cannot be predicted from the others.

## How good is +19 ns?

The fit residual is 5.8 ns, but that flatters it — only three points and two parameters, so
one degree of freedom. The honest uncertainty comes from the cycle-to-cycle spread at each
rate, 15–26 ns, which makes the intercept good to roughly **±20 ns**.

So: **path delay ≈ +19 ± 20 ns**, i.e. consistent with a couple of metres of coax plus the
pad and combiner, and firmly distinguished from zero only in the sense that it is small.
Tightening it wants more cycles per rate and more power-of-two rates (3.125 and 1.5625 MS/s
would extend the lever arm considerably).

This supersedes the earlier bin-limited estimate of 86 ± 68 ns, which used the argmax bin
rather than sub-bin interpolation and leaned on the 2026-08-31 DDC figures.

## Why this measurement was possible at all

Only because `ts2phc` was healthy. The same sweep run an hour earlier, against a PHC whose
servo had been silently killed by an `ip link` bounce, returned positions scattered from
−10 µs to +77 µs at 4–11 σ. The script now refuses to start, and stops between rates, unless
`ts2phc` has logged a servo line recently — see
`docs/measurements/2026-09-10-ts2phc-silent-failure.md`.
