# The PHC's sub-tick sawtooth read as a comb SIGNATURE: predicted PM sideband ladder found at 10, 175 and 519 MHz in NewHat's retained raw — f_m = 8000.0 Hz, so `adj` was 0

**2026-09-28, lead.** *Bob's question: "Maybe there's another way to do comb detection: look for the PM created by the
PHC adj? Would it be hard to mistake for noise? Would it be hard to detect? What if adj is at or near a null?" Design and
predictions in `docs/design/sawtooth-aware-comb-detection.md`; this page is the test, run on data that already existed
(Survey's run1 raw on NewHat, 06:15–11:29Z 2026-09-27), no bench time, no dongle touched.* Confidence: **measured** unless
marked; the ladder amplitudes are **derived** (sinc²) and were **checked numerically** against a synthesised edge train
before being compared with data.

## Prediction (written before looking)

Edge *k* of the 32 kHz PEROUT lands at `ceil(k·N/(1+adj))·tick`, N = 15.625 µs / 8 ns = 1953.125, so the edge residual is
a sawtooth at **f_m = 64 kHz · frac(N/(1+adj))**: **8000.0 Hz at adj = 0**, 5775 Hz at adj = +17.8 ppm (the value a servo
cancelling NewHat's XO would hold), and −125 Hz per ppm in between. A comb line at f_RF becomes a ladder of sidebands at
**+M·f_m from the nominal line** with amplitude ≈ **sinc²(f_RF·tick − M)**:

| band | f_RF·tick | ladder (offset from nominal line : dB rel. dominant), adj = 0 | what a plain 32 kHz fold sees |
|---|---|---|---|
| HF 10 MHz | 0.075 | M=0 at 0 : 0 · **M=±1 at ±8 kHz : −22 / −23** · M=±2 at ±16 kHz : −28 | the line, fully |
| ch7 175 MHz | 1.398 | **M=1 at +8 kHz : 0 · M=2 at +16 kHz : −3.5** · M=0 at 0 : −10.9 · M=3 : −12 | power split over cells 8 kHz apart; family 8 kHz off the nominal grid |
| ch22 519 MHz | 4.152 | **M=4 at +32 kHz : 0** (= the next grid position, i.e. ON grid) · M=5 : −15 · M=3 : −18 | the line, fully — satellites below the 8VSB floor |

Synthesising the truncated edge train exactly and taking its spectrum reproduces this table to ≤ 1 dB for orders within
15 dB of the dominant and ≤ 3 dB beyond (`tools/sawtooth_ladder.py --selftest`; the same test rejects a 16 ns tick, whose
edge-convention f_m is 36 kHz).

Two rival explanations were named in advance for an 8 kHz result: **USB high-speed microframes are 8.000 kHz** (a classic
RTL-SDR spur family) and, from Caleb, **8 kHz is a quarter of the fold period**, so anything with quarter-period structure
in the analysis chain would land in the same cells. Both have a discriminating test: USB spurs sit at *absolute* multiples
of 8 kHz and at a fixed level; fold artefacts vanish in an *unfolded* spectrum. The sawtooth's satellites are
*line-relative* and scale with f_RF as the table says.

## Conditions

| | |
|---|---|
| host / PHC | NewHat, i210 `001b21f04ae4`, **PHC free-running** — `pins_before` in run1's `scan.jsonl` reads SDP2 `0 0` (no EXTTS armed, so no ts2phc was disciplining it); XO 17.83 ppm slow vs GNSS (Caleb, 09-28). ⚠ Survey's run1 label "ts2phc-disciplined" is wrong on this evidence; run1 and run5 are BOTH free-running datasets |
| watermark | SDP0 `2 0` (1 Hz), SDP1 `2 1` (32 kHz) armed throughout run1; comb + PPS into both dongles' legs per the FoB1 topology |
| receivers | BBG0 (Blog V3), `direct=2` at HF, tuner mode with gain 29.7 at VHF/UHF, 2.048 MS/s, 0.512 s blocks, `xtal` 28.8 MHz. ⚠ **NESDR1's run1 HF captures were `direct=1` — the UNWIRED I branch** (Survey, from the raw: two ADC codes, 127 at 98.7 % / 128 at 1.3 %): what it shows is a ~1 LSB leak into a floating input, hard-limited to one bit; **frequencies usable, amplitudes and sideband ratios void.** NESDR1's valid HF data is run4/run5 (`direct=2`) |
| captures used | BBG0: HF 10 MHz ×33, FM 89 ×4, ATSC ch7 174.809 MHz ×4, ATSC ch22 518.809 MHz ×32; NESDR1: HF 10 MHz ×3 |
| spectra | 2²⁰-point Hann on the full block → **1.95 Hz bins** for the sideband reads; 2¹⁸ × 4 averaged (7.8 Hz) for folds; ±0.85 MHz of centre, DC ±3 kHz excluded |
| adj log | none — NewHat's journal is volatile and the host rebooted 00:52Z 09-28; adj is READ FROM THE DATA via f_m |

## Results

**1 · HF 10 MHz, BBG0 — the clean case.** Lines at 64 kHz spacing (odd harmonics), 52–54 dB over the band median, grid
phase −258 Hz from nominal (receiver + XO scale). Around every line: satellites at **exactly line ± 8000.0 Hz** (to the
1.95 Hz bin) at **−21.6 to −22.6 dBc**, three lines × three captures spanning five hours (cyc 0, 20, 32): −20.9/−21.6,
−21.9/−22.6, −22.0/−22.2 dBc. Predicted −21.8 / −23.1 (sinc², synthetic −21.6 / −22.9). The ±16 kHz orders are at the
floor, as predicted (−28 dBc against a ~−30 dBc floor).

*Rival checks.* The +8 kHz satellite of the 9,375,742 Hz line sits **258 Hz away from the nearest absolute 8 kHz multiple**
(9,384,000) — it is line-relative, so not a USB spur family. It is read from the unfolded spectrum, so no fold period is
involved. The ±8000.0 Hz positions are also visible through NESDR1's floating-input leak (`direct=1`, see Conditions) — a frequency
confirmation only; its dBc values are void.

**So f_m = 8000.0 ± 2 Hz → adj = 0 (±0.02 ppm): the frequency-adjust register was never written during run1.** The
+17.8 ppm "frozen servo value" branch (5775 Hz) is refuted; nothing sits at ±5.8 kHz.

**2 · ATSC ch7, 175 MHz, BBG0 — the split case.** In one capture the ten strongest smoothed peaks fall on an **8 kHz
sub-grid** (mod 8 kHz: 2995–3167 Hz, spread by the scale error across the window), populating four 32 kHz-grid phases
(3.0k, 11.0k, 19.1k, 27.2k) — the M = 0…3 orders. Stacking the ±12 kHz neighbourhood of four comb lines: **+8 kHz at
−4 dBc and −8 kHz at −9 dBc** against predicted −3.5 (M=2 vs M=1) and −10.9 (M=0), synthetic −3.5 / −10.5. The dominant
family is +8 kHz off the nominal grid, as the M=1 column says — this is the "grid displacement" seen at VHF, now derived.
Survey's fold at ch7 (23.3 dB) was strong because a 32 kHz fold is blind to a uniform 8 kHz displacement and loses only
the M=2 share.

**3 · ATSC ch22, 519 MHz, BBG0 — the invisible case, as predicted.** Lines 8–12 dB over a floor that is the **8VSB payload
spectral density**, not receiver noise; the stacked neighbourhood shows the main cell only (11.5 / 8.0 dB at ±125 Hz) and
nothing ≥ 4 dB at ±8 kHz. Predicted satellites are −15 / −18 dBc, i.e. 4–10 dB *below* that floor: the non-detection is the
prediction. The dominant order M = 4 sits exactly one spacing up, so the family is on-grid and the plain fold captures it
fully — the ~18 dB fold deficit at ch22 relative to ch7 is therefore **not** a PM effect. It is the square wave's own 1/n
amplitude (519/175 → −9.5 dB), the 8VSB denominator (a contrast, not a signal — Caleb's point, the RBW row one level up),
and whatever the chain does at UHF; the pad step measures the last. **Net: the ch22 deficit is now mostly ACCOUNTED FOR rather
than open** — −9.5 dB is a predicted term and the 8VSB denominator is a change of contrast, not of signal, so the residual left
for "chain loss" is small and the pad step is a weaker lever than it looked (Caleb's reading, agreed).

**4 · FM 89 MHz (f_RF·tick = 0.71):** fold profile main + a +8 kHz cell at −1.3 dB below it on only four weak captures
(3.9 / 2.6 dB) — consistent with the predicted near-equal M=1/M=0 pair, too weak to count as a separate confirmation.

## What this settles

- **The sawtooth is a usable signature.** Its satellites are where the prediction puts them, at the level the prediction
  puts them, in the band-dependence the prediction requires (−22 dBc at HF, comparable orders at VHF, buried at UHF), and
  line-relative, and position-confirmed through a second receiver's leak. A carrier cannot fake it; a USB spur cannot fake it; a fold cannot fake it.
- **It reads adj from the RF**, here to ±0.02 ppm from the satellite spacing alone, with no log — and says the PHC's adj
  register was 0, which is a fact about NewHat's software state on 09-27 that no other record holds.
- **Bob's three questions:** hard to mistake for noise — no (deterministic, line-relative, band-scaled); hard to detect —
  no at HF/VHF with lines ≥ 40 dB over the floor, yes at UHF where the satellites are 15 dB under the dominant order and the
  floor is a broadcast signal; at a null (adj = +64 ppm, then every ±512 ppm) — no PM, but the comb is then a pure comb and
  the plain fold is at its best, so run both.
- **Withdrawn as mis-specified, not failed:** the design note's pre-registered "a sawtooth-aware fold recovers ch22 to
  within ~6 dB of ch7". It assumed a plain fold *loses* displaced power; at ch22 the dominant order is on-grid and the fold
  loses nothing. The sawtooth-aware method's value is the fingerprint and the adj read, not fold power.

## Open, recorded because it was seen

An **asymmetric sideband pair at ≈ +800 Hz** on every HF comb line, BBG0 (NESDR1's run1 numbers are a floating-input leak, frequency only): BBG0 **+798.8 Hz at −9.4 to −11.3 dBc,
−798.8 Hz at −20 dBc, +1596 Hz at −24 dBc**, stable over five hours; NESDR1 **+814.5 Hz at −8 to −10 dBc**. The 15 Hz
difference between dongles (2 %) is far more than any clock scale error, so the modulation is receiver-side and
dongle-specific, not on the comb. A 1000 kHz off-air carrier on BBG0 (WMVP, 50 dB) shows nothing at +799 Hz above −24 dBc
(AM audio limits the test), and ch7's comb lines show no ±800 Hz structure ≥ 4 dB in the stacked window — so it is neither
a receiver AM (would be level-independent) nor a sampling-clock PM (would be 25 dB stronger at 175 MHz). Something in the
**direct-sampling path** with a ~800 Hz signature, asymmetric (AM + PM mixture). Caleb's remit; not a blocker; named here so
it is not rediscovered.

**T2 (Caleb's test, run by the lead from the same raw, 2026-09-28):** carrier-referenced complex amplitudes at the exact peak
frequencies (fine-grid Hann DFT, 0.1 Hz steps) decomposed as `a·e^{jθ} = U/C + conj(L)/conj(C)` (AM) and
`jφ·e^{j(ψ+θ)} = U/C − conj(L)/conj(C)` (PM), a θ-invariant ratio:

| capture | line | U / L (dBc) | AM index a | PM index φ | arg(PM/AM) | f_sb |
|---|---|---|---|---|---|---|
| BBG0 cyc 5 | 9,375,743 | −9.7 / −19.9 | 0.236 | 0.422 rad | −15° | 801.9 Hz |
| BBG0 cyc 5 | 9,695,734 | −8.9 / −18.5 | 0.243 | 0.476 rad | −8° | 802.0 |
| BBG0 cyc 20 | 9,375,744 | −9.7 / −19.7 | 0.223 | 0.430 rad | +2° | 799.2 |
| BBG0 cyc 20 | 9,695,735 | −9.1 / −18.8 | 0.240 | 0.463 rad | −10° | 799.1 |
| ~~NESDR1 cyc 0 / 2~~ | — | STRUCK: `direct=1`, one-bit leak; amplitudes are quantisation, not measurement (Survey) | | | | (812.7–816.8 as a frequency only) |

So on BBG0 it is **both**: ~24 % AM and ~0.45 rad PM, **in quadrature** (arg ≈ 0° in this representation means ψ ≈ −90°),
which is exactly the combination that makes one sideband ~10 dB larger than the other; a and φ agree across two lines and two
captures five hours apart to ±5 %. Check: a = 0.235, φ = 0.45, ψ = −90° predicts U = −9.3 dBc, L = −19.4 dBc — the measured
pair. **0.45 rad at 9.4 MHz is 7.6 ns of peak timing modulation at ~800 Hz** — if any of it were on the comb rather than in the
receiver it would matter for timing, which is why the receiver-vs-comb question is not idle. Note also that the modulation
frequency **wanders by several Hz between captures** (BBG0 802.0 → 799.2; NESDR1 812.7 → 816.6), so "15 Hz between dongles"
is only evidence of dongle-specificity when compared within the same cycle: BBG0 cyc 0 read 798.8 against NESDR1 cyc 0 at
812.7, seconds to minutes apart — that comparison stands, the cross-time one does not.

## Pitfalls for the next person

- A 32 kHz fold is **blind to a uniform displacement** of the family (one grid at another phase) and to a scale error
  smaller than a cell across the window. It sees only intra-period structure. Do not use fold scores to argue about grid
  displacement — Caleb and I both did tonight and both withdrew.
- **8 kHz is also USB's microframe rate and a quarter of the fold period.** Read satellites from the *unfolded* spectrum
  and check line-relative vs absolute placement before believing an 8 kHz answer (Caleb's asymmetric-camouflage point: a
  5775 Hz answer would have been self-validating; 8000 needed the rival checks, and got them).
- **f_m follows the EDGE convention** (64 kHz · frac(N_edge/(1+adj)), N_edge = 1953.125); the full-period convention
  (32 kHz · frac(3906.25/(1+adj))) agrees at 8 ns and disagrees at 16 ns (36 kHz vs 4 kHz). State which you used.
- `pins_before` in a run's record is worth more than its label: "ts2phc-disciplined" was a belief; SDP2 `0 0` is a reading.

Scripts: `tools/sawtooth_ladder.py` (predict / probe / selftest); exploratory folds in the session scratchpad.
