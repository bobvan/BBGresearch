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

---

## T2 RESULT (the lead, 2026-09-28) — it is AM and PM in QUADRATURE, and that closes the location question

Carrier-referenced fine-grid Hann DFT at the exact peak frequencies, θ-invariant ratio. BBG0, two
lines × two captures 5 h apart:

| | |
|---|---|
| AM index | **a = 0.223–0.243** |
| PM index | **φ = 0.422–0.476 rad** |
| relative phase | **arg(PM/AM) = −15…+2°**, i.e. **ψ ≈ −90°, QUADRATURE** |
| consistency | a = 0.235, φ = 0.45, ψ = −90° predicts **U = −9.3, L = −19.4 dBc** = the measured pair |

NESDR1 (lines only ~20 dB over its floor) gives a = 0.35–0.45, φ = 0.21–0.60 with scattered phases
— **floor-limited, not a disagreement**. Constraint 4 is now a number rather than an exclusion:
both mechanisms, comparable in effect, in quadrature.

### ⚠ The frequency WANDERS — and it strengthens constraint 1 rather than weakening it

Measured: BBG0 802.0 (cyc 5) → 799.2 (cyc 20); NESDR1 812.7 (cyc 0) → 816.6 (cyc 2). **Several Hz
per capture.** The lead's caveat is that the 15.7 Hz between dongles is therefore only evidence of
dongle-specificity *within one cycle* (BBG0 798.8 vs NESDR1 812.7, taken minutes apart — that
comparison stands).

Two amendments, one in each direction:

- **The cross-time comparison survives better than the caveat allows.** The populations are
  **disjoint**: BBG0 spans 798.8–802.0, NESDR1 812.7–816.6, a **10.7 Hz gap** against within-dongle
  wander of only 3.2 and 3.9 Hz. The separation is ~3× the wander. With n=3 each that is not
  conclusive — the bands could overlap over longer observation — so the same-cycle comparison
  remains the load-bearing evidence, but the two are consistent rather than in tension.
- **The wander is itself a new and stronger form of constraint 1.** It is **0.40 % and 0.48 %** —
  percent-scale over hours. A frequency divided from a 28.8 MHz crystal cannot wander percent-scale
  over any temperature range the bench sees (<0.01 %). So the wander independently rules out a
  clock-derived origin, without relying on the between-dongle difference at all.

### THE LOCATION QUESTION IS NOW CLOSED: it is generated inside each dongle

Combine the same-cycle frequency difference with a fact about the chain: **the legs are passive** —
resistive splitter, pads, cable, whip combiner. An ~800 Hz oscillation requires an **active**
element, and there is none between the injector and each dongle's ADC input. Two dongles fed from
one splitter show **different modulation frequencies at the same instant**, which a common upstream
source cannot produce.

**Therefore the modulation is generated inside each dongle, and the comb is NOT carrying it.**

This matters for the accuracy budget, which is what made the lead prioritise it: **0.45 rad at
9.4 MHz is 7.6 ns PEAK timing modulation**. It is not on the comb, so it is a receiver-calibration
nuisance rather than a budget item.

⚠ **Restated against the charter's target, 2026-09-28** — this paragraph first said it would
"consume essentially the whole 10 ns target", which is wrong twice over. The charter target is
**20 ns RMS** (`docs/charter/project.md`), not 10 ns; and **7.6 ns peak is not 7.6 ns RMS** — for a
sinusoidal PM the RMS is peak/√2 = **5.4 ns**. So had it been on the comb it would have been
**~27 % of the budget**, not ~76 %. Comparing a peak against an RMS budget is this project's own
recorded error (*peak answers "did it clip", RMS answers "what is the level"*), committed here while
quoting a target that had already been superseded.

**T5 (swap the dongles between legs) is therefore downgraded from discriminator to confirmation.**
It should still be run — a passive leg *should* be passive, and "should" has been wrong here before
— but its expected result is now predicted, not open.

### How much does it actually cost us? Much less than 7.6 ns suggests

**It is a resolved spectral feature at ~800 Hz, not a phase-noise floor.** A phase estimate at the
line bin rejects it whenever the analysis window resolves 800 Hz:

| window | resolution | 800 Hz is | verdict |
|---|---|---|---|
| 1.6 s (the comb integration knee) | 0.6 Hz | 1280 bins away | resolved out |
| 400 ms | 2.5 Hz | 320 bins | resolved out |
| 25 ms | 40 Hz | 20 bins | resolved out |
| 1.25 ms | 800 Hz | 1 bin | **NOT resolved** |

