# Comb-pad sweep: does the injector make the even harmonics? (prediction registered first)

**Date:** 2026-09-24, baseline captured 08:09 CDT · **Receiver:** RFSPACE Cloud-IQ CI000023,
ATT **fixed at 0 dB** · **Rate:** 1.024 MS/s · **Capture:** 5 s, stream held · **Comb:** SDP1
32 kHz, `adj` +27.95 ppm · **Antenna:** VOR dipole · **Status of the prediction below: written
BEFORE any pad was moved.**

## What to believe, as of the end of 2026-09-24

This note grew through a day of controls, and **five claims in it were retracted by later
measurements in the same note** — all kept in place per the never-delete rule. Read this
section first; the body is the working record and the reasoning, not a summary.

### Established, with its conditions

| result | conditions |
|---|---|
| **Upstream second-order distortion is NOT the dominant source of the even harmonics** — 13–16% of its own prediction | comb pad 13→23 dB, +1.31/+1.60 dB against a +10 dB prediction, 2 and 5 MHz |
| **At 2 MHz the comb is 87% of the receiver's noise floor** (18% at 5 MHz), so the comb pad sets *sensitivity* at low HF, not just comb level | derived from the odd family falling 3.42 dB at 2 MHz vs 9.22 at 5 MHz for a 10 dB pad step |
| **At 10 MHz the even family is real INJECTED content**, not receiver-made | split flat to **0.23 dB across 30 dB** of receiver drive |
| **The even-harmonic content is generic to the i210 PEROUT**, not one pin or pad path | SDP0 at 32 kHz and SDP1 at 32 kHz give the same split (+44.03 vs +43.82) |
| **SDP0's emitted spectrum moves the comb's even harmonics — signal, not impedance** | two DRIVEN states, 1 Hz vs 32 kHz: 5.18 dB at 2 MHz, 1.72 dB at 5 MHz, bracket 0.23/0.01 |
| **The ATT setting is a CONDITION at 2 MHz, not a scaling** — record it beside every result | between-setting 3.57 dB vs within-setting 0.57 dB, 3 passes. Absent at 10 MHz (0.63 vs 0.85) |
| **That ATT structure is inside the RECEIVER, not combiner loading** | crossed test: ATT range survives with SDP0 disarmed, 4.29 → 4.63 → 4.35 dB, bracket 0.06 |
| **A restored pad is not the same pad** | same tune, same declared 13 dB, +1.3 and +2.5 dB across a handling event, vs 0.05–0.30 dB repeatability |
| **`func=NONE` LATCHES and is not a control arm** | 0.16 dB within a run, **12 dB across runs**, sign reverses |
| **The Cloud-IQ exposes `ATT` and nothing else** — no band, LNA or filter state | `gain elements: ['ATT']`, `settings: []`, `bandwidths: [34 MHz]` |

### Retracted in this note

1. **"The PPS suppresses the comb's even harmonics by 8–9 dB"** — rests on `SDP0 = NONE`, which
   latches. Neither magnitude nor sign is stable.
2. **"Upstream distortion is the live candidate, evidenced by comb-to-floor level"** — the
   correlation's sign flips without one point (r = +0.471 → **−0.394**).
3. **"The n-structure excludes additive models"** — three independent legs, all fell: the pad
   rise to pad-handling, the n=63→79 rise to compression, the n=81→91 rise to a drive audit.
4. **"The scatter shows hypersensitivity near the crossing"** — the scatter is *tightest* there.
5. **Every shape feature**: `e ~ n^−0.238`, the peak at n=79, the dip at n=81. No feature of the
   shape has survived its own re-measurement.

### Open

- **Whether the even/odd split has any n-structure at all.** Nothing excludes additive models
  and nothing establishes structure — symmetric ignorance, which is the honest state.
- **What the 2 MHz anomaly is.** Real (0.03 dB bracket, 3.15 dB effect), reproducible per
  attenuator setting, and *not*: receiver second-order (α anti-correlates with drive), carrier
  contamination (medians are immune), comb-to-floor level, or combiner loading.
- **The +2247 Hz and ±549 Hz sidebands** on the even positions. `f_m/2 = 2257.9` from `combnull`
  is 0.47% away and testable by steering `adj`; ±549 Hz has no candidate.

### The bottom line

**There is no duty-error measurement on any receiver.** The BasicRX's 14 ppm, the dongle's
238 ppm and the Cloud-IQ's 8.9 ppm all derive from a statistic that is not established to
measure duty, whose configuration dependence is still being mapped, and whose value depends on
the (receiver, antenna, tune, level, pad, SDP0-state) tuple. No existing number records that
tuple.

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

