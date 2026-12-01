# Prep for the calibration-abstract rewrite — 2026-09-30

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**Two tasks Bob set on the evening of 09-29, for the session on 09-30.** (1) Review what changed
between the survey abstract Bob started with and where it ended, and name the change in tone.
(2) Inventory the calibration work for content the calibration abstract has left out, on the
premise that calibration has had as much effort as survey and its abstract is 1,017 words
against a 2,500-word ceiling. Written for Bob to read before the session; nothing here is
applied to any draft.

Endpoints reviewed: survey `2964dce` (2,449 words, 09-28) → `344d429` (1,725 words, Bob's
09-29 pass). Calibration: draft 5 plain text (1,017 words). Inventory source: the claim
register (kept with the paper, not in this repository), the paper outline, and the measurement
index — not memory.

---

## 1. What Bob changed in the survey abstract, and what the tone change actually is

### The shape of the edit

| | before (2,449 w) | after (1,725 w) |
|---|---|---|
| title | a question plus a tease ("…and one with no complete ladder") | a descriptive noun phrase |
| Objectives | an argument: "usually ranked as if 'good for timing' were one quality. It is not." | what exists, what we seek to assess, and the deliverable |
| Methodology | roles and rules embedded in prose | **five numbered lists**: 10 classes, 5 contrast signals, 8 metrics, 4 site properties, 5 roles |
| Results | findings arranged around surprises and inversions | findings stated flat, each with its number |
| the ~500 words on pitfalls, retractions and instrument blindness | present, and framed as the "central methodological claim" | **gone entirely** |
| Conclusions | two paragraphs of argument about GNSS failure classes and the "sign inverts by role" | three plain sentences |
| Key innovative steps | five, in prose, dominated by the self-interference discipline | four, numbered, about the survey itself |

The 30 % cut is almost entirely one category of material. The numbers that survived are the
headline observables; what went was the path by which we reached them.

### The tone change, named

1. **Narrative of discovery → statement of findings.** Before: *"We previously bounded this
   negative by detectability and now withdraw that bound"*; *"One role we defined, searched for,
   and did not find"*; *"a 41 dB 'carrier' ranked third in our own ledger for three weeks proved
   to be our own comb"*. After: none of it. The reader is told what is, not how we learned it.
   This is exactly the *"we expected X and got Y, but the interesting part was Z"* pattern, and it
   was the organising device of the old draft — the roles "invert" the ranking three separate
   times as a rhetorical spine. The new draft has no spine of surprise; it has a taxonomy.

2. **Argument → framework.** The lists are the point. A reader of the old draft had to be
   persuaded of a claim; a reader of the new one is handed classes, metrics, properties and roles
   they can apply to their own metro. The "AM-vs-FM rule that predicts a whole class before
   measurement" became one plain sentence in Results ("Modulation and carrier frequency are the
   key factors…") — a fact, no longer a rule with a name.

3. **Self-correction is not abstract material.** Every retraction, every "our instrument fooled
   us", every pitfall-with-three-examples is out. The single survivor is one clause: *"every
   ranked line was checked against the watermark's own grid before it counted."* That is the
   right amount: it states the control without narrating the failure that motivated it.

4. **Derivation chains → results.** The cold-bootstrap ladder's 38× / 53× / 13× / 4× arithmetic,
   and the outdoor-to-indoor 2000 ft / 2.03 µs / 3.9 % / 26× / 11 inches / 3 m / 10 Hz / 100 Hz /
   2 s chain, are replaced by the conclusion each supported ("no combination… completes a ladder";
   "two options for bootstrapping an indoor clock"). Bob kept the observables (TDEV, ADEV, cell
   sizes, spans) and dropped the working.

5. **Evaluative → descriptive.** "the best ambiguity rung in the survey" → "second-largest cell
   size… 52.6 microseconds or 15.8 km". "Counter-intuitively the low-power stations…" → "We found
   some low-power ATSC stations disciplining their carrier from GNSS". "A backing signal's value is
   not only its accuracy" (a punchline) → "This is unsurprising, given…" (an explanation).

6. **Plain first person.** "We seek to assess", "We define", "We found", "Unsurprisingly we find
   no ideal signal, with our work serving to document the trade-offs". Modest and declarative.

