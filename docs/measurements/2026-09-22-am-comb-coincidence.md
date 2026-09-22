# The comb does create a stable offset on an empty AM channel — on one channel, not eight

**2026-09-22, 01:14–01:20 UTC.** RTL-SDR Blog dongle BBG0, **direct sampling (Q branch)**,
2.4 MS/s, tuner gain 40.2 dB, LO **1115.000 kHz** (readback), 24 blocks × 2.0 s per phase,
three phases OFF → ON → OFF. Comb = PHC SDP1 PEROUT at 32.000 kHz into the shared injector.
Analysis `tools/am_comb_coincidence.py`; raw `~/am_comb_coincidence.json` on the measurement
host. Bench held under both the `rtl-BBG0` and the new `comb` locks; SDP1 restored to `0 0`
(as found) on exit. *Confidence: measured, except where marked.*

One tuning spans 530–1700 kHz entire (±585 kHz), so **all 19 diagnostic channels were measured
in the same blocks** — same gain, same LO, same minute. The census retuned between channels.

## The toggle is decisive

| phase | LO readback | LO mod 32000 | on-grid vs mid-grid |
|---|---|---|---|
| OFF1 | 1115000.0 Hz | 27000 | **+12.98 dB** sd 1.61 |
| ON | 1115000.0 Hz | 27000 | **+58.76 dB** sd 0.68 |
| OFF2 | 1115000.0 Hz | 27000 | **+11.75 dB** sd 1.42 |

**Delta +45.77 dB, OFF bracket 1.23 dB, LO identical to 0.1 Hz across all three phases.** The
comb was present, was switched, and nothing else moved.

> ⚠ **The comb-OFF baseline is +12.98 dB, not 0 — and that is a property of the AM band, not of
> the comb.** `comb_grid_db` folds into `rate/comb = 75` phase bins and takes the **argmax**
> over them. `gcd(32000, 10000) = 2000`, so carriers on the 10 kHz raster occupy only **16 of
> those 75 bins**, and `_notch_carriers` removes just 8 carriers. The statistic then compares
> the strongest occupied bin against a bin 16 kHz away that may hold no carrier at all.
> Simulated with **no comb present**: +65.07 / +0.42 / +63.87 / +63.53 dB with 20 carriers,
> +3.54 / +7.98 / +2.49 / +2.22 with 40, +1.81 / +3.52 / +1.75 / +16.12 with 60 — **worst when
> the band is SPARSE**, which is the opposite of intuition. `COMB_MIN_DB = 8.0` is therefore
> meaningless as an absolute floor at MF.
>
> **This does not make `require_comb_pps` falsely passable:** it routes every check through
> `prove_by_toggle`, which requires a 6 dB *delta* and explicitly refuses a presence-only test.
> The exposure is (a) anyone writing a new absolute-level check in this band, and (b) the
> OFF1/OFF2 bracket, which a volatile null could trip into a spurious `SignalAbsent`. Here the
> bracket held at 1.23 dB. **Delta before level, again.**

## The result: one channel, and it is a real fixed feature

Of 19 diagnostic channels, **13 are occupied** (see the bug below). Among the genuinely empty
ones, with the comb ON:

| channel | comb OFF | comb ON | sd vs noise argmax (866 Hz) | verdict |
|---|---|---|---|---|
| **570** | +3.2 ± 162.7 | **+702.7 ± 38.0** | **0.04** | **STABLE FEATURE** |
| 550 | −13.7 ± 217.9 | −664.0 ± 649.4 | 0.75 | noise argmax |
| 710 | +334.3 ± 136.6 | +982.4 ± 623.1 | 0.72 | noise argmax |
| 870 | +4.9 ± 434.9 | −676.9 ± 371.9 | 0.43 | noise argmax |
| 1690 | −3.1 ± 149.6 | −973.5 ± 0.0 | — | tracks W, not fixed |

**570 kHz passes every pre-registered test for a real feature, including one I did not design
as a test.** Its window sweep reads −178.2 / −192.8 at W = 400 and 600, then **+702.7 at
W = 800, 1100 and 1500**, and +692.7 at 2000. The feature sits at +702.7 Hz, so a ±400 or
±600 Hz window *cannot contain it* and the argmax wanders; the moment the window is wide enough
it locks and stays put under further widening. That is exactly what a fixed spectral feature
does and exactly what a window-edge artefact does not. With the comb OFF it is absent.

**570 kHz is one of the census's two 585-family channels, and the sign agrees** (census
+583.74, here +702.7). **The sd agrees remarkably**: census 38.6, here **38.0**. The
*magnitude* does not. Receiver, antenna and window length all differ.

## What did NOT happen: the eight-corner sign test

**It did not run.** The crucial experiment needed empty channels, and at night they were not:

- **6 of the 8 discriminating corners are occupied** — 730, 1050, 1190, 1370, 1510 lock to a
  small fixed offset in *both* phases, comb-independently, and 1690 tracks the window.
- The 2 genuinely empty ones, **550 and 870**, show a noise argmax under the comb, not an
  artefact.

So the parity-versus-side question is **untouched by this run**. Neither model gained or lost
support. *This is a null on the sign models and a weak negative on the census families* — and
per the pre-registration, a negative here is weak by construction: the census's own code is
gone and this re-implements its search from prose. **It does not exonerate the comb.**

## ⚠ The occupancy classifier was wrong, and it is the fix before any re-run

`carrier_db` sampled **the single FFT bin at the exact raster frequency**. Bin width is
0.572 Hz, but every real carrier appears displaced by the **dongle's own uncalibrated clock
error** — measured here as a consistent **+2.4 to +5.9 Hz** across the band — which is ~4 to 10
bins away, past all Hanning leakage. So a strong station reads as an empty channel.

**It called 720 kHz and 890 kHz empty.** Those are WGN and WLS, measured the same night at
49.5 and 40.2 dB SNR. The classifier is not marginally wrong, it is inverted for exactly the
channels it most needed to catch.

Occupancy was recovered here by **behaviour instead of level** — a channel that locks to a
small fixed offset with sd ≲ 20 Hz in the comb-OFF phase is occupied — which is what the table
above uses. The permanent fix is to take the peak within ±50 Hz of nominal rather than the
nominal bin, and it must land before this test is repeated.

## Next

Re-pick the eight corners from **measured** night-time occupancy rather than from the raster,
using this run and the 810-block sunset data. The mod-6000/odd and mod-26000/even sets contain
only 550, 870 and 1690 that are empty after dark, which is too few to decide a sign — so the
discriminating test may only be available **by day**, when [[am-skywave-diurnal]] says far fewer
channels are occupied. That is a scheduling constraint, not a defect in the design.
