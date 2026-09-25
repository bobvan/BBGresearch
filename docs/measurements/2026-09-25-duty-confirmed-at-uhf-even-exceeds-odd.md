# ~~Duty error CONFIRMED at UHF~~ — RETRACTED the same day by a pad change (2026-09-25)

> **⚠ THE TITLE CLAIM IS RETRACTED. Read the amendment at the foot of this page first.** The 1.2 GHz
> even/odd inversion is real and reproduced; attributing it to **duty error** is not. A 10 dB comb-level
> change collapsed it, and duty is level-independent by construction. Kept in place per the
> never-delete rule — the measurements stand, the attribution does not.

**Survey's pre-registered UHF discriminator, run. Their model is confirmed and my "duty is excluded"
framing was wrong — duty is excluded as *dominant* below ~300 MHz and becomes *dominant* at UHF, exactly
at the crossover they predicted.** And the confirmation validates δ = 212 ps by prediction across a 40×
range in harmonic number.

## Result

X310 WBX-120, antenna RX2, 2 MS/s, SDP1 pad 13 dB DECLARED, `ref_locked=true`.

| tune | n | flat-only predicts | flat ⊕ duty predicts | **measured** | model error |
|---|---|---|---|---|---|
| 30.016 MHz | 938 | +8.39 dB | +8.39 dB | **+8.38 dB** | (the fitted point) |
| 300.032 MHz | 9376 | +8.39 dB | +7.30 dB | **+7.00 dB** | −0.30 dB |
| **1200 MHz** | **37500** | **+8.39 dB** | **−0.80 dB** | **−1.94 dB** | **−1.14 dB** |

**At 1.2 GHz the even harmonics are 1.94 dB STRONGER than the odd ones** — the split has inverted. Only
a term rising with n can do that, and a flat term cannot approach it. 51 of 51 harmonics above
floor + 15 dB (ODD −102.59, EVEN −100.65, floor −132.1 dBFS/bin, ADC peak 0.0138 at gain 30).

**One free parameter, fitted at 30 MHz, predicts a sign inversion 40× away in n to 1.1 dB.**

## Two attempts that had to be thrown away, and why

**At gain 0, 600 MHz and 1.2 GHz were floor-limited and I nearly read them.** 9 of 51 and 12 of 51
harmonics above floor + 15, with the *odd median itself* below the detection bar. Splits of +3.65 and
+4.16 dB looked like intermediate values between the two models and were nothing of the kind:

> **A split measured between two floor-limited families tends to 0 dB regardless of the physics**, so a
> falling split can mean duty rising *or* signal vanishing. The detection count is the gate — 50/50 and
> 51/51 at 30 and 300 MHz, 9/51 and 12/51 at gain 0.

Same family as *a quantity optimised by the signal vanishing is not a quality metric.*

**600 MHz stays unusable even at gain 30** — 3 of 51 detected, floor −106.0 dBFS/bin. The floor rose
31 dB for 30 dB of gain, so it is analogue, not quantisation: RX2 carries the antenna as well as the
comb, and 600 MHz is live UHF television. The band is occupied, not the measurement weak.

At 1.2 GHz gain 30 works because the band is quiet: floor −132.1 dBFS/bin and 51/51 detected.

## What this settles

1. **Duty error is real, is present, and its magnitude is the one measured on a different receiver at
   HF.** δ = 212 ps → e = 6.78 ppm predicts the UHF inversion to 1.1 dB. That is the strongest
   validation δ has: a bench number from the LFRX at 0.6–5 MHz predicting a sign change on the WBX at
   1.2 GHz.
2. **My "duty is excluded" was wrong as stated.** The slope test excluded duty as the *dominant* term
   over 30–300 MHz, which it is. I generalised that to "not duty", and Survey's quadrature refinement —
   that 1.06 of the 1.38 dB rise from 30→300 MHz was duty all along — was the correct reading of my own
   residual. **I called a 1.38 dB residual "flat" when 77 % of it was the mechanism I was excluding.**
3. **Survey's crossover is confirmed.** They put it at n ≈ 17,900 (572 MHz); the measurement either side
   of it behaves as predicted.
4. **The flat term is still unattributed** and still needed: at 30 MHz duty accounts for 0.02 dB of an
   8.38 dB split. Two terms, both required, one identified.

## Consequence for the band plan — unchanged, and now for a reason that holds

Treat a grid coincidence as a **real collision above 30 MHz**, and note that **above ~600 MHz the even
harmonics are as strong as or stronger than the odd ones**, so the "odd-only comb" simplification fails
completely there. Plan the collision table on **every** multiple of the PEROUT frequency at UHF — 800 kHz
against a 25 kHz grid — with no parity exemption at all.

---

## AMENDMENT — the rising term's ε clusters by chain, and PAD is a confounder with a measured size

Survey found that the implied duty error ε clusters by receiver rather than by n, which a pure
source-side term cannot do. **Checked with consistent extraction, and it survives.**

First, the extraction matters, because at the 1.2 GHz point the ratio exceeds 1:

| method at n = 37500, split −1.94 dB | ε |
|---|---|
| small-angle, ε ≈ r/(πn) | 10.61 ppm |
| correct, ε = atan(r)/(πn) | **7.61 ppm** |

**43 % apart** — so any comparison of ε across tunes must use the atan form, and a cluster separation
could be an artefact of mixing the two. It is not, here:

Two-parameter fit (flat term ⊕ duty, atan form, flat fitted **per chain**):

