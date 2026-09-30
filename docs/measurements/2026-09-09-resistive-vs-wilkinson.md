# Combining network: resistive versus Wilkinson, changing nothing else

*2026-09-09. Same ATSC channel, same attenuators, same topology, same code — only the
three combining elements swapped. Predictions were written down before the swap.*

## What was predicted, and what happened

| prediction | outcome |
|---|---|
| Pilot signal-to-noise falls ~6 dB from the extra loss | **−5.9 dB**, 56.7 → 50.8 ✓ |
| Pilot differential barely moves (it is *not* noise-limited) | 11.25 → 13.70 mHz ✓ |
| Comb differential roughly doubles (it *is* noise-limited) | 5.67 → 4.42 mHz ✗ |
| The 200–300 MHz hole disappears | **confirmed, emphatically** ✓ |
| The pulse-per-second becomes detectable | **failed** ✗ |
| If both differentials move little, the network was never the limit | **confirmed** ✓ |

The comb prediction failed only because its premise did: the comb's signal-to-noise fell by
0.7 dB rather than 6, so there was no reason for its differential to double.

**The asymmetry is the useful part.** The pilot lost 6 dB of signal-to-noise and its
differential barely changed, while the comb — which sits close to its theoretical bound —
tracked its own signal-to-noise. That independently confirms the earlier conclusion that the
pilot's excess is intrinsic to the signal rather than a noise limit.

## ~~The Wilkinsons had a passband hole~~ — REFUTED 2026-09-17 by direct measurement

> **The dividers have no hole at 200–300 MHz.** Swept on a calibrated NanoVNA (full SOLT,
> 1–900 MHz, 801 points), input to port 1, one output to port 2, the other terminated:
>
> | f | measured S21 | measured S11 | inferred here in 2026-09-09 |
> |---|---|---|---|
> | 200 MHz | **−2.64 dB** | −10.9 dB | "+0.9 dB", read as a near-total block |
> | 300 MHz | **−2.43 dB** | −13.7 dB | "−3.0 dB", read as a block |
> | 519 MHz | −2.44 dB | −22.5 dB | — |
> | 900 MHz | −2.91 dB | −30.1 dB | — |
>
> **Transmission is flat at −2.4 to −2.9 dB across the entire 10–900 MHz sweep.** The claim
> below that "around 200–300 MHz they block almost completely" is a property of neither the
> part nor its passband.
>
> **What IS band-limited is the ISOLATION, not the transmission.** Measured out-to-out with
> the input terminated: 25.6 dB at 519 MHz and 24.1 dB at 543 MHz, but only 9.2 dB at 200 MHz
> and 5.7 dB at 100 MHz — i.e. below ~200 MHz it degrades to roughly what a resistive star
> gives. That is the real frequency limit of a Wilkinson and it was never the one described.
>
> **So what produced the 2026-09-09 numbers?** Not the divider's own response. The likely
> candidate is the configuration: that run passed the signal through **three cascaded
> Wilkinsons**, and cascading stages whose match is only −11 to −14 dB at those frequencies
> can build a deep interference null that no single stage shows. That is a hypothesis, not a
> measurement — what is measured is that one divider, alone, has no hole.
>
> **What still stands from the original:** resistive dividers are flat from DC and have a good
> match everywhere, which a Wilkinson does not below ~350 MHz (−10 dB at 10 MHz). And the
> warning against a Wilkinson for a broadband PULSE is **not** refuted here — that depends on
> group delay through the quarter-wave sections, and this sweep recorded magnitude only.

### Original text, kept as the record

Comb level above the comb-off floor, identical setup either side:

| comb line | Wilkinson | resistive |
|---|---|---|
| 60.5 MHz | +33.3 dB | +41.4 |
| 100.5 | +34.7 | +42.3 |
| **200.5** | **+0.9** | **+27.9** |
| **300.5** | **−3.0** | **+31.6** |
| 400.5 | +36.0 | +33.4 |
| 500.5 | +24.1 | +36.9 |
| 584.5 | +24.8 | +23.4 |
| 700.5 | +29.8 | +44.0 |

~~The dividers are specified from 500 MHz; below that their quarter-wave sections misbehave,
and around 200–300 MHz they block almost completely.~~ **WITHDRAWN — see above. Measured S21
is −2.64 dB at 200 MHz and −2.43 dB at 300 MHz, and the match is good from ~350 MHz to at
least 900 MHz, not merely from 500.** Resistive dividers are flat from DC
upward and are **better at most frequencies despite costing 6 dB more insertion loss** —
because a hole in the response costs more than attenuation does.

**Consequence:** for a wideband injected reference, resistive combining beats a matched
divider outside its design band, and the design band is easy to leave without noticing. This
would have silently ruined any measurement below 500 MHz.

## The pulse-per-second is still not detectable

At 30 dB of attenuation, through this network, it is not there. The control settles it: a
folded profile with the pulse **on** peaks at 460 ms and 16.5σ; with it **off** the same
peak is at 463 ms and 16.5σ. It is an interferer whose folded phase wanders a few
milliseconds between captures, not the injected pulse. The two largest on-minus-off
differences sit **107 ms apart**, not the 500 ms that the rising and falling edges of a 1 Hz
square would produce.

**Why it is harder than the comb, by construction.** What is injected on the timing pin is a
1 Hz *square wave*, so its radio-frequency content is two edge impulses per second. A 1 ns
edge spreads that energy from DC to roughly 350 MHz, of which a 10 MHz capture collects
about 3%. The comb, by contrast, concentrates its energy into discrete lines — ten of them
inside the same 10 MHz window. The comb is intrinsically far easier to detect, and that is
not a defect of the setup.

