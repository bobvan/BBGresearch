# The EXTINT squelch we designed cannot work — antenna-pull test

**Date:** 2026-09-20 · **Host:** clkPoC3 · **Receiver:** u-blox ZED-X20P
**Steered clock:** Intel i210 PHC, servo at `kp=0.704, ki=0.256` (x16), squelch gate active
**External truth:** TICC #4, chA = PHC PPS, chB = lab GNSSDO+ PPS (measurement only)
**Operator:** Bob disconnected the GNSS antenna at ~00:56:05 UTC, reconnected ~01:07:45.

## The question

Our servo squelches on `timeBase == UTC and valid`, built on Bob's concern that the
receiver "may still time-mark even when the GNSS signal is lost." That gate had never
been tested. This test pulls the antenna with the servo live, so we learn what the
*safeguard* does rather than only what the receiver does.

## Result 1 — the gate never fired, and never would

**Over six minutes with the antenna disconnected the TIM-TM2 flags did not change by a
single bit:** `flags = 0xF5`, `timeBase = 2 (UTC)`, `valid = 1` — bit-identical to the
locked state. Not one squelched sample in the entire outage.

**The flags are not a fix-loss indicator on the ZED-X20P.** A gate built on them is
inert. This is the answer PePPAR-Fix was waiting on, and it is a negative one.

## Result 2 — `accEst` is the signal that works

`accEst` — the receiver's own estimate of its timestamp accuracy — responded immediately
and monotonically, before any external instrument could have known:

| t after pull | 0 | 30 s | 2.5 min | 5 min | 6 min |
|---|---|---|---|---|---|
| accEst | 30 ns | 47 | 98 | 127 | ~130 (decelerating) |

Rising ~2 ns/s at first, decelerating to ~0.17 ns/s. It is the only field in the message
that moved. **The squelch belongs on `accEst`, and it is a graded quantity, not a
boolean** — which matters, because the right response is a weight, not a gate (below).

## Result 3 — squelching would have made it WORSE here, by ~25x

Measured from outside the loop, the servo following the degrading receiver:

| window | A−B mean | drift | detrended sd |
|---|---|---|---|
| before pull | −45.9 ns | −0.015 ns/s | 5.8 ns |
| +0–2 min | −97.9 | −0.540 | 14.2 |
| +2–4 min | −104.0 | −0.314 | 16.4 |
| +4–6 min | −149.8 | −0.495 | 10.3 |

The PHC was walked **104 ns off true time in six minutes**, a sustained ~0.4 ns/s
(≈0.4 ppb induced frequency error, ~1.4 µs/hour extrapolated). The loop kept tracking
tightly throughout — short-term sd only degraded 5.8 → ~14 ns — so the servo was healthy
and the *reference* was wrong.

Against that, coasting: the free-run curve measured on this PHC the same night gives
TDEV ≈ 717 ns at 128 s and 1.7 µs at 256 s, so squelching and holding last-good frequency
would have cost roughly **a microsecond** over the same six minutes.

**Following a degraded receiver beat coasting by about 25x.**

### Why, and when it inverts

Bob's framing, and it is the whole point: **the GNSS module has a TCXO and the NIC has a
plain XO.** The receiver free-running on its own oscillator is simply a better clock than
our i210 crystal, so deferring to it remains correct even after it has lost its fix. The
I210-T1 was designed to be a good NIC; we are pressing it into service as a timekeeping
PHC ([[bbg-accuracy-goals]] — BBG hardware will choose the oscillator deliberately).

**So the squelch is not a safety property of the receiver; it is a comparison between two
degrading sources, and its correct answer depends on which oscillator is better.** On
this bench, never squelch. On BBG hardware with a proper oscillator the ranking inverts
and the squelch becomes right. A gate hard-coded either way is wrong on one of the two.

This is the ensemble-weighting logic arriving one level lower than expected: `accEst` is
the receiver's own contribution to its weight, and the local oscillator's free-run curve
is ours. The decision is `which source has the smaller projected error at the horizon I
care about` — and both sides of that comparison are now measured quantities.

## Result 4 — re-acquisition arrives as a single-sample step

```
t=988    -7 ns   27761 ppb   accEst 112
t=989   +23      27788       accEst 108
t=990  -174      27605       accEst  68   <- fix returns; receiver corrects ITSELF
t=991   -39      27690       accEst  61
t=1009    0      27819       accEst  34   <- settled, ~19 s
```

The receiver's notion of time snapped back in one sample, reporting **−174 ns** — the
accumulated walk-off, handed to us as a step. The servo absorbed a 183 ppb frequency
swing and settled in ~19 s with no instability, returning to **−50.9 ns mean, 4.6 ns sd**
against −45.9 / 5.8 before the pull.

**This creates a trap for any outlier rejector.** A −174 ns single-sample excursion is
exactly what a late-edge filter or step-detector exists to reject — and rejecting it
would be wrong, because it is the one genuinely correct sample in the sequence. Magnitude
alone cannot separate "receiver just re-acquired" from "spurious edge."

**`accEst` separates them.** The legitimate step is accompanied by a sharp accEst
*improvement* (108 → 68 at the same sample). A glitch would not improve accEst.
Detection rule: **a large phase step with a simultaneous accEst improvement is a genuine
re-acquisition and must be accepted; a large step with unchanged or worsening accEst is
a glitch.** Not yet implemented.

## What this changes

- The `timeBase == UTC and valid` gate is **withdrawn as a fix-loss detector**. It stays
  as a sanity check on message validity, which is all it ever actually tested.
- Squelch logic must be rebuilt on `accEst`, as a weight rather than a gate.
- The weight must be compared against *our own* oscillator's projected error, so the
  free-run curve is not merely diagnostic — it is an input to the run-time decision.
- Any outlier rejection in the EXTINT path must consult `accEst` before rejecting a step.

## Caveats

- One pull, one receiver, six minutes. Not a characterisation of ZED-X20P holdover.
- The receiver was indoors-adjacent with the antenna simply unplugged; a jamming or
  spoofing scenario may drive different flag behaviour.
- The 25x figure compares a measured walk-off against a TDEV-derived coasting estimate,
  not against an actual coasting run. The order of magnitude is safe; the factor is not.
