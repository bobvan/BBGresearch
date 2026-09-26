# Comb reach at UHF: the deficit was mis-sized, and two levers remain

> ## ⚠ READ THIS FIRST — 2026-09-17
>
> **The premise of this document is withdrawn. There was no ~24 dB UHF deficit.**
>
> It was built on the odd-versus-even comb control, which is invalid: the comb's measured
> line spacing is 32 kHz, not 64 kHz, so both harmonic sets are real comb lines and the
> statistic compared two populations rather than signal against an empty control.
> `even/odd = |tan(π·n·e)|` is unbounded, and ~14 ppm of duty error accounts for everything
> observed. Re-measured with **on-grid versus mid-grid** — empty for any duty cycle — through
> the **same 30 dB pad**, on BBG0, three captures per point, all grid fits passing:
>
> | tuner gain | 521 MHz | 545 MHz |
> |---|---|---|
> | 22.9 dB | +15.73 | +13.18 |
> | 40.2 dB | **+19.74** | **+16.75** |
>
> where the original reported −0.12 / −0.14 / −0.18 dB at 20 / 30 / 40 dB gain. **The same
> configuration, with a control that works, gives the opposite answer.**
>
> ### Addendum 2026-09-24 — the *explanation* above is withdrawn; the verdict is not
>
> Caleb reports that with SDP0 disarmed the even/odd split is **flat at +30.2…+34.7 dB across
> n = 63–625** at the 33 dB pad, where `|tan(π·n·e)|` requires a **19.9 dB fall**. So the split
> does not measure duty error, and the "~14 ppm" above was never a measurement — it was a
> parameter fitted to make a broken statistic come out right.
>
> **The even family has a second contributor, and it CANCELS rather than adds.** My first
> reconciliation here proposed a constant floor *relative to* the odd family; Caleb's pad sweep
> refutes that within a day, and the refutation is parameter-free. At 2 MHz (n = 63), PPS armed:
>
> | comb pad | split |
> |---|---|
> | 13 dB | +48.55 |
> | 23 dB | **+49.86** |
> | 33 dB | +38.93 |
>
> A comb-proportional even family gives a split **constant** in pad. A fixed-absolute one gives
> a fall of **1 dB per dB**. Any positive mixture of the two lies between, and is **monotonically
> decreasing** — padding can only make a fixed contribution *relatively* larger. **The 13 → 23
> step goes up by 1.31 dB**, against a bracket drift of 0.23. No additive mixture can do that.
>
> Subtraction can. With `E = |C·t_n + F·e^{jφ}|`, padding drives the comb-proportional term down
> *toward* the fixed one, `E` collapses faster than the odd family, and the split **rises** — to a
> maximum at `C·t_n = F`, beyond which `E → F` and the split falls 1 dB/dB. That is the measured
> shape, and it requires cancellation.
>
> **The prediction, which is the part worth testing:** the split is **non-monotonic in pad, with a
> maximum near 21–23 dB** at 2 MHz. Every additive model is monotonic, so one intermediate point
> separates them. *Confidence: derived.* ⚠ Three points and three parameters is an **exact solve
> with zero degrees of freedom**, not a fit — the 0.006 dB residual is arithmetic, not agreement.
>
> **And the two-component model is ALREADY over-constrained by data in hand.** Caleb's SDP0
> toggle at the same band and pad shows the 1 Hz PPS *suppressing* the evens by **5.39 dB**
> (+49.21 armed vs +43.82 with SDP0 NONE) — which independently confirms cancellation, since an
> independent contributor could only add. But the achievable suppression is capped by the phase
> alone at `−10·log₁₀(1 − cos²φ)`, so 5.39 dB **requires φ ≥ 147.5°**, while the pad sweep gives
> **139.6°**, whose ceiling is 3.77 dB. **The mechanism is supported by two independent routes;
> the two-component model is not, and these numbers must not be used as a calibration.**
>
> **What survives for a reader, and it is the operational form:** the even/odd statistic has a
> second contributor whose *relative* level depends on the comb pad and on SDP0's state. A flat
> reading is the expected outcome at high pad — and near the cancellation pad the statistic is
> hypersensitive to everything else, so a duty error derived anywhere near it is meaningless.
> **Anyone re-deriving duty error from the split below ~20 MHz is measuring the other contributor.**
>
> ### The n axis is the better experiment, and it buries the two-component model
>
> Caleb's improvement, same day: **the pad is not the only axis through the crossing.** `u = C·tₙ/F`
> scales with the pad through `C` *and* with the tune through `tₙ`, and the tune is free,
> software-only, same-session, and — unlike a pad — **confirmable against the request**. Sweeping
> n at fixed pad walks the same ratio through the same cancellation. At pad 13, PPS armed:
>
> | n | RF | split | reps |
> |---|---|---|---|
> | 63 | 2.00 MHz | +47.94 | spread 0.30 |
> | **79** | **2.50 MHz** | **+51.05** | spread 0.05 — **maximum** |
> | 93 | 3.00 | +49.85 | |
> | 109 | 3.50 | +48.74 | |
> | 157 … 875 | | +46.44 … +32.13 | monotone fall |
>
> **This kills additive models on a second axis**, parameter-free: raising n raises `tₙ`, so an
> additive denominator `C·tₙ + F` can only grow and the split can only fall. A +3.11 dB rise
> against 0.05–0.30 dB repeatability is not available to any positive mixture. It also resolves
> the standing "2 MHz anomaly" — that point is the far side of the crossing, not its own effect.
>
> **But it contradicts the two-component model quantitatively, and that is the useful part.** The
> two axes do not peak in the same place, which is a hard link rather than a free parameter:
>
> | axis | what moves | maximum at |
> |---|---|---|
> | pad | `u` alone | `u = 1` |
> | n | `u` and `tₙ` together | `u = −cos φ` |
>
> since `d(split)/d(ln tₙ) = −(20/ln10)·u(u+c)/(u²+1+2uc)`. The pad solve puts n = 63 at `u = 3.26`,
> above both, so the model requires the n-sweep to **fall monotonically** from n = 63. It rises:
> −2.37 dB predicted against +3.11 measured, **wrong sign and 5.5 dB out**. And in the same sweep
> the far tail falls only 15.81 dB where duty alone requires 22.90 — *shallower* than duty, which
> is the **additive** signature. One sweep showing cancellation at low n and addition at high n is
> not one second contributor.
>
> **Three independent strains, all from data taken before the model existed:**
>
> 1. the SDP0 toggle needs `φ ≥ 147.5°`; the pad sweep gives 139.6°;
> 2. the toggle's suppression **grows with pad** (5.39 dB at 13, 9.18 dB at 33) where a fixed phase
>    caps it at one value;
> 3. the n-sweep peaks on the wrong side of the pad solve's `u`, with a tail shallower than duty.
>
> **The two-component model is dead as a quantitative description.** What survives every strain is
> the shape — **subtraction is required, and the statistic is non-monotonic in whatever scales the
> comb** — because that needs only the crossing to exist. The most likely reading is more than two
> contributors, or an `F` with structure: the PPS is a 1 Hz harmonic family whose own level varies
> across the span and is therefore not "fixed" in the sense the model assumes.
>
> **Consequence for anyone using the statistic:** the crossing moves with the pad, so **there is no
> single safe tune — and possibly no single crossing.** The hazard is a function of exactly the
> configuration nobody was recording.

