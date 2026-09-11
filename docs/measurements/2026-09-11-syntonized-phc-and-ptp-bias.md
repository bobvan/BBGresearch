# Syntonizing a PHC, and steering PTP's idea of time away from it

**2026-09-10/11, MadHat.** Three questions, run overnight at Bob's direction: can the PHC be
held at a *constant* offset rather than steered to zero; is that offset also constant as seen
through PTP from a grandmaster; and can the per-interface bias knobs cancel it.

The motive is BBG-specific. Steering a PHC's **phase** moves every output derived from it —
the PPS and the comb whose mutual alignment is the entire point. Syntonizing instead (match
the frequency, let the phase sit) keeps those aligned, provided the resulting constant
offset can be handled elsewhere.

This was done under an explicit exception to the standing rule that production-proven
software should discipline the PHC. `ts2phc` cannot do it: it synchronises, and it steps.

## 1. The syntonizer

`syntonize.py` reads the GPS-disciplined PPS on EXTTS0, fits the phase error against time
over a sliding window, and adjusts **only the frequency** — never the phase. There is
deliberately no integral term on phase; that is exactly what would pull the offset to zero
and reintroduce steps. CPU temperature is logged with every sample.

**Measurement floor.** Successive-sample phase differences give a per-PPS jitter of
**6.7 ns**, so the reference and the timestamping are not the limit.

**Tuning matters, and the first attempt was wrong.** With a 120 s window updated every 10 s,
the same error is corrected about twelve times before it leaves the window; the loop
oscillated and the phase wandered 735 ns in 4 minutes. Non-overlapping windows fixed that.

| configuration | behaviour |
|---|---|
| window 120 s, update 10 s, gain 0.5 | oscillates; over-corrects ~12× |
| window 120 s, update 120 s, gain 0.7 | stable but slow; residual drift ~1.6 ppb |
| window 60 s, update 60 s, gain 0.8 | best; quietest 5 min window gave **−0.04 ppb, sd 14.6 ns** |

**Result (window 60 s):** over 16 minutes after settling, phase error mean +97.0 µs,
**sd 499 ns, span 1.6 µs**, residual drift +1.6 ppb.

Left running across the rest of the night's measurements, the full **32.5 minute** run gives
mean +98.0 µs, **sd 740 ns, span 2.5 µs**, residual drift **−1.31 ppb (−4.7 µs/hour)**.
Per-5-minute drift oscillates between −4.3 and +2.8 ppb about roughly zero, and per-bucket
scatter ranges 39–178 ns. So the offset holds inside a **±1 µs band over half an hour**
while the loop continuously fights the crystal. Correlation with CPU temperature is only
−0.12 — CPU temperature is a poor proxy for the NIC's crystal, which is the sensor actually
wanted.

## 2. What actually limits it: the crystal, not the loop

A loop that looks unstable and a loop that is merely *late* produce the same logs. Two
measurements separate them.

**The frequency control is not inverted.** Applying a known +1.000 ppm step changed the
realised drift by +1004.5 ppb — **ratio +1.005**, exactly POSIX. Worth stating because the
loop's behaviour looked like a classic sign inversion and the sign was nearly "fixed". (This
does not contradict the known ADJ_SETOFFSET sign inversion on this part: *phase* stepping
and *frequency* control are different paths.)

**The crystal wanders.** At one update the loop measured +1.63 ppb; two minutes later, with
no frequency change applied, the drift was **+13.09 ppb**. Across a 25-minute run the
realised drift per interval swings **±8 ppb** while CPU temperature cycles about 1 °C.

That is the whole story: a lag-one integral controller cannot null a disturbance that moves
faster than its update interval. It is also a concrete argument for the predictive filter in
the BBG design — the plant is not a constant-frequency oscillator but one whose rate moves
with temperature, so a predictor beats a reactive slope-chaser.

## 3. The offset seen through PTP is constant

The grandmaster that is properly synchronised (time-traceable, real epoch timestamps)
**never answers our Delay_Req**, so `ptp4l` stalls at UNCALIBRATED indefinitely with no
error logged. Its Sync and Follow_Up do arrive, which is enough for a one-way measurement:

```
hw_rx(Sync) − preciseOriginTimestamp(Follow_Up) = (PHC − GM) + path_delay
```

The path delay is an unknown constant, which is fine — the question is constancy, and a
constant unknown added to a constant is still constant. Hardware receive timestamps come
from `SO_TIMESTAMPING` after arming the NIC with `SIOCSHWTSTAMP`. (`tcpdump -j
adapter_unsynced` was tried first and returned nonsense on this driver — `ts_sec`
4294826558 with non-monotonic fractions.)

