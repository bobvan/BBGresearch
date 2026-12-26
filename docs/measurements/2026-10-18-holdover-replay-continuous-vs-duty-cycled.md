# 2026-10-18 Holdover replay: a clock that loses GNSS, steered by continuous ch33 from a clock that has it

**The lead, 2026-10-18, offline on run5 (2026-10-12). Bob asked for it; the spec for gaps and the CPU step is Hardy's (HAT
item 2). Confidence marks: [M] measured, [D] derived, [A] assumed.**

## Correction, 2026-10-18 evening: rerun on d0-refined ties

*The numbers below this section are the ORIGINAL run, kept as published. This section supersedes them where they differ.*

**What changed.** Survey found that tie5's coarse d0 (an FFT argmax on one chunk, 1.95 Hz bins) was up to ~0.9 Hz off: over
all 279 epochs the largest |d0_ref − d0_raw| is 0.87 Hz on NewHat (rms 0.37) and 0.24 Hz on MadHat. That biased the HF ties
through tau's first-order d0 sensitivity (~10 ns/Hz on NewHat, 1–2 ns/Hz on MadHat); an eps swap was only how it showed.
Over the epochs passing the gate in BOTH versions (125 NewHat, 134 MadHat), the ties moved 2.39 ns rms (max 14.2 ns) on NewHat
and 0.18 ns rms on MadHat. She reran all 279 run5 epochs with d0 refined to the line-power peak. **E's TDEV moves by ≤ 0.9 ns at every τ.** It is now 11.18 / 10.99 / 11.54 / 11.39 ns
at 2 / 4 / 8 / 16 min, with 24,105 s in 7 pieces (was 22,492 s in 9). The NewHat gate drops went from 15 to 11. tt6 on her new
ties reproduces her new table exactly, and the replay below was rerun on that tt6 output with the same code and settings.
The same fix is in contobs_tie (61be9e7).

**Two things changed at once, so they are separated here (Caleb's review).** The rerun scores **10 outages per clock (was
9)**: the chain now breaks 6 times, not 8 (7 pieces, was 9), so one more 1-hour start (t0 = 20,350 s, earlier than the first
original one) passes the 85 % coverage test. The other 9 starts are identical. The middle column below is the new ties on
those SAME 9 outages, which is the d0 effect alone. The right column adds the tenth outage.

