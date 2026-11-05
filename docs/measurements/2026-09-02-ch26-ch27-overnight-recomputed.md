# ch26 and ch27 overnight, 2026-09-02: recomputed from the raw phase log, with the cycle slips removed

**Receiver:** X310 with a WBX-120 on RF A, RX2, gain 31.5 dB, on MadHat. **Reference:** the M600 GPSDO's 10 MHz and PPS,
with `set_clock_source("external")` in the script. **Capture:** 12.5 MS/s, one LO centred on 545.3094 MHz, with ch26's
pilot at −3 MHz and ch27's at +3 MHz. One complex phase and amplitude per pilot per 0.1 s block, which gives 10 Hz
phase samples. **Run:** 21,600 s (6.0 h), 2026-09-01 22:55 to 09-02 04:55 CDT (03:55–09:55Z). 216,000 rows; 4 UHD
overflows. **Estimators:** OADEV, and standard (MDEV-based) TDEV, both from `allantools` 2024.06. τ = 0.1 s uses the
10 Hz series. τ ≥ 1 s uses the series averaged to 1 s as complex samples. **Analysis:** the lead, 2026-11-05,
`tools/pilotrestat.py`. The 2026-09-02 analysis it supersedes is
`2026-08-31-chicago-tv-survey-stability-geometry.md` §4.

**Single station:** each pilot's series is (transmitter − our reference), seen through one receiver and one path. The
differential cancels the receiver and the reference, but not the two paths.

## Results

| τ | ch26 OADEV | ch26 TDEV | ch27 OADEV | ch27 TDEV | ch27 − ch26 OADEV | ch27 − ch26 TDEV |
|---|---|---|---|---|---|---|
| 0.1 s | 6.27e-10 | 0.036 ns | 2.72e-09 | 0.157 ns | 2.74e-09 | 0.158 ns |
| 1 s | 2.24e-11 | 0.013 ns | 3.38e-11 | 0.020 ns | 3.99e-11 | 0.023 ns |
| 10 s | 5.65e-12 | 0.023 ns | 8.92e-12 | 0.032 ns | 9.54e-12 | 0.033 ns |
| 30 s | **5.00e-12** | 0.075 ns | 4.17e-12 | 0.047 ns | 5.25e-12 | 0.070 ns |
| 100 s | 9.87e-12 | 0.537 ns | **3.52e-12** | 0.171 ns | 9.38e-12 | 0.511 ns |
| 300 s | 1.99e-11 | 3.12 ns | 5.03e-12 | 0.784 ns | 1.94e-11 | 3.03 ns |
| 1000 s | 2.00e-11 | 8.12 ns | 8.70e-12 | 4.61 ns | 1.59e-11 | 5.56 ns |
| 3000 s | 1.32e-11 | 12.6 ns | 1.19e-11 | 14.1 ns | 5.89e-12 | 7.28 ns |
| 5000 s | 5.63e-12 | 15.1 ns | 1.00e-11 | 29.9 ns | 5.59e-12 | 15.1 ns |

**Frequency offsets** come from a straight-line fit to the phase over the whole run, against the exact pilot frequency
(channel lower edge + 177/572 MHz):

| series | offset |
|---|---|
| ch26 | −2.8736 Hz = −5.299 ppb |
| ch27 | −3.2705 Hz = −5.965 ppb |
| ch27 − ch26 | −0.3969 Hz = −0.728 ppb |

**Detrended phase, peak to peak:** ch26 109.3 ns, ch27 144.8 ns, differential 87.3 ns.
**Pilot amplitude, ch26:** 7.2e-6 to 6.5e-4, a range of **39.1 dB** (median 2.76e-4).

**Every row was checked for slips:** after the 1 s averaging, the number of steps larger than 2 rad is 0 on ch26, 0 on
the differential and 3 on ch27. The 0.1 s rows are unaffected by slips, because a slip changes one sample of 216,000.

## What changed from the 2026-09-02 numbers, and why

**The 2026-09-02 analysis unwrapped the 10 Hz phase with `np.unwrap` directly, and it slipped cycles.** A pilot ~3 Hz
off nominal advances 1.82 rad (ch26) or 2.05 rad (ch27) per 0.1 s sample, which leaves only about 1.1 rad of margin
before the ±π branch cut. Noise past that margin adds a whole cycle (1.84 ns at 542 MHz) that is not in the signal.

| | naive unwrap at 10 Hz | slips (against a slip-free unwrap) |
|---|---|---|
| ch26 | per-sample residual MAD 0.15 rad | **15 cycles, all one sign: +27.7 ns over the run** |
| ch27 | per-sample residual MAD 0.64 rad | **~16,300 cycles**; its fitted rate came out −2.28 Hz against −3.27 |