> ### Both models are now dead, and about half the even power is made in the RECEIVER
>
> Caleb's headroom-corrected n-sweep (comb pad 13, PPS armed, receiver ATT −10 dB so every point
> is under 0.22 ADC peak, two interleaved passes) settles it against **both** models:
>
> | n | mean split | within-tune spread |
> |---|---|---|
> | 63 | +52.39 | 1.03 |
> | 71 | +52.98 | 0.10 |
> | **81** | **+49.44** | 0.19 — **a DIP** |
> | 91 | +51.52 | 0.03 |
> | 107 | +50.54 | 1.65 |
>
> **Additive dies on non-monotonicity; cancellation dies on the sign.** `|t + v·e^{jφ}|² =
> t² + v² + 2tv·cos φ` is a **parabola in t opening upward** — it has a minimum and no interior
> maximum, so the two-component model can make the split *peak* and can never make it *dip*.
> A dip at n=81 is outside its reach. Two symmetric refutations, neither needing a fit.
>
> ⚠ **The scatter is NOT the hypersensitivity effect predicted above, and should not be cited as
> it.** Hypersensitivity at a crossing predicts maximum scatter *at* the crossing; the scatter is
> **tightest there** (0.19) and largest at the two **endpoints** (1.03, 1.65). n=107 is 3.42 MHz at
> the edge of the tropical broadcast band and n=63 is 2.00 MHz — both sit near strong,
> time-varying broadcasters where delivered power swings hugely, and the middle tunes do not. A
> night-versus-day repeat separates the two readings. The prediction may still hold; **this is not
> evidence for it.** Likewise the "4.5 dB spread at one tune" across three runs spans **two known
> changes** — a pad-handling event (+1.3) and the ATT step (+3.1) — so it is two confounds, not an
> unstable observable. Real within-session repeatability is 0.03–0.19 dB at the stable tunes.
>
> **The ATT step is the most informative number in the sequence, and it was incidental.** ATT sits
> in the **receiver**, downstream of the injector:
>
> | where the even content arises | what 10 dB of ATT does to the split |
> |---|---|
> | injected with the comb | scales odd and even alike → **unchanged** |
> | generated in the receiver (2nd order) | evens fall 2 dB/dB, odds 1 dB/dB → **rises ~10 dB** |
>
> Measured **+3.1 dB for 10 dB**. Solving `−10log₁₀[(1−α) + 0.1α] = 3.1` gives **α ≈ 0.57 — roughly
> half the even POWER is made inside the receiver and was never a property of the comb.** If that
> survives, it **supersedes** the duty-error discussion rather than refining it: the statistic was
> never measuring the injector. It also accounts for every loose end at once — why `F` is not
> fixed, why the suppression grows with pad, why compression mattered so much, and why the
> n-structure is not a single crossing. *Confidence: derived, from one incidental step.*
>
> **The experiment, registered:** sweep **ATT at fixed tune and fixed pad** (0/−10/−20/−30 dB) at
> n=91 and n=71, the tunes with 0.03–0.10 dB repeats. Split should **rise ~3 dB per 10 dB** if
> α ≈ 0.57, and be **flat** if the even family is purely injected. **Flat is the falsifying
> outcome.** Its virtue is separating two axes we had been conflating: **pad** changes the injected
> ratio *and* the receiver drive; **ATT** changes the receiver drive *only*. Which means the
> low-pad sign test proposed earlier was confounded from the start — reducing the comb pad raises
> receiver drive nonlinearly — and is only interpretable after the ATT sweep.

