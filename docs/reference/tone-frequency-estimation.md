# Estimating a tone's frequency from an FFT — get the interpolator right

A three-point interpolation recovers a tone's sub-bin position from its FFT peak and two
neighbours. **The formula must match the window.** Using the wrong one produces a bias that
is *zero at the bin centre and grows away from it*, which is unusually good at hiding: a
signal that happens to land near a bin looks perfect, and one that does not looks like it
has excess noise.

## Measured on synthetic Hann-windowed tones

Worst-case error across sub-bin offsets from −0.4 to +0.4, and what it costs at 584 MHz in
a 4 second capture:

| interpolator | worst error | as frequency |
|---|---|---|
| parabolic on **power** | 0.70 bin | 334 mHz |
| parabolic on **dB** | 0.81 bin | 387 mHz |
| Jacobsen on complex values | 0.20 bin | 95 mHz |
| **Hann three-point on magnitude** | **0.00003 bin** | **0.02 mHz** |

```
d = 2 (|X[k+1]| - |X[k-1]|) / (|X[k-1]| + 2|X[k]| + |X[k+1]|)
```

Note it takes **magnitude**, not power and not decibels. Jacobsen's estimator is excellent
but assumes a rectangular window; applying it to windowed data reintroduces a bias.

## How it showed up here

Two signals in the same capture, measured with the same code on two receiver channels
sharing one clock:

| | sub-bin position | old estimator | new estimator |
|---|---|---|---|
| comb line | d ≈ 0.00 | 6× its Cramér–Rao bound | 6× — unchanged |
| ATSC pilot | d ≈ 0.28 | 112× | **56×** |

The comb was unaffected because it happened to land on a bin centre. The pilot was biased by
a factor of two. **A bias that vanishes at d = 0 will pass every test performed on a tone
that lands there**, which is why this survived several rounds of checking.

## The lesson that generalises

When one signal in a measurement looks clean and another looks noisy, **check where each
one sits within its FFT bin before concluding anything about the signals.** The difference
may be in the estimator, not the physics.

And the residual matters too: after the fix, the pilot's two channels still reported sub-bin
positions differing by 0.026 bins, which at this resolution is 12 mHz — very close to the
entire remaining differential. The likely cause is that a three-point interpolator assumes an
*isolated* tone, and the ATSC pilot sits at the edge of a 6 MHz data spectrum with energy on
one side only. An asymmetric neighbourhood biases the interpolation, and any small difference
in the two channels' frequency response changes that bias differently. A clean comb line, with
nothing adjacent, does not suffer this.

## Practical checklist

- Match the interpolator to the window, and verify it on a synthetic tone before trusting it.
- Report the sub-bin position alongside any frequency measurement; it is diagnostic.
- Prefer an isolated tone as a reference. A signal with an asymmetric spectral neighbour is a
  worse timing reference than its signal-to-noise ratio suggests.
