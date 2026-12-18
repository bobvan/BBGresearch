# Comb frequency choice — 32 kHz, and why it is the unique survivor

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**Graduated from memory 2026-09-25** (was `comb-frequency-choice`, an always-loaded index line
pointing at a file recall could no longer reach). Carries the full derivation and its figures, not
just the topic. Folds in the superseded `comb-frequency-pcb-choice` raster analysis. Confidence:
measured / derived as marked.

## Use 32 kHz (half-period 15625 ns) as the standard comb frequency
Measured against the GPS-locked X310 at **−0.01 ppm**, and it clears every target: WWV/WWVH 16.0 kHz,
AM 720 kHz 16.0 kHz, ATSC ch10 pilot 10.6 kHz, WWVB 4.0 kHz, FM 90.9 12.0 kHz. It beats the earlier
50 kHz: 64 kHz line spacing gives more lines per window (34 vs 21) and a larger **15.625 µs** pulse
ambiguity instead of 10 µs.

## On the i226: 32 kHz still stands, and only constraint (2) moves (2026-12-08, the lead; Bob asked)

Derived, assuming the i226's PEROUT edges step on the **3.2 ns** SYSTIM tick that the igc driver's arithmetic favours
(`docs/measurements/2026-12-08-timehat-i226-comb-edges-on-a-3p2-or-6p4ns-grid.md`; a 6.4 ns edge grid is not excluded).
**Update 2026-12-18 (Hardy, from Caleb's measurement): the 3.2 ns tick is now MEASURED** on TimeHat's i226 at one tune
(207 MHz, adj 0, the Airspy Mini, one capture; archive `~/bbg-archive/timehat-band-delay-calretune6-20261218/`). The
32 kHz comb's half-period is 4,882.8125 ticks, a 16-phase truncation sawtooth with f_m = 12 kHz at adj 0; at 207 MHz the
−12 kHz sideband is the strongest family, the carrier 5.6 dB below it and −24 kHz 11.8 dB below, matching a simulated
3.2 ns truncation to 0.2 dB; the 6.4 ns hypothesis's strongest family (+26 kHz) is absent, about 25 dB down. The same
capture's second tune, **30.248 MHz**, agrees: the second and third strongest families are −12 kHz (−19.4 dB) and +12 kHz
(−21.1 dB), the 3.2 ns prediction (−19.3/−21.0), while a 6.4 ns grid would put the ±26 kHz families at −12.4 and
−15.8 dB and they are not among the three strongest (≥ 21 dB down, at least 8.6 dB short). **So 6.4 ns is excluded at two
tunes, 30.248 and 207 MHz, on one card, one capture, adj 0.** Why 12-08 could not separate them (Caleb): at low frequency
6.4 ns's second-order ±12 kHz nearly equals 3.2 ns's first-order ±12 kHz, and that page compared only ±12/±24 kHz;
6.4 ns's first-order ±26 kHz was never looked for.
Walking the constraint chain below on that tick:

| # | constraint | on the i226 |
|---|---|---|
| 1 | realisable (integer-ns half-period, a whole number of cycles per second) | **unchanged**: the driver writes FREQOUT in whole ns; 64 and 12.8 kHz stay silently wrong |
| 2 | null-safe | **moves.** A null (tick-clean half-period at `adj` = 0) needs 3.2 ns to divide the half-period, i.e. 16 to divide `per_ns`: c ≤ 5. So c ∈ {6, 7, 8} is null-safe (one family more than the i210's {7, 8}). But the nearest null sits CLOSER in `adj`: for 32 kHz at **−38.4 ppm** (and **+166.4 ppm** on the other side), against the i210's **+64** (and −448), because 15,625 ns is 4,882.8125 ticks, not 1,953.125. ⚠ *Corrected 2026-12-18 (Hardy): this cell said "±38.4 ppm (the i210's ±64)"; the nulls are NOT symmetric. A null is where 4,882.8125/(1 + adj) is a whole number of ticks: 4,883 at adj = −38.4 ppm, 4,882 at +166.4 ppm (sign: positive adj speeds the PHC, as CLAUDE.md pins it).* |
| 3 | c = 8 dominates c = 7 (carriers lost) | **unchanged**: a property of the frequency, not the card. The new c = 6 members (8, 40, 200 kHz) lose more carriers still |
| 4 | crystal position against the nearest null | re-check per card: TimeHat's i226 ran +24 ppb under discipline (12-08), far from −38.4 ppm |
| 5 | the RTL-SDR fringe hop that killed 160 kHz | **unchanged**: a property of the receiver |

**So 32 kHz stays the standard comb on an i226.** What the finer tick changes is the comb's QUALITY at a given frequency
(about 8 dB less sideband power; the true line dominates its sidebands up to roughly 100 MHz instead of 40 MHz), not the
choice of frequency. At a null the static edge offset is bounded by one tick, 3.2 ns rather than 8, so the closer nulls are
also a smaller hazard. ~~If the edge grid turns out to be 6.4 ns, the nearest 32 kHz null moves to about ±166 ppm and the
conclusion is the same.~~ *(2026-12-18: 6.4 ns is excluded at the one tune measured; for the record its nulls would be at
+166.4 and −243 ppm.)*

## The collision rule and the achievable set
A collision happens exactly when the target is an integer multiple of the comb frequency; even
harmonics leak, so the effective spacing is `f`, not `2f`. Achievable frequencies are doubly
constrained: (1) the PEROUT **half-period** must be an integer ns; (2) one second must hold a whole
number of cycles (or the comb phase walks against the PPS and the epoch stops sitting at a fixed
offset from the second). Half-period = 5e8/f and 5e8 = 2⁸·5⁹, so:

> **achievable f = 2^c · 5^d with c ≤ 8, d ≤ 9**

Between 5 and 300 kHz: 5, 6.25, 6.4, 8, 10, 12.5, 15.625, 16, 20, 25, 31.25, 32, 40, 50, 62.5,
78.125, 80, 100, 125, 156.25, 160, 200, 250 kHz. **Blacklist 156.25 kHz** — it is the gigabit PHY
raster (10 MHz/64) that IS this bench's interference source.

## ⚠ THE TRAP — a wrong comb frequency is invisible
**64 kHz is NOT in the set** (2⁹·5³, c=9): half-period 7812.5 ns, the part programs 7812 and emits
**64004.096 Hz = +64.00 ppm**. That is exactly the −640.0 Hz error seen at 10 MHz *while the comb
line fit residual stayed at 0.3 mHz and run-to-run scatter at 9 mHz*. An error in the assumed comb
frequency is linear in harmonic number, and so is every line's baseband position, so it is absorbed
**completely** into the fitted frequency scale `B` — nothing internal to the measurement can detect
it. **12.8 kHz is NOT either** (2⁹·5², emits +12.80 ppm). Measured vs GPS: 50 kHz +0.00, 62.5 kHz
+0.06, **64 kHz +64.00**, 32 kHz −0.01. Guard: assert `per_ns % 2 == 0 and 1_000_000_000 % per_ns == 0`
before arming (`tools/comb_arm_guard.py --list`), which makes the trap structurally unreachable.

## 32 kHz is the UNIQUE survivor of a constraint chain (derived 2026-09-20, verified both ways)
| # | constraint | excludes | leaves |
|---|---|---|---|
| 1 | **realisable**: half-period integer ns, c ≤ 8 | 12.8, 64 kHz | 23 frequencies |
| 2 | **null-safe**: `per_ns` not divisible by 8, c ≥ 7 | 25/50/100/200, 156.25, … | 6.4, 16, 32, 80, 160 |
| 3 | **c = 8 dominates c = 7** | 16, 80 kHz | 6.4, 32, 160 |
| 4 | **crystal position** (6.4 kHz nearest null at 12.8 ppm; crystals sit 28.6–28.8 ppm) | 6.4 kHz | 32, 160 |
| 5 | **measured fringe hop** | 160 kHz | **32 kHz** |

- **(1)+(2) bound the same exponent from opposite ends.** With `per_ns = 2^(9-c)·5^(9-d)`: c ≤ 6 →
  `per_ns` divisible by 8 → a NULL at `adj = 0` (static-offset hazard); c = 7 → nearest null 4f/1000 ppm;
  c = 8 → 2f/1000 ppm. Realisability needs c ≤ 8, null-safety needs c ≥ 7, so **c ∈ {7, 8}**. Null
  distance scales **linearly with f** — the real "go higher, never denser" support.
- **(3):** c = 7 loses 15 AM + WWV 10 AND 20 MHz; c = 8 loses 7 AM + WWV 20 only. No axis favours c = 7.
- **(5):** 160 kHz wins on paper (5× null margin, +7.0 dB/line, 2× ATSC clearance) but is killed by a
  MEASUREMENT — `rtlsdr-comb-fringe`'s argmax hops between peaks **3.43 µs** apart = **54.9% of a
  160 kHz ambiguity cell** (6.25 µs) but only 11.0% of a 32 kHz cell; a hop past half a cell is an
  unrecoverable integer error, and the σ figure (10.8) would have passed it. **SCOPE LIMIT:** (1)–(4)
  are arithmetic and universal; **(5) is a property of the RTL-SDR** (no hardware timestamps) — a
  design on a timestamping receiver should re-derive (5) and might then prefer 160 kHz.

## Which carriers 32 kHz actually costs (evaluated over the achievable set; all hits exact)
| comb | AM lost | NOAA lost | FM lost | WWV lost | worst ATSC pilot |
|---|---|---|---|---|---|
| 6.4 / **32** / 160 kHz | 7 | 162.400 | 0 | 20 MHz | 5441 Hz |
| 15.625 / 31.25 / 62.5 / 125 kHz | 4 | 162.500 | 20 | all six | 3059 Hz |
| 78.125 kHz | 1 | 162.500 | 4 | all six | 3059 Hz |
| 80 kHz | 15 | 162.400 | 0 | 10, 20 MHz | 10559 Hz |

- **The trade is by PRIME FAMILY, not by band.** 2-rich (`2^8·5^d`) keep FM+WWV, spend AM; 5-rich
  (multiples of 15625) spend FM and *all six* WWV to save AM. AM and NOAA move together — "one comb
  for AM, another for NOAA" buys almost nothing; what trades is AM/FM against WWV.
- **No achievable frequency clears all of NOAA.** 162.400 MHz = 2⁸·5⁵·7·29 is divisible by any f with
  c ≤ 8, d ≤ 5; escaping needs d ≥ 6, which lands on 162.500. **One NOAA channel is always lost; only
  which is a choice.**
- **32 kHz ranks 4th of 23** by channels lost (7 AM + 1 NOAA + 1 WWV = 9); the only ones that beat it
  (78.125, 156.25) sacrifice **every WWV frequency** — and WWV is this bench's ONLY external truth,
  which an estimator needs to be audited at all. So 32 kHz stays; the question is closed, not open.

## ATSC pilot immunity is a property of the PAIR, not of ATSC
Every US TV channel edge is a multiple of 2 MHz = **62.5** comb spacings, so an edge's fractional
position is 0 or 0.5. The pilot is edge + 309,440.559 Hz = **9.670017** spacings (frac 0.670017), and
0.670017 + {0, 0.5} is never an integer — so every VHF-high/UHF pilot sits at **5440.6 Hz or 10559.4 Hz**
from the nearest comb line (~10³× any search window). Clears the entire ATSC record retroactively,
including the ch26/ch22 desense check. ⚠ Do NOT use the rounded 0.31 MHz pilot offset (gives frac 0.6875,
6000/10000 Hz — wrong by ~10%). And ⚠ worst-case pilot-to-line distance runs 559 Hz (5/10 kHz comb) to
90 kHz (200 kHz comb) — **recompute for any new comb frequency; do not carry the 32 kHz result across.**

## Per-job comb frequency is legitimate (Bob, 2026-09-20)
The comb never leaves the node — it is injected into the local receiver's own antenna path and is not
transmitted, so it carries no interoperability constraint; different nodes may run different comb
frequencies and one node may change between jobs. Switching is cheap in the epoch (every achievable
period divides one second → re-pinned at zero, no phase to re-acquire) and in coherent gain (spent by
~0.9 s). The cost: each comb frequency is a separate INSTRUMENT STATE needing its own calibration
(envelope, UHF reach `f_comb/f_RF`, desense, LO placement vs the fit degeneracy) and its own ambiguity
`1/f` (31.25 µs at 32 kHz = 54σ against a dongle's 581 ns PPS; 4 µs at 250 kHz = only 6.9σ — the top of
the range is not available on a cheap node). **How to apply:** a *validated table* of allowed
frequencies with per-frequency calibration, never free choice; a frequency change inside a measurement
series is a hardware swap and obeys the interleave rule, not the sweep.

## PCB / injector-board choice (from the superseded comb-frequency-pcb-choice, 2026-09-17)
Comb frequency is the only reach lever left (the edge-rate lever is spent), but it is chosen on
PHY-raster collisions, not reach — comb SNR is already ~66 dB below the timing floor, so per-line gain
buys nothing; acquisition binds. The fitter recovers spacing to 0.05 Hz and lands phase 100% down to
23 lines, 60% at 11, 0% at 5 — so **320 kHz (7.5 lines in a 2.4 MHz dongle window) is unavailable to a
dongle node**. Collisions fall at `lcm(f_c, 156250)`, and **the axis is NOT monotonic**:

| f_c | lines / 2.4 MHz | after combination | collision every |
|---|---|---|---|
| **32 kHz** | 75 | +0.0 dB | 20.0 MHz |
| 50 kHz | 48 | +1.9 dB | 1.25 MHz — worse |
| 78.125 kHz | 31 | +3.9 dB | 0.156 MHz — every raster line |
| 100 kHz | 24 | +4.9 dB | 2.5 MHz — worse |
| 320 kHz | 7.5 | +10.0 dB (unfittable) | 40.0 MHz |

50 and 100 kHz are *worse* than 32 kHz; 78.125 kHz collides with every raster line. (The board doc
originally recommended 64 kHz — **struck: unrealisable, +64 ppm silently.** Use 32 kHz.)

## The generalisable rule (Caleb)
A differential between two channels cancels a constant offset by construction, so **a differential can
never audit its own estimator.** Keep at least one observable with external truth in every campaign or
estimator bias is structurally undetectable. (The comb is unnecessary for the NOAA shared-reference
*measurement* and necessary for its *audit*.)

Related: `carrier-viability-ledger`, `perout-tick-quantization-design`, `comb-period-must-divide-one-second`,
`rtlsdr-comb-fringe`, `comb-processing-gain`, `constant-offset-needs-known-truth`.
