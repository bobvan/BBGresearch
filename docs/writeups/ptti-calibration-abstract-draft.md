> ⚠ **SUPERSEDED RECORD (2026-10-02).** This is the markdown draft lineage; the shipping text is
> `review-copies/ptti-calibration-abstract-draft6-plaintext.txt`. Two things below are retracted and are
> left in place as record: **"correction must use the slope alone"** (too strong — the offset IS applied,
> from prediction below the sideband threshold or by cancellation above it; GLOSSARY *Harmonic fit*), and
> **"131 Hz against 22 Hz"** (the measurement page records 52.8 vs 15.5 Hz; claim-register row
> *slope-not-intercept is not cosmetic*). Each occurrence of the pair is also marked inline.

# PTTI abstract — draft 4 (2026-09-24)

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

> **Draft 6 (2026-09-30) is current: `review-copies/ptti-calibration-abstract-draft6-plaintext.txt`** — draft 5 plus Bob's 09-30 decisions (A and B applied; C, D as one sentence each; E–H as two estimator-discipline sentences; two narrative sentences rewritten as statements; the tick sentence upgraded to a demonstration; four receivers of three architectures with a note that more are expected). Prep and rationale: `ptti-calibration-abstract-prep-2026-09-30.md`.

> **Draft 5 (2026-09-28) is the plain-text, five-section version at `review-copies/ptti-calibration-abstract-draft5-plaintext.txt`** — draft 4's content re-sectioned Objectives / Methodology / Results / Conclusions / Significance, with Caleb's addition C2 (the sampling-clock beat) applied in Results. Options A and B remain unapplied, Bob's call.

> **ION submission requirements (Bob, 2026-09-28): plain text only (no symbols/equations), 500–2,500 words, structured as objectives / methodology / results / conclusions / significance; the text is displayed publicly on the ION program page if accepted.** Details: `ptti-ion-venue-fit.md`, *Submission requirements*.

**Draft 4 exists for one edit, made at Bob's direction after the 2026-09-24 injector work.**
Draft 3 is retained below unchanged, as draft 2 is below that.

## What changed, and what deliberately did not

**CHANGED — the third innovative step now covers the COMBINING NETWORK, not just the
generator.** Draft 3 said "a comb generator need not be ideal" and described edge-placement
quantisation. Measured 2026-09-24: combining the comb and the pulse at a **resistive node**
puts the pulse driver's output stage inside the comb's signal path, where it is a **nonlinear**
element. Its logic state then changes both the path's loss (odd-harmonic step **+0.040 dB**,
sd 0.013–0.017 dB over 69 harmonics) and the comb's even-harmonic structure (**+7.4 dB**), and
the effect is **level-dependent** — the odd step runs +0.040 / +0.424 / +1.670 dB as the comb
is padded 13 / 23 / 33 dB, which a linear resistance cannot do. Full account:
`docs/measurements/2026-09-24-comb-asymmetry-is-slaved-to-sdp0.md`.

The clause is phrased to carry the contribution rather than the apparatus: the first artefact
is **corrected in analysis**, the second is **removed by architecture**. That distinction is
the useful part for anyone building an injector, and it is a stronger statement than a
correction.

**NOT CHANGED — no number from 2026-09-24 enters the abstract, deliberately.** The edge
asymmetry is now measured at **212 ± 20 ps** (and 235.9 ± 24.6 ps by an independent route),
but quoting it honestly requires **three** conditions: the pulse driver's logic state, the
comb attenuation, and the analysis band. Three conditions is a paper table, not an abstract
sentence, and an unconditioned version would be exactly the error corrected five times over
in the course of establishing it. The standing "no duty-error figure" decision is reinforced.

**ALREADY ABSENT — the pad sentence.** Today's work independently undermines draft 2's
*"reducing attenuation from 13 dB to 7 dB delivered 2.8 dB more comb at UHF"*: **2.8 dB for
6 dB of pad is 0.47 dB per dB, while the comb's odd family measures 10.00 and 10.06 dB per
10 dB over a 20 dB range** — exactly linear, as a pad must be. A sub-linear response means
either the declared pad was not what it said (and 7 dB is the very value later found to have
been mis-recorded for days) or that measurement was compressed. Draft 3 had already cut the
sentence for length; it should now stay cut on grounds of correctness.

## Two earlier proposals from the calibration side are STILL UNAPPLIED — Bob's call

Neither is in draft 4, because neither was in the instruction and both change the word budget.
Both are in `ptti-calibration-abstract-caleb-proposed-edits.md` (2026-09-23) with full reasoning:

1. **The external-truth result is currently missing entirely.** Draft 3 cut the WWV sentence
   along with the unsupportable **+0.12 ppb** (a single run whose antenna, pad, splitter and
   tune were never recorded). The corrected version is **+15 ppb — four independent arms on
   two receivers at two tunes agreeing to 2 ppb — against +3.9 ppm uncorrected, 260×**, with
   an explicit sentence declining the old number. *Cost ≈ 45 words.* This is the only claim in
   the paper resting on a reference this laboratory does not own, and its absence is a real
   weakness.
2. **The 22-bit tune-truncation step.** The RTL2832 programs its downconverter by integer
   division into a 22-bit register, so the achieved tune is truncated onto an `f_xtal/2²²`
   grid (6.87 Hz at 28.8 MHz), predictable from the requested frequency and the crystal alone
   and confirmed against the fitted intercept to **2.8 mHz** and **0.1 Hz** on two units. It
   appears as ~**150 ppb** of apparent clock error at 10.3 MHz, growing as 1/f to **15 ppm at
   60 kHz** — largest exactly where time signals live. *Cost ≈ 90 words.* It is a class of
   error in every direct-sampling SDR measurement of absolute frequency, not a caveat about
   our apparatus.

**Word count: draft 4 body is 674 words against draft 3's 661** — the new clause was paid for by tightening the group-delay and significance sentences, not by cutting a claim. The call's limit is still
unknown; if it caps at 300 the cuts are structural and the ADEV and group-delay paragraphs
go first.

## One systematic to settle before submission, found 2026-09-24

A duty offset δ shifts **every** odd harmonic's phase by exactly **δ/2 as a common group
delay** — for a pulse of width *T*/2 + δ the harmonic phase is −π*n*/2 − π*f_n*δ, and the
second term is a pure delay independent of harmonic number. So if the genuine δ differs
between the pulse driver's two logic states, the comb's apparent **epoch moves, locked to the
pulse's 50 % duty cycle**. Bounding it with the whole SDP0-HIGH even/odd ratio treated as duty
gives **≤ 89 ps**, and the true value is smaller. The **2.6–3.3 ns** claim therefore survives
comfortably — it is a 3 % systematic — but it sits inside the headline number and is unmeasured.
The test is cheap: compare the odd family's **phase** between the two logic states, exactly as
its amplitude was compared on 2026-09-24.

---

## Comb-and-pulse injection for absolute timestamping of over-the-air signals with software-defined radios

**Positioning and timing from broadcast signals of opportunity require the time of arrival of
a signal the receiver did not generate, on a receiver with no disciplined timebase of its
own. Our objective was to make that measurement possible on unmodified
software-defined radios, and to establish its accuracy and its limits across receivers of
widely differing grade.** We inject a GNSS-disciplined reference into the radio's antenna
path: an RF harmonic comb — CW lines at exact integer multiples of 32 kHz in that
timebase, usable through UHF — with a one-pulse-per-second marker from the same clock. The comb supplies fine phase and frequency; the pulse resolves the ambiguity cell the
comb alone leaves open.

**Three steps carry the method.** First, the references go into the **antenna
path**, so they traverse the same chain as an arriving signal and **coexist with it in the
same capture** — the reverse of the established arrangement, where the references are the
signal of interest and the radio is the instrument. Second, comb-line frequency is fitted
against harmonic number **as a straight line and the slope alone is used**: the slope gives
the sampling-clock ratio, the intercept absorbs any fixed offset in the path. Correcting a
carrier from absolute line positions instead was worse than not correcting at all — 131 Hz [⚠ CORRECTED 2026-10-02: the measurement page records 52.8 Hz corrected vs 15.5 Hz uncorrected; 131/22 lived only in a memory file — see claim-register row 'slope-not-intercept is not cosmetic'] of residual scatter against 22 Hz uncorrected over 6.2 h. Third, **the
generator need not be ideal — and the network combining the references is part of the
generator.** Edge-placement quantisation phase-modulates every harmonic, placing
**deterministic spurs** beside each line which, above a threshold frequency, displace the
strongest line and masquerade as receiver clock error; and combining the references at a
resistive node puts one driver's output stage in the other's signal path, where it is
nonlinear, so its logic state modulates the comb's harmonic structure. We show how to detect
both, that a slope fit is immune where absolute line positions are not, and that the first is
corrected in analysis while the second is removed by architecture.