The fix de-rotates the complex pilot by a rate fixed in advance, averages 10 samples to 1 s, and unwraps there. ch27's
rate is **not** taken from its own unwrap, which is the quantity that slipped. It is ch26's rate plus the differential's
rate, and both of those unwrap cleanly. That is the CLAUDE.md wrapped-rate rule: pick the alias from an independent rate.
`tools/pilotrestat.py --selftest` builds a slipping case, confirms naive unwrap gets it wrong, and requires the method to
recover the true rate.

**Superseded, so cite this page instead:**

1. **ch26 ADEV at 30 s: 9.34e-12 → 5.00e-12.** The 15 ch26 slips are the "18 apparent ~1.4 ns phase steps" the earlier
   analysis attributed to deep fades. They sit at fades because noise is largest there, but they are unwrap slips, not
   transmitter behavior, and they inflated the mid-τ ADEV.
2. **ch26 TDEV at 1 s: 0.023 → 0.013 ns.** ⚠ Two causes, not one. The earlier scripts' "TDEV" was τ·OADEV/√3, which
   equals standard TDEV only at τ = τ₀ (0.1 s here) and reads high above it. The slips account for the rest.
3. **ch26 TDEV at 0.1 s: 0.036 ns stands.** It does not depend on the estimator or the unwrap.
4. **ch27 is not "an ordinary crystal".** The earlier figures (ADEV minimum 2.70e-10 at 100 s, TDEV 2549 ns at 5000 s)
   were the slips. ch27 is at least as stable as ch26 from 30 s to 1000 s.
5. **"The ch26/27 differential is always ch27-limited" is withdrawn.** It followed from item 4.
6. **The three-cornered hat in the 2026-08-31 page §4 is withdrawn**, including "ch26's own TDEV(100 s) ≈ 0.37 ns; the
   reference dominates beyond ~100 s". It solved three equations of which two were the slipped ch27. Its tell was
   printed in its own table: "abs27 == diff to 3 dp". Solving it again from the corrected table gives, at 100 s,
   common term ≈ 0.17 ns, ch26 own ≈ 0.51 ns and ch27 own ≈ 0.03 ns. At 1000 s ch27's own variance comes out negative,
   so the model's independence assumption fails at long τ. Treat it as **inconclusive**, not as a corrected result.
7. **ch26's offset, −5.30 ppb, stands.** This capture mixed at the exact pilot constant (309,440.559 Hz), so no −0.441 Hz
   correction applies. ⚠ Check that before applying one: this capture's log prints its centre as 545.309441 MHz,
   which is the exact value rounded for display, not the bad constant.

## Caveats — the bounds these numbers carry

- **Against the M600, so they are bounds.** At 30–100 s a GPSDO sits near 1e-11 to 1e-12, the same order as
  ch26's 5.0e-12 and ch27's 3.5e-12. Each figure is (transmitter − reference): the transmitter is at least this good, and
  the number may be reading the reference. This is the same reasoning that made ch23's 4.85e-12 at 30 s a bound in
  `2026-09-24-atsc-ch23-ch24-overnight-differential.md`. The differential cancels the reference, and is no better than
  ch26 alone at τ ≥ 100 s, so at those τ the reference is not the dominant term on ch26.
- **The X310 was on the external reference.** `ref_locked` reads true either way, so it proves nothing
  (`x310-clock-source-not-set`). The evidence is the offsets: on the internal TCXO every pilot would carry the TCXO's
  ~+1.35 ppm. Here both read −5 to −6 ppb.
- **Four overflows each insert a phase step.** On an overflow the script restarts the block, and its time column counts
  blocks rather than wall time. The lost samples (milliseconds) therefore vanish from `t`, and the precomputed
  ±3 MHz mixing phasor restarts at the wrong phase. The result is an arbitrary step of at most half a cycle (0.92 ns) per
  overflow, near t ≈ 11,200, 11,300, 15,900 and 19,500 s. They are not removed. They bound the long-τ rows at about
  ±1 ns of added wander, which is small against the 109 ns peak to peak.
- **One receiver, one antenna.** The 109 ns of wander cannot be split between the transmitter and the path from this
  run. The 2026-08-31 page's argument that the wander is not amplitude-fading multipath (phase and amplitude
  uncorrelated at 10–600 s smoothing) was made on the slipped series and has not been redone here.
- **τ ≥ 1000 s** rests on 21 or fewer independent intervals from 6 h, so treat those rows as ±30 % or worse.
- **One night.** 22:55–04:55 CDT is the quiet ionosphere and the quiet thermal hours.

## Data and reproduction

- Raw: `/home/bob/bbg/overnight_2627.csv` (12,800,866 bytes) and `overnight_2627.log`, on MadHat, archived
  2026-11-05 on gt at `~/bbg-archive/x310-pilot-phase-2026-08-31_09-02/` with `SHA256SUMS`, verified against MadHat.
- Capture script: `/home/bob/bbg/pair_diff.py` on MadHat, and `pair_analyse_long.py`, the original analysis. Both are
  host-only and not in the repo, and are archived beside the data.
- Analysis: `tools/pilotrestat.py overnight_2627.csv A B 542309440.5594 548309440.5594`.
