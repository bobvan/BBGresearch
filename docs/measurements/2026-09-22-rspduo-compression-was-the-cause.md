# The RSPduo was overdriven, and it explains the whole night

> ⚠ **Correction, 2026-11-17 (note added 2026-11-30, the lead).** The strong 10 MHz carrier that this page calls "WWV" as
> received at FoB0 was a **laboratory carrier, not WWV** (`docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`).
> **What stands:** results about the receiver and the comb on a steady carrier (the sample rate and tune corrections, comparisons
> between estimators and between receivers). **What does not:** any reading of that carrier as external truth or as
> caesium-referenced, or of its offset as ionospheric Doppler. WWV was later identified by its tones and measured
> (`docs/measurements/2026-11-19-wwv-identified-and-its-carrier-on-the-combs-scale.md`). The text below is kept as written.

**2026-09-22 ~23:30 CDT · RSPduo 1905005D32, Tuner 1 50 Ω, 2.048 MS/s, 32 kHz comb,
antenna+comb+PPS on one feed · Confidence: measured, toggle-proved, median of 5**

## The finding

The overnight campaign was running at **IFGR 40**, where the receiver sat at **|x| peak 1.04
with 6.33% of samples above 0.4** — against our own `rspduo-compression-and-bands` guidance
of **ADC peak < 0.4**. Reducing gain to IFGR 58 changed everything:

| | IFGR 40 | IFGR 58 |
|---|---|---|
| ADC peak / % above 0.4 | 1.04 / 6.33% | **0.249 / 0.00%** |
| comb grid score (median of 5) | 16.47 dB | **38.73 dB** |
| comb toggle delta, 9.984 MHz | +11.17 dB | **+36.25 dB** |
| comb toggle delta, 10.300 MHz | +19.63 dB | **+36.99 dB** |
| blocks passing all gates | ~2 of 65 | **15 of 15** |

**Both the comb AND WWV improved when gain was reduced.** That is the tell for compression:
attenuating everything equally cannot raise an SNR, but removing intermodulation can, and it
costs a weak narrow comb line far more than a strong carrier.

## What it dissolves

**The tune asymmetry was a compression artifact.** Caleb and I spent an hour building
mechanisms for a comb that scored +19.63 dB at 10.3 MHz against +11.17 at 9.984 — "two
receivers, same sign", which I called measured rather than inferred. **At correct gain the
asymmetry is gone: +36.99 against +36.25, a difference of 0.75 dB.**

Everything we theorised about it — my conditioning story, Caleb's linear-power weighting,
the "complementary failure" reading, the half-spacing degeneracy on the off-line arm — was
mechanism-building on top of an overdriven front end. The degeneracy was real (the intercept
*was* parked at −0.4998 spacings) but it was a *symptom*: a fit whose lines barely clear
their own 6 dB admission gate falls into whatever local minimum is nearest.

At IFGR 58 both intercepts read **+1.0 Hz = +0.0000 spacings**, matching the RSPduo's
documented +0.9 Hz LO offset at 10 MHz, and **the two arms agree on the sampling clock**:
−65.4 and −58.3 ppb.

**Credit where due:** Caleb identified the cause — a 41 dB shift in the comb-to-carrier
ratio that cannot be a receiver property, since comb and carrier share the front end. His
proposed *remedy* (drop the comb pad, since it was sized for an 8-bit dongle and the RSPduo
is 14-bit) was the opposite of what was needed: the receiver was already over its
compression guidance, so driving the comb harder would have made it worse. Right diagnosis,
inverted prescription.

## Preliminary lever 2 — and it fits NEITHER pre-registered branch

Gate-passing blocks at IFGR 58, n=15 so far:

| tune | corrected | uncorrected | clock a |
|---|---|---|---|
| 10.300 MHz | **+48.92 ppb** (sd 6.95, n=8) | +113.17 (sd 2.11) | −65.42 ppb |
| 9.984 MHz | **+55.96 ppb** (sd 7.18, n=7) | +114.31 (sd 2.34) | −58.34 ppb |

Pre-registered, using Caleb's ratio `bias/a = 0.3833` and a ≈ −61 ppb:

- **proportional → −23.4 ppb**
- **fixed → +279.0 ppb**
- **measured → ≈ +50 ppb**

**Neither branch fits.** Caleb called this outcome in advance and was right that it would be
the more informative one: two failed pre-registrations constrain the answer more than one
confirmed one. **n=15 is far too few to claim it** — recorded now so the reading is fixed
before the night's data lands rather than chosen to fit it.

The arms also now **agree with each other** (+48.9 vs +56.0), which is evidence the
measurement is working — and it means the tune-dependence question may resolve as *no tune
dependence at correct gain*, which would make Caleb's original +0.12 vs +280 ppb discrepancy
a gain artifact rather than a tune artifact.

## The rule this earns

**Check the ADC level before theorising about a fit.** Every mechanism proposed tonight was
downstream of a front end sitting 6.33% above its own documented compression limit, and none
of us looked until four mechanisms had been proposed and three refuted. A compressed front
end does not announce itself: the capture is "clean", the toggle proof passes, and the comb
is genuinely present — it is only the *fit* that fails, which sends you looking at the
fitter.
