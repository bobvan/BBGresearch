# Pinning the comb's epoch with the pulse — the two used together

**2026-09-11, X310 + BasicRX.** This is the step that has been outstanding since the comb
and the pulse were first treated as a pair. Both have now been measured in the *same*
capture, and the pulse's absolute position used to resolve the comb's arbitrary epoch.

## The problem, stated precisely

- **The comb** gives a delay good to about 3 ns, but a frequency-mode PEROUT takes whatever
  phase it has at arming, so that delay carries an unknown constant. It is precise and not
  absolute.
- **The pulse**, in target-time mode, is aligned to the GPS second, so its position *is*
  absolute — but it is a single band-limited edge, located to tens of nanoseconds.

Neither is sufficient. Together they should give absolute *and* precise:

```
comb_epoch = comb_delay − pps_position        (both referred to the same GPS second)
```

## The test that makes this more than bookkeeping

That equation can always be evaluated; it says nothing on its own. The test is that the
comb's epoch is a property of **the comb**, not of the receiver — so a genuine pin must come
out the same at two sample rates whose DDC delays differ substantially. If the two disagree,
the "epoch" is merely absorbing whatever each rate needs and means nothing.

## Conditions

One capture yields both: 20 ms starting 20 µs before the second, so the pulse edge sits near
the beginning and the whole record serves the comb fringe. The comb is notched out of the
record before the envelope is formed, or it swamps a single broadband edge. Twenty captures
with the pulse on and twenty with it off at each rate, differenced. `ts2phc` verified healthy
first.

## Result

| rate | comb delay | PPS position | comb − PPS | PPS significance |
|---|---|---|---|---|
| 12.5 MS/s | +1841.8 ± 3.0 ns | +1849.6 ns | **−7.8 ns** | **1067 σ** |
| 6.25 MS/s | +3713.1 ± 2.6 ns | +3697.7 ns | **+15.4 ns** | **875 σ** |

> **Comb epoch: −7.8 ns at 12.5 MS/s, +15.4 ns at 6.25 MS/s — agreeing to 23.2 ns,
> while the two rates' DDC delays differ by 1871 ns.**

The pin holds. Agreement to 1.2 % of the quantity that changes between the two conditions is
not something a meaningless constant would produce.

**The pulse is now easy.** 1067 σ with the comb running, against 24 σ on the RTL-SDR — the
combination of BasicRX's 14-bit converter, the corrected pad balance, and notching the comb
out before forming the envelope.

## What the pin buys: an absolute path delay

Solving the two rates each way makes the division of labour concrete:

| solved from | DDC group delay | intercept |
|---|---|---|
| comb (epoch-corrected) | 23.391 samples | **−29.5 ns** |
| **PPS (absolute)** | **23.101 samples** | **+1.5 ns** |

The comb's intercept is negative because it is `(comb epoch + path) mod 10 µs` — ordinary,
and exactly why the comb alone cannot give an absolute delay. **The pulse's intercept is a
real path delay: +1.5 ns.**

For comparison the WBX path measured +19 ± 20 ns. A different daughterboard has a different
internal path, and both are small. Honest uncertainty here: a two-point solve has no
redundancy, and the pulse position is good to perhaps ±20 ns at these bin sizes, so the
intercept is **consistent with zero to within a few tens of nanoseconds** rather than
established at +1.5 ns.

## Five determinations of the DDC group delay

| method | samples |
|---|---|
| WBX, pulse envelope, three-rate fit | 23.212 |
| WBX, comb fringe, two-rate | 23.440 |
| BasicRX, comb fringe, two-rate | 23.361 |
| BasicRX, comb with epoch pinned, two-rate | 23.391 |
| BasicRX, pulse alone, two-rate | 23.101 |

**Spread 23.101 – 23.440, or 1.5 %**, across two daughterboards — one with a mixer, one
without — and two independent observables. Ettus states "approximately 23 samples" from the
filter structure and declines to give a figure.

## What this completes, and what it does not

**Completes:** the comb and the pulse have now been used *together* rather than merely
demonstrated separately. That was the outstanding step in the write-up outline, and the
claim that they are complementary is no longer an argument but a measurement.

**Does not complete:** this is on the X310, which has its own timestamps. The point of the
architecture is to do it on a receiver that has none. On the RTL-SDR the pulse is detectable
(91.9 σ alone, 65 σ with the comb) and the comb fringe is clean, but the two have not yet
been combined there — and that receiver has no GPS-locked timestamp to check the answer
against, so the same experiment needs a different validation strategy.

A caveat worth carrying: injecting the pulse costs the comb a little. Fringe coherence at
12.5 MS/s fell from 0.9962 to 0.9806 with the pulse running, which is expected — a broadband
edge adds energy across every comb line — but it is a real cost and it argues for the pulse
being switched on only when the epoch needs re-establishing.
