# NESDR SMArt v5 terminated baseline — and why this is now step one for any receiver

> ⚠ **AMENDED 2026-10-03 (Caleb): THIS BASELINE WAS TAKEN ON THE UNWIRED BRANCH.** It was captured on
> `direct=1` (the I branch). The ADC-liveness sweep of 2026-09-27 (`tools/adcsweep.py`,
> `2026-09-27-nesdr1-wired-branch-is-Q.md`) established that on the NESDR SMArt v5 **only the Q branch
> (`direct=2`) is wired**, and that `direct=1` reads a dead constant from 2 MHz up. So the "clean
> terminated spectrum" below — the −115 to −127 dB floors, the "no birdie stands clear" verdict — is
> the noise of an unconnected pin, not of the receiver's HF front end. **The method decision in the next
> section stands and is the durable part; the numbers do not.** Every table on this page is void as a
> characterization of NESDR1 and must be re-taken on `direct=2`; the `birdies/rtl-NESDR1-2026-09-26T*`
> records on the host are records of nothing. Found 2026-10-03 while planning terminated baselines for
> new dongles — which is why the first step for ANY new receiver is now: **prove the wired branch by ADC
> liveness (no comb, no antenna), THEN baseline it terminated on that branch.** A dead pin gives a
> beautifully clean baseline.


**2026-09-26, FoB0.** NooElec NESDR SMArt v5, serial `NESDR1`, **direct sampling on the I
branch** (`direct=1`), **50 Ω terminator at the dongle**, 2.4 MS/s, 2²¹ samples, 3 repeats per
window, six windows covering **0–14.4 MHz**. Runtime **34 s**. Persisted on the measurement host
under `birdies/rtl-NESDR1-<UTC>.json`; each run diffs against the previous record.

## The method decision, which is Bob's and is the durable part

**A terminated noise-floor and birdie sweep is the FIRST characterization step for any new
receiver, before any injected signal.** Three reasons, and the third is the one that makes it a
*baseline* rather than merely a convenient first step:

1. It is a property of the **receiver alone** — no injector, no antenna, no chain to declare or
   mis-declare.
2. It is the **trivial bench setup**: a terminator, and nothing that can be wired wrong.
3. **It is the only receiver measurement that is exactly reproducible later.** A 50 Ω load is a
   50 Ω load in six months; *"the chain as it was that day"* is not. So it can be **diffed**,
   where every other characterization can only be re-quoted.

**Corollaries Bob drew, both adopted:** re-run it whenever a later result surprises you, to
establish that the baseline itself has not moved — and therefore **persist it**, because a
reproducible measurement that is not retained buys nothing. The reproducibility is realised only
at the comparison.

**It earned all of this within the hour.** It retired a false inference of mine (below) and
surfaced the receiver's real spur structure, from one capture.

## Result: the terminated spectrum is clean

| tune | ADC peak | noise floor | loudest in-band feature | margin vs gate |
|---|---|---|---|---|
| 1.2 MHz | 0.02287 | −124.25 dB | 0.31906 MHz, +13.79 dB | **−5.39 dB** |
| 3.6 MHz | 0.00555 | −115.26 dB | 3.48750 MHz, +21.14 dB | +1.95 dB |
| 6.0 MHz | 0.00555 | −119.33 dB | 5.96250 MHz, +16.45 dB | −2.74 dB |
| 8.4 MHz | 0.00555 | −126.92 dB | 8.22858 MHz, +17.21 dB | −1.97 dB |
| 10.8 MHz | 0.00555 | −115.15 dB | 10.80455 MHz, +19.51 dB | +0.33 dB |
| 13.2 MHz | 0.00555 | −126.52 dB | 12.34286 MHz, +18.17 dB | −1.02 dB |

**No birdie stands clear of the noise ceiling by a reliable margin.** The two windows that scrape
over the gate changed their spur count between two runs **one minute apart** (0→2 and 0→1), which
is what sitting *on* a threshold looks like rather than a detection.

