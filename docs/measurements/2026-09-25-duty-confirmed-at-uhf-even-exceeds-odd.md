# Duty error CONFIRMED at UHF — the even family exceeds the odd at 1.2 GHz (2026-09-25)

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