> **600 of 600 Sync/Follow_Up pairs matched over 10 minutes.**
> **PHC − GM + path delay = +106.096 µs, sd 361 ns, span 1.9 µs, residual trend
> +0.52 ppb.**

### The same measurement with `ts2phc` synchronizing, for comparison

Production state was restored afterwards and the identical measurement repeated, so the two
modes differ only in how the clock is steered:

| PHC steered by | mean (PHC − GM + path delay) | sd | span | residual trend |
|---|---|---|---|---|
| **syntonizer** (frequency only) | **+106.096 µs** | 361 ns | 1.9 µs | +0.52 ppb |
| **ts2phc** (synchronizing) | **+8.821 µs** | 213 ns | 1.2 µs | −0.16 ppb |

Synchronizing is about 1.7× steadier in scatter and 3× better in residual trend, which is
expected: `ts2phc` corrects phase continuously, while the syntonizer corrects only frequency
and lets the phase ride the crystal. The price is that every one of those phase corrections
moves the PPS and the comb.

**An unplanned cross-check falls out of the pair.** The difference of the two means is
**97.275 µs** — the constant the syntonizer had parked at. The EXTTS log against the M600
PPS put that same offset at **+97.4 to +98.0 µs** over the same period. Two entirely
independent paths — a GPS-disciplined PPS timestamped on EXTTS, and PTP Sync messages from
an unrelated grandmaster timestamped by `SO_TIMESTAMPING` — agree on it to within a few
hundred nanoseconds.

So yes — with the PHC syntonized rather than synchronized, the offset a PTP client sees is
constant to a few hundred nanoseconds over ten minutes. The residual drift measured this way
(+0.52 ppb) agrees with the drift measured independently against the M600 PPS (+1.6 ppb) to
within the wander, which is a useful cross-check: two references, one conclusion.

## 4. The interface bias does what the manual says

`egressLatency` and `ingressLatency` bias a port's hardware timestamps. Client-side algebra
gives `offset = offset_true + (egressLatency − ingressLatency)/2`, so **+B / −B** shifts the
computed offset by exactly **+B** — biasing only the egress side would move it by B/2 and
corrupt the path delay as well.

Three method choices made this measurable:

- **`clock_servo ntpshm`** — ptp4l computes the offset and publishes it instead of steering
  the clock, so the syntonizer keeps the PHC and nothing contends. Verified: PHC frequency
  byte-identical before and after a 70 s run. (`free_running` does *not* work — it
  short-circuits the offset computation and reports a constant 0. `nullf` is worse: it dials
  the frequency to zero.)
- **A grandmaster whose absolute time is wrong is perfectly adequate here.** The one that
  completes the Delay_Req exchange is 3615 s away from TAI and reports negative path delay,
  so it is useless as a time source — but this measures whether a *known bias* moves the
  *computed offset*, which is a property of the arithmetic, not of the reference.
- **Bracket the biased phase between two unbiased ones.** That grandmaster free-runs at
  8.12 ppm, so a single before/after pair could not separate bias from drift.

| phase | bias applied | residual from the A/C baseline | sd | n |
|---|---|---|---|---|
| A | 0 | +109.5 ns | 4285 ns | 14 |
| **B** | **+50 000 ns** | **+48 176.8 ns** | 6454 ns | 13 |
| C | 0 | −117.9 ns | 2408 ns | 13 |

> **Measured shift +48 181 ns against +50 000 applied — ratio 0.964 ± 0.038, consistent
> with unity, at 25 σ.** A and C agree to ~230 ns, so the effect is fully reversible.

## What this means for BBG

The hybrid in the earlier design note is now demonstrated end to end on real hardware:

1. Steer the PHC's **frequency only**, never its phase, so the PPS and comb keep their
   alignment and never take a step.
2. The resulting offset from GPS is **constant** — here +106 µs, stable to ±361 ns over ten
   minutes.
3. That constant can be **cancelled in PTP** with the interface bias knobs, which move the
   computed offset by the full applied amount.

The limiting term is not the method but the crystal: ±8 ppb of wander on minute timescales
means a static bias would need refreshing, and a reactive loop cannot hold the offset better
than about ±400 ns. Both point at the same fix — the predictive filter, and better still a
temperature-stable oscillator.

## Caveats

- The 25 σ bias result rests on 13–14 samples per phase with 2.4–6.5 µs of scatter, on a
  free-running grandmaster. It should be repeated against a stable reference before the
  ratio is quoted as anything better than "unity within 4 %".
- Nothing here was tested with MadHat acting as a *grandmaster*. The algebra for a GM
  announcing a biased time is the mirror of the client case and is expected to work, but it
  is expectation, not measurement.
- The syntonizer is research code. The standing rule — production-proven software
  disciplines the PHC — still applies outside this experiment.
