# The tinySA's frequency response from a known-shape source: a 1 MHz i226 PEROUT square is on 1/n to ±1.3 dB from 1 to 59 MHz

> ⚠ **AMENDED 2026-10-05 21:3xZ — the 1 MHz source is NOT a clean square above ~100 MHz, so every result on this page above 100 MHz
> taken with it is SUSPECT, including the notch tests.** The i226 places PEROUT edges on an 8 ns tick; a 1 MHz square's 500 ns
> half-period is **62.5 ticks**, so the two edges cannot both land on ticks and the 2 µs rounding pattern puts energy on a 500 kHz
> grid — at 301 MHz a half-grid line read **−70.6 dBm against −90.6 on the comb's own grid**. Re-armed at **1.25 MHz** (400 ns =
> 50 ticks; PHC adj read 0.000 ppb, so no edge walk) the half-grid falls to the floor and the lines at 301 MHz come back 22 dB.
> **The clean result is §'1.25 MHz' at the end.** The 1–60 MHz statements (source and tinySA flat to ±1.3 dB, generator flat to
> ±1 dB) are unaffected. The notch-moves-with-assembly-length result must be REPEATED on the 1.25 MHz source before the
> shield-resonance reading stands; the 36 cm assembly on the clean source shows no notch at all (300 or ~450 MHz).

**Date** 2026-10-05, 17:36–17:45Z · **source** TimeHat's i226 **SDP0**, PEROUT ch0 at **1 MHz** (armed 17:36:22Z, `--align`;
PHC free-running — irrelevant to a spectral shape) via the TimeHAT's **SMA Output** connector (whatever buffer or series
network sits between the pin and the connector is undocumented here) → **pad B, 29.84 dB** → **tinySA Ultra**, RBW 10 kHz,
internal attenuator 30 dB · **status: MEASURED**, one sitting. Raw: `~/combprove/tinysa-shape-perout1M-*.json` (TimeHat).

## Why this source

Neither the generator nor the tinySA nor the noise source is calibrated, and any pair of them measures only the PRODUCT of
two unknown responses. A square wave is the exception: its odd harmonics follow **1/n** (−20 log n relative to the fundamental)
by construction, so long as its edges are fast enough, and it has no even harmonics if its duty is 50 %. Measuring it gives the
analyzer's response directly — with the assumption stated, and a built-in check on it (the evens, and the shape of any
departure).

## Result

| n (MHz) | level (dBm) | rel. fundamental | 1/n | **deviation** |
|---|---|---|---|---|
| 1 | −21.16 | 0.00 | 0.00 | 0.00 |
| 3 / 5 / 7 / 9 / 11 | −30.28 … −41.06 | | | +0.42 / +1.29 / +0.62 / +0.24 / +0.92 |
| 15 / 21 / 31 / 41 / 51 / 59 | −44.22 … −56.88 | | | +0.46 / +0.23 / −0.08 / +0.22 / +0.03 / −0.30 |
| 71 / 101 | −59.03 / −62.38 | | | −0.85 / −1.13 |
| 151 / 201 / **301** | −68.03 / −73.94 / **−81.25** | | | −3.30 / −6.72 / **−10.52** |
| 401 / 501 / 601 / 701 / 801 / 851 | −80.06 … −83.38 | | | −6.84 / −3.69 / −3.86 / −2.09 / −4.15 / −2.90 |

Even positions (n + 1, checked to 60 MHz): −72 … −79 dBm, ≥ 51 dB below the fundamental — duty 50 % to the measurement's floor.

**1–60 MHz: the source × tinySA product is flat to the 1/n law within ±1.3 dB (mean +0.4, sd ≈ 0.4 dB).** Two independent
things would have to be wrong by equal and opposite amounts for that to be a coincidence, so this **validates both** over
1–60 MHz: the tinySA's response is flat to ~±1 dB there, and the PEROUT is an ideal square there. That is the band the generator
covers, so the generator's own response can now be read off generator → tinySA directly.

