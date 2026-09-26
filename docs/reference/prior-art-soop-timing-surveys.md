# Prior art: surveying signals of opportunity for timing

**2026-09-19.** Companion to [the common-view lineage](prior-art-lineage.md), which covers time
transfer *methods*. This covers the separate question: **has anyone surveyed what signals are out
there and how good each is for time?**

**The genre exists. A cross-band comparison at carrier-phase precision does not.**

## The closest work

### Winter, Morrison & Sokolova (NTNU / SINTEF), Sensors 24(1):213, Dec 2023

*"Analysis of 5G and LTE Signals for Opportunistic Navigation and Time Holdover."* This is the
same *kind* of study we are doing, executed well, on one signal family:

- over-the-air phase stability measured against a local atomic clock and differentially;
- **modified Allan deviation** against averaging time, so noise type is separated by timescale;
- finding that instability is *"highly variable and dependent on the implementation choices of
  the operator"*, best near **τ ≈ 0.01 s**;
- and a result worth copying the honesty of: the pair with the **worse peak-to-peak** variation
  was **more stable at most timescales** than the visually steadier pair.

**Scope: cellular only.** No broadcast, no LF, no cross-family comparison.

### "Analysis and Evaluation of Broadcast Timing and Monitoring Performance", *Electronics* 15(7):1374

Comparative across broadcast families, and the numbers locate it precisely:

| source | accuracy quoted |
|---|---|
| LF timecode (BPC) | ~**1 ms**, wide coverage |
| FM broadcast time (FMBT) | **sub-ms**, mean deviation < 500 µs over long-term monitoring |
| eLoran | **sub-ms**, high-power dedicated transmitters |
| HDTV (NIST) | **< 10 ps** at τ > 100 s — *co-located nodes*, i.e. a residual noise floor |

