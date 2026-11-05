# ch9 and ch10, 2026-08-31: absolute VHF pilot stability against GPS, and proof that they do not share a clock

**Receiver:** X310 with a WBX-120 on RF A, RX2, gain 31.5 dB, on MadHat. **Reference:** the M600 GPSDO's 10 MHz and PPS.
**Capture:** 12.5 MS/s, one LO centred on 189.3094 MHz, with ch9's pilot at −3 MHz and ch10's at +3 MHz. One phase and
amplitude per pilot per 0.1 s block, giving 10 Hz samples. **Run:** 300 s, 3,000 rows, zero overflows; the file was
written 2026-08-31 09:09 CDT. **Estimators:** OADEV, and standard (MDEV-based) TDEV, from `allantools` 2024.06.
τ = 0.1 s uses the 10 Hz series; τ ≥ 1 s uses the series averaged to 1 s as complex samples. **Analysis:** recomputed by
the lead on 2026-11-05 with `tools/pilotrestat.py` (the original analysis was 2026-08-31). Until now this run had no page
of its own; the README row cited the memory entry `ch9-ch10-gps-referenced`.

**Single station:** each channel is (transmitter − M600) through one receiver; the differential cancels the receiver and
the reference.

## Results

| τ | ch9 TDEV | **ch10 TDEV** | ch10 − ch9 TDEV | ch9 OADEV | ch10 OADEV | ch10 − ch9 OADEV |
|---|---|---|---|---|---|---|
| 0.1 s | 0.142 ns | **0.035 ns** | 0.145 ns | 2.46e-09 | 6.09e-10 | 2.51e-09 |
| 1 s | 0.068 ns | **0.039 ns** | 0.074 ns | 1.18e-10 | 6.74e-11 | 1.27e-10 |
| 3 s | 0.173 ns | 0.081 ns | 0.176 ns | 1.17e-10 | 5.82e-11 | 1.22e-10 |
| 10 s | 0.495 ns | 0.245 ns | 0.568 ns | 1.10e-10 | 5.03e-11 | 1.16e-10 |
| 30 s | 0.946 ns | 1.415 ns | 2.158 ns | 7.88e-11 | 8.72e-11 | 1.45e-10 |

At 30 s, the quadrature sum of the two channels' OADEV is 1.18e-10.

**Frequency offsets, against the exact pilot** (channel lower edge + 177/572 MHz, i.e. 309,440.559 Hz):

| channel | offset |
|---|---|
| ch9 | **−0.011 ppb** |
| ch10 | **+0.190 ppb** |
| differential | +0.0386 Hz, i.e. +0.20 ppb |

Both channels are essentially on frequency, which is what GPS-locked exciters do. ⚠ The capture script
(`ch9_ch10_diff.py`) mixed at the **rounded** constant, 309,441 Hz, so every raw slope carries −0.4406 Hz. The tool
reports the raw slopes: −0.4427 Hz for ch9 and −0.4041 Hz for ch10. The figures above add back the +0.4406 Hz. The
differential, and every ADEV and TDEV, is immune to this constant.

**Pilot level:** ch10 is 14.1 dB above ch9 (mean amplitude). This is why ch9 is the noisier channel at short τ and why
the differential tracks ch9 there.

**Slip check:** no steps larger than 2 rad remain after averaging on either channel or the differential. The naive
10 Hz unwrap used in August gave the same series here: the pilots are only ~0.44 Hz off, so each advances only 0.28 rad
per sample. The cycle slips found in the 2026-09-02 ch26/27 run (`2026-09-02-ch26-ch27-overnight-recomputed.md`) do not
apply.

## What the run shows

1. **ch10: 35 ps TDEV at τ = 0.1 s, absolute against GPS.** The number does not depend on the estimator or the unwrap.
   ⚠ **At τ = 1 s the figure is 0.039–0.042 ns, not the 0.061 ns that was quoted before.**
   - 0.039 ns is from the 1 s average and 0.042 ns from standard TDEV on the 10 Hz series.
   - The August "TDEV" was τ·OADEV/√3. It equals standard TDEV only at τ = τ₀ and reads high above it, which also
     inflated the ch9 and differential rows. The comparison with the RSPduo's best differential (0.299 ns at 1 s) still
     holds, and by more.
2. **ch9 and ch10 do not share a clock.** At 30 s the differential is worse than either channel alone, and close to the
   quadrature sum of the two. That is what two independent wanders do. A shared reference would cancel in the
   difference instead.
   - TDEV: 2.16 ns for the differential, against 0.95 ns for ch9 and 1.42 ns for ch10.
   - OADEV: 1.45e-10 for the differential, against a quadrature sum of 1.18e-10.
   - The comparison is between two transmitters at one receiver. It does not bear on broadcast RTK, whose cancellation
     is two receivers on one transmitter.
3. **The τ = 30 s row is poorly determined.** 300 s holds only ~9 non-overlapping 30 s intervals, so it is uncertain by
   tens of percent. For that reason the 100 s rows quoted in August are not repeated here. Conclusion 2 rests on 30 s,
   where the differential's excess (2.16 against 1.42 ns) is larger than that uncertainty. A longer run would firm it up.

## Caveats

- **Measured against the M600.** At 0.1–1 s, white phase noise in the receiver and signal dominates; a GPSDO is not a
  limit at 35 ps over 0.1 s. At 10–30 s the reference could contribute. The differential removes it, and still says
  independent.
- **The external reference was in use:** both offsets are within 0.2 ppb of zero. The X310's internal TCXO would put
  ~1.35 ppm on both (`x310-clock-source-not-set`).
- **Antenna not recorded** in the capture. The contemporary survey page says only "RF A / RX2"
  (`2026-08-31-chicago-tv-survey-stability-geometry.md`).
- **One 5-minute session.**

## Data and reproduction

- Raw: `/home/bob/bbg/ch9_ch10_long.csv` (169,275 bytes) on MadHat; archived on gt at `~/bbg-archive/x310-pilot-phase-2026-08-31_09-02/` with `SHA256SUMS`.
- Capture and original analysis scripts: `/home/bob/bbg/ch9_ch10_diff.py` and `ch9_ch10_analyse.py`. They are host-only
  and not in the repo.
- Analysis: `tools/pilotrestat.py ch9_ch10_long.csv 9 10 186309440.5594 192309440.5594`.