**Above ~70 MHz the product departs, and NON-monotonically:** −1 dB at 100 MHz, a **dip to −10.5 dB at ~300 MHz**, then a recovery
to −2 … −4 dB from 500 to 850 MHz. An edge's finite rise time can only roll the harmonics off monotonically, so the recovery says
this is not (only) the source's edge. It is the same "roll-off above ~300 MHz" the tinySA showed against its own CAL output on
2026-10-04 (`2026-10-04-tinysa-ultra-self-check-cal-output.md`, where edge vs analyzer was left confounded) — now seen with a
second, unrelated source, which points at the **tinySA (or the pad/cabling)**, not either source. A ringing edge on the TimeHAT
output could also make a non-monotonic spectrum, so it is **not yet attributed**; the 300–850 MHz levels (−80 … −83 dBm) are also
within ~15 dB of the floor at 30 dB attenuation. Treat the tinySA as **±1.3 dB trusted to 60 MHz and untrusted above ~70 MHz**
until a third source (or a different analyzer on the same PEROUT) separates them.

## What the fundamental says about the TimeHAT output

−21.16 dBm at the tinySA + 29.84 dB = **+8.7 dBm** of 1 MHz fundamental into 50 Ω, i.e. a **≈ 1.35 Vpp** square at the load —
far below a 3.3 V CMOS swing. A 3.3 V driver delivering 1.35 Vpp into 50 Ω implies **≈ 70 Ω of source impedance** (driver plus
whatever is between pin and connector) — consistent with a series-terminating resistor or a buffer, not a bare pin. Useful for
the watermark level budget, which has assumed a bare i210/i226 pin.

## The generator, 1–60 MHz, now readable directly (17:5xZ)

JDS8000 CH1 sine 500 mVpp → pad B → tinySA (RBW 10 kHz, atten 10), 60 frequencies 1 … 60 MHz in 1 MHz steps, each written and
read back. **Mean −38.4 dBm (−38.0 expected), 2.0 dB peak-to-peak, sd 0.39 dB; largest adjacent step 1.0 dB (3 → 4 MHz)** — the
tinySA's 0.5 dB reporting grid plus noise. No switch-over step anywhere below 60 MHz in either instrument. With the tinySA shown
flat to ~±1 dB by the PEROUT over the same band, **the generator is flat to ~±1 dB over 1–60 MHz**. Raw:
`~/combprove/genflat-1-60MHz-*.json` (TimeHat).

## Hypothesis to test next (Bob): the >70 MHz structure is the tinySA switching internal filters/paths

Bob's reasoning: the NanoVNA, same designer, covers its range in discrete bands with separate calibrations, so the tinySA likely
switches filters too, and a switch-over would show as a **discontinuity**. The test separates that from a ringing source edge: read
**every** odd line of the 1 MHz PEROUT from 60 to 900 MHz (a line every 2 MHz). A filter/path switch is a STEP between neighbours,
at a frequency that names the boundary; a ringing edge or a smooth response is a smooth curve.

## Dense ladder 1–899 MHz: NO switch-over steps — a smooth notch at ~300 MHz instead (18:0x–18:14Z)

Every odd line of the 1 MHz PEROUT, **450 lines at 2 MHz spacing**, read in 20 MHz chunks of 401 points with a point on every
line (RBW 30 kHz, atten 30). Deviation from 1/n (median per 40 MHz; line-over-floor beside it):

| band (MHz) | 0–40 | 40–80 | 80–120 | 160–200 | 240–280 | **280–320** | 320–360 | 400–440 | 520–560 | 680–720 | 840–880 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dev (dB) | +0.3 | 0.0 | −1.1 | −4.8 | −13.5 | **−18.9** | −13.3 | −7.2 | −8.2 | −13.1 | −12.5 |
| line − floor (dB) | 48 | 49 | 43 | 34 | 22 | 15.5 | 20 | 24 | 20 | 13 | 14.5 |