**Results.** GNSS hardware timestamps against comb-and-pulse timestamps **on identical
samples** from one instrument-grade receiver agree to **2.6–3.3 ns**. A consumer receiver and
an instrument-grade receiver on **one splitter, capturing simultaneously**, agree to
**5.7 ns** on a strong carrier, degrading to 61 and 109 ns as carrier signal-to-noise falls.
Over 8 h on a digital television pilot at 518.3 MHz, corrected frequency reaches an
overlapping Allan deviation of **1.7×10⁻⁹ against 9.2×10⁻⁹** at τ = 7.7×10³ s, crossing below
uncorrected at τ ≈ 2×10³ s: correction *adds* noise at short τ and
removes drift at long τ, so this is a long-τ instrument.

**The same comb measures what limits the method.** As a matched filter within one capture it
resolves group delay across the received band with no external reference, finding **30–65 ns
of variation across 8.75 MHz, repeatable to 1–3 ns**. Two receivers with nothing in common —
one LO-free and unfiltered, one a tuned superheterodyne — return the same variation, placing
it in the RF path, not the radio. It is therefore deterministic and calibratable, cancelling
when signals are compared at equal offsets from the tuned frequency; at an arbitrary offset a
signal carries a bias of that size.

**We conclude that injected comb-and-pulse calibration recovers the absolute arrival time of
an over-the-air signal on receivers that cannot timestamp at all, to a few nanoseconds where
the carrier is strong, and that its accuracy is bounded not by the receiver's grade but by
group delay ahead of it and by carrier signal-to-noise.** The significance is
that this removes the instrument as the obstacle to timing from broadcast signals of
opportunity: VLBI's calibration comb, fibre metrology's coarse/fine ladder and GNSS
metrology's injection-plus-pulse, assembled into a chain that works on receivers providing
no timebase — so the remaining limits belong to the signals and the propagation path, the
quantities such a system should be studying. The receivers used range from a consumer USB
dongle to a USRP X310.

---

## Draft 3 (2026-09-22), retained

# PTTI abstract — draft 3 (2026-09-22)

**Draft 3 exists because the call specifies five required elements** — *"objectives,
anticipated/actual results, conclusions, any key innovative steps, and the significance of
your work"* — and draft 2 carried only one of them well. Audit:

| element | draft 2 | draft 3 |
|---|---|---|
| objectives | **absent** — opened on what we did, not what we set out to achieve | opening sentence |
| anticipated/actual results | **strong** | kept, trimmed |
| conclusions | **absent** — ended on a flat fact about receiver grades | closing paragraph |
| key innovative steps | dispersed through the prose, never identifiable as steps | named, three of them |
| significance | one buried clause | its own sentences, twice |

Positioning rules from `ptti-paper-positioning` are unchanged and still govern: lead with
the technique, never with cost; the comb is described as idealised; spur compensation is a
contribution, not an apology; consumer-grade hardware working is a closing note.

**Word limit: none** (Bob confirmed 2026-09-24 — the Call for Abstracts gives no count). So
the 817-word draft 3 stands as-is; the earlier worry about a 300-word cap is resolved and no
structural trim is forced.

---

## Comb-and-pulse injection for absolute timestamping of over-the-air signals with software-defined radios

**Positioning and timing from broadcast signals of opportunity require the time of arrival of
a signal the receiver did not generate, measured on a receiver with no disciplined timebase
of its own. Our objective was to make that measurement possible on unmodified
software-defined radios, and to establish its accuracy and its limits across receivers of
widely differing grade.** We inject a GNSS-disciplined reference into the radio's antenna
path: an RF harmonic comb — CW lines at exact integer multiples of 32 kHz in the disciplined
timebase, usable through UHF — together with a one-pulse-per-second marker from the same
clock. The comb supplies fine phase and frequency; the pulse resolves the ambiguity cell the
comb alone leaves open.

**Three steps carry the method.** First, the references are injected into the **antenna
path**, so they traverse the same chain as an arriving signal and **coexist with it in the
same capture** — the reverse of the established arrangement, in which the references are the
signal of interest and the radio is the instrument. Second, comb-line frequency is fitted
against harmonic number **as a straight line and the slope alone is used**: the slope gives
the sampling-clock ratio while the intercept absorbs any fixed offset in the path.
Correcting a carrier from absolute line positions instead was worse than not correcting it
at all — 131 Hz [see correction above: 52.8/15.5 on the page] of residual scatter against 22 Hz uncorrected over 6.2 h. Third, a comb
generator need not be ideal: quantisation of its edge placement phase-modulates every
harmonic, placing **deterministic spurs** beside each line which, above a threshold
frequency, displace the strongest line and masquerade as receiver clock error. We show how
to detect this, how to correct it, how to choose generator parameters that avoid it, and
that a slope fit is immune where absolute line positions are not.

