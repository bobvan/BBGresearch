# The interface bias trick

*How a PHC can be left wherever the PPS and comb want it, while PTP still reports correct
time. Written up 2026-09-11 after the mechanism was measured end to end.*

## The problem it solves

Every output derived from a PHC moves when the PHC's **phase** is steered. For an ordinary
timing node nobody notices. For a BBG clock it is the whole difficulty: the PPS and the comb
are both derived from that timebase, and their alignment to each other is the thing the
design depends on. A servo that corrects phase — `ts2phc`, `ptp4l`, any synchroniser — moves
the PPS at every correction.

The alternative is to **syntonize**: steer the frequency, never the phase, and let the offset
settle wherever it lands. That keeps the outputs still, at the price of a PHC that is
deliberately some constant amount away from GNSS time. The trick is what pays that price.

## Why it matters more than it first appears

Frequency mode and target-time mode respond differently to discipline, and the difference is
the crux:

| output | igc mode | follows frequency discipline | follows phase steps |
|---|---|---|---|
| 1 PPS (1 Hz) | target-time | yes | **yes** |
| comb (≥ 7.14 Hz) | frequency | **yes** — measured ratio **+1.0001** | **no** |

The comb is seeded once and thereafter divides the *disciplined* SYSTIM, so it tracks
frequency exactly but ignores phase steps. Therefore:

- **Synchronizing breaks the alignment**: every phase correction moves the PPS and leaves
  the comb where it was.
- **Syntonizing preserves it**: with the frequency right and no phase steps, the PPS-to-comb
  phase relationship is *fixed indefinitely*.

That fixed relationship is worth a great deal when hunting the PPS in RF — see below.

## The mechanism