7. **Anticipated work is written as a plain proposal.** *"We note that a small network of time
   stamping SDRs with calibrated GNSS time could provide the information needed for cold
   bootstrap, much as a network of RTK base stations allows rovers to quickly fix positions."*
   This is the pattern Bob asked for on the calibration side: low-risk future work stated as a
   capability, without hedging and without a story.

### Factual corrections riding on the pass (the lead's review, per Bob's commit)

Not tone, but worth knowing so they are not "restored" by accident: the UHF pilot wrap is
**1.9 ns** at 518 MHz (the old 5.2 ns was the VHF period); a VHF pilot row was added (**TDEV
0.035 ns at 0.1 s**); the VOR level is now **38 dB over the local median at ~1 Hz RBW** (was
69 dB with no RBW — the peak-over-median-needs-its-RBW rule applied); the ATSC pilot is stated as
about 11 dB below the signal; "ambiguity bootstrap" is no longer a separate role, its content
folded into cold bootstrap's *span coverage*; roles went from six to five.

### Two places the calibration draft has the old tone

Applying the same test to draft 5 finds two sentences that would not survive Bob's survey pass:

- Methodology: *"…a comb line displaced by the reference clock's own frequency error ranked
  third in our own carrier ledger for three weeks, and only an on/off toggle of the reference
  exposed it."* — narrative of discovery, our own instrument fooling us. The survey's one-clause
  form is the model.
- Results opens: *"Correcting a carrier from absolute comb-line positions instead of the slope
  was worse than not correcting at all: 131 Hz [⚠ CORRECTED 2026-10-02: the measurement page records 52.8 Hz corrected vs 15.5 Hz uncorrected; 131/22 lived only in a memory file — see claim-register row 'slope-not-intercept is not cosmetic']… against 22 Hz…"* — "we did the wrong thing and
  here is what happened". The positive form is: the slope alone is used, and the 131 vs 22 Hz
  figure is the measured reason.

Both are flags for tomorrow, not edits.

---

## 2. Calibration content the abstract has left out

### 2a. What draft 5 already carries

Seven results and four method claims. Results: 131 vs 22 Hz; **2.6–3.3 ns**; **5.7 / 61 /
109 ns**; ADEV **1.7e-9 vs 9.2e-9** at τ = 7.7e3 s with the 2e3 s crossover; group delay
**30–65 ns over 8.75 MHz** repeatable 1–3 ns, two front ends agreeing; and the sampling-clock
beat (C2). Method: injection into the antenna path (the reversed direction); slope-not-intercept;
the generator need not be ideal (edge quantisation spurs corrected in analysis; the nonlinear
combining node removed by architecture); the self-interference discipline.

Room: **~1,480 words** to the ceiling.

### 2b. Established in the claim register and NOT in the abstract

| # | claim | number, with conditions | words | recommendation |
|---|---|---|---|---|
| **A** | external truth — comb-calibrated consumer receiver vs caesium-referenced WWV 10 MHz | **+15 ppb**, four arms, two receivers, two tunes, agreeing to 2 ppb; **+3.9 ppm** uncorrected; **260×** | ~45 | **IN.** Already drafted, in front of Bob. The only claim in the paper tied to a reference this lab does not own, and it is the direct answer to the reviewer's first question (state-of-play priority 4: "tied to no external standard"). Its absence is the draft's largest weakness |
| **B** | RTL2832 22-bit tune truncation | achieved tune on an `f_xtal/2²²` grid, **6.87 Hz** at 28.8 MHz; predicted to **2.8 mHz** and **0.1 Hz** on two units; **~150 ppb** apparent at 10.3 MHz growing to **15 ppm at 60 kHz** | ~90 | **IN.** Already drafted. A class of error in every direct-sampling SDR absolute-frequency measurement, predictable from the crystal alone — an innovative step by the call's own definition, and it lands where time signals live |
| C | X310 DDC group delay | **+1767.2 ns at 12.5 MS/s, ±1.3 ns** (23.212 / 23.361 output samples); Ettus documents the effect and declines to quantify it | ~30 | **candidate.** A concrete, citable number on an instrument-grade receiver that the vendor does not supply. Fits Results beside the group-delay result |
| D | comb is linear in injected level | **10.00 and 10.06 dB per 10 dB** of pad over 20 dB; rules out any unpadded leakage path | ~25 | **candidate, method.** It is the attenuator calibration, and it is what makes every level in the paper trustworthy. One sentence |
| E | the clip check at the tune frequency is blind | **3.03 %** of samples clipped seen at DC, **0.0000 %** at 6.25 MHz, same wiring | ~35 | **candidate, method.** General SDR-measurement statement (outline §7, inversion 1); a case where a check ran, passed, and was blind |
| F | discrete-spur background above the noise median | **11–14 dB** — the whole-spectrum median cannot see it | ~30 | **candidate, method** (§7, inversion 3). Was in the survey's old draft and cut there as pitfall material; in calibration it is a measurement-method result |
| G | within-signal ratios must be taken at the highest level the converter accepts | distortion ratio ∝ **level^−1.69**; crossover just above 13 dB | ~40 | **candidate, method** (§7, inversion 2). Stated as a procedure, no δ number needed |
| H | edge asymmetry is a fixed **time**, not a fixed fraction | the same δ is 2.7 / 6.8 / 10.6 / 21.2 ppm at 12.8 / 32 / 50 / 100 kHz — a 7.8× spread of the fraction for one physical quantity | ~35 | **candidate, method, NO NUMBER.** Bob's standing decision excludes the δ figure (three conditions). The *finding that the right variable is a time* survives without quoting δ, and it is why the abstract can say "corrected in analysis" |
| — | LFRX high-pass 30.36 Hz; resistive combiner +6.17 dB flat to 0.04 dB | instrument facts | — | out — paper table, not abstract |

