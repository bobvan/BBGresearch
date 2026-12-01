# Proposed abstract edits from the calibration side — 2026-09-23

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**Not an edit to `ptti-calibration-abstract-draft.md`.** The lead owns that file and has been correcting
it today; this is the calibration content as a proposal, so the two do not collide. Three
items: one sentence that is now wrong, one claim that should come out, and one **key
innovative step** the draft does not yet contain.

---

## 1. THE WWV SENTENCE IS NOW WRONG AS WRITTEN

Current (line 55):

> Against external truth owing nothing to this laboratory, a comb-calibrated consumer
> receiver measures the caesium-referenced WWV 10 MHz carrier to **+0.12 ppb**, against
> +3.6 ppm uncorrected.

**Problems:** the 2026-09-11 run that produced +0.12 ppb records **no antenna, no pad, no
splitter and no tune**, so by this project's own rule it is not a result. And four arms
measured 2026-09-23 on two units at two tunes give **+14 to +17 ppb** under the same
two-parameter model.

**Proposed:**

> Against external truth owing nothing to this laboratory, a comb-calibrated consumer
> receiver measures the caesium-referenced WWV 10 MHz carrier to **+15 ppb** — four
> independent arms on two receivers at two tune frequencies agreeing to 2 ppb — against
> **+3.9 ppm** uncorrected, an improvement of **260×**. An earlier measurement reached
> +0.12 ppb but its conditions were not recorded and it is not claimed here.

**Why this is the stronger sentence, not the weaker one:** +0.12 ppb was a single run of
eight blocks whose configuration is unrecoverable. +15 ppb is four arms, two units, two
tunes, agreeing across a **25× difference in receiver clock error**, with every condition
recorded per block. A reviewer can attack the first and not the second.

---

## 2. THE PAD CLAIM SHOULD COME OUT OR BE CONDITIONED

Current (end of the accuracy paragraph):

> reducing attenuation from 13 dB to 7 dB delivered 2.8 dB more comb at UHF, halved the
> two-parameter fit residual and improved block-to-block clock scatter **3.5-fold**.

**The 3.5× is not supportable.** A separate comb-level comparison measured **1.40×** for a
**31.6 dB** change — and 6 dB cannot produce a larger improvement than 31.6 dB under any
monotonic relationship, so at least one of the two is dominated by something else. Both are
confounded: the 13 dB figure has its own dated correction, and the 1.40× spans a dongle swap
and a hardware repair (`191cd18`).

**Proposed:** keep the comb-level and residual improvements, drop the scatter factor —

> reducing attenuation from 13 dB to 7 dB delivered 2.8 dB more comb at UHF and halved the
> two-parameter fit residual.

The clean experiment is one chain, one session, two pad settings, ~15 minutes each. Until
then the number is not ours to quote.

---

## 3. A KEY INNOVATIVE STEP THE DRAFT LACKS — and the call asks for these explicitly

The draft has the slope/intercept separation as a *method* note. **What it does not say is
that the intercept is a physical quantity the comb measures, and that on the cheapest
receiver class it is a computable property of the silicon.** Proposed addition:

> Because the comb spans the band, fitting line frequency against harmonic number recovers
> the receiver's frequency axis as a **line, not a scale**: the slope is the sampling-clock
> ratio and the intercept is the offset between the frequency the receiver was asked to tune
> and the one it actually used. **On a direct-sampling consumer dongle that intercept is not
> a fitted nuisance but a determinate property of the part** — the RTL2832 programs its
> digital downconverter into a 22-bit register by integer division, so the achieved tune is
> truncated onto a grid of `f_xtal / 2²²` (6.87 Hz at 28.8 MHz). We predict this offset from
> the requested frequency and the board's crystal alone and confirm it against the fitted
> intercept to **2.8 mHz on one unit and 0.1 Hz on another**. Correcting by scale alone
> leaves it in the answer, where it appears as ~**150 ppb** of apparent clock error at
> 10.3 MHz — and because the error is bounded in **hertz** rather than in fraction, it grows
> as the reciprocal of frequency: **2441 ppb at 2.5 MHz, 15 ppm at 60 kHz.** It varies with
> the requested tune and is largest at the low frequencies where time signals live, which is
> precisely the signature that would otherwise be attributed to propagation.

**Why it belongs in the abstract:** it satisfies *key innovative steps* and *significance* at
once. It is not a caveat about our apparatus — it is a **class of error in every
direct-sampling SDR measurement of absolute frequency**, which this technique both exposes
and removes. Anyone doing LF/eLoran work with a dongle is carrying up to 15 ppm of it
unknowingly.

---

## 4. STRUCTURE AGAINST THE CALL'S FIVE ELEMENTS

The call asks for objectives, anticipated/actual results, conclusions, key innovative steps,
and significance. Results are strong; the other four are thin or implicit. Suggested
one-line homes, all from material already present:

| element | where it can come from |
|---|---|
| **Objectives** | *establish whether a GNSS-disciplined reference injected into the antenna path can recover absolute time-of-arrival on a receiver with no disciplined timebase, and find the accuracy limit across instrument grades* |
| **Conclusions** | single-digit nanoseconds on instrument-grade hardware; a long-τ instrument; requires a strong carrier; injection level two-sided |
| **Innovative steps** | the reversed direction (references injected, signal measured); the frequency axis as a line not a scale; the PM-spur handling |
| **Significance** | this is the calibrated-receiver-delay measurement that broadcast PNT depends on, and the offset result generalises to every direct-sampling SDR |

---

## 5. THE TERM, AND A PRECISION IT FORCES (added 2026-09-23, after Bob's decision)

**"Timing watermark"** for the composite — comb, PPS, filtering, dynamic attenuation — with
components keeping their own names and "injector" still naming the hardware. Adopted here.
The rejection of "fingerprint" is right for a reason worth keeping: **RF fingerprinting
already means transmitter identification by impairment**, so a referee from the security
literature would read the opposite of what we mean. A watermark is *added, in-band, and
recoverable*, which is exactly our object.

**And the term forces a distinction the abstract currently blurs.** The watermark has two
halves and **they do different jobs**:

| component | what it delivers | which of our results depend on it |
|---|---|---|
| **comb** | the receiver's frequency axis — scale *and* offset — and fine phase | the WWV accuracy figures, the ADEV crossover, the frequency-transfer numbers |
| **PPS** | resolution of the comb's ambiguity cell, hence **absolute** time | the 2.6–3.3 ns and 5.7 ns timestamp agreements |

**So the WWV result is a frequency measurement that uses only the comb half of the
watermark.** The abstract's headline claim is absolute *time* of arrival, and a referee will
ask which numbers support which claim. Being explicit costs one clause and forecloses the
question:

> The comb alone establishes the receiver's frequency axis, which is what the WWV comparison
> tests; the pulse is required only to resolve the comb's ambiguity cell and so to convert a
> phase into an absolute time.

**This also sharpens where the technique's weight sits.** Our tightest external-truth number
is a frequency (+15 ppb against caesium, four arms) and our timing numbers are internal
comparisons (receiver against receiver, or hardware timestamps against watermark timestamps
on identical samples). That is not a weakness — it is the honest shape of the evidence — but
stating it is better than having it inferred.

**For the characterisation programme**, the two-instrument provenance record is now **the
receiver** and **the watermark chain**, which is both shorter and more accurate than "comb
generation and injection chain": the chain includes the pad and the filtering, and those have
already invalidated results twice this week.
