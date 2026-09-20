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

## Two checks the filter has to pass, and why it passes them differently than expected

**The threshold sweep.** A selection that tightens a *continuum* biases what survives; a
selection that separates *populations* does not. The test is to slide the threshold and watch
the **estimate**, not the scatter — scatter always improves under tightening and is never
evidence. Swept from 0.1 Hz to 38 Hz:

| sd_max | channels kept | 720 kHz | 890 kHz |
|---|---|---|---|
| 0.1 → 38 Hz | **2 at every value** | **+1.1230 Hz** | **+0.0330 Hz** |

Identical at every threshold. But the flatness is **structural, not lucky, and for a reason
worth separating from the case that prompted the test**: a residual gate of the kind that
biased the WWV calibration selects *blocks within a series*, so the surviving blocks determine
the estimate. This filter selects *series between channels* — it never removes a block from a
surviving channel, so it cannot move that channel's median at all. **A between-series cut is a
structurally safer class than a within-series gate**, and the sweep confirms membership is
stable rather than proving the estimate is unbiased, because the estimate could not have moved.

*The within-series selection that does exist here* is the per-block detection requirement.
**720 kHz is immune: 560 of 560 blocks detected, so nothing was selected.** 890 kHz drops 28 of
560 (5%), which is small but not nil, and is the one place a weak-block bias could enter.

**The stable-artefact limit, tested.** The filter cannot see an artefact that is *steady* —
anything phase-locked to the receiver's own timebase — and the comb's PM sidebands are exactly
that, sitting at a fixed offset from every line. 890 kHz has a sideband **508 Hz** away, inside
the search window.

It is still not one, and the reason is better than proximity:

| | modulation index β = 2πf·Δt | first sideband |
|---|---|---|
| 720 kHz | 0.0111 rad | **−45 dB** |
| 890 kHz | 0.0137 rad | **−43 dB** |

At MF the index is so small that sidebands are 43–45 dB below their line **regardless of where
they fall**, and higher orders vanish. So the check is not *"is it near a sideband"* but *"can a
sideband be strong enough to be found at all"* — and below 62.5 MHz it cannot, which is the same
fact as `k = 0` in the sideband-displacement rule, seen from the other side.

### ⚠ The filter licenses PER-CHANNEL reporting only — not a band statistic

*Added 2026-09-20 after the lead tested the between-series claim on his own data.* A
between-series cut is invariant **per surviving series** and still **biased when pooled across
them**, because pooling changes which series contribute even though it changes nothing any
series says. He measured 70 ppb of movement in a pooled median from a cut that provably could
not touch a single individual estimate.

So: **720 kHz at +1.12 Hz and 890 kHz at +0.03 Hz are safe to quote. "The median AM station
offset" over the survivors is not**, nor is any band-wide figure, nor a geometry statistic
weighted by which carriers passed the filter. A survey's natural output is exactly the
population statistic this forbids, which makes it worth stating rather than assuming the next
reader will notice.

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
