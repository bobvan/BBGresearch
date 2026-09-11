# The periodic output is not on the disciplined timebase

**2026-09-10, MadHat.** A day of failed attempts to detect an injected 1 PPS in an
X310's RF path ended in a single measurement that explains all of them.

## Conditions

| | |
|---|---|
| source | Intel i226 PHC (`/dev/ptp0`), PEROUT on SDP1, 500 kHz square |
| discipline | `ts2phc` from a Meinberg M600 GPS-disciplined PPS, patched `igc` (DKMS `6.18.34-ppsfix.1`, built against 6.18.39) |
| receiver | USRP X310, WBX-120, RX2, max gain 37.5 dB |
| X310 reference | same M600: external 10 MHz + external PPS |
| tuning | LO 50 MHz, 12.5 MS/s, N = 1 000 000 (80 ms), 12.5 Hz bins, rectangular window |
| path | SDP1 → 20 dB pad → combiner → RX2 |

## Result

Comb lines landed about **550 Hz** away from their nominal frequencies. Recovering the
fundamental independently from six harmonics:

| harmonic | line (baseband) | implied fundamental |
|---|---|---|
| 99th | −499.45 kHz | 500 005.56 Hz |
| 97th | −1499.46 kHz | 500 005.57 Hz |
| 95th | −2499.47 kHz | 500 005.58 Hz |
| 93rd | −3499.49 kHz | 500 005.48 Hz |
| 91st | −4499.50 kHz | 500 005.49 Hz |
| 89th | −5499.51 kHz | 500 005.51 Hz |

Against the frequency correction `ts2phc` was applying at the same moment:

| quantity | value |
|---|---|
| ts2phc frequency correction | **+11 113 ppb** |
| predicted 500000 × (1 + 11.113×10⁻⁶) | **500 005.557 Hz** |
| measured fundamental | **500 005.56 Hz** |

Agreement to five significant figures. At the same time `ts2phc`'s *phase* offset was
**9–15 ns**: the PHC's timestamps are well disciplined. It is specifically the **periodic
output** that does not follow.

**The output is off by exactly the amount of discipline being applied.**

## Why this invalidated every pulse measurement

A 1 Hz periodic output carrying an 11.1 ppm frequency error **drifts 11.1 µs per second**.

- A 4 s burst smears the pulse over 44 µs; a 48 s run walks it 533 µs. Folding cannot
  integrate through that — the energy is spread over hundreds of bins.
- It accounts quantitatively for the arm positions observed after successive aligned
  arms: +2 µs, +300 µs, +6.4 ms. Those are elapsed time × 11.1 µs/s — about 27 s and
  10 minutes, matching when those runs happened.
- It explains a comb-phase attempt that found *zero* lines: the search used nominal bin
  positions, and the lines were 550 Hz away — 44 bins.

The injected pulse was never missing. It was being smeared and walked out of every search
window by a clock error that had not been measured.

## What is and is not established

**Established:** the magnitude agreement, to five significant figures, between the comb's
frequency error and the applied correction; and that the PHC's phase is simultaneously
disciplined to 9–15 ns.

**Not established:** the mechanism. "Generated from the raw crystal" is the obvious
reading but the signs do not yet reconcile — a crystal slow by C should give an output
slow by C, and the output reads fast by C. It also sits awkwardly against an earlier
measurement in which the PEROUT *did* respond to deliberate steering (+9948 ns/s for a
commanded +10000 ppb). Both observations can coexist if the correction is applied with
the wrong sign or counted twice, but that is a hypothesis and needs a driver-level check,
not a conclusion.

## Consequences

**For the injector design.** If the i226's periodic output cannot be made to carry a
GPS-locked frequency, the injector cannot depend on PHC frequency adjustment to discipline
the comb. The alternative already identified — **disciplining the 25 MHz crystal itself**
— moves from a nice-to-have to the primary path.

**For measurement practice.** Measure the frequency of your reference before folding
against it. The comb's own line positions yield the crystal error as a free by-product,
and would have caught this on the first capture of the day rather than the last.

**As a workaround.** Re-arm immediately before each capture and keep integration far
shorter than the time to drift one resolution bin — at 11.1 µs/s that is milliseconds,
not seconds.

## What this does not affect

Measurements whose observable is a **frequency** are untouched, and several of them
independently corroborate this one: broadcast transmitter offsets have been reported in
ppb throughout, and a free-running local reference showing up as an offset comb is a
known feature of this bench. It is specifically **absolute-time** work that was ruined.

---

## Addendum: mechanism resolved from the driver source

The section above recorded the magnitude agreement and explicitly declined to claim a
mechanism. The `igc` source settles it, and refines the headline.

`igc_ptp.c` implements **two** periodic-output modes and chooses between them purely on
period, where `ns` is the half-period:

```c
if (on && (ns <= 70000000LL || ns == 125000000LL || ns == 250000000LL))
        use_freq = 1;
```

| mode | registers used | behaviour |
|---|---|---|
| target-time (`use_freq = 0`) | `TSAUXC_EN_TT`, `TRGTTIML/H`, `TSICR_TT` interrupt | each edge is **scheduled at an absolute PHC time**; the driver reprograms the next target every period, so the output **inherits the clock's discipline** |
| frequency (`use_freq = 1`) | `TSAUXC_EN_CLK` + `ST`, `FREQOUT` | a **hardware clock generator**, seeded once at the start time and **free-running at the crystal rate** thereafter |

Applied to the two signals in use:

| output | half-period | mode | disciplined |
|---|---|---|---|
| 1 PPS, 1 Hz | 500 ms | target-time | **yes** |
| comb, 500 kHz | 1 µs | frequency | **no** |

**The earlier headline needs correcting: the periodic output is not on the disciplined
timebase is true of the COMB and false of the PPS.** Only the fast output free-runs, and
that is the one carrying the 11.1 ppm error.

The cut-off — half-period ≤ 70 ms, i.e. **any output above 7.14 Hz** — is structural
rather than an oversight. Target-time mode requires one interrupt per edge to program the
next target; at 500 kHz that would be 500 000 interrupts per second.

This also dissolves two apparent contradictions. An earlier bench test found the PEROUT
*did* respond to deliberate frequency steering, and a scope observation found the 1 PPS
and the 500 kHz output holding perfect phase **to each other** while both moved against
GPS. Both follow naturally: the two outputs share one crystal, the comb is seeded from a
target time and then free-runs, and steering the clock moves the seed.

Worth noting that the PPS patch installed on this host exists for exactly this boundary —
its comment records that `500000000LL` was removed from the frequency-mode condition so
that a 1 Hz request uses target-time mode instead of producing a free-running square wave.

## Revised consequences

There is **no driver mode that will phase-control a comb**. Three ways forward:

1. **Discipline the 25 MHz crystal itself.** Then frequency mode is correct too, because
   the free-running divider is dividing a correct clock. This is the strongest fix and it
   promotes an idea previously filed as a nice-to-have to the primary path.
2. **Use the PPS for the epoch and the comb only for interpolation, with its frequency
   measured rather than assumed.** The PPS is phase-controlled and disciplined; the comb's
   offset is large but stable and can be measured against it continuously. This needs no
   hardware change and is exactly the division of labour the architecture already assumes:
   the pulse resolves the integer, the comb interpolates between.
3. Re-seed frequency mode often — weak, since it free-runs between seeds.

Option 2 is available immediately and should be tried before any hardware change.

---

## CORRECTION, 2026-09-11: frequency mode *does* follow the discipline

The measurement above stands — the comb really was ~11 ppm fast. **The interpretation was
wrong.** Frequency mode does not free-run on the raw crystal; it divides the *disciplined*
SYSTIM and tracks the frequency correction exactly.

Measured directly, with `ts2phc` stopped so its servo could not undo the step:

| | |
|---|---|
| comb as-is, servo healthy | **+0.0012 ppm** (i.e. nominal to 1.2 ppb) |
| after a deliberate **+5.000 ppm** step to the PHC | **+5.0014 ppm** |
| **ratio** | **+1.0001** |

(An earlier attempt at this gave ratio 0.089 because `ts2phc` was left running and pulled
the frequency back while the measurement was in progress. Stop the servo, or measure what
the servo is doing rather than what you asked for.)

### So why was the comb 11 ppm off?

Because **the comb's error was the PHC's own frequency error** — they are the same clock.
`ts2phc` had been silently dead for 25.5 hours with its correction frozen and increasingly
stale against a drifting crystal, so the PHC was running fast, and the comb with it. Every
comb measurement in that period was measuring the outage, not the driver.

### The distinction that actually holds

| output | mode | follows frequency | follows phase steps |
|---|---|---|---|
| 1 PPS | target-time | yes | **yes** |
| comb | frequency | **yes** | **no** |

Frequency mode is seeded once and then counts; a phase *step* moves the PHC's time without
moving the divider, so the comb's phase relative to the second shifts while its rate stays
correct.

### Why this is good news

The earlier reading implied the injector could never be frequency-locked without
disciplining the crystal itself. It can. And the true distinction is more useful than the
false one: since the comb follows frequency but not phase steps, **a syntonized PHC keeps
the PPS and comb in a fixed relative phase indefinitely**, while a synchronizing one breaks
that alignment at every correction. That is precisely the argument for the interface bias
trick — see `docs/design/ptp-interface-bias-trick.md`.

The recommendation to discipline the 25 MHz crystal is accordingly **downgraded**: it would
still help with the ±8 ppb of thermal wander, but it is no longer needed to get the comb on
frequency at all.