> **These are timecode results, not carrier-phase results.** Sub-millisecond is what you get
> decoding a time *message*. Our survey measures **carrier and pilot phase** — ATSC pilots at
> **TDEV 0.275 ns @ 1 s**, FM differential at 13 ns @ 1 s, AM ADEV 3×10⁻⁹–2×10⁻⁸. **Six orders of
> magnitude apart, and a different observable.** The one carrier-phase figure in that table
> (NIST's 10 ps) is a co-located noise floor rather than an operational link.

### Pollastri 2024, *SDR Common View on Generic Signals* (arXiv:2406.13596)

Deliberately **signal-agnostic** — any signal of sufficient bandwidth *"regardless of its content
and modulation"*, reaching tens of ns. **It is the opposite of a survey**: it avoids needing to
know which signals are good. Useful to cite precisely for that contrast.

### Already in our record

Tolman 1967, Boehm 2009, Lombardi 2010/2022, Tarasov 2023, Rosum — all in
[prior-art-lineage](prior-art-lineage.md). All are **methods on a chosen signal**, not surveys of
the choice.

## What is left for us

Not "nobody has surveyed signals of opportunity." The defensible statement is narrower:

> **A cross-band comparative survey of one metro's signals — VHF/UHF television, FM, AM, LF time
> stations, weather radio, aeronautical beacons, cellular — measured with one methodology at
> carrier-phase precision, and reporting which sources share references and which do not.**

Three elements carry it, and each is something the literature above does not do:

1. **Cross-band with one method.** Winter does cellular; *Electronics* compares families at
   timecode accuracy from published specifications rather than one measurement campaign.
2. **Carrier phase, not timecode.** Different observable, ~10⁶ better, and it is the observable
   that makes an ambiguity ladder possible at all.
3. **Reference independence measured, not assumed.** Our repeated finding that co-sited or
   same-operator transmitters do **not** share a reference (six Chicago FM stations, 7 ppm
   spread; ch9/ch10 2.9 ppb apart but independent) is the kind of negative result a methods paper
   has no reason to produce, and it changes what a network can assume.

## The third element: pitfalls, framed for the reader rather than for us

**Bob's framing, 2026-09-19, and it is the right one for a paper:** *"pitfalls" is better than
"retractions" — others considering similar survey work want to know where not to step, which is
different from describing how we misstepped.*

The distinction is between two different objects:

| | object | job | audience |
|---|---|---|---|
| **retraction** | *our record* — "we said X, X was wrong" | lets someone audit our reliability | anyone checking our claims |
| **pitfall** | *the domain* — "method M fails under condition C" | saves a stranger three days | anyone about to do this work |

Same underlying event, different useful content. *"We retracted the 3 MHz bandwidth cliff"* is
only interesting if you care about us. *"A brick-wall spectral mask suppresses correlation peak
height and manufactures an apparent bandwidth cliff — taper it"* is actionable without knowing we
exist.

**Both framings stay, in different places.** The repo keeps retractions as retractions — that is
the standing convention here and it exists because a record showing only survivors would
overstate how much confidence the survivors deserve. The paper carries the same material as
pitfalls.

> **What keeps the pitfall framing honest:** say which ones we walked into. Not at length — but
> "we lost three days to this" is evidence that the warning is real, and a list of pitfalls
> presented as foresight reads as though we knew all along. **The specific misstep is often what
> makes the warning land**: "a control with no sensitivity is not a control" is abstract advice,
> while "our control read −0.07 dB where the signal was plainly present, because a 13.7 ppm duty
> error had put the control positions level with the signal positions" is a measurement.

### Candidate list, survey-relevant, in rough order of how much time each cost

| pitfall | the trap |
|---|---|
| **Brick-wall spectral masks** | destabilise peak *position* and suppress peak *height*, manufacturing a bandwidth cliff that is not there. Taper (Tukey). |
| **Wideband power ≠ occupancy** | it measures **antenna response**. One channel read lowest of all while carrying a 37.5 dB pilot. |
| **Co-siting does not imply a shared reference** | measured repeatedly — six FM transmitters spanning 7 ppm; two TV channels 2.9 ppb apart and independent. Assuming otherwise changes what a network can do. |
| **Retuning is not free** | it can wedge the receiver, and an off-by-one in a retune loop corrupts a whole sweep silently. Prefer wide slices; check each channel against the previous. |
| **Use the actual LO, not the requested one** | they differ, and the difference lands directly in every absolute frequency. |
| **FM channel power is programme material** | ~10 dB of scatter. Use the 19 kHz pilot. |
| **Outlier-driven estimators** | ours returned 3.6 / 9.5 / 18.2 / 33.9 / 110 ns on one signal and *improved as bandwidth was removed* — physically backwards, and the tell. Rejecting fit, and MAD beside rms. |
| **MAD cannot see a tail** | robustness is the point of it, so it is blind by construction to exactly the question you may be asking. |
| **A control with no sensitivity is not a control** | state the detection floor, or "it did not move" means nothing. |
| **Name noise types from the TDEV slope** | not from lag-1 autocorrelation. |
| **Interleave every condition** | a sequential sweep attributes drift to whatever was being swept. A hardware swap does not *look* like a swept condition, which is how we missed it after writing the rule down. |
| **Check the reference is selected** | a receiver ran on its internal TCXO at +1.35 ppm while its lock indicator read true in both states. |
| **A confidence mark protects the predicate, not the SUBJECT** | we hedged a mechanism as "recalled, not sourced" and told a colleague not to rely on it — and it was about **a different receiver**. Hedging calibrates how sure you are of a proposition; it does nothing about whether the subject is the instrument in front of you, and the hedge *feels* like diligence. The disqualifying fact (that receiver has no LNA and no filter bank) was already written in three places. **When a mechanism comes from a different instrument than the data, name the instrument out loud** — naming the subject does what hedging the predicate cannot. |
| **A real pattern plus the nearest available mechanism** | three times in one afternoon, by two people: a striking correlation gets attached to whatever mechanism is at hand, and the correlation's reality is then read as support for the mechanism. `r = −0.844` between a statistic and drive was real; second-order distortion was not the cause, and a multi-tune control showed the proposed mechanism **absent at the drive where it was needed**. State the correlation and the mechanism as separate claims needing separate evidence. |
| **A stability-ranked survey is selectively blind to what matters** | the ranking criterion and the artefact signature are the same thing — coherence with the receiver's own reference — so a spurious internal carrier does not merely intrude, **it ranks well**, and the headline entries are the least verified. One level up from "a quantity optimised by the signal vanishing is not a quality metric": here the quantity is optimised by the signal *being the instrument*. A terminated-input control is part of the ranking method, not hygiene appended to it. |
| **Fading is a free liveness test, and it needs no extra capture** | an off-air HF carrier fades; an internal feature does not. Our strongest-looking 20 MHz row was the **flattest band in the run** (sd 0.50 dB over 68 min) and grouped with the non-detections, while a signal 8.8 dB *stronger* was 3.7× more variable — an ordering measurement noise cannot produce. The answer was in the SNR column from the first hour. Unlike a terminated control, which costs a session, this costs a column you already have. |
| **A unit error inside a threshold is invisible, because the threshold still returns a number** | a power-law exponent applied to a **magnitude** spectrum is double the dB it looks like: `10**(25/10)` is a 50 dB gate, which silently excluded a 41 dB line and returned a clean-looking empty result. (Caleb's instance; the shape is general.) |
| **Interleaving two conditions is not enough — their PERIODS must be coprime** | a blank-channel cadence of every 4th cycle against a gain A/B alternating every cycle has `gcd(4,2) = 2`, so **every blank landed on the same gain arm** — 30 in one cell, **0 in the other**, in a design that looks interleaved on paper. A whole cell of the matrix was missing. Found by *simulating the schedule and printing the cell counts*, not by reasoning about it: the cheap form of "ask which branch never runs", applied to a design instead of to code. Generalises to any two cadences — capture period against comb epoch, gain A/B against a retune loop, a blank against a state. |
| **The statistic must match the question** | *peak* answers "did anything clip"; *RMS* answers "what is the level"; each is useless for the other. Judging a gain-linearity test by ADC **peak** — an extreme-value statistic — made 8-VSB's peak-to-average ratio read 0.0204 and 0.0398 at the *same gain on identical captures*, and manufactured a confident 2.86 dB "front-end compression" that was 0.18 dB on RMS. The trap is that the wrong tool was already in the record, correctly, for the *clipping* check: **a right tool reached from the record ends up on the wrong question.** |
| **An argument may question an ATTRIBUTION; it must not overturn a DETECTION** | (Caleb's form, sharper than the one this entry first carried.) A claim usually bundles two things — *what was observed* and *what it is therefore caused by* — and an argument is the right instrument for the second and the wrong one for the first. Ours bundled "comb present on the antenna, absent on the injector's input as tested" with "therefore the topology is contradicted". A plausibility objection (radiated pickup explains the antenna half with no rewire) was correctly aimed at the attribution and wrongly at the detection; the retraction then moved **both**, and a four-input measurement landed on the abandoned side, 70 dB below the retraction's own expectation. **The original claim was closer to right than its retraction.** Separate the two before correcting either, and mark a retraction provisional when it rests on inference rather than observation. |
| **A difference of MEANS needs the SEM, not the per-block sd** | we called two halves of a run "agreeing to 0.081 ppb, well inside their own scatter" — comparing a difference of means against a *per-block* scatter of 0.18 ppb. With n = 46 and 11 the SEMs are 0.027 and 0.053, so the SEM of the difference is **0.059** and the observed 0.081 is **1.4 σ**: consistent with no step, which was the right conclusion, but *not* "well inside". **The honest form is a bound, not a null** — any step is below **0.12 ppb at 2 σ**. The per-block sd answers "how much does one block wander" and the question asked was "did the mean move", which has a different denominator. Same family as scatter-in-an-output-not-being-instrument-noise. |
| **A well-established fact about one END of a chain does not transfer through an unknown MIDDLE — and the better the fact, the more it invites the transfer** | we proposed cross-checking a comb's level at 162 MHz against its level at 2 MHz via its known 1/f envelope — which is flat to 0.35 dB over 11:1 *at the generator*. Carrying it between receivers requires dividing out the **path**, and the path was precisely the hypothesis under test: circular in the same way as gating on the statistic being measured. dBFS is also not comparable across receivers with different gain ranges, and a detector score (on-grid minus mid-grid) is not a level at all. **And this is what made it seductive: the 1/f envelope IS well measured, and being right about the generator is what made it feel safe to apply at the receiver.** **The well-posed version tests SHAPE, not magnitude**: a conducted path preserves the source envelope times a flat loss, while a radiated one multiplies by coupling × antenna response, which cannot be flat over an octave — so line levels at three or four tunes discriminate the two with no cross-receiver calibration and no absolute reference. |
| **A hedge on the WRONG AXIS is worse than no hedge** | it discharges the impulse to check. Twice in one day a claim carried an *accurate* qualifier attached to the wrong parameter: a mechanism marked "recalled, not sourced" whose real defect was that it described **a different receiver**, and a number marked "taking the pessimistic value" whose real defect was that it was **measured on a different chain**. In both the hedge was true, and in both it made the author feel careful about the magnitude while the subject was wrong. Hedge the thing that can actually be wrong — usually the subject, not the size. |
| **A floor measured on another chain is a BOUND, not a correction** | a discrete-spur background of 11–14 dB above the noise median is a real measurement — of *that* receiver, at *that* gain, with *that* injector driving *that* combiner, where the spur forest is substantially the bench's own. Applying it to a different receiver on an antenna produces a number that looks like a corrected result and is an upper bound on a hypothetical. Use it to *motivate* measuring your own blank, never to restate your own margins. Same family as a confidence mark protecting the predicate rather than the subject, with a number in place of a mechanism. |
| **Whether to turn a signal UP or DOWN depends on the measurand, not the signal** | *is the thing I am measuring a ratio WITHIN this signal, or a ratio BETWEEN this signal and another one?* A small feature of a large signal — a parity split, a distortion ratio, a sideband — must be measured at the **highest** level the converter will take, because any fixed-scale nonlinearity contributes to that ratio with a relative size that **grows as the signal shrinks** (measured: ratio ∝ level^−1.69, crossover just above 13 dB of pad). A signal acting as **interference** to something else must be padded **down**. The same pad request is right or wrong depending on which job is being done, and one sentence of guidance cannot tell you which. |
| **Evaluate every column you bothered to record** | three times in one day the answer was already in a logged column nobody read — ADC headroom twice, SNR variance once. Recording an operating point and never evaluating it is worse than not recording it, because the code *looks* like it is checking. |
| **A conclusion that outlives all its evidence** | one claim kept its verdict through three complete replacements of the data supporting it before failing. That pattern is itself the warning: a claim surviving while every supporting measurement is replaced is not being confirmed, it is being **protected**, because only one outcome was ever treated as falsifying. Enumerate the legs periodically and ask which still stand. |

That list is the part of a survey paper most likely to be cited, because it is the part that
transfers to a different city and a different receiver.