**The noise floor varies 11.8 dB across the range** — −115.2 dB at 3.6 and 10.8 MHz against
−126.9 dB at 8.4 MHz. Floors reproduced to ±0.3 dB between consecutive runs except 8.4 MHz, which
moved −1.13 dB. That floor structure, not the spurs, is the thing to carry into a link budget.

## The features are TUNE-RELATIVE, not fixed-frequency — which is the decision-relevant part

Every loudest feature sits at a fixed **offset from the tune**, and five of seven are exact
integer multiples of `rate/64` (37.5 kHz) or `rate/14` (171.43 kHz):

| tune | feature | offset | family |
|---|---|---|---|
| 3.6 MHz | 3.48750 | −112.50 kHz | **−3.00 × rate/64** |
| 3.6 MHz | 3.71250 | +112.50 kHz | **+3.00 × rate/64** |
| 6.0 MHz | 5.96250 | −37.50 kHz | **−1.00 × rate/64** |
| 8.4 MHz | 8.22858 | −171.42 kHz | **−1.00 × rate/14** |
| 13.2 MHz | 12.34286 | −857.14 kHz | **−5.00 × rate/14** |
| 1.2 MHz | 0.31906 | −880.94 kHz | neither — and below the gate |
| 10.8 MHz | 10.80455 | +4.55 kHz | neither — and +0.33 dB over it |

**So these are DDC and decimation artifacts of the RTL2832U chain, not birdies at fixed RF
frequencies.** The distinction decides how much they matter: **a tune-relative artifact is
avoidable by choosing the tune; a fixed birdie is not.** The two that fit no family are precisely
the two weakest, which is what noise looks like.

## What this retired: an inference of mine drawn from the wrong number

Before the terminator went on, I had reported that the **ADC peak did not move across comb pad
settings of 13, 3 and 33 dB** — bit-identical to five decimals — and inferred that the comb pad
was not in the signal path.

**The terminated run shows the same peaks with no input at all.** 0.00555 is simply the 8-bit
quantization floor, and the elevated low-window value is the DDC's own DC spike. **The comb never
set that number**, so its constancy said nothing about the pad. Inference withdrawn.

The statistic that *does* respond is absolute on-grid comb power: terminating the input dropped it
**11.4 / 13.5 / 14.1 dB** at 0.5 / 1.0 / 5.0 MHz and collapsed the on-grid-to-mid-grid
discriminant from +14/+15/+17 dB to +1.8/+2.4/+3.1. So the comb was genuinely arriving through the
cable; only my level proxy was wrong.

**Two method errors of mine are worth keeping**, because both are recorded rules I broke while
holding them:

- **I changed the statistic after the earlier states were gone.** The pad was moved 13 → 3 → 33 dB
  before I started measuring absolute level, so no two pads were ever compared with a
  level-sensitive statistic. That is retain-a-sample-of-the-raw, applied to bench states.
- **My first gate did not know how many bins it searched.** At +10 dB over the window median with
  2²¹ bins it reported **3572 spurs**; the expected noise maximum alone is +13.2 dB above the
  median. The gate is now computed from the bin count. This is the exact failure already on record
  as *"a window maximum against a global median is an extreme-value test wearing an SNR test's
  clothes."*

And a third, caught by the output rather than by me: **a spur count of zero hides the margin.** The
first corrected run printed `spurs 0` for every window, which is less informative than the loudest
feature's actual distance from the gate — a birdie appearing later shows up as the **margin
shrinking** long before a count changes from 0 to 1. The record now stores the margin.

## Still open

- **Is the comb pad in the NESDR1 path?** Needs on-grid absolute level at two pads 30 dB apart
  with the terminator off. Not yet measured, for the reason above.
- **A fixed-frequency spur search** would need the tune varied while watching one absolute
  frequency — the inverse of this sweep, which varied both together.
- **The tuner branch** (VHF/UHF) is uncharacterized for spurs; this covers direct sampling only.
