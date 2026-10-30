# FoB0 UHF pilot census on the DB8e, and a census taken in receiver overload (2026-10-17 / 10-22)

**Survey (measuring agent).** Confidence: **measured** unless marked. The survey paper's per-site UHF pilot set at FoB0, and
a pitfall: a census taken with the receiver near its rail invented one "new station" and compressed the weak ones.

## Conditions

| | |
|---|---|
| receivers | **BBG1** (RTL-SDR Blog V3, R820T, tuner mode) on TimeHat; on 10-22 also **NESDR2** (NooElec NESDR SMArt v5) |
| feed | DB8e combined → Channel Master CM-3424 out 1 → receiver, no pad, no notch, no injector; the DB8e's DB4e1 half was re-aimed ~23:00Z 10-21 (Bob) |
| capture | 2.4 MS/s, 2²⁰ samples; one Hann FFT of 2¹⁸ points, **9.16 Hz RBW**; gains **19.7 and 29.7 dB**; tune = pilot + 1.0 MHz |
| pilot rule | the peak within ±3 kHz of the nominal pilot (edge + 309,440.559 Hz), in dB over the local median (2–100 kHz from the peak). A PILOT needs ≥ 20 dB at both gains with offsets agreeing to < 50 Hz; the noise extreme over the ~655-bin window is ~10 dB |
| runs | **A** 2026-10-17 00:27Z (BBG1 direct on out 1) · **B** 2026-10-22 02:59Z (BBG1 direct; out 2 now loaded by MadHat) · **C** 2026-10-22 14:33Z (BBG1 behind a resistive 2-way splitter, the other arm NESDR2 CLOSED) · **N** 14:35Z (NESDR2 on the other arm, BBG1 closed) |
| tool | `bbg1_census2.py` / `bbg1_census3.py` (TimeHat `~/survey_tv_antenna`; analysis code shared with `bbg1_sep_sweep.py`); files `bbg1-db8e-census-20261017T002702Z.json`, `bbg1-db8e-census-20261022T025902Z.json`, `bbg1-split-census-20261022T143307Z.json`, `nesdr2-split-census-20261022T143511Z.json` |

## Run C: the un-overloaded census (BBG1 peak ≤ 0.51 at g19.7)

Pilot in dB over the local median at 9.16 Hz, g19.7 / g29.7:

| ch | C | | ch | C | | ch | C |
|---|---|---|---|---|---|---|---|
| 14 | 8.9 / 12.8 (noise) | | 22 | 47.8 / 47.2 | | 30 | 35.7 / 41.7 |
| 15 | 10.0 / 13.3 (noise) | | 23 | 48.7 / 48.2 | | 31 | 42.1 / 45.9 |
| 16 | 32.5 / 38.6 | | 24 | 47.3 / 46.8 | | 32 | 42.3 / 46.0 |
| 17 | 42.3 / 45.5 | | 25 | 42.6 / 44.2 | | 33 | 47.6 / 47.7 |
| 18 | 47.1 / 46.6 | | 26 | 45.4 / 47.0 | | 34 | 46.6 / 47.4 |
| 19 | 47.3 / 47.7 | | 27 | 46.9 / 47.2 | | 35 | 46.8 / 47.7 |
| 20 | 47.2 / 47.0 | | 28 | 31.9 / 38.3 | | 36 | 24.7 / 31.7 |
| 21 | 48.2 / 48.9 | | 29 | 31.2 / 37.9 | | | |

- **Pilot-usable: ch16–36, 21 contiguous channels.**
- **Near the 46–48 dB ceiling, where the channel's own data dominates the floor:** ch17–27 (11 contiguous) and ch31–35.
- ch14 and ch15 are noise on BBG1.

## Run B was in receiver overload, and two of its "results" were the overload

- **The overload.** At g19.7 in run B, the ch24 tune reached ADC peak **1.00** and ch22 0.91. BBG1 was at its rail. That census
  reported ch14 as a NEW station (23.8 / 28.3 dB) and ch18 up 25.5 dB.
- **The test, pre-registered before run C.**
  - The splitter adds ~4 dB of arm loss (measured: −3.98 dB in, +4.11 dB out).
  - A real pilot drops ~4 dB.
  - Intermod made in BBG1 drops ~12 dB (3×).
  - Intermod made in the booster drops 4 dB, and NESDR2 on the other arm would see it too.
- **Result, B → C at g19.7.**
  - ch14 fell **−13.8 dB** to noise, and was noise on NESDR2 too (11.2 dB). **BBG1-made intermod: the "new ch14" is RETRACTED.**
  - ch18 fell only −1.7 dB, and NESDR2 reads it at the ceiling (46.9 dB). Its offset relative to ch19 was −74 / −73 / −74 Hz
    in runs A / B / C, while the 2·ch21 − ch24 product would sit at −92 / −91 / −102 Hz. **A real station** [D].
- **What failed.** The pre-registered real-pilot band (±1.5 dB about −4 dB) FAILED as stated: strong channels moved −4.0 to −9.5 dB
  (median −5.8, sd 2.5), more at higher channels. The two runs are 11.5 h apart (night vs morning), so propagation exceeded the
  budget.
- **Compression.** ch16, ch17 and ch29 ROSE 2–3 dB despite the 4 dB loss: run B was compressing the weak channels too, so its
  weak-channel levels are biased low.
- ⚠ **A rejected method.** An offset coincidence between a line and a 2a−b pilot product is NOT evidence of intermod on this grid.
  Station offsets cluster within ~300 Hz, so a product lands within ±20 Hz of some slot ~13 % of the time per pair; 12–14 channels
  "matched" in each census, real ones included. The discriminator was the level step, not the offset.

## A → C: what the DB4e1 re-aim changed

Pilot line level at g19.7, A (10-17) → C (10-22 14:33Z), C corrected +4 dB for the splitter arm. Caveats:
- A was itself near overload (peak 0.83).
- Night vs morning, so treat ±3 dB as noise.
- Anchors: ch19 / 22 / 24 moved +1.1 / −0.5 / −0.2 dB.

| weak stations | change | | full-power | change |
|---|---|---|---|---|
| ch18 | **+27.8 dB** | | ch33 | +10.7 |
| ch16 | **+12.3** | | ch25 | −11.5 |
| ch17 | **+10.7** | | ch35 | −17.2 |
| ch30 / ch28 / ch29 | +2.0 / +1.2 / −0.5 | | ch19 / 22 / 24 | +1.1 / −0.5 / −0.2 |
| ch36 | **−9.6** | | | |

Every full-power channel stays at 42.6–48.9 dB over local, still usable.

## Pitfalls this page records

1. **Gate a census on ADC peak at every tune, not on clip fraction alone.** A peak of 1.00 with clip 1e-6 is already overload.
   It invents lines and compresses weak ones at other tunes.
2. **Pilot-grid offset coincidences cannot identify intermod.** Use a level step (a pad or splitter) or a second receiver.

Station identities (TSID decodes and FCC records) are in the survey notes; this page carries no transmitter site, bearing or range.
