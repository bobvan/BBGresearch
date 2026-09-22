# Two phase bugs, and the 21.4 ppm anomaly they were hiding

**Date:** 2026-09-21 · **Host:** MadHat · **Instrument:** TAPR TICC #4
chA = our i210 PPS on SDP0 · chB = lab GNSSDO+ PPS · both measured against the same reference

## Result

Our PPS against the lab GPS PPS, before and after two independent one-line fixes, each
applied separately with a counter reading between so both are attributable:

| stage | chB − chA | sd |
|---|---|---|
| original | 497.5001 ms | 0.0000 |
| after `ts2phc.pulsewidth` | 500.0000 ms | 0.0000 |
| after PEROUT falling-edge | **−29.7 ns** | **6.9 ns** |

**497,500,100 ns → 29.7 ns, a factor of 16.7 million.** The residual is consistent with
cable delay: the equivalent figure on the clkPoC3 chain was −46.6 ns.

## Bug 1 — `ts2phc.pulsewidth` declared 40x too large

`ts2phc.extts_polarity` is `both`, because **`igb` cannot do single-edge EXTTS at all** —
`PTP_EXTTS_REQUEST2` returns `EOPNOTSUPP`. With `both`, the man page says `pulsewidth` is
used "to detect and discard the time stamp of the unwanted edge."

It was declared **200,000,000 ns** against a real pulse of **5,020,895 ns**, measured as the
sum of the two branches ts2phc was alternating between:

```
positive branch  +2,510,448 ns   (n=180)
negative branch  -2,510,447 ns   (n=180)
sum                5,020,895 ns  = the pulse width
half               2,510,448 ns  = the observed offset, to 1 ns
```

So the rejection failed, ts2phc servoed on both edges alternately, and **the PHC parked at
their midpoint.** Diagnosis by `bbgresearch-survey-11`.

Fixed to 5,020,000 ns. `offset` went from ±2,510,448 ns to **−6…−9 ns** immediately.

## Bug 2 — the PEROUT `start` field is the FALLING edge

`PTP_PEROUT_REQUEST`'s `start` specifies the start of LOW, so `start_nsec = 0` puts the
falling edge on the whole second and the **rising edge half a period later** — 500 ms at
1 Hz, 15,625 ns at 32 kHz. Root cause and fix are PePPAR-Fix's (2026-04-12); SatPulse
applies `startOff = Period/2` for both igb and igc. Ours is `f5d1b78`; re-arming applied it.

**It was never only the PPS.** The comb is a PEROUT too, so its rising edges were half a
period off the second on every run we have ever taken — which silently breaks the property
`comb-period-must-divide-one-second` rests on, that the comb epoch is *structurally zero*.

## What this closes: the 21.4 ppm anomaly

`adj` on this card read **+7.21 ppm** on MadHat against **+28.6496 ppm** on NewHat — same
card, confirmed by MAC. Four hypotheses were killed: different card (MAC identical),
different driver (identical kernel `6.18.39`, both in-tree `igb`), different link speed
(both 1000 Mb/s full), and crystal damage from handling (an 11.2 h undisturbed baseline
showed 0.32 ppm p2p, and 10 ppb/°C puts 21.4 ppm near 2000 °C). It was recorded as an
**open anomaly** rather than resolved to the least-dead hypothesis.

**It was bug 1.** After the fix:

```
MadHat now   +28.367 ppm   spread 0.001 over 8 samples
NewHat was   +28.6496 ppm
difference     0.28 ppm    -- ordinary thermal
```

A servo whipsawed between targets 5 ms apart converges to the **average of two
contradictory demands**, and that average was 21.4 ppm from the truth.

`PHC − REALTIME` also went from 37.003 s to **37.000001 s**.

## Why it survived so long

Every indicator was green. `ts2phc` reported `s2` throughout — which means the servo is
*running*, not that the offset is small. Caleb's independent check that the PHC kept true
time to −0.015 ± 0.002 ppm against ntpd **passed**, because it validates frequency
*stability* and a steadily-wrong frequency is perfectly stable.

**Nothing in the loop could see it.** It took an external instrument — a 60 ps counter
watching both PPS signals — and Bob noticing that two trigger LEDs were blinking about
half a second apart.

## The rule that produced the fix

When analysis expects the comb in phase with the PPS and does not measure that, **failing
is correct**. We were one step from loosening a PPS detector to accept a signal 500 ms from
where it belonged — which would have worked, and would have left the clock wrong with no
remaining reason to look. Bob's instruction: *fix the PHC, not the rules for detecting it.*

## Not yet done

- The comb's fringe phase against the second is now expected to be zero and has **never been
  measured**. `comb-period-must-divide-one-second` asserts it structurally.
- `combcheck.py::amb_ns` computes the ambiguity as `1/(2·f0)` citing "a 50% square carries
  only odd harmonics" — retracted 2026-09-16, evens measured full. Independent of both bugs.
- The 31 cell slips remain attributed to pulse drive.
