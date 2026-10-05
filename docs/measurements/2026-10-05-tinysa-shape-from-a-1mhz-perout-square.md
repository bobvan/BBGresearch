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

## Next

Generator → pad B → tinySA, swept 1–60 MHz at fixed amplitude: with the tinySA now flat to ~±1 dB there, that gives the
generator's own flatness directly. Above 70 MHz, a second source or analyzer is needed before any UHF level is trusted to better
than ~10 dB on the tinySA.