| median over outages [M, replay] | original (9 outages) | **new ties, same 9 outages** | new ties, all 10 |
|---|---|---|---|
| MadHat continuous, τ_L 3 s (its optimum) | 50.4 ns | **50.3 ns** | 50.9 ns |
| NewHat continuous, τ_L 2 s (its optimum) | 85.5 ns | **84.9 ns** | 82.2 ns |
| perfect-crystal floor, τ_L 3 s (MadHat's optimum) | 44.7 ns | **44.6 ns** | 45.6 ns |
| perfect-crystal floor, τ_L 2 s (NewHat's optimum) | 46.7 ns | **46.6 ns** | 48.8 ns |
| perfect-crystal floor, τ_L 60 / 120 s | 28.1 / 25.4 ns | **28.2 / 25.5 ns** | 29.8 / 27.7 ns |
| crystal in quadrature at each optimum [D] | MadHat 23.3, NewHat 71.6 ns | **23.3, 71.0 ns** | 22.6, 66.1 ns |
| free hold rms | 29.3 / 41.6 µs | **29.3 / 41.6 µs** | 28.4 / 46.4 µs |
| gap end 300 s, τ_L 5 / 10 s, MadHat | 1.99 / 2.38 µs | **1.99 / 2.38 µs** | 2.02 / 2.46 µs |
| gap end 300 s, τ_L 5 / 10 s, NewHat | 12.0 / 14.6 µs | **12.0 / 14.6 µs** | 10.5 / 10.8 µs |
| gap end 30 s, τ_L 5 / 10 s, NewHat | 1.02 / 2.16 µs | **1.02 / 2.16 µs** | 1.12 / 1.94 µs |
| gap end 1800 s, τ_L 5 / 10 s, MadHat / NewHat | 34 / 37; 99 / 140 µs | **34 / 37; 99 / 140 µs** | 27.4 / 33.2; 92 / 116 µs |

- **The d0 correction itself moves the replay by ≤ 0.6 ns**: continuous and floor rows −0.1 to −0.6 ns. The free-hold and gap
  rows are unchanged to 0.1 %, as they must be, since they barely use the transfer.
- **Every larger was/now difference comes from the added outage, not from d0.** That is the sample spread of a 9–10-outage
  median: free hold and the 1800 s gap end are crystal-only, yet they move 10–20 % with one outage.
- **Read NewHat's 300 s gap end as a band of ~10–15 µs, not a point.** It sits above the 7.8 µs half-cell either way.
- **Other figures from the 10-outage run:** duty-cycled 2 s / 30 s best 0.61 µs (MadHat, τ_L 10 s) / 4.47 µs (NewHat, τ_L 10 s;
  4.50 at 30 s), so the continuous gain is 12× / 54×. ADEV 300 s steered at τ_L 3 s 2.79e-10 / 5.20e-10. Floor ADEV 30 s 2.29e-9
  (τ_L 3 s) / 8.9e-10 (τ_L 30 s). CPU step (4 cores) at τ_L 5–10 s still < 1 ns; τ_L 30 s
  was not rerun.

**Every conclusion of the page stands:**
- MadHat is mostly measurement-limited and NewHat crystal-limited.
- A 5-minute gap breaks NewHat's comb-cell survival while MadHat bridges it.
- 20 ns is not reached, not even by a perfect crystal (25.5 ns at a 2-min loop on the same 9 outages, 27.7 on all 10).
- The crystal requirement is still set at 30 s.

Rerun data (the lead's working copy, not an archive): ~/bbg-tt/d-replay-d0ref/ (cont / floor / duty .txt and .json). A
τ_L 3 s duty-cycled loop diverges on 2 s / 30 s data, so it is not a usable setting; the original grid did not include it.

## Result

*Amended the same day after Hardy's and Caleb's reviews: an interior optimum (τ_L 1–2 s tried), a perfect-crystal control
that gives the measurement floor, record ADEV, and the 30 s peak shown to be a hole artefact. The first version said "the i210
XO still binds"; for MadHat that was **wrong**: at its optimum MadHat is mostly measurement-limited.*

On run5's night, a simulated **network-GNSS** clock is steered only by continuous PN511 time transfer on ch33 from the other
site's GNSS-locked clock. Over 1-hour simulated GNSS outages, **conditional on the transfer chain being unbroken** (scorable
outages exist in two of run5's pieces only; the chain broke 8 times in 8 h):

| denied clock (crystal as on 10-12) | free hold | duty-cycled 2 s / 30 s (best τ_L) | **continuous (best τ_L)** | perfect-crystal floor, same τ_L |
|---|---|---|---|---|
| MadHat (i210 XO, NOT yet foamed) | 29 µs rms | 0.62 µs (10 s) | **50 ns** rms (3 s; p90 55) | 45 ns |
| NewHat (i210 XO, Pi fan cycling) | 42 µs rms | 4.6 µs (30 s) | **86 ns** rms (2 s; p90 ~130) | 47 ns |

- **Continuous observation buys 12× (MadHat) to 50× (NewHat)** over the same fields duty-cycled (tt5's same-data
  control) [M, replay].
- **The perfect-crystal control** (x_xo ≡ 0) is the measurement floor: **45 ns at τ_L 3 s, falling to 28 ns at 60 s and
  25 ns at 120 s**. A noisy crystal forces a fast loop, and a fast loop passes the measurement's ~44 ns-per-second noise.
  - In quadrature, the crystal adds ~23 ns to MadHat (√(50.4² − 44.7²) = 23.3) and ~72 ns to NewHat (√(85.5² − 46.7²) = 71.6)
    at their optima [D]. This is an approximation: the floor and the steered run share the same E, so the two terms are not
    independent (Caleb).
  - So **MadHat is mostly measurement-limited; NewHat is crystal-limited.**
- **20 ns is not reached, and not by a better crystal alone.** A perfect crystal with a 2-min loop still gives 25 ns on this
  one-channel transfer. Reaching 20 ns needs a quieter crystal (so the loop can slow down) AND a better transfer: more
  channels, and no HF-epoch ties [D].
- **The worst instant in each hour** is 0.3 µs (MadHat) and 0.9–1.0 µs (NewHat), at the 10 s HF-epoch measurement holes. The
  30 s local statistic confirms this (next section).

## Gaps and the CPU step (Hardy's cases)

A forced measurement gap at the outage midpoint, the PI integral held across it. Median over outages, the error at the
gap's end:

| gap | MadHat τ_L 5 / 10 s | NewHat τ_L 5 / 10 s |
|---|---|---|
| 30 s | 0.35 / 0.32 µs | 1.0 / 2.2 µs |
| 300 s | 2.0 / 2.4 µs | 12.0 / 14.6 µs |
| 1800 s | 34 / 37 µs | 99 / 140 µs |

- **A 5-minute gap breaks NewHat's comb-cell survival** (12–15 µs against the 7.8 µs half-cell). **MadHat bridges it with
  ~4× margin (measured).**
- **Requirement (Hardy's restatement).** Bridging 5 min needs the MEAN rate error over the gap, relative to the held
  integral, ≤ 2.6e-8. That is break-even, and the local term only. With the ~3× margin used for the 30 s cadence it is
  ~9e-9, less the SigClock rate-prediction error. The mapping from a host's 300 s stability statistic to its gap error
  differs ~3× between these two hosts, so state the requirement as a mean rate error, not a σ_y.
- **The CPU step** (−75 ppb per core, 10-min time constant, starting 20 min in): one core (−75 ppb) and four cores (−300 ppb)
  move the 1-hour rms by < 1 ns at τ_L 5–10 s, and by +40 ns at τ_L 30 s. **Continuous steering absorbs it.**

## Stability statistics (Hardy's asks 2 and 4)

Medians over outages, at the continuous optimum and its neighbors. *Peak* is the worst local |Δ²x|/(√2τ). *Away* excludes
windows within 60 s of a measurement hole of ≥ 5 s.

| | ADEV 30 s | ADEV 300 s | local 30 s: peak / median / peak away from holes |
|---|---|---|---|
| MadHat free | 8.0e-9 | 9.3e-9 | 2.8e-8 / 5.1e-9 / 2.4e-8 |
| MadHat continuous τ_L 3 s | 2.6e-9 | **2.8e-10** | 1.7e-8 / 1.6e-9 / 7.5e-9 |
| NewHat free | 3.9e-8 | 2.3e-8 | 9.1e-8 / 3.2e-8 / 8.1e-8 |
| NewHat continuous τ_L 3 s | 5.2e-9 | 5.2e-10 | 4.7e-8 / 2.2e-9 / 8.8e-9 |
| perfect crystal τ_L 3 s (floor) | 2.3e-9 | 2.4e-10 | 1.3e-8 / 1.5e-9 / 7.4e-9 |
| perfect crystal τ_L 30 s (floor) | 8.8e-10 | 1.4e-10 | 2.7e-9 / 5.9e-10 / 2.4e-9 |

- **HAT item 2's σ_y ≤ 3e-10 over 30–300 s.**
  - At 300 s, the MadHat-steered clock is **≈ at the limit** (2.8e-10). That is not a pass: a 1 h outage holds only ~11
    non-overlapping 300 s intervals and the 9 outages overlap, so the interval is wide, roughly ±30 % per outage (Hardy).
    NewHat's misses by ~1.7×.
  - **At 30 s nothing steered meets it, not even a perfect crystal** (2.3e-9 at τ_L 3 s, 8.8e-10 at 30 s). The transfer cannot
    deliver 3e-10 at 30 s. If the HAT needs that at 30 s, the oscillator alone must supply it, with τ_L ≫ 30 s. **So the crystal
    requirement is set at 30 s, not by the gaps** (Hardy).
- **The 30 s PEAK is a hole artefact, not the crystal** (Hardy's reading, confirmed). Away from holes MadHat's steered peak
  falls from 1.7e-8 to 7.5e-9 (≈ the perfect-crystal floor), and the median is 1.6e-9. The first version's explanation
  ("below the loop's time constant the clock is the crystal") was wrong: τ_L 3–10 s is below 30 s.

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
- **Loop grid:** τ_L 1, 2, 3, 5, 10, 20, 30, 60, 100, 120 s. The optimum is interior: 3 s for MadHat (50.4 ns, against 52.8 at
  2 s and 68.3 at 1 s) and 2 s for NewHat (85.5 ns, against 88.0 at 1 s and 92.4 at 3 s).
- **Perfect-crystal control:** the same measurements and loop with x_xo ≡ 0 (`--noise-only`).

## Caveats

- **One night, one channel (ch33), two sites; the crystals as they were on 10-12.** MadHat was foamed on 10-15, so its
  numbers here are its BARE crystal. NewHat's fan was cycling its crystal.
- **The duty-cycled column uses this simple PI, not bbgld's KF.** bbgld's own measured LOCKED-to-HOLDOVER results on 10-15/16
  (0.7 µs MadHat, 1.6 µs NewHat, 4 h windows, different days and conditions) are the better duty-cycled reference. Both say
  continuous is roughly an order of magnitude better.
- **The 15 s smoothing of e is bounded, not unknown** (Caleb). Under a LOCKED servo, the crystal's fast wander lives mostly in
  ∫a, which is not smoothed. e holds only the servo's residual, a few ns at 1 s, so the smoothing hides at most that.
- **Mode check (Caleb's A), done:** every scored outage was LOCKED throughout on both hosts. The largest stretch with no
  LOCKED e is 1 s, so no XO excursion was replaced by interpolation.
- **Alignment of a against e (Caleb's B), scanned k = −2..+2 s.** x_xo's 1 s TDEV is smallest at k = 0 (NewHat 5.3 ns,
  MadHat 3.2 ns). At 4 s a −1 s lag is better by 1–2 ns, which fits NewHat's N/S read-time state (e stamped 0 or 1 s
  late). That is negligible at 50 ns; it matters for a 20 ns comparison.
- **Shared and missing noise (Caleb's D).** The denied site's own EXTINT noise appears in E (−n) and in x_xo (+S(n)) and
  partly cancels (optimistic), while in a real outage that site has no EXTINT in E (pessimistic). Each is a few ns:
  negligible here, but named for the 20 ns comparison.
- **⟨E⟩_pre carries the run's de-meaning**: tt6 de-means E over the whole run, and the replay then re-estimates the constant
  from the 30 min before each outage, so no future data enters the steering. The chain blocks' whole-cell alignment, though,
  used the whole run [D].
- **Scored only where the chain is unbroken.** The 8 breaks of 10–26 min in 8 h are the largest error source a real clock
  on this chain would meet, and this table excludes them by construction.

## What it means for the HAT and for Step 1

- **The crystal matters through two channels**:
  - **the gaps it can bridge:** a mean rate error ≤ 2.6e-8 over 5 min at break-even, ~9e-9 with margin;
  - **how slow a loop it allows:** a quiet crystal lets τ_L grow toward the 25–28 ns measurement floor at 1–2 min, where a
    noisy one forces a 2–3 s loop that passes ~45 ns of measurement noise.
  A TCXO (inside the charter; not an OCXO) is the lever for both.
- **The holes are mostly ours to remove.** The 10 s HF epochs, the dropped ties and the chain breaks are all
  watermark-and-tie engineering. A UHF-visible watermark on the continuous leg removes the epochs and the retune ties (FoB0
  rebuild plan). That also removes the 30 s stability peak.
- **20 ns needs the transfer improved as well:** a perfect crystal still gives 25 ns here. Candidates are several channels
  averaged (the site-local wander is independent across sites; whether it is independent across channels is not yet
  measured), and ties without retunes.
