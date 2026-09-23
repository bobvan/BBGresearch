# The WWV tune test cannot run on the TV antenna — and a suggestive comb-fit result anyway

**2026-09-22, ~01:00 CDT · BBG0 direct sampling, 2.048 MS/s, 32 kHz comb, MadHat ·
Confidence: measured, toggle-proved · Bob-authorised**

## The blocking fact

**WWV is not receivable on the present antenna.** Carrier SNR ran **8.5–13.9 dB across all
24 blocks at both tunes**, against the 25 dB `wwvrun` requires. The antenna is the Mornixol
UHF/VHF TV directional aimed at Willis/Hancock; it has essentially no HF response.

Every apparent frequency from those blocks is therefore a **noise argmax, not a carrier**.
That is why they scatter from −9769 to +3219 ppb: a ±200 Hz search window gives a noise
argmax sd of `W/√3` ≈ 231 Hz ≈ 23,000 ppb at 10 MHz, which is the observed spread.
See [[windowed-argmax-returns-the-carrier]].

**So the +0.12 ppb vs +280 ppb question is untouched by this run and needs an HF-capable
antenna on the receiver that carries the injector.**

## The comb, by contrast, is healthy — and that was my error earlier tonight

Toggle-proved at 1.6 s captures, median of 5 per arm:

| tune | OFF | ON | OFF | delta | bracket drift |
|---|---|---|---|---|---|
| 9.984 MHz | 2.610 | 7.691 | 2.644 | +5.06 dB | 0.033 dB |
| 10.300 MHz | 2.614 | 13.814 | 2.372 | **+11.32 dB** | 0.242 dB |

Earlier in the evening I reported "no comb, the injector is not reaching BBG0" and sent Bob
to check his wiring at midnight. **That was wrong, and the cause was a detector I
hand-rolled** — RULE 1 says not to, in as many words. Mine had no carrier notch, so strong
MF broadcast carriers flattened the rival-grid spread into a confident false negative at
every frequency. The project's own `comb_grid_db` finds the comb immediately.

## Capture length: shorter is NOT better, and the optimum is 1.6 s

MEASURED, comb ON, 5 reps each, 9.984 MHz:

| capture s | median dB | spread dB |
|---|---|---|
| 0.2 | 2.06 | 0.81 |
| 0.4 | 3.88 | 3.71 |
| 0.8 | 9.31 | 5.24 |
| **1.6** | **11.45** | **4.85** |
| 3.2 | 10.39 | 12.98 |

This is the documented processing-gain curve ([[comb-processing-gain]]: +3 dB per doubling
to ~0.9 s, ragged by 1.7 s, lost by 7 s). 4.0 s captures sit past the knee, which explains
a toggle reading 12.56 dB and then 8.11 dB minutes apart with tight brackets both times.

**A selection trap, recorded because it nearly set the whole run:** an auto-selector that
picked the *smallest spread* chose 0.2 s — where the comb reads 2.06 dB against an OFF
baseline of ~2.2, i.e. absent. **A quantity that is best when the signal is GONE is not a
quality metric** ([[effort-is-not-error]]). It also seeded its best-so-far on the first
iteration unconditionally, so its usability floor never applied to that candidate.

## Suggestive, NOT established: the comb fit is noisier at the on-line tune

Caleb's mechanism concerns `clock_ratio`, which needs only the comb — so it is testable
here even though WWV is not.

| tune | median resid Hz | resid > 1 Hz | median discriminant | **r_clock scatter (ppm sd)** |
|---|---|---|---|---|
| 10.300 MHz (DC between lines) | 0.712 | 4/12 | 6.23 dB | **11.05** |
| 9.984 MHz (DC on line k = 0) | 1.038 | 6/12 | 3.25 dB | **103.52** |

**9.4× worse clock-ratio scatter at the tune where the DC spike lands on the reference
line** — the direction Caleb predicted.

**But it is confounded and must not be quoted as confirmation.** In this run the comb was
also *weaker* at 9.984 MHz (ON 7.69 dB vs 13.81 dB), and a weaker comb alone gives a
noisier fit. Tune and comb strength are not separated. Worse for the inference: in a run
twenty minutes earlier the strength ordering was **reversed** (9.984 at 12.56 dB, 10.3 at
7.46 dB), so the strength difference is not a stable property of the tune and is plausibly
just raggedness.

**To separate them:** many more reps per arm so comb strength varies *within* each arm, or
equalise the arms by injector level. Either is cheap once an HF antenna is on the receiver.