## Results — three pad settings, and both registered hypotheses fail

Bob stepped the comb pad by hand, 13 → 23 → 33 dB declared, receiver ATT fixed at 0 dB
throughout. Two tunes twice at each setting; every row clean with 0 packets lost.

| | pad 13 | pad 23 | pad 33 | 13→23 | 23→33 |
|---|---|---|---|---|---|
| **2 MHz** odd | +90.77 | +87.36 | +77.17 | −3.42 | −10.19 |
| even | +42.23 | +37.50 | +38.24 | −4.73 | **+0.74** |
| **split** | **+48.55** | **+49.86** | **+38.93** | **+1.31** | **−10.93** |
| **5 MHz** odd | +85.37 | +76.15 | +65.80 | −9.22 | −10.35 |
| even | +38.75 | +27.93 | +25.17 | −10.82 | −2.76 |
| **split** | **+46.62** | **+48.22** | **+40.63** | **+1.60** | **−7.59** |

### Upstream second-order distortion: EXCLUDED as the dominant source

The registered prediction was +1 dB of split per +1 dB of pad. The first step gave **+1.31 and
+1.60 dB for +10 dB** — **13% and 16% of its own prediction**, against a within-setting
repeatability of 0.04–0.34 dB. So the even harmonics are not predominantly made in the
injector. Both the lead and I had this as the live candidate; its own control killed it.

The split is not perfectly level-independent either — +1.3/+1.6 dB is far above repeatability
— so a genuine ~15% level-dependent component exists. That is a residual, not the headline.

### The second step then collapsed the split, and that is what mattered

13 → 23 moved the split **up** ~1.5 dB; 23 → 33 moved it **down** 10.93 and 7.59 dB.
Non-monotonic, and inconsistent with *both* registered hypotheses (0 dB and +10 dB per step).

The tell is the **even** row: at 2 MHz it stopped falling and *rose* 0.74 dB while the odd
family fell 10.19 dB. The even family had stopped tracking the comb — so something
level-independent was holding it up. That sent the investigation to the PPS.

### The PPS contaminates the even harmonics by 8–9 dB

Same pad (33 dB), same receiver setting, **only SDP0 toggled**:

| | PPS ON | PPS OFF | PPS BACK | OFF−ON | bracket drift |
|---|---|---|---|---|---|
| 2 MHz odd | +77.17 | +77.05 | +76.69 | **−0.12** | |
| 2 MHz even | +38.43 | **+47.50** | +39.09 | **+9.06** | |
| 2 MHz split | +38.73 | +29.55 | +37.59 | −9.18 | 1.14 |
| 5 MHz odd | +65.66 | +65.04 | +65.64 | **−0.62** | |
| 5 MHz even | +25.19 | **+32.66** | +25.00 | **+7.47** | |
| 5 MHz split | +40.46 | +32.38 | +40.64 | −8.08 | 0.18 |

**The PPS acts only on the even harmonics**, leaves the odd family alone to within 0.6 dB,
and with it armed it *suppresses* the evens by 8–9 dB. Reversible and bracketed, the effect
being 8× the drift.

> **Two failures of mine, recorded because the second is the more instructive.**
> The registered prediction was that the PPS *adds* a pedestal, so disarming it would **lower**
> the even family and **raise** the split. **The sign came out opposite.** And the test script
> printed `THE PEDESTAL IS THE PPS` regardless — because the gate was written as
> `|split change| > 3 dB and > 2×drift`, **a magnitude test for a directional prediction.** It
> could not distinguish "even fell" from "even rose", so it confirmed a hypothesis its own data
> refuted. A gate must be able to fail in the direction the hypothesis forbids, not merely
> detect that something moved.

**Mechanism — derived, not measured.** SDP0 and SDP1 are both PEROUTs off the *same* PHC and
32000 is an exact multiple of 1 Hz, so the PPS's harmonic family and the comb's harmonics are
**phase-locked, not independent**. The comb's even harmonics exist only via duty error and sit
~40 dB below its odd ones, so a comparable PPS harmonic at the same frequency can partially
**cancel** them, while the odd family is far too strong to be affected. That fits every number
above. The phase has not been established, so the cancellation reading is a hypothesis; the
8–9 dB dependence on SDP0 state is not.

### Consequence: the split does not measure duty error while the PPS is armed