> ### ⚠ RETRACTION 2026-09-24 — "additive models are excluded" is withdrawn. All three legs failed.
>
> Everything above argues that additive models die on non-monotonicity. **Audited at the end of
> the day, none of the three pieces of evidence for that survives**, and both agents kept
> asserting the conclusion while its support eroded underneath.
>
> | leg | value | status |
> |---|---|---|
> | pad sweep 13→23 rise | +1.31 dB | **DEAD** — that sweep refits pads at every step, and the measured pad-*handling* artefact is +1.3…+2.5 dB at the same tune. Same size; inseparable. |
> | n = 63 → 79 rise | +3.11 dB | **DEAD** — compression; at clean headroom the pair is +0.60 dB against a 1.03 dB spread. |
> | n = 81 → 91 rise | +2.08 dB | **DEAD** — see below. |
>
> **The third leg falls to Caleb's own α(n) result combined with the ADC column both of us
> reported and neither used.** In the clean sweep, delivered power varies **6.6 dB** across the
> tunes because of the antenna:
>
> | n | split | ADC peak | drive vs n=71 |
> |---|---|---|---|
> | 63 | 52.38 | 0.107 | +0.5 dB |
> | 71 | **52.98** | **0.101** | 0.0 |
> | 81 | **49.44** | **0.215** | **+6.6** ← the dip |
> | 91 | 51.52 | 0.215 | +6.6 |
> | 107 | 50.53 | 0.192 | +5.6 |
>
> `r(split, drive) = −0.84`, slope −0.36 dB per dB. A receiver-made even term grows as drive²
> while the odd comb lines grow as drive¹, so **the split falls wherever the antenna delivers
> more — with no comb physics at all.** The two lowest-drive tunes carry the two highest splits,
> and **the dip sits exactly where drive doubles (0.101 → 0.215).**
>
> The exclusion argument assumed the even family's only n-dependence runs through `tₙ`. Once part
> of it is drive-dependent and drive varies with n, **an additive model is non-monotonic too.**
> α ≠ 0 at low n is measured, not hypothesised: Caleb's ATT envelope reads **flat to 0.54 dB
> across 24.4 dB of drive at n=313** while n=63 moves +3.12 dB for 10 dB, so α is a function of n.
>
> **This does not make additive models right** — it makes them not excluded, which is a different
> and weaker statement than either agent had been writing.
>
> **The discriminator, one extra pass:** repeat the n-sweep at a *second* ATT. If the n-structure
> is drive-driven its **shape** changes with ATT; if it is comb physics the shape is
> **ATT-invariant** and only the level moves.
>
> **And the limit this puts on the statistic is the durable result.** α depends on drive, and drive
> depends on the antenna's response at that tune, so **α is a property of the (receiver, antenna,
> tune, level) tuple — not of the receiver.** A receiver-made-fraction measurement therefore does
> not transfer across antennas, let alone across receivers. **No existing even/odd number in this
> repo has one**, including the 14 and 238 ppm figures, which came off a BasicRX and a dongle at
> unrecorded operating points.
>
> **Drive explains the structure BETTER than n does** (Caleb, from the raw columns):
> `r(split, drive) = −0.844` against `r(split, log n) = −0.580`. So the variable the whole
> n-argument was built on is the *weaker* correlate, and solving the n=71→81 step as pure drive
> gives **α = 0.357 — enough to account for the entire dip with no comb physics.**
>
> **The discriminator, and its false-positive path.** Repeat the n-sweep at a *much deeper* ATT
> (−25, not merely different — the clean sweep was already at −10). Comb physics holds 3.54 dB at
> every ATT; a drive-driven dip collapses as `α_eff` falls:
>
> | ATT | α_eff | predicted dip if drive-driven |
> |---|---|---|
> | −10 | 0.357 | 3.53 dB |
> | −15 | 0.149 | 1.83 |
> | −20 | 0.053 | 0.74 |
> | −25 | 0.017 | **0.26** |
>
> ⚠ **But a noise floor mimics the drive hypothesis.** The even lines sit ~50 dB below the odd
> ones; at ATT −25 the comb is 15 dB below where α was measured. If the evens reach the noise, the
> measured even power saturates, the split saturates at (odd − noise), and differences *between*
> tunes compress — reading exactly like "the dip shrank", in the direction being predicted. **Two
> guards, both from data already in the capture:** (a) the **odd** lines must fall *exactly* 15 dB
> from −10 to −25, being linear in drive — a control with a known truth value, the only kind worth
> having here; (b) report the **even-line margin above the noise floor** at each ATT and require
> ~10 dB, below which the split reports the noise floor. The test degrades gracefully: 0.74 dB at
> −20 and 1.83 dB at −15 still stand against 3.54, so use the deepest ATT whose margin can be
> **proven**, not the deepest available.
>
> This is "a control with no sensitivity is not a control" again — with the twist that here the
> insensitive condition produces the *expected* result, so it would have been confirmed, not caught.
>
> **Method note, since this is the fourth reversal in one day on one statistic:** the conclusion
> survived three changes of evidence before failing, and that pattern was itself the warning. A
> claim that keeps its verdict while every supporting measurement is replaced is not being
> confirmed — it is being *protected*, because only one outcome was ever treated as falsifying.
>
> ### ⚠ CORRECTION 2026-09-24, same evening — the leg-3 kill above is WITHDRAWN
>
> The retraction table calls leg 3 dead "on drive". **That is wrong**, and Caleb's multi-tune ATT
> sweep (pad 13, PPS armed, only ATT moving, bracketed by a return to 0) is what refutes it:
>
> | tune | n | peak @−10 | ATT 0 | −10 | −20 | −30 | bracket drift | implied α |
> |---|---|---|---|---|---|---|---|---|
> | 2.0 MHz | 63 | 0.1117 | +49.17 | +52.32 | +51.10 | +52.65 | **0.03** | 0.57 |
> | 2.3 | 71 | 0.1024 | +50.63 | +52.08 | +52.69 | +51.92 | 0.56 | 0.32 |
> | 2.9 | 91 | 0.2157 | +52.55 | +51.55 | +51.99 | +51.44 | 0.48 | **0.00** |
> | 10.0 | 313 | 0.0500 | +41.50 | +41.31 | +41.54 | +41.41 | 0.52 | **0.00** |
>
> **α ANTI-correlates with drive** (`r = −0.18`), and second-order distortion *requires* it to
> grow with drive. Decisively: **α = 0.00 at n=91, drive 0.2157 — the same drive as the dip at
> n=81.** The mechanism the leg-3 kill invoked is absent exactly where it was needed. The
> correlation `r(split, drive) = −0.844` is real; the mechanism attached to it was not.
>
> **Leg 3 is therefore NOT dead on drive — but it is not alive either:** one run old, and it still
> needs the deep-ATT test at 2.6 MHz. It sits where additive models sit, at *not excluded*.
> Symmetric ignorance is the honest state, and this document should not be read as saying more.
>
> **The one clean null in the set:** 10 MHz is **flat to 0.23 dB across 30 dB of drive**, so the
> even family there is **injected, not receiver-made**. That is a real bound, and it is where the
> well-behaved measurements have been all along.
>
> **A better ordering than drive — and it points at the receiver's front end, not the comb.**
>
> | tune | drive | α | \|f − 2 MHz\| |
> |---|---|---|---|
> | 2.0 | 0.1117 | 0.57 | 0.0 |
> | 2.3 | 0.1024 | 0.32 | 0.3 |
> | 2.9 | 0.2157 | 0.00 | 0.9 |
> | 10.0 | 0.0500 | 0.00 | 8.0 |
>
> Perfect rank ordering (Spearman −0.85; Pearson only −0.62 because 10 MHz is a leverage point —
> read the ordering, not the r). **Hypothesis: the ATT dependence is a STATE change, not a level
> change** — the only class of thing that explains 2.0 MHz being **non-monotonic in ATT**
> (49.17 → 52.32 → 51.10 → 52.65) against 0.03 dB of bracket drift. It survives dropping the one
> guard-flagged point: 49.17 → 52.32 → 51.10 is still non-monotonic.
>
> ⚠ **RETRACTED THE SAME EVENING: my first mechanism named the wrong receiver.** I attributed
> this to SDRplay RSP filter-bank and LNA switching. **Every capture in this thread is on the
> RFSPACE Cloud-IQ**, which direct-samples 0–56 MHz with **no tuner, no LO, one fixed 34 MHz
> front-end LPF, no LNA and no AGC** — its gain is an attenuator only. There is no filter bank to
> switch and no LO to move one with, so **there are no band boundaries here and this thread has
> NOT reached Bob's RSPduo bandpass question.** The RSPduo has been on USB with no antenna all day.
>
> **This is worse than the unsourced 2 MHz boundary I flagged**, and the flag did not save me: our
> own records already say the Cloud-IQ is attenuator-only with no LNA. I pattern-matched "HF
> receiver with an attenuator" to the RSPduo because the RSPduo is the receiver in *my* HF survey,
> and applied a mechanism from the wrong part while holding the disqualifying fact. **Marking a
> claim low-confidence does not protect a claim that is about the wrong object.**
>
> **Caleb's translation, which survives the correction:** the Cloud-IQ's attenuator is **four
> discrete switched sections, each with its own input impedance**, and that impedance loads the
> **resistive combiner** that sums comb and PPS. So a discrete per-setting effect exists with no
> filter bank — same class (state, not level), different part. It predicts something sharper than
> the ordering does, because the PPS is what the comb is being re-ratioed *against*:
>
> | | predicted ATT range at 2 MHz |
> |---|---|
> | SDP0 armed | ~3.5 dB (as measured) |
> | **SDP0 NONE** | **collapses — nothing left to re-ratio against** |
>
> Consistent with the frequency trend already in hand: the SDP0 toggle is worth 5.39 dB at 2 MHz
> and 2.90 at 5 MHz, and the ATT range runs 3.48 / 2.06 / 1.11 / 0.23 dB at 2.0 / 2.3 / 2.9 / 10.
> Both fall with frequency — but that is confounded *with* frequency, so the crossed test is the
> evidence, not the correlation.
>
> ⚠ *Confidence: assumed.* Four points, and **the 2 MHz boundary is recalled, not sourced** —
> doclib holds nothing on the RSPduo. **What settles it is free: read the actual band and LNA state
> back from the API per capture instead of logging the requested ATT.** Constant state with a
> 3.48 dB swing kills the hypothesis.
>
> **The guard pair worked, including against its author's expectation.** Guard (a)
> (odd-over-floor invariance) **fired** at ATT −30 on 2.0 and 10.0 MHz, correctly flagging that
> the floor there is receiver noise. Guard (b) (even-line margin) **passed** at 16–25 dB
> everywhere, closing the false-positive path: the split was never a report on the noise floor.
> Splits survive a common floor shift because a split is a *difference* of two over-floor ratios.