**Every window length this project uses resolves it away**, so the 7.6 ns does not enter our phase
results — it would only bite an analysis with >800 Hz effective bandwidth (windows under ~1.25 ms).

What it *does* cost is **level**: a PM index of 0.45 suppresses the carrier by J0(0.45) = 0.950,
i.e. **−0.45 dB**, and AM does not suppress the carrier, so ~0.45 dB is the whole effect. Small,
but it is a systematic sitting inside every direct-sampling comb-line amplitude, and the record
already contains level comparisons quoted to better than 0.5 dB.

### T6 — NEW, free, and the wander handed it to us: regress the frequency on TEMPERATURE

A percent-scale wander over hours is the signature of an **RC-timed oscillator drifting with
temperature** — and **NewHat is outdoors on a back-yard table overnight**, which is a large,
monotonic temperature ramp supplied for free. Every cycle's raw is retained, so the frequency
series already exists.

- *Thermal RC*: frequency tracks ambient smoothly and roughly monotonically across the night.
- *Switching regulator*: frequency tracks **load** (CPU/USB activity), not ambient, so it should
  correlate with capture activity rather than with time-of-night.

These are distinguishable from data on disk plus the Pi's own thermal sensor, and they name
different components. ⚠ Note the two dongles' first-pass trends run **opposite** (BBG0 decreasing
over cyc 5→20, NESDR1 increasing over cyc 0→2) — with two points each that is not a contradiction,
but it is a reason to fit the whole series rather than two endpoints, and a reason not to assume
both dongles use the same oscillator topology.

---

## 2026-09-28, later — tuner mode is CLEAN, constraint 2 is void, and the frequency scaling is now the discriminator

### The tuner-mode absence, properly established (the lead)

ch7, 2²⁰-point spectra (1.95 Hz bins), comb lines **48–50 dB over the band median** — ample
headroom — and a ±25 Hz search around ±800 Hz on nine line/capture pairs found **only windowed
noise**: best cells −36 to −42 dBc against a local floor median of −48 dBc, which is exactly what a
maximum over ~25 noise bins reads (~+8 dB), and the "peak" frequencies **scattered 776–825 Hz
instead of clustering**.

**That is how an absence should be established** — headroom stated, the extreme-value inflation of a
windowed maximum accounted for, and the non-clustering of the peak frequency used as the positive
tell that it is noise. Both of us have previously reported a windowed maximum as a detection.

**So: the ~800 Hz modulation exists in DIRECT SAMPLING only, and is absent in tuner mode to
< −40 dBc.**

### ⚠ Constraint 2 (WMVP clean) is VOID as I stated it

I wrote that WMVP at 1 MHz being clean to −24 dBc ruled out linear common-path modulation. **It never
had the sensitivity.** The MF sideband is **−36.4 dBc**, 12 dB below the bound that control offered,
and it sits under AM broadcast audio. A negative needs its bound *compared against the effect size*,
and I compared it against nothing.

**The replacement is stronger:** the tuner-mode absence at < −40 dBc, with the comb lines 48–50 dB
clear, on the same receiver and the same chain.

### Sampling-clock PM is also excluded, and by the same measurement

In tuner mode the ADC sees a **3.57 MHz IF**, not the RF. So ADC-clock/aperture jitter gives an index
set by 3.57 MHz regardless of the tune — which at ch7 would read **≈ −18 to −22 dBc** (scaling the
HF φ = 0.429 rad by 3.57/9.4). Observed: < −40 dBc. **Excluded by ~20 dB.**

### The frequency scaling, and what it says

| tune | sideband U | recovered (a+φ) |
|---|---|---|
| 991,976 Hz (MF) | **−36.4 dBc**, 2f at −47.9, ratio **2.0000** | 0.0303 |
| ~9.4 MHz (HF) | −9 to −11 dBc | 0.6325 |

**+26.4 dB over a 9.5× frequency ratio → amplitude ∝ f^1.35.**

**And this kills "AM of the reference" outright.** At HF the split is a = 0.224, φ = 0.429. An AM of
the supply or ADC reference is **frequency-independent**, so a = 0.224 alone would put MF's upper
sideband at **−19.0 dBc**. Measured: −36.4 dBc, **17.4 dB below**. So the AM-looking component
scales with frequency too — meaning it is not amplitude modulation of the reference, and **both terms
scale together**, which is the signature of a **timing** mechanism.

| mechanism | predicted exponent |
|---|---|
| modulated sampling instant / propagation **delay** (a fixed Δt) — φ = 2πf·Δt | **f^1.0** |
| modulated **threshold/bias** on a finite-slew signal — φ = ΔV/A | f^0.0 |
| pure **AM** of the reference | f^0.0 |

