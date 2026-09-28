# NewHat's even comb family sits ~6 dB under the odd and is FLAT in n — so it is not a duty error

**2026-09-28, NewHat (outdoors, FoB0), BBG0 `direct=2`, run5 retained raw.** Prompted by Survey's
observation (`2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md` §2) that even-position lines at
k = 32, 34 sit ~6 dB under the odd ones, which the HF duty model does not predict.
Confidence: **measured**.

## Method

Power at each **nominal** grid position `n·32 kHz`, ±60 Hz search window (the XO offset is ~24 ppm
= 24 Hz at 1 MHz), referenced to the capture's median. **Odd and even positions receive identical
treatment**, so any bias from the windowed maximum is common to both families and cancels in the
ratio. Grid-based, not peak-found — a bare peak-finder on this data returns the ±8 kHz PM satellites
as carriers (453 peaks where ~32 lines exist).

## Result

| fc | clipped | ADC peak | odd (dB over median) | even | **even − odd** | duty model predicts |
|---|---|---|---|---|---|---|
| 1.00 MHz | **yes** | 1.162 | 78.30 | 71.34 | **−6.96** | −63.6 |
| 5.00 MHz | no | 0.364 | 9.23 | 8.02 | −1.21 | −49.6 |
| 10.00 MHz | no | 0.196 | 32.42 | 26.41 | **−6.01** | −43.5 |
| 12.50 MHz | no | 0.132 | 19.66 | 12.73 | **−6.93** | −41.6 |

⚠ **Exclude the 5 MHz row from any conclusion**: its odd lines are only 9.2 dB over the floor, so the
even measurement is floor-limited and not comparable.

## Two conclusions

**1. It is not receiver clipping.** That was the first hypothesis here — 1.024 and 1.088 MHz lie
inside the MF capture, which *is* clipped (peak 1.162), and clipping IMD fills even positions.
**Refuted:** the gap is the same ~6–7 dB at 10 and 12.5 MHz where ADC peak is 0.13–0.20 and clip
fraction is exactly zero.

**2. It is FLAT IN n, and that is the whole finding.** −6.96 dB at n = 32, −6.01 at n = 312, −6.93 at
n = 390 — a **12× span in harmonic number with no trend**. A *timing* asymmetry cannot produce that:
`even/odd = |tan(π·n·ε_duty)|` grows with n, which is why the model predicts −64 dB at n = 32 and
−42 dB at n = 390. **A flat ratio means half-wave symmetry is broken by something
frequency-independent — an amplitude/shape asymmetry, not an edge-position one.**

## This is already in the record, under a different model

CLAUDE.md's edge-asymmetry row states it as measured: *"SDP0's output stage IS a nonlinear element in
the comb path, and it MAKES the even family: the family is comb-derived, from a FIXED-KINK I-V
nonlinearity whose relative contribution grows as the comb shrinks (ratio ~ level^−1.69)."* A
fixed-kink nonlinearity acting on the comb gives an even family **roughly flat in n** — which is what
is measured here.

**So the duty model was never the right comparison for these lines.** It applies to the *genuine edge
asymmetry* δ ≈ 212 ps, a much smaller and strongly n-dependent effect living underneath this one.
Reporting "the duty model does not predict this" is correct but reads as an anomaly; the accurate
statement is **"this is the nonlinear even family, and flat-in-n is its signature"**.

⚠ **Flat-in-n is the discriminator to use from now on**, and it is cheap: one measurement at two
widely separated n. Timing asymmetry rises with n; the nonlinear family does not.

## ⚠ CONSEQUENCE: δ cannot be measured on NewHat's chain as currently padded

The same CLAUDE.md row records that the genuine edge asymmetry and this distortion **cross over just
above the 13 dB pad** — δ_LOW is clean at 13 dB, degrades at 23, meaningless at 33.
**NewHat's comb pad is 10 dB, not 13** (`newhat-measurement-host`). Combined with the flat −6 dB
even family measured here, the nonlinear term dominates on this chain, so **any δ extracted from an
even/odd ratio on NewHat is contaminated** and must not be quoted.

To measure δ here the pad must go to 13 dB first. That is the **same padded bench window** the
~800 Hz sideband's frequency exponent needs (which requires MF unclipped), so both wants are served
by one run — worth scheduling together rather than twice.

## Related

- `2026-09-28-the-800hz-comb-sideband.md` — the clip table for these same captures, and why MF and
  2.5 MHz are unusable.
- [[even-harmonic-method-prohibited]] — `even/odd = |tan(π·n·e)|` is unbounded; the model itself.
- `docs/measurements/2026-09-24-*` — the δ / pad-crossover lineage.