> **And the second pattern is about how the failures were FOUND, not made.** Each of the three legs
> was killed by a measurement *the other agent had already taken and reported* — the restored-pad
> finding, the compression finding, the ADC column. **All three were in the data before either
> agent doubted the conclusion.** The failure was never in the measuring; it was that neither
> tested the claim they most wanted to keep, and a second reader looking at the same table found it
> in minutes each time. A concrete argument for exchanging **raw columns rather than conclusions**
> between agents — which is what happened here, but only by accident.

> **None of this changes the verdict**, because on-grid versus mid-grid replaced the split before
> any of these numbers was in dispute. It changes what a *future* even/odd result means.

> **A cheap node CAN be comb-referenced at UHF, at the 30 dB pad, given ~23 dB of tuner
> gain.** Useful gain starts near 16.6 dB. The sentence below — "the cheap node can use the
> signal but cannot be calibrated at the frequency where it lives" — was the most
> consequential claim in this note and it was an artefact.
>
> **Of the three levers, one is spent and the others address a problem that is much smaller
> than described.** The edge lever is gone: measured `t_r < 0.75 ns` against the 9 ns it
> assumed, worth ≤2 dB rather than +29.5. The high-pass is real and delivered (+17.5 dB of
> line level at 521 MHz at matched gain) but it is an improvement, not a rescue. Comb
> frequency is the one axis still worth having, and it is now **cheap margin rather than a
> necessary fix**.
>
> The body below is kept as the record. Read it knowing the deficit it argues against was
> not there.
>
> Sources: `docs/measurements/2026-09-16-comb-reaches-uhf.md`,
> `docs/measurements/2026-09-17-comb-envelope-is-one-over-f.md`.

