# The AM census: 38 carriers found, 2 real — and the discriminator was already in the data

**2026-09-20.** An overnight absolute-frequency census of the AM broadcast band, on a
comb-calibrated LO-free receiver. The instrument performed perfectly and **36 of its 38
detections are the injected comb.** Kept in full, because the failure mode is the most
transferable thing this project has produced for survey work.

## Conditions

| | |
|---|---|
| receiver | X310 **BasicRX** — LO-free, so no mixer and no synthesiser: no LO-offset term can exist |
| band | 530–1700 kHz in one capture, so every carrier is measured against one comb simultaneously |
| reference | 32 kHz injected comb, GNSS-disciplined; **k = 0 below 62.5 MHz**, so the comb's 4.4 kHz phase-modulation sideband is identically absent |
| blocks | 560, all usable; comb fit residual median **0.00023 Hz**, discriminant 33.4 dB, clock +0.0069 ± 0.0052 ppm |
| antenna | directional TV antenna — roughly **λ/300** at 1 MHz, so every level is a floor |
| search | ±1500 Hz around each 10 kHz raster point; comb lines and PM sidebands masked to ±150 Hz |

**Nothing was wrong with the capture.** That is the point: a clean instrument, a clean comb fit,
560 of 560 blocks good, and a result that is almost entirely artefact.

## What the numbers actually were

| kHz | n | median offset | **sd across blocks** | f mod 32 kHz |
|---|---|---|---|---|
| **720** | 560 | **+1.12 Hz** | **0.02 Hz** | 16000 |
| **890** | 532 | **+0.03 Hz** | **0.04 Hz** | 26000 |
| 710 | 519 | −585.79 | 38.57 | 6000 |
| 570 | 489 | +583.74 | 38.69 | 26000 |
| 1680 | 560 | **+739.97** | 70.78 | 16000 |
| 1360 | 560 | **+739.97** | 70.78 | 16000 |
| 1200 | 560 | **−739.97** | 70.80 | 16000 |
| 880 | 560 | **−739.97** | 70.80 | 16000 |
| … | | | up to 636.8 | |

**Four independent transmitters do not share an offset to 0.01 Hz with identical standard
deviations.** That is a mechanism, not a coincidence.

And the offsets are a pure function of `f mod 32000` — the channel's position in the comb grid.
Five values of that modulus across all 38 channels, each producing one family of offsets
regardless of which station it is.

## Why the comb mask missed them, and why widening it is the wrong fix

The mask excluded ±150 Hz around comb lines and PM sidebands. **The artefacts sit 345–1016 Hz
out** — outside the mask and inside the ±1500 Hz search window.

Widening the mask to 1016 Hz would blank most of a 10 kHz raster: it would remove real carriers
in order to suppress artefacts, and the two real detections here sit at +1.12 and +0.03 Hz,
comfortably inside the region that would be blanked.

## The discriminator, which the run had already recorded

**Temporal stability.** A real carrier holds its frequency across blocks; an artefact does not.

| | n | sd range |
|---|---|---|
| real | 2 | **0.022 – 0.044 Hz** |
| artefact | 36 | **38.6 – 636.8 Hz** |

**884× apart with no overlap.** The threshold is therefore not a tuned parameter — anywhere in
the empty decade between them gives the same answer. Implemented in
[`tools/carrier_stability.py`](../../tools/carrier_stability.py), along with the coincidence
test.

**Grid position is not what corrupts a channel; absence of a carrier is.** 720 kHz sits at
`mod = 16000`, the *same* grid midpoint as the ±739.97 family, and reads +1.12 Hz with sd
0.02 Hz. Where a carrier exists the search finds it. Where none exists the search finds the
comb, and which piece of comb it finds is set by the grid offset.

## ⚠ The rule that would have caught this was written down nineteen days earlier

`tv-survey-method`, 2026-09-01, on receiver spurs in the TV survey:

> Round LO offsets land on spurs … producing *identical* "offsets" on several channels at once
> (+2424.24 Hz on ch12/13/15; −221.25 on ch17/18). **Identical offsets across different
> channels is the tell.**

Same tell, same band-survey context, nineteen days old, and not reached for — because it is
filed under *tuned receiver, LO spurs*, and this was an *LO-free receiver with an injected comb*.
A rule indexed by the apparatus that taught it does not fire when the apparatus changes.

That is the third instance of this shape in a fortnight, and it is the reason the claim index in
`docs/reference/agent-handoff-gotchas.md` exists.

## What survives

Two carriers, both well inside the FCC ±20 Hz tolerance:

| kHz | offset | sd | |
|---|---|---|---|
| 720 | **+1.12 Hz** | 0.02 | 1.6 ppb at 720 kHz |
| 890 | **+0.03 Hz** | 0.04 | 0.03 ppb |

That is a real result and a small one: **two transmitters, absolutely referenced, sitting three
to four orders of magnitude inside their regulatory tolerance.** It is consistent with the
earlier relative measurement (sd 0.012–0.082 ppm across five carriers) and adds traceability
that measurement did not have.

The census it was meant to be — "how close to nominal do AM transmitters actually run" — needs
re-running with the stability filter in the loop. The capture was sound, so this is an analysis
change, not a new night.

## For the survey talk: the entry this adds to the false-positive catalogue

Each item in that catalogue produced a confident wrong answer here first. This one is the
strongest yet, because the instrument was *working correctly throughout*:

> **A search window wider than the reference's exclusion mask finds the reference.** Where no
> carrier exists, the peak search returns structure from the injected comb, and the recovered
> "offset" is a deterministic function of the channel's position modulo the comb spacing — so
> unrelated channels report identical offsets, to a precision that gives the game away. The fix
> is not a wider mask, which costs real carriers; it is **temporal stability**, which costs
> nothing and separates the populations by nearly three orders of magnitude.

It generalises past combs: **any injected or instrumental reference with structure across the
band will be found by a search that does not require its candidates to persist.**
