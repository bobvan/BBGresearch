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

1. ~~Gain switching inside the session~~ — **RULED OUT (12:56Z):** the same 15-session tuner run with the gain stepped 29.7 → 40.2 → 29.7
   inside every session (bbgld's pattern) gave median **−1965.5 ns, robust sd 21.3 ns, range 59 ns** — indistinguishable from fixed gain.
   (`epochtest-BBG1-20261006T125631Z.json`; `epochtest.py --gain-b 40.2`.)
2. The antenna feed: weaker epoch lines on a live feed (fewer than 25, lower SNR) widen τ's scatter.
3. The receiver: NANO1 (FoB0) / NESDR1 (FoB1) rather than BBG1.
4. ε mismatch between the two epoch segments (the lead's deploy/2026-10-06e now refuses sessions whose ep0/ep1 rates disagree by
   > 0.2 ppm — the first-run artefact above shows why that guard matters).

## Where the field 140 ns most likely comes from (with the lead's overnight check, 46d9d4d)

The lead found the overnight closures correlate with the per-session ε fit (+0.83 FoB0, +0.66 FoB1; slopes +5.2 / +3.6 ns/ppb, far below a
sign slip) and reads it as NOISE in a single 2 s ε fit, multiplied by the placement interval (the arm places every ATSC segment with ep0's
ε alone, across a ~10 s session). This run quantifies that noise: **within a session the two epoch fits of ε differ by ~0.007 ppm sd → ~5 ppb
per single 2 s fit → ~50 ns per session over a 10 s placement**, a large share of the ~140 ns. Here the A → A interval is 2.78 s and uses
the MEAN of two fits (≈ 3.5 ppb → ≈ 10–15 ns), which is why these closures are clean. Remedies, in order: place with the ep0/ep1 mean ε
(the lead's next step); longer epoch segments (ε noise ∝ T^−3/2 for a phase-slope fit); a slow per-dongle ε model (the crystal warms
smoothly: −1.05 → −1.22 ppm over 15 minutes here).

## Addendum (2026-10-06 ~15:10Z): the per-retune shift is two samples

**Derived, not proved.** −1963.6 ns over two retunes is −981.8 ns per retune, and **two samples at 2.048 MS/s are 976.6 ns**,
within 5 ns. So a retune most likely slips the stream by a whole two samples, and is not an analog delay. That makes the shift
**discrete and countable**: correct it by counting retunes between the epoch and the measured segment, never by calibrating a
constant. It bears on the lead's −985 ns constant in the 10-06 free-run test, which is one retune within that test's ~330 ns per
session. **To prove it:** repeat at a second sample rate (2.4 MS/s should give 833 ns per retune), and count retunes per
session in bbgld's record.

**PROVED 2026-12-20 at the second rate (Caleb).** On NewHat, BBG0 (Blog V3, tuner mode) at **2.4 MS/s** in one `read_async` stream lost −826.1, −829.1 and −827.5 ns at three retunes (two samples are 833.3 ns there; a fixed ~1 µs would be 2.36 samples), the PPS reading −1.92 to −2.08 samples independently, with a call to the SAME frequency and a retune without a gain write slipping the same. So it is two samples per `set_center_freq`, not a delay. The watermark solution now counts it from the record (`feature/wms-rtl-retune-slip`). `2026-12-20-bbg0-loses-two-samples-at-every-retune.md`.

**Checked the same day by the lead against bbgld's logs.** Two results:
- **NANO1 (R820T2, MadHat) slips like BBG1.** The epoch closure over a session's four retunes is −3955 ns overnight and −3936 ns
  today, about −984 to −989 ns per retune against 976.6 for two samples. That holds across the replug. So the two-sample
  slip is now seen on two dongles of different makes, both on R820T-family tuners, at 2.048 MS/s. The ~5–12 ns per retune beyond
  two samples is not explained.
- **The lead's −985 ns free-run constant is NOT a retune slip.** Retune counts (ch19 1, ch24 2, ch33 3) and segment offsets are
  identical before and after the replug, and the four-retune closure moved 19 ns, where one extra slip would move it ~977. It
  stays open on the lead's side (candidates: smoothed-ε lag while the free-running comb rate changes; drift in b's training span).