**Best current candidate: supply-modulated PROPAGATION DELAY of the direct-sampling input path.**
It predicts f^1.0; it exists only in direct sampling (the tuner-mode signal enters by a different
path, so that buffer is not in circuit), which is exactly the observed mode dependence; and a
propagation delay that moves with rail voltage is ordinary behaviour, so an ~800 Hz PFM ripple on the
rail produces an ~800 Hz Δt modulation. The AM/PM quadrature comes free: a rail perturbation moves
both the delay and the gain/reference, and those are naturally ~90° apart.

### ⚠ NEXT: FIT THE EXPONENT ON SEVEN POINTS, DO NOT PROJECT FROM TWO

**f^1.35 from two points has no error bar, and 1.35 is not resolvably different from 1.0 here.** This
project's record on two- and three-point power laws is bad: `T^-1.69` from 4 points predicted
0.00047 ppm against a measured bound ≥8.9× above it, and the standing rule is **bound it, don't
project it**.

The data to do it properly is already on disk: **`nightscan` sweeps LF, MF, 2.5, 5, 7.5, 10 and
12.5 MHz** — seven points over a 40× frequency range, many captures each, in run1 and run5 raw.

- exponent **1.0 ± small** → timing/delay modulation, and Δt is then reportable in ps
- exponent **0** → threshold or reference AM after all, and the MF/HF pair is being misread
- exponent **2** → something else, and the candidate list reopens

Report Δt in **picoseconds**, not an index in radians — the index is frequency-dependent by
construction, and "quote the absolute time, never the fraction" is the δ-vs-ε_duty lesson. At HF,
φ = 0.429 rad at 9.4 MHz is **Δt = 7.3 ns peak**; if the exponent is 1.0 that same Δt should
reproduce the MF number, and it is the single parameter to publish.

---

## ⚠ 2026-09-28 — THE MF ANCHOR IS CLIPPED, so the f-scaling argument built on it is WITHDRAWN

**MEASURED, and it should have been the first thing checked.** ADC peak and clip fraction on the
captures the frequency-scaling argument used:

| dongle / run | tune | peak | clip % | distinct codes | |
|---|---|---|---|---|---|
| BBG0 run1 | **1.000 MHz** | **1.3759** | **0.43** | **256** | **CLIPPED** |
| BBG0 run1 | 2.500 MHz | 0.9149 | 0.0000 | 232 | **CLIPPED** (peak > 0.9) |
| BBG0 run5 | 0.300 MHz | 1.0855 | 0.0001 | 246 | **CLIPPED** |
| BBG0 run5 | **1.000 MHz** | **1.1826** | **0.48** | **256** | **CLIPPED** |
| BBG0 run5 | 2.500 MHz | 0.9628 | 0.0000 | 237 | **CLIPPED** |
| BBG0 run1/5 | 5 / 7.5 / 10 / 12.5 MHz | 0.13–0.42 | 0.0000 | 31–88 | usable |
| NESDR1 run5 | 0.300 MHz | **1.4142** | **44.09** | 256 | **RAILED** |
| NESDR1 run5 | 1.000 MHz | **1.4142** | **23.61** | 256 | **RAILED** |

**Consequence: the −36.4 dBc MF sideband was measured in a CLIPPED capture, and a hard limiter
REMOVES AMPLITUDE MODULATION.** So a clipped MF anchor reads low *for exactly the reason* that was
attributed to a frequency-dependent mechanism.

**Therefore the following are withdrawn:**

- the **f^1.35** two-point exponent (its low-frequency anchor is invalid);
- my inference that *"AM is frequency-independent, MF is 17.4 dB below what a = 0.224 predicts,
  therefore both terms scale together, therefore it is a TIMING mechanism"* — **that whole step is
  void**, because clipping suppresses the AM term at MF and produces the same signature;
- the derived claim that **supply-modulated propagation delay** is the leading candidate *on the
  strength of the exponent*. The mechanism remains plausible on the mode-dependence evidence (present
  in direct sampling, absent in tuner mode to < −40 dBc, which is unaffected by this), but it no
  longer has a scaling argument behind it.

**The rule that would have caught it is already in CLAUDE.md**, twice: *"gate a capture on ADC clip /
headroom (esp. a comb or any square wave)"* and *"peak answers 'did it clip', RMS answers 'what is
the level'"*. GLOSSARY's **Direct sampling** entry states outright that **both dongles saturate below
~2 MHz on a bare whip** and that clean comparison is only possible above ~2.5 MHz. Neither of us
checked the headroom of the data we were reasoning about.

### And the exponent is NOT recoverable from this raw