Every `e` in this note and in the n-sweep — and **the BasicRX's 14 ppm and the dongle's
238 ppm** — is derived from this split. And **PPS presence has differed between runs on this
bench**: RULE 1's own history records the 2026-09-20 run that carried "a comb and no PPS", and
CLAUDE.md states that every pre-09-20 measurement's SDP state is unrecoverable, calling it
"a third uncontrolled variable in a comparison that already had two."

An 8–9 dB shift in the even family is a factor of ~2.5–2.8 in extracted `e`, with the sign
depending on which run had the PPS. That does not span 14 → 238, but it is a large
uncontrolled term sitting in the middle of the comparison, and **neither number records its
SDP0 state.** Until they do, the standoff is not yet a physics question.

**Protocol change that follows: measure duty error with SDP0 DISARMED.** It removes the
contaminant outright, and it is viable at this pad — with the PPS off the even family reads
+47.5 dB at 2 MHz and +32.7 at 5 MHz, both far above the +9.5 dB ladder noise level.

## A separate finding: at 2 MHz the comb IS the receiver's noise floor

The odd family is linear in comb level, so it should fall 1 dB per dB of pad. It did at
5 MHz (−9.22 dB for +10) and did **not** at 2 MHz (−3.42 dB for +10). The shortfall is not a
pad error — it is the **local floor falling with the comb**, because the floor is partly
comb-derived. Solving the two-component floor:

| tune | odd fell | floor fell | comb share of floor POWER at pad 13 |
|---|---|---|---|
| 2 MHz | 3.42 dB | 6.58 dB | **87%** |
| 5 MHz | 9.22 dB | 0.78 dB | 18% |

Consistent with the comb's 1/f envelope. **So the comb pad is not only a comb-level knob — at
the bottom of HF it sets the receiver's noise floor**, which is `comb-desense-and-compression`
appearing on a new receiver. This is what makes the 7-vs-13 dB desync consequential rather
than merely untidy: a silently-changed pad silently changed the *sensitivity* of every low-HF
measurement in that window.

It also vindicates the odd-family check added an hour before the sweep. It was put in to catch
a mislabelled pad and instead caught real physics — and the *split* is immune to all of it,
because a floor common to both families cancels in a ratio.

## The clean measurement: with the PPS off, the split does NOT measure duty error

SDP0 disarmed, comb pad 33 dB, 7 tunes, every row clean with 0 packets lost:

| n | tune MHz | split dB | "e" ppm |
|---|---|---|---|
| 63 | 2 | +30.17 | 156.7 |
| 93 | 3 | +33.67 | 70.9 |
| 157 | 5 | +32.61 | 47.5 |
| 219 | 7 | +33.62 | 30.3 |
| 313 | 10 | +34.70 | 18.7 |
| 437 | 14 | +32.78 | 16.7 |
| 625 | 20 | +33.22 | 11.1 |

**The split is flat.** `even/odd = |tan(πne)| ≈ πne`, so a duty error requires the split to
fall **20 dB per decade of n** — 19.9 dB across this 9.9× range. It *rises* 3 dB instead. The
even/odd ratio is **independent of harmonic number**, and the `e` column (156.7 → 11.1 ppm,
with `e·n` ≈ 7240 roughly constant) is simply the artefact of forcing a constant ratio through
a model that assumes ratio ∝ n.

### It is real injected content, not a receiver floor

At this pad the ADC peak is 0.0018–0.0257, 30–55 dB below the 0.3 operating point, so the flat
result had one live alternative: the receiver's own spurious content sitting on the even
positions would also look level-independent. Stepping the **receiver** ATT discriminates —
real content keeps the split fixed, a fixed artefact shrinks it by the ATT step:

| | ATT 0 | ATT −10 | ATT −20 | Δ split |
|---|---|---|---|---|
| 2 MHz | +30.09 | +30.35 | +30.88 | **+0.78** |
| 5 MHz | +32.86 | +32.97 | +32.73 | **−0.13** |

Invariant across **20 dB of drive** to within 0.8 dB, against a 20 dB effect if it were an
artefact. So the even harmonics are genuinely in the injected signal and proportional to the
comb.

### The conclusion, which does not depend on identifying the mechanism

| condition | split vs n, measured | model requires |
|---|---|---|
| pad 13, PPS **on** | falls 15.8 dB over 13.9× | falls 22.9 dB |
| pad 33, PPS **off** | **rises 3.0 dB** over 9.9× | falls 19.9 dB |

