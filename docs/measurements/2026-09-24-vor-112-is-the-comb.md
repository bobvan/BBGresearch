# The ledger's rank-3 "VOR at 112.0001 MHz" is our own comb — and a caveat on the full sweep

**2026-09-24 · BBG0 tuner mode, VOR dipole on the single feed, comb 32 kHz, `vor_comb_check.py`,
5 blocks × 1 s, OFF→ON→OFF, pins restored as found · Survey's test, lead ran it under lock**

## The headline result is clean

| channel | grid | OFF1 | ON | OFF2 | Δ | |
|---|---|---|---|---|---|---|
| 108.40 ~~DPA~~ | mid-grid | 37.30 | 36.97 | 37.71 | **−0.74** | real off-air signal, comb-independent (control). ⚠ *corrected 2026-10-03:* **the 108.40 line is NOT DPA** — the FAA record puts the DuPage VOR/DME at **114.55 MHz** (TACAN 92Y) since **2025-07-11**, same site; 108.4 was its pre-2025 channel. The line is a real off-air navaid-band carrier of **unknown identity** until its Morse ident is read from the raw; its role as a comb-independent control is unaffected |
| **112.00** | **on-grid** | 28.17 | **39.86** | 30.01 | **+9.85** | **tracks the comb — OURS** |

The pre-registered 2×2: **the suspect at 112.000 rises 9.85 dB with the comb and the DPA
control (a real off-air VOR, horizontally polarised) stays flat and present.** So 112.000 is the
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

**The mechanism is PM sidebands, not a pedestal (Survey's diagnosis, verified here from the
recorded offsets).** My first read said "broadband pedestal"; that was wrong. Every tracking
channel's comb-ON peak lands on a **SYSTIM PM sideband** — `nearest comb line + k·4457.1 Hz`
— to within 30 Hz, five for five:

| chan | nearest line | measured | k | predicted | miss |
|---|---|---|---|---|---|
| 111.60 | −16000 | −2648.2 | +3 | −2628.7 | −19.5 |
| 112.00 | 0 | +4426.6 | +1 | +4457.1 | −30.5 |
| 112.10 | −4000 | +449.8 | +1 | +457.1 | −7.3 |
| 112.30 | −12000 | −3095.6 | +2 | −3085.8 | −9.8 |
| 113.00 | −8000 | −3551.1 | +1 | −3542.9 | −8.2 |

A pedestal lifts the window uniformly and its argmax would wander; it cannot place a peak on
a specific predicted line five times. And the three non-tracking channels have offsets that
move <4 Hz across the toggle (108.40 +508→+505, 110.00 −538→−541, 114.20 +1394→+1392) — real
carriers. So my weak/strong *selection* was right and the *agent* was wrong: a strong real
signal (37–70 dB) masks the sidebands, a weak one (18–30 dB) cannot. **111.60 tracked because
its real signal is 18 dB, not because mid-grid failed** — mid-grid is empty of comb LINES by
construction, but not of the ±4457 Hz sideband family that reaches out to the ±16 kHz
half-spacing. The refinement: a mid-grid point is a clean control only when it also carries a
strong real signal (DPA at 37 dB worked; IKK at 18 dB did not).

**Consequence beyond the VOR row (Survey, `e6cb24b`):** the comb contaminates up to **16 kHz
from its nearest line**, not just the grid positions — so a collision table computed from
grid arithmetic alone understates the comb's reach and is a *lower bound* on what is spoiled.
The ledger's ATSC structural-immunity argument is amended: the pilot's true clearance from
the nearest sideband is ~983 Hz (k=1), not the ~5.4 kHz line clearance — 5.5× smaller. The
immunity survives (pilot search windows are far under 983 Hz) but is now quoted at the margin
that actually applies.

**The 112.000 result stands regardless** — on-grid, +9.85 dB, strong-signal controls flat.

## Process caveat: gain was too high

ADC peak ran **0.49–0.72 across the sweep** (112.00-ON hit 0.72), against the 0.2–0.4 target.
I set 25.4 dB from a sweep of the DPA channel alone — one of the quieter ones — when the
sweep should have been the loudest channel (110.00 at 70 dB). The +9.85 dB step at 112.000
is far too large to be a compression artefact, so the headline holds; but the weak-channel
behaviour above may be partly compression (the comb's total power desensing a weak channel),
which is a second reason not to read the weak channels quantitatively. A re-run at ~19 dB would tighten
the weak-channel picture if Survey wants it. Lesson: **set gain from the LOUDEST channel a
sweep will visit, not the first.**
