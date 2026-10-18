# 2026-10-18 Holdover replay: a clock that loses GNSS, steered by continuous ch33 from a clock that has it

**The lead, 2026-10-18, offline on run5 (2026-10-12). Bob asked for it; the spec for gaps and the CPU step is Hardy's (HAT
item 2). Confidence marks: [M] measured, [D] derived, [A] assumed.**

## Result

On run5's night, a simulated **remote-GNSS** clock is steered only by continuous PN511 time transfer on ch33 from the other
site's GNSS-locked clock. Over 1-hour simulated GNSS outages, inside stretches where the transfer chain is unbroken:

| denied clock (crystal as on 10-12) | free hold, no steering | duty-cycled, 2 s per 30 s (best loop) | **continuous (best loop, τ_L = 3 s)** |
|---|---|---|---|
| MadHat (i210 XO, NOT yet foamed) | 29 µs rms | 0.62 µs (τ_L 10 s) | **50 ns** rms (p90 55, worst 65) |
| NewHat (i210 XO, Pi fan cycling) | 42 µs rms | 4.6 µs (τ_L 30 s) | **92 ns** rms (p90 108, worst 134) |

- **Continuous observation buys 12× (MadHat) to 50× (NewHat) on the same fields, the same night, and the same clocks**
  [M, replay]. The duty-cycled arm is tt5's same-data control: identical measurements, kept 2 s in every 30 s.
- **It does not reach the 20 ns target on these crystals.** Tightening the loop helps all the way down to 3 s, so the i210
  XO's wander still dominates over the transfer noise [D].
- **The worst instant in each hour is 0.3 µs (MadHat) and 1.0 µs (NewHat)** at τ_L 3 s (median over outages). These are
  likely the 10 s measurement holes at each HF epoch, which the loop bridges on a held integral while the XO moves [D, not
  isolated]. A UHF-visible watermark (no epochs) removes those holes.
- **The transfer chain broke 8 times in 8 h** (holes of 10–26 min; tie-gate drops and drop-report rules). The table scores
  only outages with ≥ 85 % measurement coverage, so **a real clock on run5's chain would have done worse** than this table
  in those holes: see *Gaps* below.

## Gaps and the CPU step (Hardy's cases)

A forced measurement gap at the outage midpoint, the PI integral held across it. Median over outages, the error at the
gap's end:

| gap | MadHat τ_L 5 / 10 s | NewHat τ_L 5 / 10 s |
|---|---|---|
| 30 s | 0.35 / 0.32 µs | 1.0 / 2.2 µs |
| 300 s | 2.0 / 2.4 µs | 12.0 / 14.6 µs |
| 1800 s | 34 / 37 µs | 99 / 140 µs |

- **A 5-minute gap breaks NewHat's comb-cell survival** (12–15 µs against the 7.8 µs half-cell). MadHat survives it at 2 µs.
  So the oscillator sizes the gaps a clock can bridge, and on these crystals a single dropped HF tie (a 5-min hole) is
  already the limit.
- **The CPU step** (−75 ppb per core, 10-min time constant, starting 20 min in): −75 ppb (one core) and −300 ppb (four
  cores) move the 1-hour rms by < 1 ns at τ_L 5–10 s, and by +40 ns at τ_L 30 s. **Continuous steering absorbs it**, as long
  as the loop is tighter than the step's time constant. Hardy's peak local stability (|Δ²x|/(√2τ), median over outages) is in
  the table below.

| | stab 30 s | stab 300 s |
|---|---|---|
| MadHat free | 2.8e-8 | 2.2e-8 |
| MadHat continuous τ_L 3 / 10 s | 1.7e-8 / 2.5e-8 | 1.5e-9 / 2.0e-9 |
| NewHat free | 9.1e-8 | 5.1e-8 |
| NewHat continuous τ_L 3 / 10 s | 4.7e-8 / 1.2e-7 | 4.9e-9 / 8.6e-9 |

