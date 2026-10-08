# An absolute level anchor that does not go through the tinySA: Fluke 117 → generator → LFRX, 2026-10-07

**Date:** 2026-10-07 ~21:50–22:08Z · **Instruments:** Fluke 117 True RMS DMM (AC volts, high-Z, connected alone to the
generator's CH1); JDS8000 function generator (CH1 sine, set by `fgenset.py` with read-back, on its isolated DC supply);
pad A (30.00 dB) + 10 dB pad (10.11 dB), both measured at 10 MHz in E2; X310 LFRX RF-B CH-A on MadHat, `tools/x310uhf.py`
at 3.125 MS/s · **Confidence:** measured, plus one stated assumption (generator flatness 2 kHz–1 MHz)

## Why

Every absolute level in the receiver characterisation traced back to one instrument, the tinySA: the injected comb levels were
its CW reading of a PEROUT through pad B. On 10-06 the WBX's noise reading disagreed with the tinySA's own noise reading by
≈ 3 dB at 301 MHz. That put the WBX NF somewhere between 1.4 and ~6.5 dB, depending on which tinySA reading was right. This
page builds a level from a DMM instead, and carries it to HF.

## Step 1: the generator's amplitude label against the Fluke

Sine, **2.000 Vpp set** (read back each time), open-circuit, so 0.7071 V rms expected.

| frequency | Fluke reading | vs 0.7071 V |
|---|---|---|
| 60 Hz | 0.7095 V (0.709–0.710) | +0.03 dB |
| 400 Hz | 0.7105 V | +0.04 dB |
| 1 kHz | 0.7115 V | +0.05 dB |
| 2 kHz | 0.7085 V | +0.02 dB |
| 5 kHz | 0.622 V | −1.12 dB |
| 10 kHz | 0.440 V | −4.12 dB |

- **The generator's label is right to ≤ 0.05 dB from 60 Hz to 2 kHz.** The Fluke's spec is ±1 % (≈ 0.09 dB) from 45 to 500 Hz,
  and 1–2 kHz agree with it.
- **The Fluke rolls off above ~2 kHz (−3 dB near 8 kHz).** A DDS output does not lose 4 dB at 10 kHz, so this is the meter. It
  is specified only to 500 Hz.
- The mV range was not used: the limit is the meter's accuracy (≈ 0.09 dB), not its resolution (one count = 0.012 dB). Staying at
  2.000 Vpp also avoids any internal attenuator step in the generator between the anchored setting and the one used next.

## Step 2: carry it to 10 MHz into the LFRX

Same setting (2.000 Vpp sine) at **10 MHz**, through pad A (30.00) + 10 dB (10.11) into the LFRX, with the Fluke disconnected (its
input capacitance would load the output at 10 MHz). A 50 Ω source into 50 Ω gives +3.98 dBm; with the Fluke's +0.04 dB that is
+4.02 dBm, so **−36.09 dBm at the LFRX**.

| gain | line read | conversion via the GENERATOR (DMM-anchored) | conversion via the COMB (tinySA-anchored, 10-06) | difference |
|---|---|---|---|---|
| 0 | −52.51 dBFS (three repeats within 0.01) | **−16.42 dB** | −16.06 (8.75 / 11.25 MHz lines: −16.03 / −16.09) | **−0.36 dB** |
| 6 | −46.54 | **−10.45** | −10.05 (−10.02 / −10.07) | **−0.40** |

**The two independent routes to an absolute level agree to 0.4 dB at HF.** The residual sits inside what the chain can claim:
the generator's flatness from 2 kHz to 10 MHz is **assumed** below 1 MHz (no instrument here covers it) and measured ±1 dB above
it (tinySA, 10-04); the pads were measured at exactly this frequency; the 10 MHz comb conversion is interpolated between two
lines, and the comb's harmonic levels are the derived 1/n model.

## Step 3: the same source into the tinySA (Bob's consistency check, ~22:20Z)

Same generator setting (10 MHz, 2.000 Vpp) and the **same 40 dB of pads**, moved from the LFRX to the tinySA's RF port.
`tinysa_level.py`: internal attenuator fixed at 10 dB, 20 scans of ±50 kHz, 51 points, peak per scan.

| | level |
|---|---|
| predicted from the Fluke | −36.09 dBm |
| **tinySA, mean of 20 scans** | **−36.02 dBm** (sd 0.21, so ±0.05 on the mean; range −36.4 to −35.9) |

**The tinySA agrees with the DMM route to 0.07 dB at 10 MHz**, reproducing the 10-04/05 finding (generator label ≈ tinySA within
~0.3 dB) more tightly. So the three instruments add up: Fluke → generator → tinySA closes, and Fluke → generator → LFRX closes to
the LFRX's own scale. **The LFRX's 0.4 dB difference therefore lives on the COMB route, not in the tinySA's CW reading.** The
candidates are the derived 1/n harmonic model (the tinySA measured only the 1.25 MHz fundamental of the square wave; the 8.75 and
11.25 MHz lines were computed from it) and the interpolation to 10 MHz. Use the generator figures (−16.42 / −10.45 dB) as the
LFRX's absolute conversion at 10 MHz. Treat comb-derived HF levels as good to ~0.5 dB.

## What this settles, and what it does not

- **The tinySA's CW reading is not 3 dB off, at least at HF.** It is within **0.07 dB** of a DMM-traceable level at 10 MHz (step 3). So the
  10-06 tinySA CW-vs-noise disagreement at 301 MHz most likely belongs to the **noise** reading: the tinySA's detector/RBW
  convention for noise (flagged ±2 dB at the time).
- **So the WBX's low NF figures (≈ 3.5 dB at gain 20, 1.4–3.2 dB at gain 31.5, 10-06 page) are more likely right than the ~6 dB
  alternative,** with ~±1.5 dB of remaining uncertainty at UHF from the tinySA's response there (its PEROUT-ladder shape check, ±1.3
  dB to 450 MHz) and the 10 dB pad's unmeasured UHF value. They are still low for a WBX, so an absolute UHF anchor remains the open
  item; nothing on this bench above 60 MHz is independent of the tinySA.
- **The HF absolute scale is now DMM-traceable to ±0.4 dB**: LFRX conversion −16.4 dB at gain 0, −10.45 at gain 6, at 10 MHz.
  Any HF level read through the LFRX inherits it.

Raw: `~/caleb-x310/x310uhf-lf-conv-20261007T2207*.json`, levels file `injected-levels-fgen-10M-20261007.json` (MadHat).
