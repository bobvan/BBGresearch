# BBG1 (RTL-SDR Blog V3): Q branch wired, I not — and its direct-sampling input clips at −27.9 dBm for a 5 MHz sine

**Date** 2026-10-05, 16:00–16:20Z · **host** TimeHat (first dongle there; commissioning in `host-commissioning.md`) · **DUT**
`rtl-BBG1` (EEPROM serial read back), direct sampling, 2.048 MS/s · **stimulus** JDS8000 generator CH1 sine 5.000 MHz on its
isolated DC supply → **pad B, 29.84 dB** (measured the same day, `2026-10-04-e2-pad-values-at-10mhz-by-aba-substitution.md`) →
BBG1 · **dBm anchor**: generator label (open-circuit Vpp into 50 Ω) agreeing with the tinySA to ~0.3 dB on two hosts —
consistent to ~0.5 dB, absolute perhaps ±1 dB, nothing traceable (see *Anchor*) · **status: MEASURED**.

## 1. Which branch is wired — a positive identification, and the method limit that forced it

A first liveness sweep with BBG1 on a **50 Ω load** read 1 code / 0.71 LSB / peak 0.0055 on **both** branches at every tune
1–14 MHz — bit-identical to BBG0's known-unwired branch. That is not a property of BBG1: direct sampling has no gain stage, so a
load's thermal noise is far below one LSB, and a wired-but-quiet branch looks exactly like an unwired one. **A liveness verdict
needs a stimulus** (now written into `tools/adcsweep.py`). With −38.0 dBm at 5 MHz on the input:

| tune | `direct=1` (I) | `direct=2` (Q) |
|---|---|---|
| 3.0 MHz | 1 code | 1 code |
| 4.5 / 5.0 / 5.5 MHz | 1 code | **55 / 57 / 55 codes, ~40 LSB rms, peak 0.32–0.34** |
| 7.0 / 10.0 MHz | 1 code | 1 code |

**Q is wired, I is not** — the tone appears on Q exactly where the DDC's ±1 MHz passband covers 5 MHz and nowhere else, which is
the signature of a wired branch carrying a real signal. `radios.json` `direct_branch: 2` is now MEASURED for BBG1 (was "assumed
from BBG0"). Two tool defects found on the way and fixed: `adcsweep`'s summary demanded "live at EVERY tune" (fails a wired
branch under a single tone; now "live at ANY tune"), and it accepted tunes in MHz for a Hz argument (my first stimulus run tuned
to 0 Hz — the same slip the lead made in `combprove` an hour earlier; both tools now refuse tunes below 100 kHz).

## 2. Level sweep: linear, then a hard clip (`tools/levelsweep.py`)

Generator stepped 50 → 4456 mVpp in 3 dB steps (each write read back); tune 5.25 MHz so the tone sits at −250 kHz, clear of the DC
spike; 0.45 s per step after discarding 50 ms; tone level = FFT peak (Hann, coherent gain corrected) relative to complex full
scale 1.0.

| mVpp set | dBm at BBG1 | tone dBFS | rms LSB | peak | samples at the rails |
|---|---|---|---|---|---|
| 50 | −57.90 | −30.88 | 3.88 | 0.037 | 0 |
| 199 | −45.90 | −18.50 | 15.98 | 0.133 | 0 |
| 792 | −33.91 | −6.68 | 62.14 | 0.496 | 0 |
| 1119 | −30.90 | −3.61 | 88.44 | 0.703 | 0 |
| **1581** | **−27.90** | **−0.56** | 125.66 | **0.995** | **4.5 × 10⁻⁴** (onset) |
| 2233 | −24.90 | +0.63 | 144.81 | 1.301 | 0.44 |
| 3155 / 4456 | −21.90 / −18.90 | +0.81 / +0.87 | 148–150 | 1.414 | 0.50–0.52 (both converters railed) |

(full table of 14 steps in `~/combprove/levelsweep-BBG1-q-5MHz-20261005T161658Z.json` on TimeHat)

- **Linear region (10 unclipped steps, −57.9 … −30.9 dBm): slope 1.003, tone dBFS = dBm + 27.20 (sd 0.12 dB).** So BBG1's Q
  direct-sampling path has a fixed conversion of **0 dBFS ≙ −27.2 dBm** for a 5 MHz sine.
- **Clip onset −27.9 dBm** (peak 0.995, first rail hits); **hard clip by −24.9 dBm** (44 % of samples on the rails, tone gains
  only +1.2 dB for +3 dB in). The step is abrupt — no soft compression in the steps before it (each within ±0.3 dB of +3).
- The preliminary estimate from the single liveness point (−28.6 dBm) agreed to 0.7 dB.

## Anchor

dBm here rests on the generator's label (50 Ω, open-circuit Vpp) and the tinySA agreeing with it to ~0.3 dB on two hosts and two
days; the pad is a measured ratio. Relative results (slope, the clip *step*) do not depend on it; the absolute numbers (−27.2,
−27.9 dBm) carry ±1 dB until an independent anchor (a DMM on AC volts at 1 kHz into 50 Ω) is taken.

## What it means

- **Watermark level budget:** on a Blog V3 in direct sampling, everything the antenna and the watermark deliver *together* must
  stay below about **−28 dBm peak-equivalent** at the input, at HF. The converter has no AGC and no gain control in this mode — the
  pad is the only lever — and the clip is abrupt, so the margin must be designed in, not observed.
- **Dynamic-range work next:** the noise floor needs a stimulus-free measurement in dBm/Hz (the terminated load is sub-LSB in
  direct sampling, so the floor is the converter's quantisation, not thermal noise) to turn this ceiling into an MDS and a range.
