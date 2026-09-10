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
