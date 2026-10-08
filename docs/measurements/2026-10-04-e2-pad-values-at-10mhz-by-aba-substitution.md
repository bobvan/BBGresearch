# E2: the pad kit measured at 10 MHz, A–B–A against a bare jumper — all seven within 0.2 dB of their labels

**Date** 2026-10-04, 21:40–21:58Z · **host** MadHat · **source** JDS8000-series generator CH1 (`tools/jds8000.py`), sine
10.000 MHz, **50 mVpp** displayed (−28 dBm into 50 Ω), on its isolated DC 5 V supply · **analyzer** tinySA Ultra, RBW 10 kHz,
internal attenuator fixed at 10 dB (mixer ≈ −38 dBm bare), 51-point scans of ±50 kHz every ~2.5 s, peak bin logged · **path**
CH1 BNC → [pad] → SMA jumper → tinySA RF in; Bob swapping pads, the logger segmenting plateaus · **raw** every read in
`~/combprove/e2-padstep-20261004T214016Z.jsonl` on MadHat (≈ 400 reads) · **status: MEASURED**, one sitting.

## Method

The tinySA reports its peak on a **0.5 dB grid** in this mode (every read lands on x.47 or x.97 dBm), and it *dithers* between
the two adjacent quanta when a level sits between them. So a plateau is reported as the **mean of all its reads**, which turns
the dither into sub-quantum information, and a new plateau is declared only when a read departs more than 0.75 dB (above the
quantum) from the running mean. Each pad is the mean of its neighbouring bare plateaus minus its own plateau mean. The
sequence was bare → 1 → bare → 2 → bare → 3 → bare → 6 → bare → 10 → bare → 20 → 30 → bare (the bare between 20 and 30 was
skipped; the bares agree well enough that it does not matter).

## Result

| pad label | plateau mean (dBm) | n reads | **measured** | vs label |
|---|---|---|---|---|
| bare ×7 | −28.51 … −28.62, **mean −28.56, sd of plateau means 0.035** | 13–53 each | — | reference |
| 1 dB | −29.45 | 60 | **0.91 dB** | −0.09 |
| 2 dB | −30.57 | 20 | **2.04 dB** | +0.04 |
| 3 dB | −31.69 | 31 | **3.15 dB** | +0.15 |
| 6 dB | −34.59 | 24 | **6.01 dB** | +0.01 |
| 10 dB | −38.66 | 18 | **10.11 dB** | +0.11 |
| 20 dB | −48.73 | 21 | **20.20 dB** | +0.20 |
| 30 dB | −58.60 / −58.54 (two closings) | 22 + 10 | **30.00 dB** (30.06 / 29.91) | 0.00 |

Uncertainty per pad ≈ ±0.1 dB (bare repeatability 0.035 dB; plateau standard errors 0.04–0.07 dB; one quantum of residual
grid bias possible on the shortest plateaus). **Every pad is within 0.2 dB of its label at 10 MHz.** Frequency dependence not
measured — the watermark legs run to UHF, where these SMA pads are specified flat to a few tenths but unverified here.

## Two things learned about the instruments on the way

1. **The tinySA compresses mildly with ~−26 dBm on its mixer.** The first pass ran the generator at 200 mVpp (bare −16 dBm,
   10 dB internal attenuation): the 30 dB pad read **30.50** there against **30.00** here, and a 12.04 dB generator step read
   **12.50** — the same half dB both times, in the direction of a squashed bare reading. Operating rule: keep the mixer at or
   below ~−35 dBm (input minus internal attenuation) for level work. (An earlier reading of this same half dB as "the 1 and 2 dB
   pads read 0.5" was wrong — Bob had not yet inserted them; those were the dither. The compression inference survives on the
   30 dB and the amplitude step, which were not dither.)
2. **The generator's amplitude scale is linear to 0.04 dB over 28 dB** (5000 → 200 mVpp read −28.00 vs −27.96 predicted, at a
   level where the analyzer was not compressing). `r15` (CH1 amplitude, mV) is now a verified write.

## What it changes

The pads are no longer "a claim until stepped" at 10 MHz — the 3 dB on the PPS leg and the 30 dB are what their labels say,
and so the −3 dB-vs-"13 dB" leg puzzle of this morning (`2026-10-04-leg-attenuation-by-perout-swap.md`) is not a pad error:
the legs measured equal because the *path*, not the pads, sets the difference. The "13 dB" comb-leg pad is **the 10 + 3 stacked** (Bob): **13.26 dB** by composition, ±0.15. FoB1's antenna-leg pad is a **20 dB** from a second set of this
same kit (Bob's notes; the 15 dB in the FoB1 design page was my recommendation, not what was built) — expect ~20.2, unstepped there. `docs/design/watermark-generation-characterization-plan.md` E2 is done for this kit at this frequency; the UHF
check and the 13 dB pad remain.

## A second 30 dB pad, "pad B" (2026-10-05, TimeHat)

A different 30 dB pad from the one above (Bob, before it went between the generator and BBG1), measured the same way on a new host:
generator CH1 50 mVpp sine, alternating **10 and 5 MHz** each cycle (r13 written and read back every time), tinySA RBW 10 kHz,
attenuator 10 dB; sequence pad → bare → pad → bare, Bob swapping. Raw: `~/combprove/padcal-30dB-B-20261005T155316Z.jsonl` (TimeHat).

| | 10 MHz | 5 MHz |
|---|---|---|
| pad plateaus (dBm) | −58.34 ± 0.06 (n 18), −58.24 ± 0.07 (n 11) | −58.10 ± 0.08 (n 18), −58.04 ± 0.07 (n 12) |
| bare plateaus (dBm) | −28.51 ± 0.07, −28.35 ± 0.14 | −28.22 ± 0.08, −28.23 ± 0.09 |
| **pad B** | **29.83 dB** (29.83, 29.82) | **29.85 dB** (29.88, 29.82) |

**Pad B = 29.84 ± 0.1 dB at 5–10 MHz**, flat between them to 0.02 dB; 0.16 dB under its label (pad A: 30.00). The generator +
tinySA chain itself reproduced across hosts: bare −28.2…−28.5 dBm here vs −28.5…−28.6 on MadHat the day before. ⚠ The two
30 dB pads are not interchangeable at the ±0.1 dB level — **label them** (A = the 10-04 pad, B = this one) or the next
substitution inherits the wrong number.