Usable direct-sampling tunes are **5, 7.5, 10, 12.5 MHz only** — a **2.5×** range in tune (~3.4×
counting the ±1 MHz of comb lines inside each capture). An attempt gave **f^1.25 ± 1.09**: the
uncertainty equals the value, so it cannot distinguish f^0 from f^1 from f^2, and the per-tune medians
were non-monotonic (−14.3, −19.9, −13.8, −3.5 dBc) rather than following any power law.

⚠ **That attempt was also methodologically wrong and is reported here only as a negative result.** It
selected "comb lines" with a bare peak-finder (local maxima ≥30 dB over the global median) and found
**453 peaks across three captures where only ~32 comb lines exist per capture** — so it was treating
the **±8 kHz PM satellites** (and noise spikes) as carriers and measuring *their* ±800 Hz
neighbourhoods. The count itself was the available tell and it was not checked. CLAUDE.md says **"do
not hand-roll a detector"** and **"fit the grid, robustly"**; a peak-finder is neither.

**What the exponent actually needs: bench time, not more analysis.** A deliberate run with the comb
**padded so that MF is unclipped** (DC-tuned clip check at every pad step, peak < 0.4), giving clean
anchors from ~0.5 to 12.5 MHz — a 25× range — with the grid fitted by `combverify`/`fit_grid` rather
than a peak-finder. Until then the frequency dependence of this sideband is **unmeasured**, not
measured-and-uncertain.

---

## ⚠⚠ 2026-09-28, post-power-cycle — THE SIDEBAND IS CONTROLLED BY THE PHC's `adj` REGISTER. It is COMB-side, not inside the dongle.

**MEASURED on NewHat, BBG0 `direct=2`, 10 MHz, 3-capture averaged spectra, ADC peak 0.55 (unclipped),
comb proven from the RF at +20.7 dB discriminant.** One register write, reversible, both arms at a
**defined** `adj` (driven→driven, never an undefined state):