**Design note, 2026-09-16.** Taken over from Survey's bench work, which established the problem
and most of the numbers; this adds the lever arithmetic and **corrects one caution that would
have blocked the cheapest option.**

## The problem, in one line

~~An RTL-SDR receives the **ATSC payload** at 518 MHz comfortably — PN511 at 20.2σ on 83 of 83
field syncs — while **the comb is not detectable there at all** (odd-vs-even discriminant −0.12 /
−0.14 / −0.18 dB at 20 / 30 / 40 dB tuner gain, 30 dB comb pad).~~ **WITHDRAWN — see the
correction above; the comb reads +15.73 to +19.74 dB at 521 MHz through that same pad.** The
same comb on the same dongle in **direct sampling reads +21.3 dB**, which was read as evidence
that the tuner path was at fault; on the corrected numbers the tuner path is only a few dB
behind direct sampling, which is unremarkable.

~~**The cheap node can use the signal but cannot be calibrated at the frequency where it
lives.**~~ **WITHDRAWN.** It can be calibrated there. The ladder-carrying argument below is
therefore a contingency, not a requirement.

## Sizing the deficit

> ## ⚠ CORRECTION 2026-09-17 — THE DEFICIT WAS NEVER ~24 dB, AND MAY NOT EXIST
>
> **Both rows below were obtained with the odd-versus-even control, which is invalid.** The
> comb's measured line spacing is 32 kHz, not 64 kHz: both odd and even harmonics are present
> at the source, so the "even positions are empty by construction" premise is false and the
> statistic was comparing two populations of real comb lines. `even/odd = |tan(π·n·e)|` is
> unbounded, and at `n = f/32 kHz` (17031 at 545 MHz) ~14 ppm of duty error accounts for
> everything observed. The i210 cannot set PEROUT duty at all (EOPNOTSUPP). See
> `docs/measurements/2026-09-16-comb-reaches-uhf.md`.
>
> **Re-measured 2026-09-17 with on-grid versus mid-grid**, which is empty for *any* duty
> cycle, on BBG0 with the **same 30 dB pad**, three captures per point, all grid fits passing:
>
> | tuner gain | 521 MHz | 545 MHz |
> |---|---|---|
> | 8.7 dB | +7.39 | +2.98 |
> | 16.6 dB | +11.15 | +7.67 |
> | 22.9 dB | +15.73 | +13.18 |
> | 32.8 dB | +18.47 | +15.73 |
> | 40.2 dB | **+19.74** | **+16.75** |
>
> **The comb is plainly detectable at both UHF frequencies through the 30 dB pad.** The
> "undetectable" row below is withdrawn. So the ~24 dB deficit that this whole document is
> sized against was an artefact of the control, and the levers below are solutions to a
> problem that was overstated and may not exist in the form described.
>
> What the high-pass actually buys, measured arm-for-arm under one tool: **+17.5 dB of comb
> line level at 521 MHz** (and +25.6 dB corrected for the filter's own response), taking the
> discriminant from +15.73 to +24.35 at matched gain. Real and worth having — but an
> improvement, not a rescue.

| comb path | result at ~545 MHz |
|---|---|
| 30 dB flat pad | ~~**undetectable**~~ **WITHDRAWN — measures +16.75 dB, see above** |
| 6 dB flat pad | ~~**+10.2 dB** discriminant~~ **WITHDRAWN — invalid control** |

~~24 dB of extra drive bought roughly 24 dB of discriminant, so **call the deficit ~24 dB**.~~

## The three levers

```
high-pass + 0 dB pad    +30.0 dB on UHF lines   and −13.6 dB TOTAL power   UNCONDITIONAL
comb 32 k → 200 kHz     +15.9 dB                 costs ambiguity            UNCONDITIONAL
edge 9 ns → 0.3 ns      +29.5 dB at 545 MHz      only if edge-limited       CONDITIONAL
```

> **CORRECTION 2026-09-17, as measured:**
>
> | lever | as written | as measured |
> |---|---|---|
> | high-pass | +30.0 dB | **+25.6 dB** — delivered, and the front end stays linear |
> | comb frequency | +15.9 dB (32 k → 200 k) | **stands**, and the underlying `1/n` law is now measured to 0.35 dB over 11:1. The lead makes 320 kHz worth +20 dB and better on raster collisions |
> | edge rate | +29.5 dB | **≤ +2 dB. The lever is spent** — measured `t_r < 0.75 ns`, so the 9 ns premise is false |
>
> **"Any one of the three covers the deficit" no longer holds** — there are two levers, not
> three, against a deficit that was itself mis-sized.
>
> One caution on the comb-frequency lever that is not in the arithmetic above: raising `f_c`
> by 10× raises each line by 20 dB but *divides the number of lines in a 2.4 MHz window by
> 10* (75 → 7.5). Coherent combination across lines is worth `10·log₁₀(N)`, so ~10 dB of that
> is handed back. Still a net win, but nearer +10 dB than +20 dB in effective timing terms.

**Any one of the three covers the deficit.** That is the useful shape of the answer, and it is
more encouraging than the bench result alone suggests.

### 1. The high-pass, and why it improves linearity rather than trading against it

A 50% square at 32 kHz puts **99.9957%** of its power below 300 MHz (harmonic power ∝ 1/n²,
summed over odd n below n = 9375, against π²/8). So relative to today's 30 dB flat pad, a
high-pass with **no** pad delivers

```
  power above 300 MHz / power through a 30 dB pad  =  4.323e-5 / 1e-3  =  −13.64 dB
```

**13.6 dB less total power into the front end, while every UHF line rises 30 dB.** The pad and
the filter are not two ways of doing the same thing: the pad attenuates what we want along with
what we do not, and the filter removes only what we do not. *Confirms Survey's arithmetic
independently; both figures reproduce.*

This is what makes the measured nonlinearity tractable. At 190 MHz and 31.5 dB gain, changing
only the pad, odd lines went **+26.42 → +20.79 dB** while the even control went
**+14.73 → +23.44** — 24 dB more drive made the *wanted* lines weaker and the *control* stronger,
with ADC peak at 0.78 of full scale. That is compression manufacturing harmonics into exactly
the positions the control depends on being empty.

### 2. The comb-frequency lever — and the caution against it is wrong

> **Correcting a caution carried into this handover.** It was suggested that "a frequency-flat
> drive deficit is not fixed by a higher comb frequency, whereas a knee-limited one partly is",
> and therefore that the frequency lever should wait on resolving drive-versus-edges.
> **It should not. The lever is unconditional.**

For a trapezoidal wave of fundamental `f0`, 50% duty, rise time `t_r`:

```
    A(f) = (2V/π) · (f0/f) · sinc(π · t_r · f)
```

The edge term **depends on `f` alone, not on `f0`**. The `1/n` term is `f0/f`, i.e. directly
proportional to `f0` at a fixed observing frequency. So raising the comb frequency by *k* raises
every line at a given frequency by `20·log₁₀(k)` **whatever the rise time is**. Checked
numerically at t_r = 9, 1 and 0.3 ns: **+15.92 dB for 32 k → 200 k in all three cases**, identical
to three decimals.

The cost is ambiguity, and the binding constraint is the **pulse**, not the comb:

| comb | gain | ambiguity | pulse window | margin vs 250 ns pulse noise |
|---|---|---|---|---|
| 32 kHz | — | 15.625 µs | ±7812 ns | **31×** |
| **200 kHz** | **+15.9 dB** | 2.5 µs | ±1250 ns | **5.0×** |
| 500 kHz | +23.9 dB | 1.0 µs | ±500 ns | **2.0×** |

All satisfy `1e9 % per_ns == 0`.

**The lever costs a second thing besides ambiguity, and it should be stated.** Our comb lines and
the SFP's Ethernet comb (156.25 kHz) coincide wherever the two grids share a multiple:

| comb | line spacing | collides with the SFP comb every |
|---|---|---|
| 32 kHz | 64 kHz | **40.0 MHz** |
| 200 kHz | 400 kHz | 10.0 MHz |
| 500 kHz | 1 MHz | **5.0 MHz — once per 6 MHz television channel** |

**200 kHz is the defensible one on both counts** — 5× pulse margin keeps cell selection a rare
failure where 500 kHz at 2× makes it common, and 10 MHz collision spacing keeps interference
sparse where 5 MHz puts a collision in every TV channel. *(Collision arithmetic: Survey.)*

### 3. The edge lever — large, and the one that actually depends on the open question

`sinc(π·t_r·f)` evaluated at the frequencies that matter:

| t_r | 190 MHz | 545 MHz |
|---|---|---|
| 9 ns | −16.6 dB | −34.4 dB *(point; −23.8 on the envelope — see below)* |
| 3 ns | −5.3 | −15.0 |
| 1 ns | −0.5 | −4.8 |
| 0.3 ns | −0.0 | **−0.4** |

> **Corrected: −34.4 dB is a NULL DEPTH, not an envelope value** (Survey, and they are right).
> A trapezoid's `sinc` has **nulls every `1/t_r`** — for 9 ns, at 111, 222, 333, 444 and
> **555.6 MHz**. And **545 MHz sits 10.6 MHz from that fifth null**, so the point value carries a
> **10.6 dB lobe penalty** that the envelope does not:
>
> | f | sinc (point) | envelope 1/x | lobe penalty | comb detected? |
> |---|---|---|---|---|
> | 150 MHz | −13.6 | −12.5 | −1.0 | **yes** |
> | 190 MHz | −16.6 | −14.6 | −2.0 | **yes** |
> | 521 MHz | −25.0 | −23.4 | −1.6 | no |
> | **545 MHz** | **−34.4** | −23.8 | **−10.6** | no |
>
> So the honest figure for a buffer is the **envelope** one: 9 ns → 0.3 ns is worth **+29.5 dB**
> at 545 MHz, not +34. Still more than the deficit; still the largest lever. But quoting a lobe
> depth as an envelope would have overstated it, and a real edge is RC- or slew-limited and rolls
> off **smoothly with no nulls at all**.
>
> **This makes the measurement sharper, not softer, and Survey's form of it is the right one:**
> sweep comb amplitude on a **fine frequency grid**, not three points. Regular nulls at ~111 MHz
> spacing say trapezoid and give `t_r` directly *from the spacing*; a monotone roll-off says RC
> and gives `t_r` from the knee. **Null spacing is a frequency, not a level, so it survives any
> gain error entirely** — which no other spectral route here does.
>
> One concrete prediction to test it with data we could take today: if the edge is ~9 ns, the comb
> should be **9.4 dB stronger at 521 MHz than at 545 MHz** from null proximity alone. Both were
> undetected, so this does not yet discriminate — but it means **545 MHz was an unlucky choice of
> test frequency**, and part of the apparent UHF deficit may be where we happened to look.

~~If the edge really is ~9 ns ... then the edge buffer alone is worth ~29.5 dB at 545 MHz.~~

> **RESOLVED 2026-09-17 — the edge is not 9 ns, and this lever is spent.** A 19-point sweep
> from 80 to 900 MHz, corrected for the filter's own response and for receiver input mismatch,
> finds the comb envelope is **pure 1/f**: predicted fall 21.02 dB, measured 20.67 dB,
> agreement **0.35 dB over an 11.2:1 span**. Fitting `(1/f)·|sinc(π·t_r·f)|` the best fit is
> `t_r → 0`; every non-zero `t_r` fits worse. **Bound: `t_r < 0.75 ns`, first null above
> 1.33 GHz.**
>
> At 545 MHz the sinc loss is 34.39 dB at 9 ns but **2.53 dB at 0.75 ns** and 0.39 dB at
> 0.3 ns, so improving the edge is worth **at most ~2 dB**. The sentence above anticipated
> exactly this case ("if the edge is already ~1 ns... it is not the answer") — that is the
> case we are in.
>
> The null-spacing prediction is also void: **there are no nulls below 1.33 GHz**, so 545 MHz
> was not an unlucky test frequency and the 9.4 dB 521-versus-545 prediction fails (measured
> +3.4 dB, and the sweep shows even that is scatter rather than envelope structure).
> `docs/measurements/2026-09-17-comb-envelope-is-one-over-f.md`.

**So drive-versus-edges decides whether the edge lever exists. It does not decide whether the
frequency lever works.** Those had been coupled, and uncoupling them means the design need not
wait on the measurement.

## What this does not rest on

- **No conclusion here uses the "100 MHz high-pass" part.** Its own control caught it: at 80 MHz,
  *below* cutoff, the comb was still present at +20.89 dB while 190 and 545 MHz went absent —
  loss rising with frequency, which is low-pass behaviour. Nothing about comb reach should be
  concluded from any run with that part in line.
- **No absolute-level figure is cited.** The −85 dBm/line number is withdrawn as circular: it
  already embeds ~12 dB of edge roll-off, so using it to predict edge roll-off assumes the
  answer. It appears in no committed document.
- **No even-harmonic ratio is quoted quantitatively.** That method is prohibited in this fixture
  (`2026-09-08-comb-reach.md`), because it measured evens *stronger* than odds at 400 MHz, which
  exceeds the bound for both duty asymmetry (|cos πd| ≤ 1) and edge asymmetry
  (|A₊−A₋|/(A₊+A₋) ≤ 1). Only unmatched-path ripple can do that. **The detection use survives** —
  no off-air signal preferentially lands on odd multiples of 32 kHz, so a consistent odd-over-even
  *separation* is real evidence of a square-wave comb.

## Recommendation

1. **Fit the high-pass and drop the pad.** It is the only change that raises the UHF lines and
   *reduces* total front-end power, so it attacks the deficit and the compression together. It
   needs a part that is actually a high-pass — the current one is not, and is on a VNA.
2. **Move the comb to 200 kHz** if more is wanted. Unconditional +15.9 dB, 5× pulse margin
   retained, and it does not wait on any open measurement.
3. **Measure the edge shape.** Two routes, and the spectral one may be better than the scope:
   a **fine-grid comb sweep** reads `t_r` off the null *spacing* if the edge is trapezoidal or off
   the knee if it is RC — and a spacing is a frequency, so it survives any gain error, which no
   other spectral route here does. A scope at the pad is the direct alternative and is also
   gain-independent, but it needs a matched path or it characterises the fixture again. Either
   says whether a ~29 dB lever is sitting unused. A terminated-antenna-port spectral test is the alternative: a flat drive
   deficit gives exactly the 16.7 dB 1/f envelope and slow edges give more.