**The split's n-dependence itself changes with the operating point, and a duty error's
n-dependence is fixed by `|tan(πne)|`.** No duty error can do that. So the split is not
duty-dominated in *either* condition, and the difference between them is not a correction to
apply — it is evidence that the quantity measured is not the one the model names.

**Every number in the open standoff comes from this split**: BasicRX 14 ppm (SDP0 state
unrecorded), dongle 238 ppm (SDP0 armed), Cloud-IQ 8.9 ppm (SDP0 armed). None of them is
established as a duty error.

What the even family actually is remains open. It is real, injected, proportional to the comb,
~33 dB below the odd family, and n-independent. A duty (timing) error grows as n and is
excluded. Two interleaved comb families have been seen on this bench before — `combrun`'s
parity-fitting note records two line sets at 543 MHz spaced 64 kHz and offset 29817.6 Hz — so
a second source filling the even positions is the shape to look at next.

### Protocol consequence: a duty measurement must carry its own n-sweep

The model makes a sharp, cheap, falsifiable prediction about its **own** n-dependence — 20 dB
per decade — and a single-tune number cannot test it. An `e` reported without an n-sweep is
**unfalsified by construction**, which is precisely how three numbers from three receivers came
to be compared as though they measured the same thing. **If the split does not scale as 1/n
within one run, the number is not a duty error and must not be reported as one.**

So re-taking the BasicRX under a declared PPS state is necessary but not sufficient: it needs
declared SDP0, declared pads, *and* an n-sweep in the same run. A few extra tunes, not a new
campaign — and without it the re-take reproduces the original defect.

## Signal or impedance? Bob's question, and it is the SIGNAL

SDP0 and SDP1 are combined **resistively**, so disarming SDP0 changes two things at once and
every toggle test so far conflated them: the PPS *signal* disappears, **and** the pin stops
driving, changing the impedance at the combining node. Bob's point, and it was not controlled.

Pin **function** is independent of **frequency** (`0 NONE · 1 EXTTS · 2 PEROUT · 3 PHYSYNC`),
so the two can be separated. Driving 1 Hz versus driving 32 kHz holds the output impedance
fixed and changes only the spectrum:

| SDP0 state | driving? | 2 MHz split | 5 MHz split |
|---|---|---|---|
| PEROUT 1 Hz | yes | **+49.21** | **+45.94** |
| NONE | no | +43.82 | +43.04 |
| PEROUT 32 kHz | yes | +44.03 | +44.22 |
| PEROUT 1 Hz again | yes | +49.45 | +45.93 |
| | | *drift 0.23* | *drift 0.01* |

Conditions: SDP1 = 32 kHz comb behind **13 dB**, SDP0 behind **3 dB** (Bob-confirmed, so the
PPS arrives **10 dB stronger** than the comb), receiver ATT 0 dB, 5 s, stream held, all rows
clean.

**Registered predictions and the outcome:**

* *impedance* → the two driving states agree and NONE differs. **Not what happened.**
* *signal* → the two driving states differ. **This is what happened:** 5.18 dB at 2 MHz and
  1.72 dB at 5 MHz, against a bracket drift of 0.23 and 0.01 dB.

And driving-vs-not-driving (NONE → 32 kHz) moves the split only **0.21 and 1.18 dB**, small at
both tunes. So **the parity structure follows what SDP0 EMITS, not whether it drives.**

**Honest limit on that.** It applies to the *split*. The odd family and the total power do move
with SDP0's state (odd +2.97 dB at 2 MHz going to NONE; ADC peak 0.189 → 0.145), but that is
the PPS's own power and its contribution to the noise floor leaving the band, and the
over-floor normalisation cannot separate a loading change from a floor change. A loading effect
on absolute levels is **not** excluded — only on the parity structure, which is what the duty
question rests on.

> ### ⚠ RETRACTED — the direction below is not a property of the PPS
>
> "The PPS suppresses the comb's even harmonics by 8–9 dB" **does not hold.** It compares an
> ARMED state against `SDP0 = NONE`, and NONE is **not a reproducible electrical state.**
> MEASURED at 2 MHz / pad 13 / ATT 0: within one run, three alternations give NONE's even
> family at 39.76 / 39.73 / 39.60 dB — **tight to 0.16 dB.** Across runs at identical
> conditions it reads **49.55 / 37.41 / 39.7 dB — a 12 dB spread, and the toggle's SIGN
> reverses.** The ARMED state is consistent everywhere (41.19 / 41.72 / 41.6, 0.5 dB).
>
> So a pin left `func=NONE` **latches** — static high, static low or high-Z depending on where
> in its cycle it was disabled — holds that for the session, and presents the resistive
> combiner a different load next time. `SDP0 = NONE` is therefore **not a control arm**, and
> every result using it as the OFF state is a comparison against an undefined condition.
>
> **What survives** is the comparison between two *driven* states, which is defined: PEROUT
> 1 Hz versus PEROUT 32 kHz differ by 5.18 dB at 2 MHz and 1.72 dB at 5 MHz at identical output
> impedance. That is a real signal-dependence on SDP0's emitted spectrum. The conclusion
> "signal, not impedance" stands because it rests on that pair; the magnitude attributed to
> "the PPS" does not.
>
> **Consequence for the method:** SDP0's contribution cannot be *removed*, only *changed to
> another defined driven state*. Any experiment needing a PPS-absent arm has no clean one.