Steering lowers the 300 s statistic 10–15× but not the 30 s one: below the loop's time constant the clock is the crystal.

## Method

`tools/contobs_reduce/replay.py` (selftest fires the loop, the held integral and the sign), on `tt6.py` output.

- **Transfer error E** per field: `tools/contobs_reduce/tt6.py`, Survey's tt5 with the plumbing generalised. It reproduces
  her published run5 TDEV table to ≤ 0.05 ns at every τ (11.39 / 11.18 / 12.41 / 11.33 ns at 2 / 4 / 8 / 16 min; duty control
  28.6 / 24.6 / 16.1 / 14.8 ns), from a 500 Hz average of run5's 4 kHz pilot.
- **The denied clock's free oscillator**, from its own record: x_xo = e − ∫a, with e = PHC − GNSS = −phase_ns (EXTINT) and
  a the steering bbgld actually applied (positive speeds the clock). e is smoothed over 15 s first, so the EXTINT's own white
  noise (4–8 ns at 1 s on NewHat, the double-rise glitch) is not replayed as oscillator noise.
- **The measurement**: m = x_sim + E − ⟨E⟩_pre. ⟨E⟩_pre is E's mean over the 30 min before the outage: the constant a real
  clock learns while it still has GNSS (a warm arm). 1-s means of ≥ 20 fields.
- **The loop**: type-2 PI at 1 Hz, ζ = 0.7, natural time constant τ_L (kp = 2ζ/τ_L, ki = 1/τ_L²). In a measurement hole the
  integral is held and P is zero. It starts from bbgld's own 300 s average applied frequency.
- **Outages**: 1 h, starting every 10 min where the 30 min before and the hour itself have ≥ 85 % measurement coverage.
  That gives 9 starts per clock, **overlapping and from two run5 pieces, so not independent**.

## Caveats

- **One night, one channel (ch33), two sites; the crystals as they were on 10-12.** MadHat was foamed on 10-15, so its
  numbers here are its BARE crystal. NewHat's fan was cycling its crystal.
- **The duty-cycled column uses this simple PI, not bbgld's KF.** bbgld's own measured LOCKED-to-HOLDOVER results on 10-15/16
  (0.7 µs MadHat, 1.6 µs NewHat, 4 h windows, different days and conditions) are the better duty-cycled reference. Both say
  continuous is roughly an order of magnitude better.
- **The 15 s smoothing of e** hides any oscillator wander faster than 15 s. That wander is below the EXTINT's resolution
  anyway, but it makes the τ_L = 3 s figures **optimistic by an unknown amount** [A].
- **⟨E⟩_pre carries the run's de-meaning**: tt6 de-means E over the whole run, and the replay then re-estimates the constant
  from the 30 min before each outage, so no future data enters the steering. The chain blocks' whole-cell alignment, though,
  used the whole run [D].
- **Scored only where the chain is unbroken.** The 8 breaks of 10–26 min in 8 h are the largest error source a real clock
  on this chain would meet, and this table excludes them by construction.

## What it means for the HAT and for Step 1

- **The oscillator matters again once observation is continuous, through the gaps, not the loop.** A crystal that bridges
  a 5-min hole within the 7.8 µs half-cell needs σ_y ≲ 2.6e-8 at 300 s. NewHat's bare i210 with a cycling fan does not
  reach that; MadHat's does, just. *Derived from the gap table.*
- **The holes are mostly ours to remove.** The 10 s HF epochs, the dropped ties and the chain breaks are all
  watermark-and-tie engineering. A UHF-visible watermark on the continuous leg removes the epochs and the retune ties
  (FoB0 rebuild plan).
- **To approach 20 ns**, the steered error needs both a quieter crystal (a TCXO, inside the charter; not an OCXO) and the
  holes closed. This replay cannot separate how much each contributes, because the measurement noise (~44 ns per second,
  12–18 ns of site-local field wander at 15–30 s) sits close to the crystal term at τ_L = 3 s.
