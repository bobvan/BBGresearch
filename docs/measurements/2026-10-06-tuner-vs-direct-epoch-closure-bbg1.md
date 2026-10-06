# Epoch closure per session on BBG1: tuner mode is stable to ~20 ns, not 140 — the R820T tuner path is not the cause by itself

**Date** 2026-10-06, 12:47–12:56Z · **host** TimeHat · **comb** TimeHat i226 SDP0 PEROUT **32 kHz** (the production frequency; armed
12:47:18Z; PHC free-running at adj 0) → 50 cm → pad B → **BBG1** (R820T Blog unit, Q-branch direct sampling measured) ·
**tool** `tools/epochtest.py` — the lead's `comb_epoch` and closure formula from `src/bbg/bbgad_pn511.py` used **verbatim**, and
bbgld's R1 capture (one `read_async` stream, retune without stopping, 4 × 64 k buffers, 0.3 s settle counted in samples) · 2.048 MS/s,
2²¹ samples per segment · **status: MEASURED**. Raw `~/combprove/epochtest-BBG1-20261006T125405Z.json` (TimeHat).

**The question (the lead, 2026-10-06 morning):** FoB0/FoB1 PN511 sessions show the tuner-mode 30 MHz epoch closure spreading
**~140 ns robust sd per site**, against **±5 ns** for BBG3's HF direct sampling — a per-session component common to all channels,
limiting common view to ~150 ns per slot. Is that the tuner path itself?

## Method

Each session = one fresh open, one continuous stream, **A → B → A**; `comb_epoch` on each A segment gives τ (mod 15.625 µs) and the
sampling-scale error ε; closure = the lead's `dt = Δs / (fs·(1 − ε)) + (τ_B − τ_A)`, wrapped to ±7.8 µs. 15 sessions per mode, gain
fixed at 29.7 in tuner mode (direct sampling has no gain).

- **tuner:** A = 30.048 MHz (n = 939, the lead's epoch tune), B = 521 MHz
- **direct (Q):** A = 5.024 MHz (n = 157), B = 10.016 MHz

## Result

| mode | closure median | **robust sd / session** | sd | range | ε over the run |
|---|---|---|---|---|---|
| **tuner** | **−1963.6 ns** | **20.1 ns** | 19.9 | 64.6 | −1.05 → −1.19 ppm (warming) |
| **direct** | **−21.4 ns** | **15.9 ns** | 17.0 | 59.9 | −1.19 → −1.13 ppm |

All 60 epoch segments fitted 25 lines. **On BBG1, with a clean comb and a fixed gain, tuner-mode closure is stable to ~20 ns per
session — within ~4 ns of direct sampling — not ~140 ns.** The tuner median is **two retunes × −0.98 µs**, matching the lead's
"each retune shifts the sample timeline by ~1.0 µs" (BBG3, 2026-10-05); direct-sampling retunes add ≈ 0.

## The first run, kept (a sign error, and what it looked like)

A first version **subtracted** the sample-count term (`(τ₂ − τ₁) − Δs/fse`) — the mirror the `bbgad_pn511.py` docstring warns about.
It left `2·ε·Δt` (Δt ≈ 2.78 s; ≈ 6.06 µs at ε = −1.09 ppm) in every closure: direct sat at +6.03 µs, and tuner **climbed monotonically
from +3.63 to +4.27 µs across 15 sessions** because ε drifted −1.00 → −1.13 ppm as BBG1 warmed — **an apparent 200 ns "per-session
spread" that was a formula error times a warming crystal.** Same family as the lead's caution that the non-mirror sign choices
miss by µs; any closure statistic should be checked for correlation with ε before it is read as instrument scatter.

## What is left to explain the ~140 ns (candidates, not tested)

1. **Gain switching inside the session** — bbgld steps 29.7 (epoch) → 40.2 (ATSC) → 29.7; a gain step reprograms the R820T IF/VGA and
   can move group delay. This run held gain fixed. **Next test: the same run with the gain switched mid-session.**
2. The antenna feed: weaker epoch lines on a live feed (fewer than 25, lower SNR) widen τ's scatter.
3. The receiver: NANO1 (FoB0) / NESDR1 (FoB1) rather than BBG1.
4. ε mismatch between the two epoch segments (the lead's deploy/2026-10-06e now refuses sessions whose ep0/ep1 rates disagree by
   > 0.2 ppm — the first-run artefact above shows why that guard matters).