`ptp4l` exposes two per-port knobs that bias hardware timestamps
([ptp4l(8)](https://manpages.debian.org/unstable/linuxptp/ptp4l.8.en.html)):

- **`egressLatency`** — added to egress timestamps.
- **`ingressLatency`** — subtracted from ingress timestamps.

In two-step mode the Follow_Up's `preciseOriginTimestamp` derives from the hardware egress
timestamp, so these shift the time a port attributes to an event **without touching the PHC
at all**.

### Use both, with opposite signs

Biasing one side alone does not work. For a client, with `t1` biased by B:

```
offset = ((t2 − t1 − B) − (t4 − t3)) / 2 = offset_true − B/2
```

The client moves by only **B/2**, *and* the computed mean path delay is corrupted by the
same amount. Biasing both sides equally and oppositely fixes both:

```
egressLatency = +B,  ingressLatency = −B
    ⇒  offset = offset_true + B
```

which is the consistent statement "this port's clock reads B late" in both directions, and
leaves the path-delay calculation undistorted.

## It was measured, and it works

Three phases, the biased one bracketed by two unbiased ones so the reference's own drift
(that grandmaster free-runs at 8.12 ppm) cannot masquerade as the effect:

| phase | bias applied | residual from the A/C baseline | sd | n |
|---|---|---|---|---|
| A | 0 | +109.5 ns | 4285 ns | 14 |
| **B** | **+50 000 ns** | **+48 176.8 ns** | 6454 ns | 13 |
| C | 0 | −117.9 ns | 2408 ns | 13 |

> **Shift +48 181 ns for +50 000 ns applied — ratio 0.964 ± 0.038, consistent with unity,
> at 25 σ, and fully reversible** (A and C agree to ~230 ns).

## Three measurement traps, all of which cost time

**`free_running 1` measures nothing.** It looks like exactly the right option — "don't
adjust the local clock" — but it short-circuits linuxptp's offset computation and reports a
constant `master offset 0` with `path delay 0` forever. It is not a measurement mode.

**`clock_servo ntpshm` *is* the measurement mode.** It computes the offset and publishes it
to a shared-memory segment instead of steering the clock. Verified: PHC frequency
byte-identical before and after a 70 s run, so a syntonizer can keep the clock while ptp4l
measures. Use an unused `ntpshm_segment`. (`nullf` is not a substitute — it dials the
frequency to zero.)

**A grandmaster with wrong time is fine for this test.** The one that completes the
Delay_Req exchange here is 3615 s from TAI and reports negative path delay. It does not
matter: this measures whether a *known bias* moves the *computed offset*, which is a
property of the arithmetic, not of the reference. Conversely the properly-synchronised
grandmaster on this network never answers Delay_Req at all, so `ptp4l` stalls at
UNCALIBRATED indefinitely **with no error logged** — a one-way Sync measurement is the way
to use it.

## What the whole arrangement then looks like

1. Steer the PHC's **frequency only**. The PPS and comb keep a fixed relative phase and
   never take a step.
2. The PHC sits a **constant** distance from GNSS — measured here at +106.096 µs, stable to
   **sd 361 ns** over ten minutes against a GPS-traceable grandmaster.
3. **`egressLatency`/`ingressLatency` cancel that constant**, so PTP clients see correct
   time from a clock that is deliberately not on it.

For comparison, the same measurement with `ts2phc` synchronizing gave +8.821 µs at sd 213 ns
— steadier by about 1.7×, which is the price of the trick, and small.

## The payoff for finding the PPS in RF

This is not only tidiness. Before, with the servo dead, the PPS drifted ~11 µs/s: it smeared
across any coherent average and could not be found at all — repeated searches returned
4.8 σ against a −3.9 σ noise floor, which is to say nothing.

With the frequency disciplined the PPS is *stationary*, and 120 captures average coherently:

> **ON − OFF difference: +1840.0 ns at 270 σ**, against a next-largest excursion of 4.7 σ
> anywhere in the 4 ms window.

Two independent gains are at work, and the second is the larger:

- **A smaller search space.** If the PPS sits at a fixed offset from the comb, and the comb
  is trivially detectable, the search shrinks from a whole second to the comb's ambiguity —
  from ~12.5 million trials at 80 ns resolution to a few hundred. That is worth roughly
  2.5 σ of detection threshold.
- **Coherent averaging.** A stationary pulse averages as √n; a drifting one does not average
  at all. This is what took the detection from nothing to 270 σ.

### It reproduces the rate dependence, which is the real check

Repeating at three sample rates, with a 200 µs window around the second:

| rate | PPS position | ON σ | OFF σ | bin | DDC delay measured 2026-08-31 | residual |
|---|---|---|---|---|---|---|
| 25 MS/s | +920 ns | 155.0 | 28.5 | 40 ns | +831.5 ns | +88.5 ns |
| 12.5 MS/s | +1920 ns | **322.6** | 44.1 | 80 ns | +1767.2 ns | +152.8 ns |
| 6.25 MS/s | +3680 ns | 257.5 | 42.5 | 160 ns | +3662.6 ns | +17.4 ns |

The positions track the independently measured receive-chain group delay across a 4×
range of sample rate — which is the strongest evidence that what is being detected really
is a pulse arriving through the receive chain, and not an artefact.

**The residual is the RF path delay, and it is bin-limited, not resolved.** The three
values scatter over 135 ns while the bins are 40/80/160 ns, and a repeat at 12.5 MS/s moved
the peak one bin (+1840 → +1920 ns). So the honest statement is **path delay ≈ 86 ± 68 ns**,
and extracting a real number needs sub-bin interpolation on the envelope rather than the
argmax bin. Taking the differences instead of the absolute positions gives the same picture:
1000 ns measured between 25 and 12.5 MS/s against 935.7 ns expected, and 1760 ns between
12.5 and 6.25 against 1895.4 ns — agreement at the one-to-two-bin level.

One detail worth noting: the OFF control peaks in the *same bin* as the ON peak at every
rate. That is expected rather than suspicious — both the injected pulse and the internal
coupling arrive within tens of nanoseconds of the second, while the DDC delay they share is
measured in microseconds, so at these bin sizes they are indistinguishable in position and
separable only by the ON−OFF difference.

## Caveats

- The 25 σ bias figure rests on 13–14 samples per phase against a free-running reference. It
  should be repeated against a stable one before the ratio is quoted better than "unity
  within 4 %".
- Nothing was tested with this host acting as a **grandmaster**. The GM-side algebra mirrors
  the client case and is expected to work, but that is expectation, not measurement.
- The syntonizer used here is research code, and its residual (±8 ppb of crystal wander it
  cannot track) is what limits how constant the offset stays.
