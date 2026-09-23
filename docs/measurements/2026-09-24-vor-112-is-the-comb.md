# The ledger's rank-3 "VOR at 112.0001 MHz" is our own comb — and a caveat on the full sweep

**2026-09-24 · BBG0 tuner mode, VOR dipole on the single feed, comb 32 kHz, `vor_comb_check.py`,
5 blocks × 1 s, OFF→ON→OFF, pins restored as found · Survey's test, lead ran it under lock**

## The headline result is clean

| channel | grid | OFF1 | ON | OFF2 | Δ | |
|---|---|---|---|---|---|---|
| 108.40 DPA | mid-grid | 37.30 | 36.97 | 37.71 | **−0.74** | real VOR, comb-independent (control) |
| **112.00** | **on-grid** | 28.17 | **39.86** | 30.01 | **+9.85** | **tracks the comb — OURS** |

The pre-registered 2×2: **the suspect at 112.000 rises 9.85 dB with the comb and the DPA
control (real VOR, horizontally polarised) stays flat and present.** So 112.000 is the
32 kHz comb's 3500th harmonic, **the ledger's rank-3 "VOR, best non-broadcast candidate"
falls**, and the DPA control both confirms the antenna works and shows the toggle is not
moving something bench-wide (the stop-condition did not fire).

## But the full sweep is messier, and it is Survey's to interpret

| channel | grid | OFF1 | ON | OFF2 | Δ | real-signal level |
|---|---|---|---|---|---|---|
| 108.40 DPA | mid-grid | 37.30 | 36.97 | 37.71 | −0.74 | strong (37) — flat |
| 110.00 | mid-grid | 70.06 | 69.53 | 70.11 | −0.58 | strong (70) — flat |
| 111.60 IKK | **mid-grid** | 17.91 | 31.97 | 19.51 | **+12.46** | **weak (18) — TRACKS** |
| 112.00 | on-grid | 28.17 | 39.86 | 30.01 | +9.85 | tracks |
| 112.10 | off-grid | 21.58 | 57.32 | 21.66 | +35.66 | weak (22) — tracks |
| 112.30 | off-grid | 30.01 | 36.28 | 28.91 | +6.27 | tracks |
| 113.00 | off-grid | 29.65 | 58.26 | 30.86 | +27.41 | weak (30) — tracks |
| 114.20 | off-grid | 38.42 | 38.41 | 38.89 | −0.48 | strong (38) — flat |

**Five of eight channels "track," including 111.60 — a designated MID-GRID control that
should be empty of comb lines by construction.** The pattern is not random: **the three that
do NOT track (108.40, 110.00, 114.20) all have strong real signals (37–70 dB); every channel
that tracks has a weak one (18–30 dB).**

**Lead's read, offered as a read not a verdict (Survey owns the band-plan interpretation):**
the weak-channel "tracks" is most likely the comb's broadband pedestal (measured 19–25 dB
below its lines) plus any comb line the ±several-kHz search window catches, exceeding a weak
real peak — not those nominal positions being comb lines. A strong real signal masks that
contribution; a weak one doesn't. If so, "tracks" is a reliable verdict only where the
nominal frequency is exactly a comb line (112.000) or the real signal is strong enough to
stay the peak. **The 112.000 result stands regardless** — it is on-grid, it rose 9.85 dB, and
the strong-signal controls confirm real carriers stay flat. But **111.60 tracking undercuts
"mid-grid is empty by construction" as a general control premise**, and that is worth Survey's
attention for the ledger and for any future comb-coincidence test.

## Process caveat: gain was too high

ADC peak ran **0.49–0.72 across the sweep** (112.00-ON hit 0.72), against the 0.2–0.4 target.
I set 25.4 dB from a sweep of the DPA channel alone — one of the quieter ones — when the
sweep should have been the loudest channel (110.00 at 70 dB). The +9.85 dB step at 112.000
is far too large to be a compression artefact, so the headline holds; but the weak-channel
behaviour above may be partly compression (the comb's total power desensing a weak channel),
which is a second reason not to read those as comb lines. A re-run at ~19 dB would tighten
the weak-channel picture if Survey wants it. Lesson: **set gain from the LOUDEST channel a
sweep will visit, not the first.**
