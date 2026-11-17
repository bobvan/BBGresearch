# Comb-calibrated dongle vs caesium WWV: −14.9 ± 18.9 ppb, and the residual gate is *harmful*

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** The 10 MHz arm is **unverified as WWV; presumed the laboratory carrier** (captures 06:24 to 09:24 CDT 2026-09-20, no ticks demonstrated); the 5 MHz arm is unverified. "Against caesium" is withdrawn. The finding about the residual gate does not depend on what the carrier was and stands. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**Run:** 06:24–09:24 CDT, 3575 blocks, 5 and 10 MHz, RTL-SDR direct sampling,
2.4 MS/s, 2^19 samples (0.218 s), 32 kHz comb, 7 dB pad, permissive 0.5 Hz gate ·
**Confidence:** measured. First run with gates recording alongside measurements.

## Headline

At 10 MHz, **n = 1787 — every block in the run, no selection applied** (see the
conditioning check below):

| | median | sd (per block) |
|---|---|---|
| uncorrected (= the dongle's own clock error) | **+214.85 ppb** | 16.95 |
| comb-derived correction | −230.61 ppb | 635.04 |
| **corrected** | **−14.90 ppb** | 637.11 |

s.e. of the median is **18.9 ppb**, so the corrected result is **consistent with
zero at 0.79 σ**. The comb removes 215 ppb of clock error and leaves nothing
resolvable. The correction's sign and scale are right: it applied −230.6 ppb where
−214.9 was needed.

**It works by averaging, not per block.** Correlation between the applied correction
and the actual per-block error is **r = +0.11** — essentially none. The comb
estimate is unbiased noise around the right value (sd 635 ppb against a dongle that
drifts only 17 ppb), so it cancels in the mean and is useless in a single block.

## The residual gate makes the answer WORSE — selection bias

| residual gate | n | corrected median | s.e. | σ from zero |
|---|---|---|---|---|
| ≤ 0.02 Hz | 57 | +109.03 | 32.40 | 3.4 |
| ≤ 0.03 Hz | 203 | **+90.47** | 15.44 | **5.9** |
| ≤ 0.05 Hz | 494 | +52.25 | 10.31 | 5.1 |
| ≤ 0.10 Hz | 870 | +28.39 | 12.53 | 2.3 |
| ≤ 0.20 Hz | 1332 | −3.20 | 16.27 | 0.2 |
| **none** | **1787** | **−14.90** | **18.88** | **0.8** |

Tightening the gate genuinely cuts the scatter (637 → 176 ppb) — but it introduces a
**bias that grows faster than the precision improves**, reaching 5.9 σ at 0.03 Hz.
Low residual is not a proxy for a correct slope; selecting on it selects a skewed
subpopulation.

**Rule: for an ensemble clock estimate, do not select on fit residual — use every
block.** The gate remains useful for its original purpose, rejecting catastrophically
broken fits (a midpoint lock, which the discriminant's *sign* catches), but it must
not be used to "clean up" data before averaging. This inverts the working assumption
from 2026-09-19, which made the residual the primary gate.

*This finding was only visible because gates now record the measurement rather than
returning in place of it. Under the previous code every one of these 1787 blocks
would have been `ok=false` with no number.*

## Against the 2026-09-11 result of +0.12 ppb — a 150× discrepancy to resolve

| | 2026-09-11 | 2026-09-20 |
|---|---|---|
| samples per block | **9.6 M (4 s contiguous)** | **524 288 (0.218 s)** |
| rate | 2.4 MS/s | 2.4 MS/s |
| per-block sd | **0.84 ppb** | **637 ppb** |
| n | 8 | 1787 |
| result | +0.12 ppb | −14.9 ± 18.9 ppb |

Per-block scatter differs by **~760×**. Comb-fit slope precision goes as
`1/(T × rate) = 1/nsamp`, so the **18.3× shorter block accounts for ~18× of it. The
remaining ~40× is unexplained** and deserves a controlled comparison before either
number is quoted in the abstract.

**The 2^19 cap is ours, not the dongle's.** `rtldirect-capture-runaway` (2026-09-19)
caps captures at 2^19 samples because the async cancel fails above it — yet
2026-09-11 took **9.6 M contiguous samples over the same direct `librtlsdr` path**
and passed all three loss checks. So a 4 s capture is demonstrably achievable and
the cap is a property of the current tool. **Fixing it is the single highest-value
change available here**, worth ~18× directly, because incoherent averaging of M
blocks is √M worse than one coherent block of the same total length.

**For the abstract:** any quoted figure must carry its capture length. 0.12 ppb and
19 ppb are the same method at different block lengths, not a disagreement about
whether the method works.

## 5 MHz never came up — my greyline expectation was wrong

I kept 5 MHz on the argument that sunrise enhancement might lift it. It did not.

| quarter of the run | median SNR |
|---|---|
| 1 | 16.6 dB |
| 2 | 16.5 dB |
| 3 | 16.4 dB |
| 4 | 15.8 dB |

Flat, then slightly falling: **0 of 1788 blocks reached the 25 dB gate.** It cost
half the 10 MHz block rate. On a morning run into daylight, 10 MHz alone is the
right choice — the "never drop a frequency" rule was written for evening-into-night
and does not transfer.

Their comb fits were fine (residuals 0.009–0.019 Hz), which is itself useful: it
separates "no carrier" from "no comb", a distinction the old early-return code
destroyed.


## Conditioning check — is this number itself a selected sample?

Applying the rule from `selecting-on-a-two-cause-statistic` to this result, after
Survey followed the same rule into her ledger's headline claim. I reported "SNR ≥ 25
dB, n = 1787", which *reads* like a selection. It is not:

| cut | n | median | s.e. |
|---|---|---|---|
| every block with a measurement | 1787 | −14.90 | 18.88 |
| SNR ≥ 25 dB (as reported) | 1787 | −14.90 | 18.88 |
| SNR ≥ 50 dB | 1787 | −14.90 | 18.88 |
| **SNR ≥ 54 dB** | **1158** | **+74.45** | **15.95** |

**Every 10 MHz block in the run produced a comb fit and a carrier, and all 1787 sat
above 50 dB.** So the stated SNR gate removed nothing and there is no hidden
within-series cut: the number is over the whole population, not a survivor set.

**But the hazard was live, not absent.** At a 54 dB threshold the cut finally bites
and the estimate moves **89 ppb**. The gate was vacuous because 10 MHz happened to be
strong all morning — luck of conditions, not design. On a night where the carrier sat
near the threshold, the same reported cut would have silently selected.

The `capture_clean` cut is likewise negligible here (3 not-clean blocks of 1787;
removing them moves the median 0.07 ppb) — but note it removed 720 of 11,273 blocks
overnight, so it is not always negligible.

**Stated correctly: −14.9 ± 18.9 ppb over every 10 MHz block observed, with no cut
applied that removed any block.** That is a stronger claim than the one first written,
and it is only checkable because gates now record alongside measurements.


## Estimator audit — the +214.85 ppb is the dongle, not a half-bin artefact

Prompted by Survey finding a fixed **half-bin** offset in her own pilot estimator
(`pilot_freq` returned bin + 0.5000 bin for tones at exact bin centres). The measured
dongle clock error here is **+214.85 ppb = 2.145 Hz**, and half a bin at this
configuration is **2.288 Hz** — 6% away. Close enough that the headline could have
been mostly estimator bias.

`peak_at` + `zp_spectrum` tested against synthetic tones of exactly known frequency,
swept across one bin (rate 2.4 MS/s, nfft 524288, bin 4.578 Hz):

| tone position in bin | error |
|---|---|
| 0.00, 0.10, 0.25, 0.50, 0.75, 0.90 | **≤ 0.01 ppb** |

**Clean — no constant offset, no scalloping.** The near-match to half a bin was a
coincidence and the clock error is real.

Worth stating why this was checkable at all: a constant offset is invisible to every
difference-based statistic (ADEV, stability, differentials, availability, or coherence
between two observables that both carry it) and shows up **only against an external
known truth**. WWV is caesium-referenced, so this campaign has one. See
`constant-offset-needs-known-truth`.