**Results.** GNSS hardware timestamps against comb-and-pulse timestamps **on identical
samples** from one instrument-grade receiver agree to **2.6–3.3 ns**. A consumer receiver
and an instrument-grade receiver on **one splitter, capturing simultaneously**, agree to
**5.7 ns** on a strong carrier, degrading to 61 and 109 ns as carrier signal-to-noise falls.
Against external truth owing nothing to this laboratory, a comb-calibrated consumer receiver
measures the caesium-referenced WWV 10 MHz carrier to **+15 ppb** (two dongles, two tunes,
901 blocks), against +3.6 ppm uncorrected.
Over an 8 h observation of a digital television pilot at 518.3 MHz, corrected frequency
reaches an overlapping Allan deviation of **1.7×10⁻⁹ against 9.2×10⁻⁹** at τ = 7.7×10³ s,
crossing below the uncorrected value at τ ≈ 2×10³ s: correction *adds* noise at short τ and
removes drift at long τ, so this is a long-τ instrument and short-τ comparisons misrepresent
it.

**The same comb measures what limits the method.** Used as a matched filter within a single
capture, it resolves group delay across the received band with no external reference, and
finds **30–65 ns of variation across 8.75 MHz, repeatable to 1–3 ns**. Two receivers sharing
nothing — one LO-free and unfiltered, one a tuned superheterodyne — return the same
variation, placing it in the RF path rather than in either radio. It is therefore
deterministic and calibratable, and cancels when signals are compared at equal offsets from
the tuned frequency; a signal timestamped at an arbitrary offset carries a bias of that size.

**Recovering the watermark also exposes receiver behaviour that enters at the level of the
result, not the noise, and must be accounted for in the timestamping system as a whole
rather than in the receiver alone.** Correcting only for a dongle's measured sampling
frequency left several hundred ppb of apparent carrier error; most of it is the RTL2832's
22-bit DDC frequency register, whose 6.87 Hz quantisation step shifts the apparent comb-line
intercept. Because that shift is fixed in hertz its fractional-frequency cost scales
inversely with the carrier — from a few hundred ppb near 10 MHz to over two thousand near
the bottom of the HF band — and it vanishes only when the comb's fitted intercept, not its
slope alone, is applied, recovering the +15 ppb above.

**We conclude that injected comb-and-pulse calibration recovers the absolute arrival time of
an over-the-air signal on receivers that cannot timestamp at all, to a few nanoseconds where
the carrier is strong, and that its accuracy is bounded not by the receiver's grade but by
group delay in the path ahead of it and by carrier signal-to-noise.** The significance is
that this removes the instrument as the obstacle to timing from broadcast signals of
opportunity: VLBI's calibration comb, fibre metrology's coarse/fine ladder and GNSS
metrology's injection-plus-pulse, assembled into a chain that works on receivers providing
no timebase — so the remaining limits are properties of the signals and the propagation
path, which are the quantities such a system should be studying. The receivers used range
from a consumer USB dongle to a USRP X310.

---

## Draft 2 (2026-09-18), retained

# PTTI abstract — draft 2 (2026-09-18)

**Positioning** (`ptti-paper-positioning`): lead with the technique; novelty is the
*combination* of comb and pulse; accuracy across a range of SDR grade is a result and
belongs in the body with numbers; consumer-grade hardware working is a flat closing note,
never the lede. The audience is not value-shopping.

**The comb is described as idealised** (Bob, 2026-09-18): lines at exact integer multiples
of the comb frequency, no generator artefacts. Our generator's sidebands are **one sentence
of aside** — that we used an imperfect generator, characterised its artefacts and worked
around them — with the detail reserved for the full paper. The technique is not the
generator we happened to build it with.

---

## Comb-and-pulse injection for absolute timestamping of over-the-air signals with software-defined radios

We describe a receiver-calibration technique in which a GNSS-disciplined reference is
injected directly into a software-defined radio's antenna path, and report its accuracy
across receivers of differing grade. The injected signal combines two components: an RF
harmonic comb — a dense set of CW lines at exact integer multiples of 32 kHz in the
disciplined timebase, usable through UHF — and a one-pulse-per-second marker derived from
the same clock. The comb supplies fine phase and frequency; the pulse resolves the
ambiguity cell the comb alone leaves open. Andrich *et al.* have shown that an SDR can
measure sine and pulse references to 0.36 ps and 16.6 ps; there the references are the
signal of interest and the radio is the instrument. **Here the direction is reversed.** The
references are injected into the **antenna path**, where they traverse the same chain as an
arriving signal and **coexist with it in the same capture**, so that the **time of arrival
of an over-the-air signal** is recovered absolutely on a receiver that provides no
disciplined timebase of its own. That is the measurement positioning and timing from
broadcast signals of opportunity depends on.