**What to try:** reduce the pulse attenuator from 30 dB to 5–10 dB and re-run the same
on/off control. If it is still absent, the alternative worth considering is dropping the
pulse from the radio path altogether and bridging the ambiguity with a **second, much lower
comb frequency** instead — a comb at 1 kHz would give 500 µs of unambiguous range with
energy in lines rather than spread across a continuum.

## Method note

Both failures in this session were caught by the same discipline and neither would have been
caught without it: **switch the injected signal off and repeat.** The false pulse detection
looked like 10 to 15 σ until the control was run.

---

## Addendum 2026-09-30 — re-read to answer "what is the Wilkinson's loss on the L (MF/HF) leg?"

Bob asked whether swapping the injector's resistive 2-way splitter for a Wilkinson would cost
the MF/HF leg its comb, and whether we had measured the loss anywhere but one spot. Re-reading
this page against that question turns up three things, and the third is the one that matters.

### 1. The low-frequency loss IS measured, and it is small

The 2026-09-17 refutation sweep was **1–900 MHz, 801 points, full SOLT** — not a spot check —
and it reports **S21 flat at −2.4 to −2.9 dB across the entire 10–900 MHz** span, with
**S11 −10 dB at 10 MHz** ("the match is good from ~350 MHz to at least 900 MHz, which a
Wilkinson does not below ~350 MHz (−10 dB at 10 MHz)"). So at 10 MHz — the middle of the band
the delta/linearity/even-odd work lives in (1.3–11.2 MHz) — insertion loss is **~2.6 dB**, and
the port still accepts power.

Physics bounds the rest: a Wilkinson does not become *lossy* below its design band. Its
quarter-wave sections go electrically short as f falls, so the structure degenerates toward a
direct parallel junction bridged by the isolation resistor — i.e. toward a tee, a few dB per
leg. What degrades below band is the **isolation and the match**, which is exactly what the
measurements show (isolation 25.6 dB at 519 MHz → 5.7 dB at 100 MHz, S11 −22.5 → −10 dB).
**There is no mechanism that produces 20 dB of insertion loss at MF.** Bob's proposed
mitigation — trade any Wilkinson loss against the existing 20 dB L-leg pad — therefore has
~20 dB of authority against a few dB of exposure, and covers this risk completely.

### 2. What was swept and never written down, and the raw is gone

The sweep covered 1–900 MHz but this page quotes only **10–900 MHz**, at four spot frequencies
(200/300/519/900). The sub-10 MHz points were measured and never reported, and **no touchstone
file was kept** — `find` over the repo and `NOTES/` returns no `.s2p`. So a question the
instrument already answered has to be re-asked on the bench. This is the
*retain-a-sample-of-the-raw* lesson landing on a VNA sweep rather than on an IQ run: the
reduction (four numbers in a table) was irreversible, and the question it cannot answer
arrived three weeks later. **Save the touchstone next time.**

Also unmeasured: the 09-17 sweep recorded **magnitude only**. This page's own surviving
warning — that a Wilkinson in a broadband *pulse* path is not cleared, because that depends on
**group delay through the quarter-wave sections** — therefore still stands untested.

### 3. ⚠ The end-to-end RF test never showed the Wilkinson's insertion-loss advantage AT ANY FREQUENCY

This is new analysis of the original table, not a new measurement. A Wilkinson costs ~3 dB per
leg against a resistive star's ~6 dB, so through the three-stage 2026-09-09 network the
Wilkinson build should have read roughly **+9 dB better**. Measured, Wilkinson minus resistive:

| comb line | W − R | vs the +9 dB expected |
|---|---|---|
| 60.5 MHz | **−8.1 dB** | 17 dB short |
| 100.5 | **−7.6** | 17 short |
| 200.5 | **−27.0** | 36 short |
| 300.5 | **−34.6** | 44 short |
| 400.5 | **+2.6** | 6 short |
| 500.5 | **−12.8** | 22 short |
| 584.5 | **+1.4** | 8 short |
| 700.5 | **−14.2** | 23 short |

**Eight frequencies, zero deliveries.** The best case (+2.6 dB at 400.5 MHz) is still 6 dB
short of the expectation, and the pattern is not a band edge — it alternates (worse at 500.5,
better at 584.5, worse at 700.5), which is the signature of an **interference null** rather
than a roll-off, consistent with the cascade hypothesis already recorded here. Note
particularly that **519 and 700 MHz are inside the design band**, where a single divider
measures S21 −2.44 dB and S11 −22.5 dB, and the network was still 12.8 and 14.2 dB down. The
single-divider sweep does not explain the end-to-end result.

**Status: OPEN, and it is a disagreement between two of our own measurements.** The component
sweep favours the Wilkinson; the only end-to-end comb test of these parts on this bench
disfavours it at 6 of 8 frequencies and never confirms it at any. The number of stages (three
then, one in any proposed swap) is the obvious confound and the cascade null the obvious
bridge, but neither is measured. Until it is, **a Wilkinson does not go into the injector** —
and specifically not into the comb path, whose group delay across the band is a published
measurand (30–65 ns over 8.75 MHz, repeatable to 1–3 ns) that a quarter-wave structure would
add an unmeasured term to.

### The measurement that would settle it

1. One divider alone, **0.3–900 MHz**, S21 + S11 + **phase/group delay**, and **keep the .s2p**.
2. One Wilkinson vs one resistive star **in the actual injector leg**, comb on/off control at
   519 MHz and at 10 MHz, everything else held (RULE 2: set both SDPs, record the pads).
3. If (1) and (2) agree, the cascade hypothesis is confirmed and a single Wilkinson is usable.
   If they disagree again, the divider is not the variable we think it is.