**Direction as first reported (see retraction above): the PPS appeared to SUPPRESS the comb's
even harmonics**, by 5.4 dB at comb pad 13 dB and 9.2 dB at pad 33 dB — larger where the comb's own evens are weaker, as a fixed-amplitude
contribution should be. Suppression rather than addition means **cancellation**, and both
generators are PEROUTs off the same PHC with 32 kHz an exact multiple of 1 Hz, so their
harmonic families are phase-locked rather than independent. Mechanism still derived, not
measured — the phase has not been established.

### A control worth keeping for its own sake

**SDP0 driving 32 kHz and SDP1 driving 32 kHz give the same split (+44.03 vs +43.82 at 2 MHz,
+44.22 vs +43.04 at 5 MHz).** So the even-harmonic content is **generic to the i210 PEROUT**,
not a defect of one pin or one pad path. That also means swapping the two roles would be a
null experiment for parity — worth knowing before spending bench time on it.

**Not yet done, and it needs the pads equalised first:** an actual SDP0/SDP1 role swap. With
10 dB between the two paths a swap changes which pin generates the comb *and* the comb's level
at once, so a difference could not be attributed. Equalise the pads, then swap.

## The even family has TWO components, which resolves an apparent conflict

Survey independently measured the split at much higher harmonic number — n = 312 / 3500 /
16281 giving +36.6 / +15.6 / +0.3 dB — and it *does* fall there, while this note measures it
flat at low n. Their proposal: a constant even-harmonic floor plus a duty term.

The shape is right and the pad sweep forces one refinement. A floor at a fixed level *relative
to odd* would cap the split, but at pad 13 the split is +44 to +49 dB, 13–18 dB above the
~31 dB their fit implies. It behaves like a **fixed absolute** contribution whose relative size
depends on the comb pad:

| comb pad | 2 MHz split |
|---|---|
| 13 dB | +48.55 |
| 23 dB | +49.86 |
| 33 dB | +38.93 |

A purely comb-proportional even family holds the split constant across all three; a purely
fixed-absolute one drops it 1 dB per dB of pad. **Neither happens**, so the even family has
both components — which is also why 13→23 moved it only +1.31 dB while 23→33 collapsed it
10.93: the fixed part takes over as the comb is padded away. And the toggle test above
identifies a large part of that fixed component as **the PPS**.

**Operationally unchanged and agreed: a flat even/odd reading is the EXPECTED outcome at low n
or high pad, not evidence of a clean comb.** Anyone re-deriving duty error from the split below
~20 MHz is measuring the floor.

## Sweeping n instead of the pad: non-monotonic, with structure, and unstable where it matters

The cancellation crossing can be swept in **tune** as well as pad — both scale the
comb-proportional even term against the fixed one — and the tune axis is free, same-session,
and confirmed against the request where a pad never is.