| chain | fitted ε | fitted flat | rms |
|---|---|---|---|
| X310 WBX RX2 — 30 MHz / 300 MHz / 1.2 GHz | **7.40 ppm** | 8.3 dB | 0.06 dB |
| RTL-SDR BBG0 — 190 / 521 / 545 MHz (2026-09-16) | **12.36 ppm** | 7.3 dB | 0.24 dB |
| LFRX bench measurement (δ = 212 ps at 32 kHz) | **6.78 ppm** | — | — |

**1.67× apart between chains**, and both fits are tight, so it is not fitting noise. Survey's conclusion
holds: **a term rising as ~n is present and is not purely source-side.**

### Two observations that sharpen it

**The split is by BOX, not by front end.** The LFRX (direct-sampling, no mixer, 0.6–5 MHz) and the WBX
(superheterodyne, 30 MHz–1.2 GHz) agree to **9 %** — 6.78 against 7.40 ppm — while the dongle sits
1.67–1.8× away. Two front ends with nothing in common give the same ε; a third chain gives a different
one. So whatever is receiver-side is **not** the mixer, the LNA, or the tuner.

**PAD IS A CONFOUNDER, AND ITS SIZE IS MEASURED.** The 2026-09-16 dongle data was taken *with the pad
removed* — about 13 dB more comb than my 13 dB pad. And the even/odd ratio is **level-dependent by
measurement**: ratio ∝ level^−1.69 in the distortion-dominated regime (2026-09-24). So the two chains
differ in a parameter already known to move this quantity, and "receiver-dependent" is not the only
reading of a 1.67× separation.

The direction does not obviously fit — more level should give *less* relative distortion, and the
higher-level chain shows the *higher* ε — which is itself informative: it means the rising term's level
dependence, if any, is not the same as the flat term's. But it leaves pad confounded with receiver.

### Consequence for the third-receiver test: hold the pad fixed

Survey's proposal — the same two UHF tunes on a third receiver, antenna port terminated — is the right
experiment, and it needs one addition to be interpretable:

> **The third receiver must run at the SAME comb pad as the X310 points (13 dB).** Otherwise pad and
> receiver move together again and the result cannot separate them, exactly as the existing two datasets
> cannot.

Better still, and cheaper than a third chain: **re-run the existing two UHF tunes on the X310 at a
second pad.** That varies level with the receiver held fixed, which is the clean design, and it needs a
pad change rather than a cable move. If ε is level-dependent, the clustering may be pad all along.

**Neither is runnable without Bob** — the third receiver needs the injector moved to the RSPduo with its
antenna port terminated, and the pad sweep needs the attenuator changed.


---

## RETRACTED — the pad change kills the duty attribution, and the thread is parked

Bob moved SDP1's pad 13 → 23 dB. Re-measured, pre-registering three hypotheses for how the even/odd
ratio should respond to 10 dB less comb. **None matched.**

| | 13 dB pad | 23 dB pad | predicted for 23 dB |
|---|---|---|---|
| 300 MHz (n = 9376) | +7.00 dB | **+8.76 dB** | +7.06 / −1.84 / −8.63 |
| 1.2 GHz (n = 37500) | −1.94 dB | **+10.32 dB** | −1.94 / −4.62 / −9.37 |

With less comb the even family got *relatively weaker* — by 1.8 dB at 300 MHz and **12.3 dB at 1.2 GHz**.
Implied level exponents of the ratio: **+0.18 at 300 MHz, +1.23 at 1.2 GHz.**

**Duty's even/odd ratio is level-INDEPENDENT.** So whatever produced the 1.2 GHz inversion is not duty,
and the quantitative agreement reported above — a two-parameter fit landing within 1.1 dB of three
points — was weaker evidence than I treated it as. **The inversion is real and reproduced; the
attribution is withdrawn.**

**What the level exponent points at instead:** second-order intermodulation of the comb *with itself* in
the WBX front end. Two odd harmonics sum to an even one, which predicts ratio ∝ level¹ against the +1.2
measured. That is **receiver-side**, which also accounts for Survey's finding that the implied duty error
clusters by chain rather than by harmonic number.

### The gate fired twice in ten minutes, and it mattered both times

The first 1.2 GHz capture at 23 dB gave **+13.95 dB** with the even family only 13 dB above the floor —
below my own 15 dB bar. A 16-second capture gave **+10.32 dB**. **A 3.6 dB error, in the direction that
would have exaggerated the effect being claimed.** Detection count is part of the measurement.

### PARKED — what a later session needs, and the one thing that must change first

**The VOR antenna is still combined into WBX RX2**, so every number above was taken with an antenna
sharing the port. That is a genuine confound and it must be removed before the level sweep is
load-bearing:

> **Terminate the combiner port the antenna feeds, keeping `SDP1 ──[pad]──► port A` and
> `SDP0 ──[3 dB]──► port B` into WBX RX2.** Then four captures — 300 MHz and 1.2 GHz at two pads —
> settle the level exponent cleanly.

Three reasons the antenna matters: on-air signals give the front end extra mixing partners and
comb-on-comb products land *exactly on the even harmonics*; the band changes between captures taken
hours apart, so anything varying on air is folded into what is attributed to the pad; and the comparable
2026-09-16 dongle dataset was taken **terminated**, so matching it is what makes the two chains
comparable at all.

**Standing honest position:** a term rising with n is present and dominates the even family at UHF and
high comb level; it is **strongly level-dependent** and therefore not duty; a **flat-in-n** term is
present at all levels; and δ = 212 ± 20 ps remains measured on the LFRX at HF and untested at UHF.
