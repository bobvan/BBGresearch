# The ~800 Hz asymmetric sideband on every HF comb line — constraints and a pre-registered test set

**Found by the lead, 2026-09-28**, in NewHat run1 retained raw while measuring the sawtooth PM
signature (`2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md`). Recorded here because it is a
receiver-calibration problem. **Status: OPEN. Mechanism not established.** Everything below marked
*measured* is the lead's; the constraints and predictions are mine and are **derived / assumed**.

## What was measured

On **every** HF comb line, in **direct sampling**, stable over 5 hours:

| dongle | +offset | dBc | −offset | dBc | 2f | dBc |
|---|---|---|---|---|---|---|
| BBG0 (Blog V3) | **+798.8 Hz** | −9 to −11 | −798.8 Hz | −20 | +1596 Hz | −24 |
| NESDR1 (NESDR SMArt v5) | **+814.5 Hz** | −8 to −10 | — | — | — | — |

- **Asymmetric** by ~10 dB, upper strong.
- `+1596 / 798.8 = 1.9980` — a genuine **2f**, so this is a modulation with harmonic content, not
  two unrelated spurs.
- **Absent at ch7** (tuner mode, VHF) at ≥4 dB, where a sampling-clock PM would be ~25 dB stronger.
- **Absent on WMVP** (off-air AM carrier at 1 MHz, same captures) above −24 dBc.

## Four constraints, and together they exclude most of the obvious candidates

**1. It is NOT derived from the 28.8 MHz sampling clock — and this is the strongest constraint.**
The two dongles differ by **15.7 Hz = 19,654 ppm (1.97 %)**. Any frequency produced by integer
division from the sampling clock inherits only the *crystal* tolerance, which is ±100 ppm or at
worst a few hundred — **the observed spread is ~200× too large**. The implied divisors are not
round numbers either (36,054.1 and 35,359.1). So this is a **free-running low-frequency
oscillator** — an RC timer or a switching regulator, whose part-to-part spread is naturally
percent-level — and not a digital artefact of decimation, DDC or USB cadence.

**2. It is NOT linear modulation in the receiver's common signal path.** A supply ripple on the ADC
reference, a clock PM, or a shared-path microphonic modulates *everything* by the same fraction.
WMVP is in the same captures and clean to −24 dBc while the comb lines carry −9 dBc, so the effect
is **≥13 dB weaker on the off-air carrier than on the comb**.

**3. It is NOT in the shared comb / injector path.** That path is common to both dongles, so it
would deliver one frequency to both. They differ by 1.97 %.

**4. The asymmetry rules out pure AM and pure PM.** Both produce *symmetric* sideband pairs (AM
in-phase, PM anti-phase). A ~10 dB asymmetry requires **AM and PM together**, with the relative
phase setting which sideband survives.

## The hypothesis that survives, and why it is not arbitrary

**A dongle-internal ~800 Hz perturbation acting on a signal that is in the NONLINEAR region.**

Constraints 2 and 3 look contradictory — not in the common receive path, not in the shared comb
path — and the thing that reconciles them is **level**. There is independent measured evidence
that the comb drives these front ends into saturation and the off-air carriers do not: in direct
sampling there is **no gain control at all**, and both dongles **saturate below ~2 MHz on a bare
whip** — NESDR1 peak **1.4142** (both converters railed), BBG0 **1.03–1.15**. In a saturated or
compressing front end a small supply/bias perturbation produces large sidebands on the strong
signal while leaving a weak linear-region carrier untouched. That is exactly the observed pattern.

It is the same family as two results already in the record: **SDP0's output stage is a nonlinear
element in the comb path**, and the even/odd distortion ratio scaling as **level^−1.69** — a
fixed-scale artefact whose relative size is set by where on the transfer curve the signal sits.

⚠ **Confidence: this is a hypothesis with one supporting coincidence, not a finding.** It has not
been tested, and the project's record on exactly this kind of plausible mechanism is poor — a
connector story, a rolloff story and a receiver-fault story were all advanced and withdrawn within
the last 48 hours. The tests below are written to be able to refute it.

## Pre-registered tests, cheapest first

**T1 — Sample-rate invariance. FREE, analysis + one capture, no hardware change.**
Capture at 2.048 MS/s and 2.4 MS/s.
- *Physical oscillator* (the hypothesis): offset **unchanged**, 798.8 Hz at both rates.
- *Digital artefact* (decimation, DDC, USB cadence): offset **scales** with rate.
This is first because it splits physical from digital for nothing, and constraint 1 already
predicts the answer — so it is a check on constraint 1, not just on the mechanism.

**T2 — Sideband PHASE, from retained raw. FREE, no capture at all.**
Measure the two sidebands' phases relative to the carrier. AM → in-phase, PM → anti-phase, and the
ratio gives the **AM/PM split** that constraint 4 says must exist. This turns the asymmetry from a
puzzle into a measurement, and it can be done on data already on disk.

**T3 — Comb-pad sweep with EVERY receiver setting fixed.** Sweep the *source*, not the receiver
gain — a receiver-gain sweep bounds only distortion downstream of the gain element, and there is no
gain element here anyway.
- *Saturation*: dBc **falls sharply** as the comb comes out of compression, and the sideband
  **vanishes** once the DC-tuned peak is below ~0.4.
- *Linear modulation*: dBc **constant** across the sweep.
⚠ **Run the clip check TUNED TO DC at every pad step**, separately from the measurement tune: a
square wave's clipping flat-top is low-frequency content and is invisible at an offset tune
(measured 3.03 % at DC vs 0.0000 % at 6.25 MHz on the same wiring). And demand the level actually
move ~10 dB per 10 dB of pad — a pad value in this record has disagreed with the bench three times
in four days.

**T4 — Comb OFF, strongest off-air HF carrier.** If the mechanism is "modulates whatever is in
compression", then with nothing in compression nothing should appear. A positive here would refute
the level story and reopen common-path modulation.

**T5 — SWAP THE DONGLES BETWEEN LEGS.** This is the direct test of "receiver-side, dongle-specific",
which is currently an *inference* from the 15.7 Hz difference rather than a measurement.
- offset follows the **dongle** → internal to the receiver;
- offset follows the **leg** → it is the chain after all, and constraint 3 is wrong.
Cheap, decisive about *where*, and it is the one test whose result cannot be explained away.

## What NOT to conclude yet

Do not write "the dongles have an 800 Hz supply spur" anywhere. Constraint 1 makes a free-running
internal oscillator the *best* candidate; it does not identify one, and no supply rail has been
probed. **Name the configuration in any claim**: this is *~800 Hz sidebands at −9 dBc on 32 kHz comb
lines, BBG0 and NESDR1, direct sampling, 1–12.5 MHz, on an unpadded bare-whip chain that is
measurably saturating below 2 MHz*. That sentence cannot be over-generalised; "the dongles have a
spur" can.

## Related

- `2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md` — where it was found; `f_m = 8000.0 Hz`, adj = 0.
- `GLOSSARY.md` — **Direct sampling** (no gain control, both dongles saturate below 2 MHz; peak
  answers "did it clip", RMS answers "what is the level"), and the new **f_m** symbols row.
- CLAUDE.md rows: sweep the SOURCE not the receiver gain; clip-check at DC; set the level by asking
  whether the ratio is WITHIN or BETWEEN signals (this is a ratio **within** one signal, so the
  instinct to pad for headroom is the wrong one — but here padding is the *independent variable*).