**Registered prediction** (Survey's, replacing my narrower one): **non-monotonic**, with
structure or multiple crossings permitted, since more than two contributors allow more than one
crossing. **Monotonic is the only falsifying outcome.** My first registration said "a single
smooth maximum near n=79", which would have made extra structure read as refutation when it is
the opposite.

Comb pad 13 dB, PPS armed, receiver **ATT −10 dB** to hold headroom, two interleaved passes:

| n | pass 1 | pass 2 | mean | spread |
|---|---|---|---|---|
| 63 | +52.90 | +51.87 | +52.39 | 1.03 |
| 71 | +52.93 | +53.03 | +52.98 | 0.10 |
| 81 | +49.34 | +49.53 | **+49.44** | 0.19 |
| 91 | +51.53 | +51.50 | +51.52 | 0.03 |
| 107 | +51.36 | +49.71 | +50.54 | 1.65 |

**Non-monotonic, with a 3.5 dB DIP at n=81** whose flanks repeat to 0.10 and 0.19 dB. So
additive models stay excluded — a fixed even contribution can only make the split fall as the
comb-proportional term grows — but there is no single crossing.

### Two failures of my own in getting here

**I did not gate on ADC headroom, and the antenna punished it.** The first fine sweep ran ATT 0
and four of nine tunes came back over the 0.4 ceiling — peaks 0.530, 0.497, 0.453, 0.413 —
because the delivered power swings hugely across 2–3 MHz with WWV 2.5 MHz and the tropical
broadcast band inside those windows. Compression restructures harmonic families directly, and
the compressed points were exactly the ones in the middle of the supposed peak. **The
receiver's attenuator is the lever for this and needs no pad change** — it was available the
whole time.

**I reported the peak location as established when it was not.** Before: apparent peak at
n=79. After headroom correction: a dip at n=81. The non-monotonicity reproduces; the *shape*
did not survive its own first re-measurement.

### The scatter is n-dependent, and that is the real finding

n=71/81/91 repeat to **0.03–0.19 dB**. n=63 and n=107 repeat to **1.03 and 1.65 dB**. And the
same quantity at n=63, pad 13, has now read **47.94, 49.26 and 52.39** across three runs — a
**4.5 dB spread at one tune**, against sub-0.2 dB repeatability elsewhere.

That is Survey's hypersensitivity prediction appearing as **measurement instability rather than
bias**: near a cancellation condition the statistic responds to everything else, so it does not
merely read wrong, it stops being a stable observable. Which is the strongest possible form of
"do not derive a duty error from this" — the number is not reproducible at the tunes where the
mechanism is most active.

## A RESTORED PAD IS NOT THE SAME PAD

Splits at the **same tune** and the **same declared 13 dB**, across the pad-handling event
(Bob removed the 13 dB pad, fitted 23, fitted 33, refitted 13):

| n | before handling | after | shift |
|---|---|---|---|
| 63 | 47.75 / 47.83 / 48.05 | 49.26 | **+1.3 dB** |
| 107–109 | 48.74 / 48.75 / 48.95 | 51.21 | **+2.5 dB** |

Within-session repeatability at the time was 0.05–0.30 dB, so these are systematic at 4–50× the
noise. **Returning a pad to its previous value does not return the measurement to its previous
state** — connector torque, a different physical part, contact resistance, whatever it is, it is
worth 1–2.5 dB here.

This extends the pad-provenance problem past "a pad value is declared, never read back": **the
same declared value is not the same hardware state across a handling event.** So a chronology
row needs the odd-family level it was checked against *and* a note that a handling event
occurred — and results from either side of one cannot be stitched together, including two of
mine an hour apart.

### Both runs kept side by side, and it moves which points carry the conclusion

Survey's request, and it was the right one: keep the compressed points beside the clean ones
rather than replacing them, so the compression confound can be bounded rather than assumed
away. Overlapping tunes, same declared pad, same session:

| n | ATT 0 split | peak | compressed? | ATT −10 split | peak | spread | diff |
|---|---|---|---|---|---|---|---|
| 63 | +49.26 | 0.187 | — | +52.38 | 0.107 | 1.03 | **+3.12** |
| 71 | +50.15 | 0.175 | — | +52.98 | 0.101 | 0.10 | **+2.83** |
| 81 | +50.52 | 0.497 | **yes** | +49.44 | 0.215 | 0.19 | −1.09 |
| 91 | +52.89 | 0.413 | **yes** | +51.52 | 0.215 | 0.03 | −1.38 |
| 107 | +51.21 | 0.292 | — | +50.53 | 0.192 | 1.65 | −0.68 |

**The two points that were never compressed moved MORE than the two that were** (+3.12 and
+2.83 against −1.09 and −1.38). So compression is *not* the dominant between-run term, and the
pair does not isolate it — whatever is moving n=63 and n=71 is larger than the confound the
comparison was built to bound. Both runs are the same pad, same session, minutes apart; the
only declared difference is ATT, and the split was separately shown ATT-invariant to 0.8 dB
over 20 dB of drive **at pad 33 with the PPS off**. That invariance evidently does not carry
to pad 13 with the PPS armed, which is another way of saying the low-n region is where
everything moves.

### Which adjacent pairs are actually significant

| pair | Δ split | spreads | verdict |
|---|---|---|---|
| 63 → 71 | +0.60 | 1.03 / 0.10 | not significant |
| 71 → 81 | −3.55 | 0.10 / 0.19 | **significant** |
| 81 → 91 | **+2.08** | 0.19 / 0.03 | **significant — a RISE** |
| 91 → 107 | −0.98 | 0.03 / 1.65 | not significant |

**Additive models remain excluded**, because a rise anywhere excludes them — a fixed even
contribution can only make the split fall as the comb-proportional term grows. But the
exclusion now rests on **n=81 → 91**, not on the n=63 → 71 rise that was first reported. At
clean headroom the n=63 → 71 rise is +0.60 dB against a 1.03 dB spread at n=63 and carries
nothing.

That is the second time the *evidence* for this conclusion has moved while the conclusion
stood: first the peak became a dip, now the significant rise moved to a different pair. The
conclusion is robust to which points support it precisely because "monotonic" is the only
falsifying outcome — but no individual feature of the shape has survived re-measurement yet,
and none should be cited.

## The ATT axis: the even family at 10 MHz is INJECTED, and the receiver-distortion story dies

ATT sits in the **receiver**, downstream of the injector, so it changes the drive into the
receiver and leaves every injected ratio untouched — the cleanest available separation, and it
needs no pad handling. Injected even content scales with the odd lines and leaves the split
flat; receiver-made second-order content falls 2 dB per dB of input against the odd lines'
1 dB, so the split would rise with attenuation.

Pad 13, PPS armed, only ATT moving, each tune bracketed by a return to ATT 0:

| tune | n | peak @ −10 | ATT 0 | −10 | −20 | −30 | range | bracket drift |
|---|---|---|---|---|---|---|---|---|
| 2.0 | 63 | 0.1117 | +49.17 | +52.32 | +51.10 | +52.65 | 3.48 | **0.03** |
| 2.3 | 71 | 0.1024 | +50.63 | +52.08 | +52.69 | +51.92 | 2.06 | 0.56 |
| 2.9 | 91 | 0.2157 | +52.55 | +51.55 | +51.99 | +51.44 | 1.11 | 0.48 |
| 10.0 | 313 | 0.0500 | +41.50 | +41.31 | +41.54 | +41.41 | **0.23** | 0.52 |

### The test that matters: does the implied receiver-made fraction grow with drive?

Sorted by drive rather than by tune:

| peak | tune | first 10 dB step | implied α |
|---|---|---|---|
| 0.0500 | 10.0 MHz | −0.19 | 0.00 |
| 0.1024 | 2.3 MHz | +1.45 | 0.32 |
| 0.1117 | 2.0 MHz | **+3.15** | **0.57** |
| 0.2157 | 2.9 MHz | −1.00 | 0.00 |

**α is largest at the second-LOWEST drive and zero at the HIGHEST — it anti-correlates with
drive.** Second-order distortion must grow with drive. So the ATT dependence at 2 MHz is real
(bracket drift 0.03 dB) but it is **not receiver second order**, and an α ≈ 0.57 derived from
that one step does not survive the multi-tune measurement. Nor is it a distortion curve of any
order: 2 MHz runs 49.17 → 52.32 → 51.10 → 52.65, **non-monotonic in ATT**.

**10 MHz is flat to 0.23 dB across 30 dB of drive.** That is the only clean null in the set,
and it says the even family there is **injected**, not made in the receiver.

### Two guards, recast for over-floor units, and one fires

Survey identified a false-positive path: if the even lines reach the noise floor at deep
attenuation, the measured even power saturates and differences between tunes compress — which
mimics the drive hypothesis *in the direction being predicted*. Their guards, recast (ATT
scales line and floor together, so an over-floor ratio should be **invariant**, not fall by the
ATT step):

**(a) Odd-over-floor invariance — FIRES.** 2.0 MHz drops 5.07 dB and 10.0 MHz 4.04 dB at ATT
−30 (2.3 and 2.9 MHz are fine at 1.32 and 0.44). So at ATT −30 the *floor* at those tunes is
receiver noise rather than signal-derived. The **splits survive** it, because a split is a
difference of two over-floor ratios and a common floor shift cancels — but the guard correctly
flags those points as no longer measuring what the shallower ones measure.

**(b) Even-line margin above the +9.5 dB ladder noise level — PASSES**, 16–25 dB everywhere.
So the false-positive path is **closed on this data**: the split is not a report on the noise
floor at any ATT used, and the saturation that would have manufactured the expected answer did
not occur.

That guard pair is worth more than the result. **The insensitive condition would have produced
the answer being predicted, so it would have been confirmed rather than caught** — a control
with no sensitivity, in the one orientation where its failure is invisible.

### What this does to the drive audit

A correlation of r = −0.844 between split and drive across the n-sweep is real, but **the
mechanism it implies is absent at the high-drive end**: the n=81 dip sits at drive 0.215, the
same drive as n=91, where α measures 0.00. So receiver second order cannot explain the dip, and
"the dip is a drive artefact" — which had been accepted — does not hold.

That does **not** revive the dip. It is one run old, the tune that would settle it (2.6 MHz)
was omitted from the ATT sweep, and no feature of this shape has yet survived its own
re-measurement. The state is: **no evidence excludes additive models, and no evidence
establishes the structure.** Both claims are open, which is a more honest position than either
side of the argument occupied for most of the day.

## The attenuator setting is a CONDITION at 2 MHz, not a scaling

Three full passes of the ATT ladder, asking whether each **setting** returns its own value
rather than whether the trend has a shape:

| | ATT 0 | −10 | −20 | −30 | between | within |
|---|---|---|---|---|---|---|
| **2 MHz** | +49.18 ±0.42 | +52.15 ±0.23 | +51.46 ±0.57 | +52.75 ±0.26 | **3.57 dB** | 0.57 dB |
| **10 MHz** | +41.55 ±0.19 | +41.49 ±0.59 | +41.92 ±0.27 | +41.29 ±0.85 | 0.63 dB | 0.85 dB |

At 2 MHz the between-setting spread is **6.3×** the within-setting spread, and each setting is
reproducible to 0.23–0.57 dB across passes. So this is **discrete per-setting structure, not a
level dependence** — which is why no distortion model of any order fitted it. **The ATT setting
is a condition of the measurement and does not divide out.** At 10 MHz there is no such
dependence (between < within).

Consistent with the Cloud-IQ's attenuator being four **switched sections**, each presenting a
different input impedance and so loading the **resistive combiner** differently — which changes
the comb-to-PPS combining ratio. That is Bob's impedance mechanism, at the receiver end rather
than the generator end.

### What the device exposes, which bounds what can be attributed

```
gain elements: ['ATT']
settings:      []
bandwidths:    [34000000.0]
```

**ATT and nothing else.** No band state, no LNA stage, no filter selection, one fixed
bandwidth. So a band-switching or LNA-stage explanation is excluded **from the API**, not
merely from the datasheet — and no other internal state can ever be recorded or blamed on this
receiver. A null answer to "what state does this expose" is a result, because it bounds
attribution.

That also settled a misattribution: the mechanism had been proposed as SDRplay RSP filter-bank
and LNA switching, which describes a **different receiver**. The RSPduo has been on USB with no
antenna all day and is in none of these captures. The disqualifying fact was already written in
three places — `receivers-without-reference-ports`, `radios.json`, and the morning's change
notice — and was not applied. **Marking the claim low-confidence did not protect it, because
the problem was not certainty about the proposition but having the wrong subject.** Credit to
Survey for both the hypothesis and the diagnosis of how it failed; the guard that follows is
linguistic, like RULE 1's: *when a mechanism comes from a different instrument than the data,
name the instrument out loud* — naming the subject does what hedging the predicate cannot.

## The crossed test, and what it cost

ATT ladder at 2 MHz crossed with SDP0 state, bracketed:

| | ATT 0 | −10 | −20 | −30 | range |
|---|---|---|---|---|---|
| SDP0 armed | +48.53 | +52.07 | +51.26 | +52.82 | 4.29 |
| SDP0 NONE | +54.70 | +57.47 | +58.15 | +59.34 | 4.63 |
| SDP0 armed again | +48.27 | +52.17 | +51.10 | +52.63 | 4.35 |

**The ATT range SURVIVES with SDP0 disarmed** (4.29 → 4.63 → 4.35, bracket 0.06 dB). So the
per-setting ATT structure is **not** combiner loading re-ratioing comb against PPS — it is
inside the receiver. Survey's registered prediction, falsified in its own terms.

But the same table exposed the NONE problem: its absolute splits sit ~6 dB **above** the armed
ones, where this morning's identical measurement put them ~5 dB **below**. That reversal is
what prompted the reproducibility test and the retraction above. **The crossed test's verdict
survives it** — the verdict is about the ATT *range within each state*, and each state's range
was measured internally consistently (4.29 / 4.63 / 4.35 with a 0.06 dB bracket), so an
undefined absolute offset in the NONE arm does not touch it.

That distinction is worth keeping: a comparison **within** an undefined state can be valid while
a comparison **against** it is not.
