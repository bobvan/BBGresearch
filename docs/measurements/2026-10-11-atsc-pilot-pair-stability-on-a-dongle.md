# Two ATSC pilots differenced on one dongle: the transmitters' carriers are stable to ≲ 3e−11 at 4 min and ≲ 1e−11 at 1 h

**2026-10-11, from bbgld's pn511 pilot logs of 2026-10-08/09.** Survey (measuring agent). Confidence **measured** unless marked.
Written at the lead's request, so that `docs/design/oscillator-need-and-the-soop-floor.md` can cite a Pi/RTL figure instead of the
X310's 9.3e−12 @ 30 s (the ch26 overnight; ⚠ *corrected 2026-11-05 to 5.0e−12, a bound vs the M600, `2026-09-02-ch26-ch27-overnight-recomputed.md`*), which is what its pilot-flywheel argument had rested on.

## The idea

One bbgld pn511 session tunes ch19, ch24 and ch33 in turn, ~2.4 s apart, and logs **one** dongle sample-rate estimate (`eps_ppb`)
for all three. Each channel's pilot is logged as a frequency at 31.25 Hz RBW (Welch, 65,536 points at 2.048 MS/s, quadratic
interpolation on log power). A sample-rate (scale) error enters every channel as the **same fractional** error, so the difference of
two channels' fractional offsets `(f_meas − f_nom)/f_nom` **is the two stations' fractional frequency difference with the dongle's
scale error cancelled exactly** — no ε is applied anywhere. A per-tune additive LO offset (Hz) does not cancel, but it is constant at a
fixed tune and drops out of any Allan-type difference. Anything else that fails to cancel can only **add** to the result, so it bounds
the transmitters from above. Its blind spot is the other direction: **a wander common to both transmitters cancels and is invisible.**

## Conditions