Because injected reference and received signal traverse the same tuner, mixer and sampler,
measuring the comb in a given capture determines the receiver's instantaneous
frequency-scale error, which is then divided out of any signal in that same capture.
Fitting measured comb-line frequency against harmonic number as a straight line separates
two effects that any single-line measurement conflates: the slope yields the sampling-clock
ratio, while the intercept absorbs any fixed frequency offset in the path. **The distinction
is not cosmetic — correcting a carrier from absolute line positions rather than from the
slope was worse than not correcting it at all, 131 Hz [see correction above: 52.8/15.5 on the page] of residual scatter against 22 Hz
uncorrected over 6.2 h.** A comb generator need not be ideal. Quantisation of its edge
placement phase-modulates every harmonic, putting **deterministic spurs** beside each line
which, above a threshold frequency, displace the strongest line and masquerade as a receiver
clock error. **We show how to detect this, how to correct for it, and how to choose
generator parameters that avoid it**, and note that a fit to the slope is immune to it where
absolute line positions are not.

Accuracy was established across instrument grades under conditions that isolate the method.
Comparing GNSS hardware timestamps against comb-and-pulse timestamps **on identical samples**
from one instrument-grade receiver gives agreement of **2.6–3.3 ns**; a consumer receiver and
an instrument-grade receiver on **one splitter, capturing simultaneously**, agree to
**5.7 ns** on a strong carrier, degrading to 61 and 109 ns as carrier signal-to-noise falls —
the method requires a strong carrier and is not a low-frequency technique. Against external
truth owing nothing to this laboratory, a comb-calibrated consumer receiver measures the
caesium-referenced WWV 10 MHz carrier to **+0.12 ppb**, against +3.6 ppm uncorrected.

Over an 8 h observation of a terrestrial digital television pilot carrier at 518.3 MHz, the
corrected frequency shows an overlapping Allan deviation crossing below the uncorrected
value at τ ≈ 2×10³ s and reaching 1.7×10⁻⁹ against 9.2×10⁻⁹ at τ = 7.7×10³ s. **The
crossover is set by the ratio of the comb measurement's own noise (2.9×10⁻⁸ per block) to
the receiver oscillator's short-term stability (2.5×10⁻⁹): correction necessarily *adds*
noise until the oscillator has drifted further than the comb can resolve, so the method is a
long-τ instrument and short-τ comparisons misrepresent it.** Injection level is a two-sided
constraint: the comb carries a broadband pedestal 19–25 dB below its own lines, which at
full drive cost the weaker of two channels its data-field recovery entirely, while 30 dB of
attenuation rendered the comb unusable. **Within that window the level matters more than
expected** — reducing attenuation from 13 dB to 7 dB delivered 2.8 dB more comb at UHF,
halved the two-parameter fit residual and improved block-to-block clock scatter 3.5-fold.

The receivers used range from a consumer USB dongle to a USRP X310.

---

## Notes on this draft

**Changes from draft 1, all Survey's review:**

- **The optical-comb negation is gone.** The appositive that follows ("a dense set of CW
  lines at exact integer multiples of 32 kHz") already disambiguates completely, and opening
  on what the contribution is *not* spends the reader's first attention badly.
- **Bob's items 3 and 4 were collapsed into one sentence and are now split.** The
  range-across-grades is a *result* and sits in the body with numbers; the consumer-grade
  remark is one flat specific line at the end. Draft 1 had the only appearance of the range
  claim inside an apologetic "we note in closing that…", which simultaneously buried the
  result and inflated the aside.
- **The range claim is now cited rather than gestured at.** Survey pointed out I already had
  the measurements — `three-way-timing-comparison`, `overnight-multifrequency-run`,
  `wwv-external-truth` — and had lost track of them.
- **PN511 is dropped entirely.** Availability is Survey's result and belongs in their
  abstract; I have no comb-referenced arrival time of my own, so claiming it here would put
  the same number in two papers and invite a reviewer to ask which owns it.

**NOVELTY CLAIM RETRACTED, 2026-09-18** — the lead's literature search (`d99986a`,
`docs/reference/prior-art-comb-plus-pps-sdr-calibration.md`), verified here against
arXiv:1803.01438. "Combining comb and pulse is, to our knowledge, new" **does not survive**:
Andrich, Ihlow, Bauer, Beuster and Del Galdo (IEEE TIM 2018) use a commodity USRP N210 with
10 MHz sine + 1 PPS and reach 0.36 ps / 16.6 ps. Not citing it would read as not having
looked.

*Caveat on the review:* the quote "absolute time synchronization requires both signal types"
could **not** be confirmed from the abstract page and should not be quoted until someone has
the full text in hand. The conclusion does not depend on it.

