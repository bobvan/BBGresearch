# Overnight ch22 on a dongle, with the comb PROVED in the RF — 2026-09-20/21

Eight hours on one $25 dongle, first run where the reference was **proved present by an
ON/OFF toggle** rather than assumed. Two arms on the same night, same host, same channel.

## Conditions

| | 30 dB arm | 13 dB arm |
|---|---|---|
| host | MadHat (i210, X20P) | same |
| receiver | RTL-SDR **BBG0**, 2.4 MS/s, gain **29.7 dB** (a real tuner step; 30.0 is not) | same |
| antenna | directional TV antenna, aimed Willis/Hancock | same |
| signal | ch22 WLS-TV, pilot 518.309441 MHz | same |
| blocks | 2 s every 10 s | same |
| **comb pad** | **30 dB** | **13 dB** |
| **comb proved?** | no — unverified, and later shown absent at this pad | **yes, by toggle** |
| PPS | armed on SDP0; **not** proved in the RF | same |
| duration | 2.45 h, 884 blocks | **7.99 h, 2877 blocks** |
| reference | **`comb_ref=1 pps_proved=0`** in the file header | same |

⚠ **This is not a controlled repeat of the 2026-09-16 NewHat run.** Host, splitter and antenna
arrangement all changed with the consolidation onto MadHat, and those cannot be separated from
the pad. It is closer to that baseline than 7 dB would have been, and no closer.

## Result

**2877 blocks, 0 failed, 2877/2877 clean, 100.00% field-sync availability** (237,790 of 237,795
slots). PN511 σ median **20.93**, 10th percentile 20.43, worst block 19.70 — never near the
~8 σ detection floor.

**The comb was present all night**: on-grid vs mid-grid mean **9.92 dB**, minimum 6.87 dB, with
34 blocks of 2877 (1.2%) below the 8 dB bar. At the 30 dB pad the same statistic read
**+1.6…+2.6 dB — indistinguishable from the comb switched off.**

### Stability, steady state (hour 0 dropped)

| τ (s) | ADEV | TDEV |
|---|---|---|
| 10 | 2.13e−10 | 1.23 ns |
| 20 | **1.95e−10** | 0.97 ns |
| 80 | 2.76e−10 | 1.43 ns |
| 320 | 6.46e−10 | 3.60 ns |
| 1280 | 2.23e−09 | 12.41 ns |

**Re-observation cadence: ~25 s for 1 ns, ~1000 s for 10 ns.**

## The long-τ figures are far better than the 2026-09-16 baseline, and short-τ is not

| | 2026-09-16 (NewHat) | this run | ratio |
|---|---|---|---|
| ADEV @10 s | 1.75e−10 | 2.13e−10 | 1.2× **worse** |
| TDEV @10 s | 1.0 ns | 1.23 ns | 1.2× worse |
| TDEV @80 s | 11.1 ns | **1.43 ns** | **7.8× better** |
| TDEV @320 s | 107 ns | **3.60 ns** | **30× better** |
| re-observe for 10 ns | ~75 s | **~1000 s** | **13× better** |

Short-τ matches; the two runs differ almost entirely in **low-frequency wander**. The earlier
run's TDEV rose as ≈τ^1.6 (random-walk FM); this one rises as ≈τ^0.9. **Confidence: measured,
cause not established.** Candidates are the warm start (the dongle had been powered 2.5 h),
the host change, and simply a different night. *Not* the pad — see below.

## The pad costs nothing, and the evidence is stronger than PN511 σ

Within-hour fractional sd looks 4–6× worse in the 13 dB arm (3.5–3.8 ppb against 0.6–0.9 ppb at
the same elapsed hour), which reads at first like the hotter comb degrading the pilot. It is the
opposite:

| | block-to-block MAD | rms | rms/MAD | σ | saturation |
|---|---|---|---|---|---|
| 30 dB, hours 1–2 | 167–185 mHz | 183–197 mHz | 1.1 | 21.6 | 0.00000 |
| **13 dB, hours 1–2** | **141–146 mHz** | 153–159 mHz | 1.1 | 20.9 | 0.00000 |

**Block-to-block scatter is LOWER with the comb 17 dB hotter.** So the extra within-hour spread
is slow drift inside the hour, not measurement noise — and the 13 dB arm ran overnight while the
30 dB arm ran in the evening. Thermal, not the pad. `rms/MAD = 1.1` in both says no heavy tail.

**So a 17 dB hotter comb costs nothing at UHF** — not in PN511 σ, not in pilot measurement
noise, not in saturation. That is the desense A/B, obtained without a split run.

## What this run cannot say

- **No epoch or ambiguity claim.** The PPS was armed but **never proved in the RF**
  (`pps_proved=0`), and `ts2phc` converged frequency but not phase — a 2.4998 ms error
  confirmed independently on a TICC.
- **Every stability figure still carries the dongle's own TCXO.** The comb was *present and
  proved* but not used to de-embed it: the scale estimator was removed as unvalidated
  (see `docs/reference/subtick-sawtooth-regimes.md` and the notes in `tools/atsc_long.py`).
  **24 raw IQ snapshots, 2^21 samples each, were saved every 20 minutes** so that estimator can
  be built against real in-channel data and applied retrospectively.
- **The comb sat half a cell off the second all night.** `PTP_PEROUT`'s `start` field specifies
  the *falling* edge, so the rising edge was 15,625 ns late — fixed in `sdpout.py` after this
  run. Harmless here (a constant phase, and this run makes no epoch claim).

## Method note that cost a wrong number

The two arms have **different CSV layouts** — the comb scale columns were replaced by a single
presence column between them. Analysing both with positional indices reported a PN511 σ of
**32021** and **14.85%** availability for the 30 dB arm: other columns wearing the wrong label,
and neither figure absurd enough to be obviously wrong at a glance. **Index by column name.**
