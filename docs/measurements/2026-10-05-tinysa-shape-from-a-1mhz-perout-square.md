# The tinySA's frequency response from a known-shape source: a 1 MHz i226 PEROUT square is on 1/n to ±1.3 dB from 1 to 59 MHz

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

## Next

Generator → pad B → tinySA, swept 1–60 MHz at fixed amplitude: with the tinySA now flat to ~±1 dB there, that gives the
generator's own flatness directly. Above 70 MHz, a second source or analyzer is needed before any UHF level is trusted to better
than ~10 dB on the tinySA.
