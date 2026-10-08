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

## 3. Noise floor (direct sampling, Q, 5 MHz) — referenced to a tone in the same capture (`tools/bbg1_floor_and_gain.py`)

Floor = tone dBm − (tone power / mean noise-bin power) − 10·log₁₀(bin width); noise bins exclude ±30 kHz around the tone, ±10 kHz
around DC and the outer 20 % of the band; median × 1/ln 2 for the mean. ⚠ The script as committed subtracts the Hann ENBW (1.76 dB)
a second time, so its PRINTED floors are 1.76 dB low; corrected values here.

| tone at BBG1 | tone / noise-bin | **floor** |
|---|---|---|
| −57.9 dBm (50 mVpp) | 77.9 dB | **−144.7 dBm/Hz** |
| −37.9 dBm (500 mVpp) | 96.9 dB | −143.7 dBm/Hz (≈ 1 dB of generator noise or spur now showing) |

An ideal 8-bit converter at 28.8 MS/s with this full scale (−27.2 dBm) would give ≈ −148.7 dBm/Hz, so BBG1 is ~4 dB worse
(≈ 7.3 effective bits). **Dynamic range ≈ 117 dB·Hz** (−27.9 dBm clip to −144.7 dBm/Hz), ≈ 87 dB in 1 kHz. Measured with the
tone search widened to ±20 kHz: a first run searched ±23 Hz around the nominal offset while the crystal put the tone 47 Hz away
in direct sampling (508 Hz in tuner mode at 50 MHz), and read noise as tone — void, not recorded.

## 4. Tuner-mode gain table (50 MHz, −65.9 dBm tone, every `set_tuner_gain` step)

All 29 nominal steps 0.0 … 49.6 dB; readback echoes the request (it is a cached echo, not a measurement); tone measured each step.

- **The control works and is monotonic** to 48.0 dB: 0 → 48.0 nominal = **50.0 dB measured**.
- **Steps are not their labels:** the bottom four (0 → 3.7 nominal) deliver **9.2 dB**; from there the curve runs **+3 to +5.6 dB
  above nominal**, roughly parallel. Use a measured table for anything level-dependent; the librtlsdr table is labels.
- **49.6 dB reads 1.1 dB BELOW 48.0** — compression (tone peak 0.90 FS at 48.0); 48.0 is the useful top at this input level.
- **`gain=None` is NOT auto gain:** it leaves the tuner at its lowest step (−49.8 dBFS, = 0.0 dB). Only the RTL2832 digital-AGC flag
  (`agc=1`) changes anything (+16 dB). A tool passing `gain=None` expecting "auto" gets minimum gain.
- Tone offset −508 Hz at 50 MHz = BBG1's crystal, ≈ −10 ppm; −47 Hz at 5 MHz in direct sampling (−9.4 ppm) — consistent.