Every row above passes the claim-register gate today.

### 2c. Measured 2026-09-28 and NOT YET IN THE REGISTER — must be registered before use

These are in `docs/measurements/2026-09-28-*` but the register's latest entries are 09-26, so
nothing from this list may enter the prose until it has a row. All are established by the
register's own definition (measured, conditions recorded, corroborated).

| # | claim | number, with conditions | why it matters to the abstract |
|---|---|---|---|
| **I** | the PEROUT edge tick is exactly **8.000 ns**, to ~1 part in 10⁵ | `f_m = 32000·frac(3906.25/(1+adj))` matches measurement to **≤ 2.4 Hz at nine adj settings over 36 ppm**; slope exactly −125.0 Hz/ppm; BBG0 direct=2, 10 MHz, unclipped | **upgrades the method paragraph.** "Deterministic spurs beside each line" becomes "spur positions predicted in closed form from the tick and the applied correction, confirmed to the hertz across 36 ppm" — an assertion becomes a demonstration. ~35 words |
| **J** | the sampling-clock beat's mechanism and law | `f_beat = 28.8 MHz × \|adj + ε_XO − ε_d\|`; four confirmations, one **pre-registered**: predicted +11.6 Hz between dongles from independently measured ε_d, measured **+12.96 Hz**; reflects off zero; −6 to −10 dBc | C2 is already in the abstract; **the register has no row for it**. Add the row so C2 is gated |
| K | the even family is **flat in n** (−6.96 / −6.01 / −6.93 dB at n = 32 / 312 / 390) | 12× span in harmonic number, no trend; not clipping (same at zero clip); duty model predicts −64 to −42 dB | the discriminator between the nonlinear even family and δ: timing asymmetry rises with n, a fixed-kink nonlinearity does not. Supports "removed by architecture" with a test. ~30 words, or paper-only |
| L | per-receiver crystal offset from the ch22 pilot in tuner mode | BBG0 **+0.355** (indoor) / −0.110 (outdoor) ppm; NESDR1 **+0.757 / +0.604** ppm — sub-ppm, TCXO-class; and the i210 XO's **3.4 ppm** indoor→outdoor shift | Survey's measurement; calibration content. It is the `ε_d` the beat needs, and the reason the beat is "predictable from quantities calibration already measures". Paper; possibly one clause in the abstract |
| M | the beat is a spectral contaminant, not a timing floor | coherent PM of 0.45 rad at ~780 Hz averaged over a 0.512 s capture leaves **0.003 ns**; the sideband is 400 bins from the line at 1.95 Hz | **derivation, not measurement** — my attempt to measure it had a 900 ns estimator floor, 300,000× the effect, and is recorded as a negative with its bound. Do not put a bound in the abstract; draft 5's Conclusions correctly omit it |

Not calibration-abstract material, deliberately: the PHC-discipline / bbgld lessons (node
design), the 13-day RTC finding (node commissioning), the dongle wedge and retune-in-place
(reliability engineering). All real; none belongs in a calibration abstract.