| `adj` | 760–840 Hz max | excess over local pedestal | verdict |
|---|---|---|---|
| **+26,591 ppb** (as the servo left it) | −39.2 dBc | +4.0 dB | **absent** |
| **0 ppb** (run1's condition) | **−11.4 dBc** | **+29.4 dB** | **unmistakable** |

**A 27.8 dB change in the sideband from the PHC's frequency-correction register alone**, and −11.4 dBc
reproduces the lead's run1 figure of −9 to −11 dBc on the same dongle. Setting `adj = 0` recreates
run1's condition exactly.

### The frequency moves with `adj` too — linearly, at −29.3 Hz/ppm

| `adj` | feature (strongest in 200–3000 Hz) | dBc |
|---|---|---|
| 0 ppb | **+793.8 Hz** | −10.2 |
| 500 ppb | +782.0 Hz | −10.3 |
| 1,000 ppb | +764.5 Hz | −9.5 |
| 2,000 ppb | +735.2 Hz | −10.0 |

**Slope −29.3 Hz/ppm, linear over 0–2 ppm, amplitude flat at ≈ −10 dBc** — then collapsing to
−39 dBc by 26.6 ppm. So `adj` sets both its frequency and (beyond a few ppm) its visibility.

### WHAT THIS OVERTURNS — the "inside each dongle" conclusion is withdrawn

Earlier in this page the location question was declared **closed**: the legs are passive, two dongles
fed from one splitter showed different modulation frequencies at the same instant, therefore the
source is inside each dongle, therefore **"the comb is NOT carrying it"**. **That conclusion is
withdrawn.** A quantity controlled by the PHC's own frequency register cannot be a dongle-internal
oscillator. The passive-legs argument was sound and the inference from it was wrong, because the
premise it rested on — that the two same-instant frequencies were both valid measurements — has since
been undermined (NESDR1's run1 was on the unwired `direct=1` branch at two ADC codes, and the weak
maxima I later found at 804.9/814.7 Hz sat only 3.5–6.1 dB over pedestal, i.e. below any honest gate).

### ⚠ AND IT RESURRECTS THE TIMING BUDGET, which I had dismissed on that basis

With the modulation comb-side, the PM part is **timing modulation on our own reference**:

    PM index 0.45 rad at 9.4 MHz  =  7.62 ns PEAK  =  5.39 ns RMS
    against the charter's 20 ns RMS target       =  27 % of budget

**NewHat ran at `adj = 0` for the whole of run1**, so run1's comb carried this. It is suppressed by
~28 dB once the PHC is being steered by more than a few ppm, which is the normal disciplined state —
so the exposure is at **`adj ≈ 0`**, i.e. an undisciplined or just-started PHC, which is exactly the
condition a cold-starting node passes through.

### Mechanism still OPEN, and the obvious model does not fit

An 8 ns-tick edge sawtooth predicts `f_m = 32000·frac(31250/8/(1+adj))`, giving **−125 Hz/ppm** and
8,000 Hz at `adj = 0`. Measured: **−29.3 Hz/ppm** (ratio 4.27) and **793.8 Hz**. Neither matches, and
no single `A·frac(M/(1+adj))` fits both the slope and the offset. So this is **not** the known edge
sawtooth — it is a second `adj`-dependent structure, and the lead separately confirmed the real f_m
satellites at ±8000.0 Hz at `adj = 0`, so both exist simultaneously.

**Next, and it is cheap:** map the frequency over a wider `adj` range to find the wrap, which pins
`A` and `M` separately; and re-measure the AM/PM split (the lead's T2 method) at `adj = 0` now that
the amplitude is known to be 28 dB larger there than in the servoed state, to confirm the PM index and
hence the budget number.

---

## 2026-09-28 — THE adj MAP: f_m confirms an exactly-8 ns tick to 2.4 Hz, and the ~800 Hz feature is a BEAT that NULLS at adj = 27.2 ppm

**MEASURED, BBG0 `direct=2` at 10 MHz, 2-capture averaged spectra, unclipped, comb proven from the
RF.** `adj` set explicitly, 11 s settle, top offsets 30 Hz–25 kHz from the strongest comb line:

| adj (ppm) | peaks, +Hz(dBc) |
|---|---|
| 0 | **786(−10)**  8001(−22)  1571(−24)  8786(−27) |
| 20 | **208(−9)**  5501(−22)  59(−22)  415(−24) |
| 25 | **61(−10)**  4876(−21)  124(−24) |
| 26.5 | 4688(−21)  36(−24) |
| 27 | 11270(−20)  4626(−22)  10964(−23) |
| 27.5 | 4565(−23)  9128(−28) |
| 28 | 11092(−21)  4501(−22) |
| 31 | **110(−20)**  4126(−22)  4016(−25) |
| 36 | **255(−19)**  3501(−23)  3755(−25) |

### Result 1 — the PEROUT tick is EXACTLY 8 ns, confirmed to 2.4 Hz over a 36 ppm range

The −22 dBc track is `f_m`. Against `f_m = 32000·frac(3906.25/(1+adj))` with the tick at **exactly
8.000 ns**:

| adj ppm | measured | predicted | error |
|---|---|---|---|
| 0 | 8001 | 8000.0 | +1.0 |
| 20 | 5501 | 5500.0 | +1.0 |
| 25 | 4876 | 4875.1 | +0.9 |
| 27 | 4626 | 4625.1 | +0.9 |
| 31 | 4126 | 4125.1 | +0.9 |
| 36 | 3501 | 3500.2 | +0.8 |

**Maximum error 2.4 Hz across nine settings spanning 36 ppm**, with a measured slope of exactly
**−125.0 Hz/ppm**. Since `f_m` is `32000·frac()` of a ratio, it is **hypersensitive to the tick** — a
0.006 % tick error moves `f_m` by 1.25 kHz — so agreeing to ~1 Hz over this range pins the tick to
**~1 part in 10⁵**. This is a far stronger confirmation than the sideband-ordering argument that
settled 8 ns on 2026-09-26, and it is obtained from one dongle in three minutes.

### Result 2 — the ~800 Hz feature REFLECTS off zero: it is a BEAT, not a sawtooth

Tracking the −10 dBc feature by continuity: **786 → 208 → 61 → (below 30 Hz) → 110 → 255 Hz**. It
descends, passes through zero, and comes back up at the same rate.

    descending slope  -29.0 Hz/ppm  ->  zero at adj 27.10 ppm
    ascending  slope  +29.0 Hz/ppm  ->  zero at adj 27.21 ppm
    two independent zeros agree to 0.10 ppm

**A sawtooth WRAPS — its frequency jumps to `A` when `frac()` crosses zero. An absolute value
REFLECTS. This reflects.** So the empirical law is

    f_obs  =  29.0 Hz/ppm  x  | adj  -  27.2 ppm |

which means it is a **difference frequency between two things that coincide at adj = 27.2 ppm**, not a
quantisation sawtooth. That also retires the earlier failed attempt to fit
`A·frac(M/(1+adj))` — no such form can reflect.

### ⚠ Why it looked "absent with the servo running": NewHat's operating point IS the null

The servo holds `adj` at **+26.6 to +27.2 ppm**, and the null is at **27.2 ppm**. That is coincidence —
`adj` is set by this XO's error — but it explains the whole earlier confusion, including the −39 dBc
"absent" reading, which was the feature sitting **below 30 Hz**, not a suppressed amplitude. My
"collapse at large adj" was a search-window artefact.

### ⚠ CONSEQUENCE — this is the DOMINANT comb artefact and it is a budget item away from the null

It is **−10 dBc against f_m's −22 dBc**, i.e. **12 dB stronger than the known edge sawtooth** — the
largest structure on our comb lines. And `adj` is set by the XO's temperature: measured excursions
are **3.4 ppm indoors→outdoors** and **~1.5 ppm over two hours of morning warming**. So on a deployed
node `adj` wanders several ppm around the null, putting this artefact **0 to ~150 Hz from every comb
line at −10 dBc for most of the day**.

With the AM/PM split measured in quadrature (PM index 0.45 rad), the timing part is

    0.45 rad at 9.4 MHz  =  7.62 ns peak  =  5.39 ns RMS  =  27 % of the charter's 20 ns RMS target

**on our own reference, whenever `adj` is off the null.** NewHat happens to be parked on the null
today; that is luck, not design, and it will drift off it as the temperature changes.

**Next:** identify what beats. Two quantisation processes whose difference is 29.0 Hz/ppm, coinciding
at 27.2 ppm. `f_m`'s own slope is 125.0 Hz/ppm, so the partner would need 96 or 154 Hz/ppm; neither is
an obvious 8 ns-tick form, so the second process is not yet identified. Re-measuring the AM/PM split
at `adj` deliberately **off** the null (where the amplitude is 28 dB larger than in the servoed state)
is the way to confirm the PM index and therefore the budget number.

---

## ✅ 2026-09-28 — MECHANISM IDENTIFIED: a beat between the PHC's PEROUT edge grid and the RTL2832's 28.8 MHz sampling clock

    f_beat  =  28.8 MHz  x  | adj  +  eps_XO  -  eps_d |

where `eps_XO` is the i210 XO's fractional error and `eps_d` the dongle crystal's. **Four
independent quantitative confirmations, one of them pre-registered:**

**1 — the slope is the dongle's crystal.** A beat's slope in Hz per ppm is just the beating
frequency in MHz. Measured **29.0 Hz/ppm**; the RTL2832 crystal is **28.8 MHz → 28.8 Hz/ppm**. (And
`f_m`'s 125.0 Hz/ppm is likewise exactly the i210's **125 MHz** SYSTIM tick rate — the two slopes
identify the two clocks.)

**2 — it REFLECTS off zero rather than wrapping**, which is what an absolute value does and a
`frac()` sawtooth cannot: 786 → 208 → 61 → (<30 Hz) → 110 → 255 Hz, with descending and ascending
zeros agreeing to 0.10 ppm.

**3 — the absolute value at `adj = 0` is predicted.** With `eps_XO ≈ −27.2 ppm` and BBG0's
`eps_d = +0.355 ppm`, the model gives **793.6 Hz**. Measured across three runs: **786, 793.8,
778.0 Hz** — the ±8 Hz spread being 0.55 ppm of XO drift between runs, consistent with the
1.5 ppm/2 h warming measured the same morning.

**4 — PRE-REGISTERED two-dongle test, and it passed.** The model says two dongles at one `adj` must
differ by `28.8 MHz × (eps_d,N − eps_d,B)`. Using the lead's **independent** ch22-pilot values
(BBG0 +0.355, NESDR1 +0.757 ppm, measured in *tuner* mode on different data) that is **+11.6 Hz with
NESDR1 higher.** Measured at `adj = 0`: **BBG0 778.03 Hz, NESDR1 790.99 Hz → +12.96 Hz**, implying
`Δeps_d = 0.450 ppm` against the pilot's 0.402 ppm. **Agreement to 12 % between two instruments that
share nothing.**

### This resolves the entire contradictory history — both sides were right

| earlier claim | verdict |
|---|---|
| "dongle-specific, therefore inside each dongle" | **half right** — the `eps_d` term is real and now quantified |
| "adj-controlled, therefore comb-side, the dongle claim is withdrawn" | **half right** — the `adj + eps_XO` term is real |
| "the comb is not carrying it" / "the comb IS carrying it" | **neither** — it is a beat *between* the two clocks |

The wander at fixed `adj = 0` is the PHC's XO walking with temperature (the lead's point, and it also
explains the 35,000× ratio that puzzled us: 29 Hz/ppm on an 800 Hz beat is **3.6 %/ppm**, so 0.26 ppm
of XO drift is 0.9 % of the beat — the ratio *was* the beat's own lever).

### ⚠ It is a SAMPLING artefact, so it does NOT degrade the emitted comb — but it is in the calibration path

A beat with the **receiver's own sampling clock cannot exist on the physical signal.** So the
5.39 ns RMS is **not** carried by the comb we emit, and the budget concern I raised two hours ago is
withdrawn *again* — this time with a mechanism rather than an inference. The reference is clean.

**But it is in the instrument**, which is worse for my remit than a reference defect: it corrupts any
timestamp recovered from that comb, at −6 to −10 dBc, on whichever dongle does the recovering.

### ⚠ AND IT IS IRREDUCIBLE FOR A GIVEN DONGLE, which is the deployment consequence

The beat nulls where the PHC's rate matches **the dongle's crystal**. A servo steers the PHC to
**GNSS**, not to the dongle — so a correctly disciplined node retains

    28.8 MHz x eps_d   =   10.2 Hz (BBG0)   /   21.8 Hz (NESDR1)

and that is exactly why the servoed maxima sat ~10 Hz above zero rather than at zero. **Disciplining
the clock better cannot remove it.** Three things can:

1. **Trim the dongle crystal** (`rtl_eeprom` offset) to drive `eps_d → 0`;
2. **Mask ±28.8 MHz·eps_d** around every comb line in analysis — requires `eps_d` per dongle, which
   the ch22-pilot method already delivers to ~0.01 ppm;
3. **Accept and record it** as a per-dongle condition, which is the minimum: it belongs in each
   receiver's characterisation beside its branch and crystal.

**Retired by this result:** the "supply-modulated propagation delay" and PFM/burst-regulator
hypotheses, the thermal-RC hypothesis, and the search for a second `frac()` process at 96 or
154 Hz/ppm. There is no second quantisation process — there are two clocks.

### Does the beat BOUND a recovered timestamp? Derivation says no; my measurement had no power

**Derivation.** The beat is a coherent sinusoidal PM at ~780 Hz with index 0.45 rad. Over one 0.512 s
capture that is **399 beat cycles**, and a coherent PM averaged over N cycles leaves ~φ/(2πN) =
**1.8e-4 rad = 0.003 ns** at 9.4 MHz. Separately, at 1.95 Hz resolution a 780 Hz sideband is **400
bins** from the line, so a line-bin phase estimate does not see it at all. **So the beat should not
bound a narrowband timestamp, masked or not.** It bounds only estimators whose bandwidth approaches
the beat frequency — windows under ~1.3 ms, or windowed-max spectral statistics.

**Attempted measurement, reported as a negative with its bound.** Per-line phase residual (converted
to a delay) with the beat STRONG (`adj = 0`) versus NULLED (`adj = 27.2 ppm`), BBG0, 4 captures each:

| condition | per-line phase residual |
|---|---|
| beat strong | 903, 852, 828 ns (one 14,969 ns outlier excluded — phase-unwrap failure) |
| beat nulled | 934, 989, 893, 869 ns |

Difference **−60 ns**, i.e. the beat-strong case is if anything *lower*. **But the estimator's own
floor is ~900 ns, which is 300,000x the predicted 0.003 ns effect, so this test has no power and is
not evidence for the derivation.** The 0.18 rad of per-line scatter is my crude estimator — no carrier
notching, no robust grid fit, lines of wildly differing SNR, and an unwrap across 43 lines that failed
outright in one of four captures — not the bench.

⚠ **So there is NO measured post-masking bound, and none should be asserted.** A real test needs the
proper pipeline (`combrun.peak_at`, robust `fit_grid`) at ps-level per-line precision. The abstract's
Conclusions correctly omits the beat from its list of bounds.

---

## ✅ 2026-09-30 — CLOSED END TO END: the null predicted from the comb slope in the same session matches the beat's measured null to 0.02 ppm

The beat law `f_beat = 28.8 MHz × |adj + ε_XO − ε_d|` nulls at `adj_null = −(ε_XO − ε_d)`. The comb's
own spacing scale at `adj = 0` measures exactly `ε_XO − ε_d` — so **the model predicts the null from a
quantity the same captures contain, with no external input at all.** Both measured 2026-09-30 ~13:xxZ,
NewHat indoors, BBG0 `direct=2` at 10 MHz, PHC unservoed (`adj = 0`), SoC 44.6 °C:

| measurement | value |
|---|---|
| comb spacing scale at `adj = 0`, three captures, 49/49 lines each, residual rms 0.16 Hz | **−27.537 ppm** (sd **0.003**) |
| → predicted null `adj_null = −scale` | **+27.54 ppm** |
| beat null from the descending side (24 → 26 ppm: 102.3 → 43.7 Hz, slope 29.3 Hz/ppm) | 27.49 ppm |
| beat null from the ascending side (29 → 32 ppm: 41.7 → 129.6 Hz, slope 29.3 Hz/ppm) | 27.58 ppm |
| beat null, both sides fitted with slope fixed at 28.8 Hz/ppm | **27.52 ppm** |
| **difference, predicted − measured** | **−0.02 ppm** |

Two independent observables — a line-spacing fit across 49 harmonics and a sideband offset tracked
through zero — agree on where the PHC's rate equals the dongle's crystal rate, to two hundredths of a
part per million. **The mechanism is not merely consistent with the data; it predicts one measurement
from the other with nothing left free.**

### And the morning's "prediction of 28.4 ppm" was right in form and stale in input

It used Survey's run6 slope, **−28.35 ppm** (BBG0, n = 57, measured across 03:35–12:30Z). The same
quantity measured now reads **−27.54**. So the i210 XO moved **+0.81 ppm** (faster) between the
overnight mean and 13:xxZ — **at an unchanged SoC temperature** (44.6 °C now against 43.9–46.1 °C
during run6). That is the fourth datum, and the sharpest, for the caveat recorded this morning on the
PHC page: **SoC temperature is a proxy that does not capture the XO's state.** A 0.8 ppm move with
no change in the proxy is exactly what a sensor in the wrong place looks like. The sensor at the
I210-T1 card is now the only regressor worth logging.

### What this settles for the abstract and the paper

The sentence in draft 5 — *"predictable from quantities calibration already measures"* — is now
demonstrated in its strongest form: the beat's location is predicted from the comb slope alone, in
the same capture, to 0.02 ppm, and the per-dongle separation (11.6 Hz predicted, 12.96 measured) is
predicted from the pilot-based crystal offsets. Nothing about it is fitted after the fact.

---

## 2026-09-30 — MF clipping on NewHat is the COMB's doing on BBG0, and comb-on-a-hot-antenna on NESDR1

Bob asked about the comb pad before FoB1 (10 dB now; round values only). The question it turns on is
whether the MF saturation recorded on 09-28 comes from the comb or the antenna. **Measured by toggling
the comb driven→driven (32 kHz ↔ 1 Hz on SDP1, never `NONE`), MF 1 MHz, `direct=2`:**

| dongle | comb | ADC peak | clip % |
|---|---|---|---|
| BBG0 (72 cm whip) | 32 kHz ON | **1.2035** | **0.473** |
| BBG0 | 1 Hz (driven OFF) | **0.0337** | 0.000 |
| NESDR1 (14.4 cm whip) | 32 kHz ON | **1.4142** (railed) | **22.9** |
| NESDR1 | 1 Hz (driven OFF) | **1.2084** | 0.001 |

**BBG0's MF clipping is entirely the comb** — the antenna contributes 0.034 of full scale. **NESDR1's
antenna alone is at 1.21** (its Q-branch is much hotter at MF, as measured 09-27: 114/93 vs 21/23 LSB),
and the comb on top rails it. So on NewHat as built, **every MF/AM capture is corrupted by our own
instrument on one dongle and by antenna-plus-instrument on the other.** That is the survey's AM rows.

**Consequence for the pad, with round values only (3 / 10 / 20 / 30 dB):**

| pad | BBG0 MF peak (comb-dominated, scales with pad) | HF lines over median (now 30–40 dB) | UHF comb (now a 5.6 dB fold at 519 MHz) |
|---|---|---|---|
| 10 (now) | 1.20 — clipped | 30–40 dB | marginal |
| **20** | **~0.38 — clean, 8 dB of headroom** | **~20–30 dB, fine** | **~−4 dB — likely lost on a whip** |
| 30 | ~0.12 | ~10–20 dB, marginal for fits | gone |

**Recommendation: 20 dB for FoB1.** It unclips BBG0's MF outright, takes NESDR1 from railed to
marginal (its residual 1.21 is the antenna and needs an antenna-side attenuator or a shorter whip,
which no comb pad can fix), keeps HF comb lines strong enough for every fit in this record, and costs
the UHF comb — which at FoB1 matters less than clean MF/HF: the ATSC pilots are measured against GPS
truth through the pilot itself, and the comb's UHF role (the tick and the beat) is closed.

Everything closed today (tick, beat, null) was at 10 dB. None of it depends on the pad: the beat's
frequency is pad-independent by construction (28.8 MHz × a rate difference), and the tick is read from
`f_m`'s position, not its level. δ is the one thing a pad change touches (distortion ∝ level^−1.69, so
more pad degrades it) and δ is not planned at FoB1; it wants a round-value SWEEP at FoB0 later, not a
single setting now.