What survives, and every qualifier is load-bearing: a comb **and** a pulse injected into the
**antenna path** of a **commodity** SDR, **coexisting in the same capture** with an
over-the-air signal, to calibrate the chain so the **external** signal's arrival time is
recovered absolutely. Independently confirmed: Andrich's radio is *"the measuring instrument
itself, not a device being calibrated"*. Also still unpublished elsewhere: the X310 DDC
group delay, +1767.2 ns at 12.5 MS/s to ±1.3 ns, which Ettus documents and declines to
quantify.

**Do not distinguish on cost class** (Bob, 2026-09-18). Andrich's own abstract calls the
N210 "off-the-shelf", and it is a sibling of our X310; arguing "commodity" or "cheap" invites
a fight over a word and is not the point even though an N210 and a dongle differ by two
orders of magnitude. **Distinguish on what is being timestamped**: comb+PPS injection gives
precise time of arrival for the over-the-air signals that PNT from broadcast signals of
opportunity needs. That is the BBG context and the real difference.

**FRAMING DECIDED (Bob, 2026-09-19): engineering assembly, not invention.** VLBI's comb,
fibre metrology's coarse/fine ladder and GNSS metrology's injection-plus-PPS, assembled into
a chain that recovers time of arrival for over-the-air signals. A weaker claim than "novel
technique" and a far more durable one, and it is what we actually did.