### 2d. Bounded and open — describe, do not quote

- **≤ 89 ps comb-epoch modulation from the pulse driver's logic state.** The register says
  *"3 % of the 2.6–3.3 ns headline — measure before submission."* It sits inside the headline
  number and is unmeasured. **This is the one item I would measure rather than write around**:
  compare the odd family's *phase* between SDP0's two states, exactly as its amplitude was
  compared on 09-24. Existing tooling, one afternoon, comb on the bench now.
- ADEV crossover mechanism — open; draft 5 describes it without attributing it. Correct as is.
- δ's own ~12 % floor; the sub-3 MHz δ excess; the 8.0–9.5 MHz outlier — paper, not abstract.

### 2e. The four untested receivers, and what "low-risk" means for each

The register lists ten devices. Receivers with an accuracy figure in the abstract: the RTL-SDR
Blog V3 (BBG0) and the X310. Distinct receiver families with **no accuracy figure**: four.

| receiver | what is known | risk of an accuracy run before submission |
|---|---|---|
| **SDRplay RSPduo** | clock ratio and LO measured against the comb; **linear envelope characterised** (`rspenvelope.py`, the thing that sank its 09-22 night); compression cause established; `Timestamps: NO`; `getFrequency` reports the request | **low.** The failure that stopped it is now a checked precondition. Same three-way protocol as the dongle. It is the mid-grade point the "widely differing grade" sentence wants |
| **NooElec NESDR SMArt v5 (NESDR1)** | wired branch established (Q, direct=2); comb present on its leg at HF; crystal +0.76 ppm; band medians 4–6 dB above BBG0's at HF | **low.** It is on the bench, alive, and characterised. A second consumer unit of a different make turns "a consumer USB dongle" into "two consumer dongles of different make" |
| **RFSPACE Cloud-IQ** | works; both API failure modes characterised (UDP loss on stderr; readback lags per retune); att-only gain, 0–56 MHz direct-sampling | **moderate.** The traps are known and worked around, but it has no comb-accuracy result at all and is a network receiver. Its value is a third direct-sampling *architecture* at HF — where truncation and the beat live |
| **RX888 mk II** | FX3 in DFU; firmware uploads and the device never re-enumerates; SuperSpeed config error on the port | **high. Do not write as done.** |

BBG1 / BBG2 are the same family as BBG0 (branch assumed, not measured) and `rtl-00000001` is
a stock tuner-only unit; none adds a *family*.

**Writing as though done — what is defensible:** "across N receivers of M families" with
N = 4 and M = 3 (RTL-SDR V3, NESDR SMArt, RSPduo, X310 — four receivers, three
architectures) is low-risk and honestly forward-dated. Adding the Cloud-IQ makes it four
architectures at moderate risk. The RX888 stays out.

### 2f. A structural suggestion, matching the survey's new form

The survey now leads with a taxonomy. The calibration abstract has none; it reads as a
method plus a list of results. The equivalent framework is already in the characterisation
programme and the outline:

- **receivers**: N units, M architectures (LO-free direct-sampling, superheterodyne with a
  shared LO/ADC reference, superheterodyne without one, network-attached)
- **characterisation axes**: linear envelope, frequency response, group delay vs frequency,
  sample-rate stability, DC/LO position, fixed spurs, image rejection, timestamp availability,
  LO–ADC reference sharing, tune-readback semantics, settling, gain-dependent delay, tempco
- **artefact classes and their remedies**: injector edge quantisation → *corrected in
  analysis* (now predicted to the hertz); combining-node nonlinearity → *removed by
  architecture*; the two-clock beat → *predicted and masked out*
- **what bounds accuracy**: path group delay; carrier SNR — and neither is the receiver

Numbered, that is the calibration abstract in the survey's voice, and it is a table Bob could
build the rewrite around rather than editing sentence by sentence.

---

## 3. Suggested order for tomorrow

1. Decide A and B (both drafted, both gated, ~135 words together).
2. Register I and J (the tick and the beat) so C2 and any tick sentence are gated; K and L to
   the register as paper material.
3. Choose which of C–H go in as one sentence each; none needs a new measurement.
4. Apply the survey's tone test to the two flagged sentences.
5. Decide the receiver count to write against (§2e), and whether to spend the afternoon on the
   ≤ 89 ps systematic rather than write around it.