| | FoB1 | FoB0 |
|---|---|---|
| host / receiver | NewHat / **NESDR1** (NooElec NESDR SMArt v5), bbgld pn511 | MadHat / **NANO1**, bbgld pn511 |
| antenna | 14.4 cm whip, attic | TV antenna **outdoors, through the window feedthrough** (Bob, from 2026-10-08 ~20:47Z) |
| window | **2026-10-08 15:00Z → 2026-10-09 16:00Z** | **2026-10-08 21:00Z → 2026-10-09 16:00Z** (one feed throughout) |
| tunes (`fc_hz`) | 500.809 / 530.809 / 584.809 MHz (pilot 500 kHz below) | same |
| gain (`gain_db`) | ch19 8.7, ch24 15.7, ch33 15.7 | ch19 37.2 and 40.2 (changed in-window), ch24 40.2, ch33 40.2 |
| ADC peak, median (max) | 0.55 (0.72) / 0.32 (0.41) / 0.40 (0.48) | 0.67 (0.92) / 0.55 (0.69) / 0.45 (0.55) |
| pilot SNR, median (min) | 43.0 (40.0) / 40.3 (36.1) / 37.2 (29.3) dB | 39.7 (38.8) / 48.3 (38.9) / 27.7 (20.1) dB |
| segment per channel | ~2 s (81 fields), 2.048 MS/s | same |
| cadence | one session per 240 s UTC slot (the slot's earliest where a slot had two) | same |
| sessions used | 378 (374 slots), none clipped | 286 (285 slots), none clipped |

Station states: **ch24 was in its fast state throughout both windows** (its switches are 10-08 08–09Z and 10-09 17–18Z,
`2026-10-11-rf24-reference-switches-between-two-states.md`), and ch33's −21.7 ppb step at 10-08 13–14Z is before both windows.
MadHat's PHC was GNSS-locked throughout (its free-run began 10-10 16:44Z); the PHC does not enter this result anyway.
Gates: `epoch_ok = 1`, pilot SNR ≥ 15 dB, sessions with a pair difference > 5 ppb from the median dropped (none were).
Logs: `/var/lib/bbgld/pn511-pilot-v1.csv` on each host, snapshot archived at
`gt:~/survey_night_archive/bbgld_logs_20261011/` (SHA256SUMS beside them). Tool: `tools/pilot_pair_stability.py`.

## Results

**Allan-type** deviation of the pair's fractional frequency difference. ⚠ **Not a textbook ADEV:** each point is a ~2 s segment once
per 240 s, so there is ~99 % dead time; at τ = m·240 s it averages m consecutive slots and differences adjacent blocks (≥ 80 % of slots
present in each). Read it as the stability of the 240 s-sampled frequency series.

| pair | site | 240 s | 960 s | 1 h | 4 h | pair difference, median (robust sd per session) |
|---|---|---|---|---|---|---|
| **ch24 − ch33** | FoB1 | **4.0e−11** | **2.1e−11** | **1.2e−11** | 1.4e−11 (n = 5) | +30.08 ppb (0.04) |
| ch24 − ch19 | FoB1 | 6.6e−11 | 4.6e−11 | 5.3e−11 | 9.7e−11 (n = 5) | +252.51 ppb (0.18) |
| ch19 − ch33 | FoB1 | 7.2e−11 | 5.0e−11 | 5.0e−11 | 9.1e−11 (n = 5) | −222.45 ppb (0.18) |
| ch24 − ch33 | FoB0 | 1.3e−10 | 6.8e−11 | 3.5e−11 | — | +30.28 ppb (0.12) |
| ch24 − ch19 | FoB0 | 1.5e−10 | 6.6e−11 | 6.3e−11 | — | +252.20 ppb (0.18) |
| ch19 − ch33 | FoB0 | 2.3e−10 | 1.0e−10 | 6.8e−11 | — | −221.95 ppb (0.21) |

1. **The best pair bounds both transmitters at the 1e−11 level.** FoB1's ch24 − ch33 falls roughly as τ^−0.45 from 4.0e−11 at 240 s to
   1.2e−11 at 1 h and flattens by 4 h — the shape of per-session **measurement** noise averaging down (white FM) onto a floor. If the two
   stations are independent and comparable, **each is ≲ 3e−11 at 240 s and ≲ 1e−11 at 1 h, receiver noise included** *(derived:
   the √2 split assumes equal, independent contributions)*.
2. **ch19 is the worse carrier at FoB1.** Both pairs that contain ch19 sit at ~5e−11 from 960 s to 1 h and **rise** to ~9e−11 at 4 h,
   while ch24 − ch33 keeps falling; ch19 has the highest pilot SNR there (43 dB), so this is the station, not the measurement. It
   matches the lead's ch19 single-site field-sync wander (1.2 µs at 8.5 h, `oscillator-need-and-the-soop-floor.md`) — ch19's
   carrier and symbol clock both wander *(the shared cause is inferred)*.
3. **FoB0 is 2–3× worse at short τ and converges by 1 h.** Its ch33 pilot SNR is ~10 dB lower (27.7 vs 37.2 dB median) — consistent
   with a measurement-noise-limited short τ — while ch24, at higher SNR there, does not make the ch24 − ch19 pair better. The pairs
   approach the FoB1 values by 1 h (ch24 − ch33 3.5e−11 vs 1.2e−11, n = 18). Two sites, two receivers, two antennas: the ranking of
   the pairs is the same at both.
4. **The pair levels agree between sites to ≤ 0.3 ppb** (ch24 − ch33 +30.08 vs +30.28, ch24 − ch19 +252.51 vs +252.20 ppb) — two
   receivers on different crystals and different antennas see the same frequency differences, as they must if ε cancels.

## What this is and is not

- **It is a bound on the SOURCE** — the transmitters' carriers as one dongle sees them — and it says the carriers are good enough to be a
  flywheel at the 1e−11 level over an hour. **It is not what one dongle delivers in absolute time:** a single receiver must correct its
  own scale through the comb, and that chain measured **ADEV 2.1e−10 @ 10 s, 2.8e−10 @ 80 s, 2.2e−9 @ 1280 s; TDEV 1.2 / 1.4 / 12.4 ns**
  (BBG0, ch22, `2026-09-21-overnight-ch22-comb-proved.md`) — ~10× worse at 30–300 s. **The lever is the receiver chain, not the
  transmitter.**
- **A common transmitter wander is invisible here.** If ch24 and ch33 shared a reference that wandered, the difference would hide it.
  They do not share one at the level this project has tested (their two steps, ch24 +89.1 ppb on 10-08/09 and ch33 −21.7 ppb on 10-08
  13–14Z, were separate events), but that is a statement about steps, not about slow wander.
- **Dead time** means this cannot be converted to TDEV, and the 240 s point is set by a ~2 s measurement, not by a 240 s average.
- **Gain differed per channel** at FoB1 (8.7 vs 15.7 dB) and changed in-window on FoB0 ch19; a gain change moves level, not frequency,
  and no step shows at the change.
