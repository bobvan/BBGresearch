# NewHat's 240 s crystal cycle collapses when the pn511 cadence goes 240 s → 30 s; a sample-indexing bug inflated its 10 s XO ADEV 11×

**Date:** 2026-10-11 (Caleb). **Status:** measured; the load-vs-supply split is open.

## Conditions

| | |
|---|---|
| hosts | NewHat (F9T EXTINT, i210 crystal); MadHat (ZED-X20P, fixed time mode) as the control |
| observable | bbgld EXTINT log `/var/lib/bbgld/extint-*.csv`: `applied_ppb` (the frequency the EXTINT PI applies; NewHat kp 0.4 / ki 0.08, unchanged since 10-07) and `phase_ns`. LOCKED rows, `ok=1`, glitch 0, abs(phase) ≤ 300 ns |
| "crystal" | applied + d(phase)/dt per second, a loop-gain-independent cross-check; it agrees with the applied-only fold to ≤ 0.5 ppb in every cell below |
| fold | 1200 s centred running-mean high-pass, then mean per phase bin of `t mod P` (12 bins at 240 s, 6 at 30 s); "p-p" is max − min bin mean, "se" the largest bin standard error |
| change | pn511 `period_s` 240 → 30 at **19:51:52Z** (lead, schedule.json). The radio/CPU duty becomes near-constant instead of a burst every 240 s |
| before | NewHat 01:55–18:29Z 10-11 (12.4 h), and 20:21–23:50Z on 10-10 (3.5 h, same UTC hours as "after") |
| after | 20:21:30–~23:50Z 10-11 (2.3 h), excluding the bbgld restarts at 20:46Z and 21:40:59Z (±1 min). Campaign windows 18:29–20:19Z excluded entirely |
| not a factor | the KF Q_FREQ change at 21:40:59Z (the KF estimates only; it never touches adjfine — lead, corrected to me) |

## Result

| NewHat | 240 s fold p-p | 30 s fold p-p | ADEV 30 s | 100 s | 300 s |
|---|---|---|---|---|---|
| 10-10 20:21–23:50Z, 240 s cadence | **74.2 ppb** (se ≤ 1.2) | 0.4 (se ≤ 0.9) | 2.0e−8 | 3.6e−8 | 2.2e−8 |
| 10-11 01:55–18:29Z, 240 s cadence | **17.6 ppb** (se ≤ 0.5) | 0.8 (se ≤ 0.3) | 1.4e−8 | 2.1e−8 | 2.5e−8 |
| 10-11 20:21–23:50Z, **30 s cadence** | **3.9 ppb** (se ≤ 0.9) | 0.6 (se ≤ 0.6) | **5.9e−9** | **6.4e−9** | 1.2e−8 |

| MadHat (control) | 240 s fold p-p | 30 s fold p-p | ADEV 30 s | 100 s | 300 s |
|---|---|---|---|---|---|
| 10-11 before 18:29Z | 3.8 (se ≤ 0.3) | 0.3 | 1.5e−8 | 1.2e−8 | 1.5e−8 |
| 10-11 after 20:21Z | 6.3 (se ≤ 0.8) | 1.0 | 1.1e−8 | 1.3e−8 | 1.3e−8 |

1. **The 240 s line collapses** on NewHat, 4.5× against the 12 h average and 19× against the same UTC hours the evening before. That is the outcome agreed in advance as the only conclusive one, because grid sessions at 240 s multiples and the keep_every_k raw writes leave some 240 s structure. The residual 3.9 ppb is about that size. **It is not time of day:** the 10-10 window at the same hours carried the largest line.
2. **No line appears at 1/30 Hz** (≤ 0.6 ppb, se 0.6). Hardy's test predicted that a load cause would move the line to 30 s, reduced by the crystal's thermal mass. That doesn't separate the two causes here: at 30 s cadence the duty is near-constant, so the drive at 1/30 Hz is itself small, and a thermal low-pass with a corner below 1/240 Hz would cut it a further ≥ 8×. **What it rules out:** a cycle that simply follows whatever the capture period is, at undiminished amplitude.
3. **NewHat's crystal is now the better of the two at 30–100 s** (5.9–6.4e−9 against MadHat's 1.1–1.3e−8). The capture-locked cycle was most of NewHat's 30–300 s instability, and MadHat barely changed.
4. **Mechanism:** the cycle is driven by the capture duty — CPU/radio heat at the crystal, or supply load. **Not separated:** that needs a crystal-temperature probe, or a split with the dongles parked while the fold runs. *(derived)*

## The 10 s ADEV of 2.3e−7 is a tool artifact (`tools/xoadev.py` on main at 4a15da3)

`xoadev.adev` builds x = ∫applied − phase per row and takes the second difference over **τ rows, not τ seconds**. NewHat's F9T path drops a TM2 now and then, leaving a 2 s step between rows: 3,214 of ~49,000 LOCKED intervals on 10-11, none on MadHat. A window that straddles one has unequal halves. x carries the ~28 ppm mean applied frequency, so the extra second adds **28,000 ppb × 1 s ≈ 28 µs** to that second difference. The top 309 of 31,159 τ = 10 s differences (all ≈ 56 µs) hold 90 % of the variance.

Indexing by time (x keyed on the integer second; use only windows where t, t+τ and t+2τ all exist) gives:

| NewHat 10-11, whole day | 10 s | 30 s | 100 s | 300 s |
|---|---|---|---|---|
| xoadev.py as committed | 2.6e−7 | 4.2e−8 | 2.1e−8 | 2.4e−8 |
| time-indexed | **2.3e−8** | **1.3e−8** | 1.9e−8 | 2.4e−8 |

MadHat is unchanged to two figures (no gaps). The same bug also lifts NewHat's 30 s value 3×. The page `docs/design/oscillator-need-and-the-soop-floor.md` quotes 3.4e−8 at 30 s and 2.7e−8 at 100 s, which mix this artifact with the 240 s era. NewHat's true numbers are about 1.3–1.4e−8 in the 240 s era and **6e−9 since 19:51:52Z**.

## Bearing on the shadow KFs

The lead's paradox: NewHat's shadow KFs beat MadHat's although its crystal "reads worse by ADEV". It dissolves. Every 11m+ shadow ran after 20:46Z, entirely in the 30 s era, where NewHat's crystal is **2× better** than MadHat's at 30–100 s. The "worse" figure was the indexing artifact plus pre-change data. *(derived; I have not re-run the shadow comparison itself)*
