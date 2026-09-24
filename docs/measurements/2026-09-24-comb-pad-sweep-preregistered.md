# Comb-pad sweep: does the injector make the even harmonics? (prediction registered first)

**Date:** 2026-09-24, baseline captured 08:09 CDT · **Receiver:** RFSPACE Cloud-IQ CI000023,
ATT **fixed at 0 dB** · **Rate:** 1.024 MS/s · **Capture:** 5 s, stream held · **Comb:** SDP1
32 kHz, `adj` +27.95 ppm · **Antenna:** VOR dipole · **Status of the prediction below: written
BEFORE any pad was moved.**

## Why this is the decisive control

The even/odd harmonic split has been read as the comb generator's **duty error**, `e`, via
`|tan(πne)|`. An attenuator sweep on the receiver bounded even-order nonlinearity *downstream
of the attenuator* to ≤2.2% of the split — but **the attenuator is inside the receiver**, so
that control is blind to anything generating even harmonics *upstream*: the injector, the
resistive combiner, the pads, the cabling. Upstream distortion scales with **comb** level,
which a receiver-gain sweep never changes.

Stepping the **comb pad** changes the comb level and nothing else. It is the only control that
separates the two.

## The prediction, registered before the pad moved

| hypothesis | how even/odd scales | split vs pad |
|---|---|---|
| **PEROUT duty error** | a property of the waveform; even/odd = `\|tan(πne)\|`, independent of level | **unchanged** |
| **Upstream 2nd-order distortion** | even ∝ comb², odd ∝ comb¹, so even/odd ∝ comb¹ | **+1 dB of split per +1 dB of pad** |

So **+10 dB of pad moves the split by +10 dB if the evens are made upstream, and by 0 dB if
they are the duty cycle.** The measured repeatability below is 0.05 dB at 2 MHz, so a 10 dB
effect is 200× the noise. There is no ambiguous outcome.

**Two tunes, because one cannot separate three outcomes.** 2 MHz is the anomaly (e ≈ 19–20 ppm,
breaks the duty model's monotonicity); 5 MHz is the in-family control (e ≈ 9.7 ppm).

- both splits move with the pad → the injector generates the evens **generally**
- only 2 MHz moves → the effect is **specific to low harmonic number**
- neither moves → the pad is **not the variable**, and 2 MHz needs a third explanation

## Baseline, comb pad 13 dB (DECLARED, not read back)

There is no software control of the injector attenuators, so every pad value here is a
**claim about hardware state** set by hand. Recorded as declared.

> **The first declared value was WRONG, and this is the failure mode the field was added
> for.** This baseline was captured and committed as "7 dB", taken from
> `injector-rf-topology`, which records *"13 dB until 2026-09-18 ~11:50, 7 dB after"*. Bob:
> *"We've been running the comb on 13 dB pad. Not sure when that started… it's been at least
> a few days."* So the pad is **13 dB**, the state record has been wrong since some point
> before the change-notice protocol existed, and **nothing in the measurement complained** —
> a mislabelled axis on a pad sweep is silent, exactly as the `--pad-db` help text warns.
>
> **It does not invalidate this experiment**, because the discriminator is the *slope* of
> split against pad and a slope needs only the **delta**, which is whatever is added to
> whatever is there. It does invalidate the absolute label, and it means the comb has been
> **6 dB weaker** than the record claimed for days — see the consequences section.

| tune MHz | n | ADC peak | odd-n dB | even-n dB | **split dB** | e ppm |
|---|---|---|---|---|---|---|
| 2.0 | 63 | 0.1886 | +90.52 | +42.00 | **+48.52** | 18.946 |
| 5.0 | 157 | 0.1350 | +85.31 | +38.89 | **+46.42** | 9.684 |
| 2.0 | 63 | 0.1884 | +91.03 | +42.45 | **+48.57** | 18.829 |
| 5.0 | 157 | 0.1338 | +85.43 | +38.60 | **+46.83** | 9.235 |

Repeatability: **0.05 dB** at 2 MHz, **0.41 dB** at 5 MHz. All rows clean, 0 packets lost.

**Headroom for the test.** The even family sits +42 dB over its local floor at 2 MHz against a
ladder-wide noise level of +9.5 dB, so it can fall 32 dB before it stops being measurable.
Under the distortion hypothesis +10 dB of pad drops it 20 dB (to +22, still clear) and +20 dB
drops it 40 dB — below the floor, which is itself the unambiguous signature rather than a
failed measurement.

## Requested pad settings

Baseline 7 dB is taken. Wanted, in order of value:

1. **17 dB** (+10 dB) — a 10 dB delta, 200× the repeatability. Sufficient on its own.
2. **27 dB** (+20 dB) — gives a slope over three points rather than two, and drives the
   distortion case below the floor.
3. If only the known 13 dB pad is to hand, **13 dB** (+6 dB) still resolves the question:
   6 dB against 0.05 dB repeatability.

Each pad move is a **change notice**, and the pad must be restored to its starting value
afterwards or its new value announced.

## The odd family verifies the pad delta — so a wrong declared value cannot fool this

Added after the 7-vs-13 dB discovery, and it closes the gap that discovery exposed. The two
families answer different questions:

* **The ODD family is linear in comb level.** It must fall **exactly 1 dB per 1 dB of added
  pad**. So it is not a result — it is the *verification that the pad actually moved by what
  was declared*, read from the RF rather than taken on trust. If the odd family moves by 10 dB
  when +10 dB was declared, the delta is confirmed; if it moves by 4, the declared value is
  wrong and the row is labelled from the data instead.
* **The SPLIT (odd − even) tests the mechanism**, per the registered prediction above.

This is the same discipline as RULE 1 one level down: a hand-set pad is a *claim about
hardware state*, and the only thing that settles a claim about hardware state is the received
signal. The absolute pad value remains unverifiable from one capture — but every **delta**
from here on is verifiable, which is what the sweep needs.

## Results

*(to be filled as pad settings are captured)*