**Retracted from draft 2, 2026-09-18:** the "fixed local-oscillator offset ≈ −14.8 kHz that
the driver does not report", and the 28 ppm that went with it. That figure was **our own
comb's artefact**, not a receiver property — see
`2026-09-18-comb-phase-modulation-4.4kHz.md`. The *measured* consequence it illustrated
survives untouched (131 Hz against 22 Hz [⚠ CORRECTED 2026-10-02: the page's pair is 52.8 vs 15.5 Hz; the comparison survives, the numbers do not]), because that comparison is between two ways of
fitting and does not depend on what caused the contamination. Only the attribution changed,
and the passage is now stronger for it: the artefact is evidence that the slope is robust.

**Checked against the artefact, 2026-09-18** — the displacement is `k·f_m` with
`k = round(f/125 MHz)`, so it is identically absent below 62.5 MHz and cancels wherever the
slope alone is used:
- **WWV 10 MHz, +0.12 ppb** — k = 0. Unaffected.
- **8 h ADEV at 518.3 MHz** — the correction divides by the slope-derived ratio, and all
  comb lines are displaced together so the spacing is untouched. Unaffected.
- **2.6–3.3 ns and 5.7 ns cross-receiver agreements** — same comb through one splitter,
  common-mode. Unaffected.

**Standing rule:** the idealised-comb framing is safe for describing the technique. It is
**not** a licence to quote any number taken above 62.5 MHz that used absolute line positions
rather than the slope. None currently does.

**Open before submission (2026-09-18):**
- **The desense side of the 7 dB pad is NOT re-verified.** 7 dB was chosen on comb-quality
  grounds alone; whether it still leaves the weaker channel its data-field recovery — the
  constraint that ruled out full drive — has not been measured at that level. The sentence
  above deliberately claims only the comb-side result.
- **"How to choose generator parameters that avoid it" rests on a derivation plus ONE
  negative test** (12.8 kHz failing where 32 kHz worked). Enough to state the rule, not
  enough to call it demonstrated. It is the weakest sentence in the abstract.
- **The WWV +0.12 ppb / +3.6 ppm pair deserves re-derivation** on the LO-free GNSS-referenced
  BasicRX rather than the dongle it came from. k = 0 at 10 MHz so the comb artefact is
  genuinely absent, but that reasoning should not be leaned on twice.

**What this abstract still cannot claim:**

- **The two-receiver calibration floor.** The cross-transmitter differential came out
  *better* than the two-receiver one (2.449×10⁻⁹ against 5.994×10⁻⁹), which is backwards;
  the cross-transmitter figure sits below either arm, and independent arms cannot do that.
  Survey's leading hypothesis is that ch22 and ch19 are **co-sited** Chicago full-power
  transmitters, so their propagation path is largely common-mode and cancels in a
  cross-transmitter differential while being absent from a two-receiver one. That fits the
  asymmetry where the other candidates do not, and it is testable with a non-co-sited pair.
- **The 8 h ADEV curve is single-grade.** It is consumer hardware; the cross-grade agreement
  is established separately. The abstract says so rather than implying one curve covers both.

---

## Added 2026-09-22 — a parked claim that probably cannot be closed before submission

Draft 2's "what this abstract still cannot claim" says the two-receiver calibration floor
awaits a test on **a non-co-sited pair**, Survey's hypothesis being that ch22/ch19 are
co-sited Chicago full-power transmitters whose common propagation cancels in a
cross-transmitter differential.

**That test may not be available in this metro at all.** `chicago-tv-geometry-hdop` records
that Chicago's full-power TV is essentially all on two downtown towers ~2.5 km apart, that
downtown-only geometry is **singular**, and that the scattered stations supplying all
297 degrees of azimuth are the **low-power, weak (12–37 dB pilots)** ones. The pair we did
run, ch22/ch24, is on two different structures — John Hancock and Willis — but the ledger
puts those **2–3 degrees apart in azimuth from the suburbs**, close enough that one
directional antenna covers both. Different buildings, one corridor.

So "strong enough for this measurement" and "genuinely non-co-sited" are close to mutually
exclusive here, and a weak suburban partner may not deliver the differential at all.

**Consequence for the abstract: do not promise the test.** The current wording parks the
claim without promising it, which remains correct and should not be strengthened. If the
co-siting question is to be answered before submission it needs a deliberate experiment with
a suburban station *and* a directional antenna — a different measurement with a different
antenna requirement, not a longer run of the existing one.

## Added 2026-09-22 — the group delay paragraph is new and rests on one day's data

The 30–65 ns / 8.75 MHz figure comes from `2026-09-22-rx-group-delay-vs-frequency.md`,
measured today. It is well controlled — two front ends with nothing in common agree, the
comb-off control is clean, repeatability is 1–3 ns — but it is **one day, one bench, one
antenna installation**. The claim in the abstract is deliberately limited to what that
supports: the effect exists, it is in the path rather than the radio, and it is
deterministic. It does **not** yet support a general statement about SDR front ends.

A direct periodicity test, which would identify a reflection and name its distance, came out
**inconclusive** and is recorded as such: the strongest period landed at exactly the Nyquist
limit of the sweep step, an unresolved artifact rather than a detection.

---

## Added 2026-09-22 — two corrections from Caleb, both accepted, one of them mine

### The crossover MECHANISM is withdrawn; the crossover itself is not

Draft 3 said the τ ≈ 2×10³ s crossover was *"set by the ratio of the comb measurement's own
noise (2.9×10⁻⁸ per block) to the receiver oscillator's short-term stability (2.5×10⁻⁹)."*
**That attribution is wrong and the sentence is now cut.** 2.9×10⁻⁸ is the comb estimate's
**output scatter**, not the estimator's noise — and `2026-09-21-comb-estimator-noise-by-
split-half.md` establishes that r = 0.979 against the dongle's true wander, so **~96% of
that scatter is the quantity being measured, not error.** The estimator's own noise,
measured by differencing two grids on disjoint halves of one capture so no reference is in
the loop, is **~7× smaller**.

This is the `scatter-in-an-output-is-not-instrument-noise` rule, which is in CLAUDE.md
because this project keeps making it. I wrote the sentence anyway, three days after the rule
went in. Caleb caught it with the rule itself.

**But the repair is NOT to substitute the smaller number, and this is the part worth
keeping.** The τ ≈ 2×10³ s crossover is a **measured feature of the 8 h ADEV curves**, not a
prediction. A noise term ~7× smaller predicts a crossover **much earlier** than the one
observed. So the corrected mechanism does not fit the measurement either, and the honest
state is: **the crossover is measured, its mechanism is unexplained, and the abstract now
describes it without claiming a cause.** Plugging in the better number would have replaced a
wrong explanation with a different wrong explanation that happened to cite a good
measurement.

*(Distinct from the crossover in `2026-09-21-comb-referencing-crosses-over-with-block-
length.md`, which is a crossover in BLOCK LENGTH — between 0.22 s and 3.5 s, and explicitly
unmeasured. Two different quantities, easily conflated, and they must not be cited for each
other.)*

### The WWV external-truth number needs a stated condition, and possibly re-derivation

Caleb reports the same measurement now reading **+279.90 ppb (n=460)** and **+280.19 ±
0.30 ppb (n=94)** against the abstract's **+0.12 ppb** — roughly 900σ apart on the old
result's own SEM. The configurations differ in tune frequency, and **both known grid traps
fire in the new one and neither fires in the old.** Verified arithmetically:

| | 10.3 MHz (gave +0.12 ppb) | 9.984 MHz (gives +280 ppb) |
|---|---|---|
| tune ÷ 32 kHz | 321.875 — **off-line** | **312.000 — exactly ON a comb line** |
| WWV offset from tune | −9.375 spacings | +0.5000 spacings |

**CORRECTED 2026-09-22, same day: only ONE mechanism differs, not two.** I first wrote that
both known grid traps fire at 9.984 MHz. That is wrong, and it overstated Caleb's own
hypothesis back at him. The half-spacing degeneracy is a property of where **BAND CENTRE**
sits on the grid, not where the carrier sits — `wwvrun`'s own measured table is explicit
(tune 10.0000 MHz, 0.500 of a spacing: discriminant −24.4 dB, 0 lines, FAILS; tune
10.0160 MHz, 0.000: +21.7 dB, 63 lines). At 9.984 MHz band centre sits at **0.000 of a
spacing — the documented GOOD case, which is exactly why `tune_for` rounds to a comb line.**
The carrier then sitting half a spacing away is the intended, documented consequence and
costs nothing; `tune_for`'s comment says so. 10.3 MHz gives 0.875, also clear of 0.500.

**So the two configurations differ in exactly one respect: whether the dongle's DC offset
spike lands on comb line k = 0**, the line `clock_ratio` takes `n_ref` from. Caleb had this
right and I added a second mechanism that is not there. Caleb's per-line data shows it: k = 0 sat 8 Hz off
the local trend at SNR 51.7 dB against 59–62 dB for its neighbours — a centre line *weaker*
than its neighbours and displaced is a DC spike, not a comb line.

Caleb is right to flag rather than claim: a centre point has near-zero leverage on a fitted
slope, so this need not bias the ratio much. **Until it is resolved the abstract must carry
the tune condition with the number**, and if 10.3 MHz does not reproduce +0.12 ppb the
figure cannot be published as it stands.

**One coupling neither of us should miss: the split-half estimator-noise measurement above
was itself taken at 9.984 MHz**, the suspect configuration. It is probably robust — the DC
spike is at the same frequency in both halves and cancels in the difference — but that is an
argument, not a check, and it should be stated wherever that 7× is cited.

---

## Added 2026-09-24 — draft 3 edits (Bob-authorised)

Two changes Bob approved, plus the term:

- **WWV result is +15 ppb, not +0.12.** Draft 3's trim had dropped the WWV external-truth
  line entirely; it is restored as the *full-model* number — +15 ppb across two dongles
  (BBG0, BBG2), two tunes, 901 blocks (`2026-09-23-dongle-tune-dependence-is-the-intercept`).
  The +0.12 ppb from 2026-09-11 is **not** cited: it cannot be reproduced on today's chain
  and its run recorded no antenna, pad, splitter, or tune.
- **The DDC finding is stated as a system-level limit, not a receiver quirk**, per Bob:
  *"skip the configuration examples — they detract from the larger point about the
  timestamping system as a whole."* So no direct-vs-mixer / which-ADC-input list; the point
  is that watermark recovery exposes behaviour entering at result-level. Wording follows
  Bob's: several hundred ppb when correcting only for the measured sampling frequency, most
  of it the 22-bit DDC register's 6.87 Hz step shifting the comb intercept.
- **ppb given as a band-scaled range, not two points** (Bob): a few hundred ppb near 10 MHz
  to over two thousand near 2.5 MHz, from the fixed 6.87 Hz step scaling as 1/f_carrier
  (max per carrier: 687 ppb at 10 MHz, 2747 at 2.5, 275 at 25). Measured at 10 MHz,
  scale-only: +172 to +282 ppb across tunes — consistent with a partial-step residual.
- **Term: "timing watermark"** for the injected composite (`timing-watermark-term.md`).

**Length:** the two additions are ~110 words; draft 3 was ~657, so it is back near 770 and
the injection-level detail (flagged unverified below) should be the cut that pays for it.

## Added 2026-09-24 — sideband reach: a full-paper point, NOT an abstract edit

Survey established (VOR comb-coincidence, `2026-09-24-vor-112-is-the-comb`) that the comb's
SYSTIM PM sidebands contaminate out to **±16 kHz from every line** (the half-spacing), 5.5×
the line clearance, and amended the ledger's ATSC immunity margin accordingly. I said I'd
widen the abstract's spur sentence to match — but on checking, **the abstract body makes no
clearance or immunity claim to amend.** Its only "immune" is *a slope fit is immune to the
spur where absolute line positions are not* — the comb's effect on its OWN clock estimate,
which is correct and unchanged. The ±16 kHz reach is about the comb spoiling *other* carriers
(survey/ledger territory), not about calibrating the receiver (this abstract's subject).

So no body edit. **The point is captured here for the full paper's "how to choose generator
parameters" section**, where avoiding the SoOP carrier you intend to timestamp — keeping it
clear of the sideband family, not merely the lines — is a real design consideration worth
stating at length. Forcing it into the abstract would add tangential content to a piece that
is already at 817 words with no length pressure to justify padding.
