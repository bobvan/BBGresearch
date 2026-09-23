# Design: SDP → divider → comb, and clocking the LF ADC from the same edge

**For the field-test PCB spin.** Bob's proposal: run the PHC's SDP faster than the comb
so the same edge source can directly clock a two-channel ADC for LF (WWVB 60 kHz,
eLoran 100 kHz) off a loopstick, dividing down to the comb. **Confidence:** derived,
with the PM result verified numerically and the constraint algebra checked both ways.

## 1. A divider does NOT reduce the PEROUT phase modulation

A PEROUT edge lands on the first SYSTIM tick at or past its target:

```
  t_k = k*h + e_k ,   e_k = (-k*h) mod D ,   D = 8(1+adj) ns
```

A divider toggles on every **N-th input edge**, so output edge *m* is input edge *mN*:

```
  t_out(m) = (mN)*h + e_{mN} = m*(N*h) + ( (-m*(N*h)) mod D )
```

and `N*h` **is** the comb half-period. The divided chain therefore produces **exactly**
the edge-error sequence a direct PEROUT at f_comb would. Verified numerically: 800 kHz
÷25 and a direct 32 kHz give bit-identical error sequences at adj = +28.6 ppm.

**A divider passes through the jitter of whichever input edge triggers it — it does not
average over N.** Timing jitter stays ~8 ns peak / 2.45 ns rms, and the modulation index
on a comb harmonic, `β = 2π·f_RF·τ`, is unchanged. Phase jitter *in radians at the
divided frequency* does shrink, but that is not what the comb harmonics see.

> **Expect no 10× or 20× PM benefit from the divider. There is none.**
> **PM depends only on the final comb frequency, never on how you reached it.**

## 2. The divider constrains the frequency plan — hard

* **null-safe comb**: `f_comb = 2^a·5^b` with **a ≥ 7**, else the sawtooth freezes at
  adj = 0 into an unknown per-boot offset of up to 8 ns (`comb-frequency-choice`)
* **realisable SDP**: `f_sdp = 2^c·5^d` with **c ≤ 8** (PEROUT half-period an integer ns)
* `f_sdp = N·f_comb`, `N = 2^p·5^q` ⟹ `c = a+p ≤ 8` and `a ≥ 7` ⟹ **p ≤ 1**

> ### N MAY CONTAIN AT MOST ONE FACTOR OF 2
> **Legal:** ÷2, ÷5, ÷10, ÷25, ÷50, ÷125, ÷250
> **Illegal:** ÷4, ÷8, ÷16, **÷20**, ÷40, ÷100, ÷200

**÷10 is legal; ÷20 is not.** ÷20 = 2²·5 forces a ≤ 6 and puts a null at adj = 0.

**250 kHz is unreachable.** A null-safe comb needs f_comb divisible by 2⁷, so f_sdp must
be too, and 250000 = 2⁴·5⁶ (250000/128 = 1953.125). **No valid f_sdp exists between
160 kHz and 400 kHz.**

### Valid (f_sdp, N, f_comb) triples

| f_sdp | N | f_comb | ADC Nyquist | WWVB 60 k | eLoran 100 k |
|---|---|---|---|---|---|
| 160 kHz | 5 | 32 kHz | 80 kHz | yes | **NO — see hazard** |
| 400 kHz | 25 | 16 kHz | 200 kHz | yes | yes |
| **800 kHz** | **25** | **32 kHz** | **400 kHz** | **yes** | **yes** |
| 800 kHz | 10 | 80 kHz | 400 kHz | yes | yes |
| 2 MHz | 125 | 16 kHz | 1 MHz | yes | yes |

### ⚠ Do not use 160 kHz
Its 80 kHz Nyquist puts eLoran out of band, and the alias lands at
**|100 − 160| = 60 kHz — exactly on WWVB.** The two LF signals you want would sit on
top of each other, and the collision is not obvious from the sample rate alone.

## 3. Recommendation

> **f_sdp = 800 kHz, N = 25, f_comb = 32 kHz.**

Keeps the comb frequency the entire bench is validated on, and gives 400 kHz Nyquist
with margin for a practical anti-alias filter. Fallback if the ADC or the Pi cannot take
800 kHz: **400 kHz ÷25 → 16 kHz comb** — 200 kHz Nyquist still covers both signals, at
the cost of a comb frequency we have **not** validated and a tighter filter.

## 4. Pi throughput — raw bandwidth is not the problem; the interface is

| f_sdp | bits | 2-ch rate | 4 s capture | 1 h |
|---|---|---|---|---|
| 800 kHz | 16 | **3.20 MB/s** | 12.8 MB | 11.2 GB |
| 800 kHz | 24 | 4.80 MB/s | 19.2 MB | 16.9 GB |
| 400 kHz | 16 | 1.60 MB/s | 6.4 MB | 5.6 GB |

For comparison, this Pi already sustains **4.80 MB/s** losslessly from an RTL-SDR at
2.4 MS/s, and **100 MB/s** from the X310 (`simultaneous-capture-pi5`). **So 3.2 MB/s is
below what is already demonstrated and the byte rate is not the risk.**

**The risk is the interface and, above all, lossless contiguity.**

* **SPI**: 800 kHz × 2 ch × 16 bit needs SCLK ≥ 25.6 MHz before overhead — plausible on
  RP1 with DMA, but it must be DMA, not PIO.
* **I2S/PCM**: 51.2 Mbit/s at 32-bit frames is far outside normal codec use; do not
  assume the Pi's PCM block will do it.
* **Contiguity is the binding requirement, not throughput.** Our whole method needs
  unbroken records — comb-fit slope precision goes as 1/nsamp — and this project has
  been bitten twice by exactly this: the `rtldirect` 2^19 runaway and its 82% not-clean
  rate, both of which looked like results rather than errors.

**Open item to settle before the schematic is frozen:** demonstrate a two-channel
800 kHz capture on a Pi that passes loss checks over a 4 s record. That is a bench test
with any suitable ADC breakout — it does not need the PCB — and it should be done
**before** committing the 800 kHz clock, because the 400 kHz fallback changes the comb
frequency and therefore the whole validated chain.

## 5. What the divider actually buys

Not PM reduction, and not comb-frequency freedom — it *removes* options rather than
adding them. It buys **ADC coherence**: the sampling clock and the comb descend from one
edge source, so the ADC's timebase *is* the PHC's, with no second oscillator to
characterise or discipline. That is worth the constraint, but it should be chosen for
that reason and not for a jitter benefit that does not exist.