**Bob's filter-switch hypothesis, tested:** a path or filter switch is a step between neighbouring lines. **No adjacent pair of lines
anywhere from 1 to 899 MHz differs by more than ~1.4 dB** (the tinySA's 0.5 dB grid plus noise), except one −3.5 dB pair at
883/885 MHz where the lines are only 12 dB over the floor. A 6-line-median step test flags only the *slopes* into and out of one
feature. So **no switch-over discontinuity ≥ 1.5 dB exists in the tinySA's (or this source's) response below 900 MHz** — with the
caveat that a switch whose two paths happen to match within a dB would not show, and that ≥ 900 MHz (the tinySA's "ultra" mode)
was not reached.

**What is there is a smooth NOTCH centred near 300 MHz, ~19 dB deep, ~±60 MHz wide**, recovering to −6 dB by 440–480 MHz, then a
gentle decline to −12 … −15 dB by 900 MHz (possibly a second, shallower dip near 900 = 3 × 300). A smooth notch with a hint at its
third multiple is the signature of a **reflection / transmission-line resonance** (a quarter-wave stub or a mismatched-line
round trip: ~16 cm of coax at 300 MHz), which could sit in the TimeHAT output network, the pad, the cabling or the tinySA input.
The tinySA's own CAL output showed a roll-off above ~300 MHz yesterday through a different short jumper, which leans toward the
tinySA input — **not yet attributed**.

**Discriminator (cheap):** add a known extra length of coax between pad B and the tinySA and re-read 200–420 MHz. A reflection in
the cabling moves the notch; a notch that stays put is in the source or the tinySA, and then BBG1's tuner reading the same lines
across 260–340 MHz separates those two.

## ⚠ RETRACTED (2026-10-06 00:1xZ): "the 300 MHz notch is a common-mode (shield) resonance" — it was the 1 MHz source

> **Retraction.** Repeated on the tick-clean 1.25 MHz source in the configuration that produced the notch (SDP0 → 50 cm → pad B
> on the tinySA): **no notch** — +0.5 dB at 250–300 MHz, and the 55 cm and 32 cm runs agree within a constant 0.53 dB (one
> reporting step of the 1.25 MHz reference) at every 50 MHz band from 0 to 1000 MHz. The notch belonged to the 62.5-tick 1 MHz
> source. What stays UNEXPLAINED is why that source's artefact tracked the assembly so reproducibly (five configurations, 0.5 dB);
> the likeliest reading is that its split of energy between its own grid and the half-grid depended on the load it drove. The
> section below is kept as the record of the reasoning, and of how a reproducible, configuration-tracking effect still had the
> wrong cause. Ferrite test: not needed.

### (superseded) The 300 MHz notch is a COMMON-MODE (shield) resonance of the cable assembly

Four configurations of the same source (TimeHat SDP0, 1 MHz) into the same tinySA, 140–420 MHz re-read for each
(`/tmp/notchread.py`, saved as `~/combprove/perout1M-notch-*.json` on TimeHat). Deviation from 1/n, median of each 20 MHz band:

| assembly between TimeHAT SMA out and tinySA RF in | 240–260 | **280–300** | 340–360 | notch? |
|---|---|---|---|---|
| 50 cm → pad B on the tinySA (first dense run) | −11.8 | **−18.9** | −11.9 | yes |
| same, every joint re-mated (Bob restored it) | −11.8 | **−18.9** | −11.9 | yes — reproducible to 0.5 dB, so NOT a seating fault |
| pad B on SDP0 → 50 cm → tinySA | −11.5 | **−19.0** | −12.0 | **yes — pad moved to the other end, notch identical** |
| 1.5 m → pad B on the tinySA | −4.3 | −4.9 | −3.3 | no |
| 50 cm → pad B → 1 m → tinySA | −5.6 | −5.3 | −4.3 | no |

**The notch depends on the TOTAL LENGTH of the assembly and not at all on where the pad sits.** An inner-conductor reflection is
isolated by a 30 dB pad and would depend on the pad's position, so it is excluded; a mis-seated joint is excluded by the re-mate.
What fits is a **common-mode resonance on the outer conductor**: the shield runs unbroken from the TimeHAT's ground to the
tinySA's ground through the pad body, the ~55–60 cm assembly is ≈ λ/2 near 300 MHz, and a resistive pad has nothing in that path.
Lengthening the assembly anywhere moves the resonance down (~100 MHz for 1.5 m, where the comb lines are stronger and the effect
diluted). Optional confirmation not yet run: a clamp-on ferrite on the original assembly (should kill it) or a 25 cm assembly
(should move it to ~600 MHz). Credit: Bob, who designed the decisive pad-at-the-source configuration.

**Consequences.**
1. **The tinySA's response is NOT −19 dB at 300 MHz.** Through a non-resonant assembly it is ≈ −5 dB at 140–340 MHz relative to
   1/n and within ~1–2 dB by 380–420 MHz (source edge, cable loss and analyzer combined). The 10-04 "tinySA roll-off above
   ~300 MHz" from the CAL self-check was through a different short jumper and deserves the same suspicion. **Rule for UHF level
   work on this bench: vary the assembly length (or add a ferrite) before attributing any notch to an instrument.**
2. **The watermark legs are this situation.** Each leg is coax between separately grounded boxes (NIC board → divider → dongle);
   a shield resonance puts a 15–20 dB hole in the comb at whatever frequency the leg's total length selects, and no pad on the
   inner conductor can remove it. It is a candidate explanation for UHF comb levels that would not reproduce between setups. On
   the prototype — injector traces short, one ground plane, the SDR on the same board — it should not arise; until then, **record
   the cable assembly with every UHF comb level**, as RULE 2 already asks of pads.
3. Filter switching (Bob's hypothesis) was tested separately on the dense ladder: no switch-over steps ≥ 1.5 dB below 900 MHz.

## Next

Generator → pad B → tinySA, swept 1–60 MHz at fixed amplitude: with the tinySA now flat to ~±1 dB there, that gives the
generator's own flatness directly. Above 70 MHz, a second source or analyzer is needed before any UHF level is trusted to better
than ~10 dB on the tinySA.

## 1.25 MHz — the clean source (tick-integer), 1.25–998.75 MHz, 400 lines (21:18–21:22Z)

TimeHat SDP0 re-armed at 1.25 MHz (21:18:32Z, after a USB-plug-induced igc reset killed the first arming at 16:17:14 local —
sysfs printed `2 0` over a dead pin until the RF said otherwise); 32 cm cable → pad B on the tinySA; 20 MHz × 401-point chunks with
a point on every line, RBW 30 kHz, attenuator 30 dB; saved per chunk (`~/combprove/perout1p25M-dense-20261005T211855Z.json`).

| MHz | 0–50 | 100–300 | 300–450 | 500–550 | 600–650 | 700–750 | 800–850 | 850–900 | 900–950 | 950–1000 |
|---|---|---|---|---|---|---|---|---|---|---|
| dev from 1/n (dB) | +0.8 | +0.9 … +1.1 | +1.3 | +0.2 | −0.6 | −2.4 | −4.7 | −6.0 | −7.4 | −9.2 |
| line − floor (dB) | 52 | 46 … 39 | 37 … 35 | 31.5 | 29.5 | 25 | 25 | 22.5 | 20 | 17.5 |

- **Source × tinySA flat within +1.3 dB from 1.25 to 450 MHz** (band spreads 0.4–0.6 dB), then a SMOOTH roll-off: −3 dB near
  775 MHz, −6 dB at 900, −9 dB at 1 GHz. Above 450 MHz the edge rise time and the tinySA are not separated (a sub-ns edge alone
  gives a roll-off of this shape).
- **No discontinuity anywhere to 1 GHz:** no adjacent pair (2.5 MHz apart, both ≥ 10 dB clear) differs by > 2 dB, and a 6-line
  median step test across 850–950 MHz finds nothing > 1 dB. Bob's filter-switch hypothesis (from a NanoVNA change he saw at
  900 MHz) is **not supported for this tinySA at ≥ 1 dB below 1 GHz** — a switch may be seamless, or above 1 GHz.
- **No notch with the 36 cm assembly.** The 55 cm-assembly notch tests are to be repeated on this source.

**Working trust map for the tinySA (with this source and 32 cm + pad B):** ±1.3 dB to 450 MHz; a known smooth roll-off to −9 dB at
1 GHz that may be partly the source; no steps.

**Lesson for every PEROUT used as a known-shape source (and for comb-frequency choice):** pick a frequency whose HALF-period is a
whole number of edge ticks (8 ns on i210/i226: half-period a multiple of 8 ns, i.e. f = 1/(16k ns) — 1.25 MHz, 500 kHz, 62.5 kHz,
… ; 32 kHz has a 15,625 ns half-period = 1953.125 ticks and is NOT one of them). Otherwise the comb carries a deterministic
half-grid at UHF.

## 55 cm on the clean source (2026-10-06 00:04Z) — the retraction's data

SDP0 1.25 MHz → 50 cm → pad B on the tinySA (1.25 MHz reference −20.91 dBm): deviation from 1/n per 50 MHz band = the 32 cm run
− 0.53 dB at EVERY band 0–1000 MHz (one band −1.03): +0.25 … +0.73 to 450 MHz, then −0.4, −1.3, −2.8, −5.2, −6.8, −8.2, −9.8 at
500/600/700/800/850/900/950 MHz. Lines 17–52 dB over the floor. No notch; no assembly dependence; no steps.
`~/combprove/perout1p25M-dense-20261006T000451Z.json` (TimeHat).
