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

## Open item found on the way — the ~800 Hz sideband (now Caleb's; pointer only)

✅ **MECHANISM IDENTIFIED 2026-09-28 (Caleb, later the same day; see his page's final section) — it is a BEAT between the
PHC's PEROUT edge grid and the RTL2832's 28.8 MHz sampling clock:** `f_beat = 28.8 MHz · |adj + ε_XO − ε_d|`. Four
quantitative confirmations: the slope 29.0 Hz/ppm *is* the dongle crystal (28.8 Hz/ppm), as f_m's 125.0 Hz/ppm is the i210's
125 MHz tick; it reflects off zero at adj = 27.2 ppm rather than wrapping; the value at adj = 0 is predicted (793.6 vs
778–794 measured); and a **pre-registered two-dongle test passed** — the model predicted BBG0 and NESDR1 differ by
28.8 MHz × Δε_d = +11.6 Hz from my independent tuner-mode ch22-pilot crystal values, measured +12.96 Hz (12 %). The
day's contradictory history resolves: "dongle-specific" and "adj-controlled" were each half right — the ε_d term and the
adj + ε_XO term — and "is the comb carrying it" had no answer because it is a beat *between* the two clocks. **So the two
paragraphs below are superseded in one respect: it is a SAMPLING artefact, the emitted comb is clean, and my "5.39 ns RMS on
the reference, 27 % of the budget" is withdrawn.** What stands, and is worse for calibration: it sits in the calibration path
at −6 to −10 dBc on whichever dongle recovers the comb, and it is **irreducible by disciplining the PHC** — the null is where
the PHC's rate matches the *dongle's* crystal, not GNSS, so a correctly steered node keeps a residual at 28.8 MHz·ε_d
(10.2 Hz on BBG0, 21.8 Hz on NESDR1). Remedies: trim the dongle crystal, or mask ±28.8 MHz·ε_d around every comb line with
ε_d from the pilot method, or at minimum record ε_d per receiver beside its branch and crystal. My −0.99 correlation is the
PHC XO walking with temperature, and the 35,000× ratio is the beat's own lever (3.6 %/ppm). Retired with it: thermal-RC,
PFM/regulator, supply-modulated delay, and the search for a second frac() process.

⚠ **REVERSED 2026-09-28 (Caleb, 9d965e3 / be7b004): the feature is COMB-SIDE, not inside the dongle.** Its level is
controlled by the PHC's `adj` register (−11.4 dBc at adj = 0, −39.2 dBc at +26.6 ppm, one register write, reversible) and its
frequency is `29.0 Hz/ppm · |adj − 27.2 ppm|` — a BEAT between two processes that coincide at 27.2 ppm, reflecting off zero,
not a sawtooth. Every "receiver-side, dongle-specific" statement below is withdrawn with it (the same-instant frequency
comparison rested on NESDR1's one-bit leak). **My −0.99 correlation reads differently now and supports comb-side:** the
"crystal scale" I correlated against is the comb's *spacing* scale, which carries the PHC XO's frequency as well as the
dongle's — with adj = 0 the beat frequency is set by the PHC XO, so f_sb tracking that scale is the comb's own oscillator
moving, not the dongle's. The T2 split (0.45 rad PM at 9.4 MHz) therefore sits ON THE REFERENCE: **5.39 ns RMS = 27 % of the
charter's 20 ns budget at adj ≈ 0**, suppressed ~28 dB once the servo holds adj near 27 ppm — i.e. the exposure is a cold or
undisciplined PHC, which every node passes through at start. Same commits: the PEROUT tick is 8.000 ns to 1 part in 10⁵
from the f_m-vs-adj map (−125.0 Hz/ppm). Caleb's page owns the rest.

An asymmetric sideband pair at ≈ +800 Hz on every direct-sampling comb line of BBG0 (+798.8 Hz at −9.4 to −11.3 dBc, −798.8 at
−20 dBc, +1596 at −24). The lead's contributions from run1's retained raw, all folded into Caleb's page
`docs/measurements/2026-09-28-the-800hz-comb-sideband.md`, which owns the interpretation:

- **T2 (AM/PM split):** on BBG0 it is ~24 % AM plus ~0.45 rad PM (7.3 ns peak at 9.4 MHz) **in quadrature** — reproduces the
  −9.3/−19.4 dBc pair; a = 0.224 ± 0.008, φ = 0.429 ± 0.007 rad over 33 captures / 2.1 h. NESDR1's run1 numbers are void
  (`direct=1`, one-bit leak).
- **Mode dependence:** present in direct sampling (−10 dBc at 9.4 MHz; ~~−36.4 dBc at 992 kHz~~ **WITHDRAWN — that MF capture is
  CLIPPED**: ADC peak 1.376, clip 0.43 %, 256 codes (Caleb, from the raw), and a hard limiter suppresses exactly the AM term the
  argument turned on, so the MF number and any frequency-exponent built on it are void; the lead did not check the headroom of
  the capture before quoting it — the `gate a capture on ADC clip` rule, unapplied. Clean direct tunes are 5–12.5 MHz only, a
  2.5× range on which the exponent is unmeasurable from this raw; it needs a padded run), **absent in
  tuner mode at 175 MHz to < −40 dBc** (nine line/capture pairs 48–50 dB over the floor; the ±25 Hz search returned only
  windowed-noise, peak frequencies scattered 776–825 Hz). A sampling-clock PM would have put −18 dBc on the 3.57 MHz IF.
- **T6 (wander):** f_sb 796.6–804.1 Hz over 2.1 h, non-monotonic, depth fixed to 3 % while frequency moves 1 %; no repeating
  intra-capture ramp (−0.12 ± 0.41 Hz per 0.5 s, 8 × 64 ms sub-windows). **And it tracks the dongle's own crystal:** the comb
  spacing scale (0.01 ppm resolution from lines 1.024 MHz apart) moved 0.264 ppm over the same span with
  **corr(f_sb, crystal scale) = −0.99** — one slow common variable (temperature or supply) drives both, at a fractional ratio of
  ~35,000:1. (An earlier 0.2 ppm-quantised pass read "crystal flat"; withdrawn.)

Cost for us, per Caleb's page: every window length this project uses resolves 800 Hz out, so no phase cost; a level term of
J0(0.45) = −0.45 dB inside every direct-sampling comb-line amplitude, which belongs in the level budget.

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

## 2026-09-30 — independently reproduced, and used FORWARD on a live servoed PHC

Two things happened to this page's predictor two days after it was written, both worth recording because they are the tests a
retrospective tool does not usually get.

**1 · An independent implementation agrees to 1 part in 10^5.** Survey's own `f_m_hz`, written separately for the survey's
satellite mask, returns **4583.76 Hz** at `adj = +27.3307 ppm` against `tools/sawtooth_ladder.py`'s **4583.8 Hz** — 0.04 Hz
apart. ⚠ **Correction to my own first comparison:** I reported these as agreeing to "0.24 %" (4583.8 vs ~4595), which was a
comparison at **two different adj values** — her 4595 figure came from a selftest at +27.2406 ppm. At matched adj there is no
discrepancy to explain. A cross-check between two predictors is only a cross-check **at matched inputs**, and quoting one is a
way to manufacture a disagreement of exactly the size of the input difference (11 Hz here = 0.09 ppm of servo motion).

**2 · Run forward, it found a live bug that synthetic tests had passed.** On the suggestion that the *order weights*, not just
`f_m`, decide which cells a mask must cover, Survey ran `predict 519e6 27.3307` and found her `comb_mask_adaptive` had the
satellites **hard-coded at ±8000 Hz** — the `adj = 0` case only. At 519 MHz and the servo's live adj the dominant order is
**M = 4, displaced +18,335 Hz**, with M = 3 and M = 5 at −17.5 and −14.8 dBc one `f_m` either side; at `adj = +27.33 ppm`
`f_m` is 4583.8 Hz, so an 8 kHz-only mask covers **no satellite at all**. Now derived per run from the recorded `adj`, with a
discriminating selftest arm that asserts the 8 kHz-only mask misses the 4.58 kHz satellite. Ladders for her close-out:

| tune | `f_RF·tick` | dominant | orders within 26 dB of it (offset from the nominal line) |
|---|---|---|---|
| ch22 519.209 MHz | 4.154 | **M = 4, +18,335 Hz** | M=5 −14.8 (+22,919) · M=3 −17.5 (+13,751) · M=6 −21.6 (+27,503) · M=2 −22.9 (+9,168) · M=7 −25.4 (+32,086) · M=1 −26.2 (+4,584) |
| ch7 174.809 MHz | 1.398 | **M = 1, +4,584 Hz** | M=2 −3.6 (+9,168) · M=0 −10.9 (0) · M=3 −12.1 (+13,751) · M=−1 −15.6 (−4,584) · M=4 −16.3 (+18,335) · M=−2 −18.6 (−9,168) · M=5 −19.1 |

~~So three orders either side of the dominant covers everything above ≈ −26 dBc at UHF, which is the justification for
stopping there rather than a guess.~~ **⚠ WRONG REASONING, RIGHT OUTCOME — corrected 2026-09-30 (Survey), which is the worst
pair to publish.** Three orders does cover the family, but not because the weights have decayed by then: **the ladder WRAPS.**
The fold is on the 32 kHz PEROUT grid, so positions live mod 32,000 Hz, and at run7's adj **7·f_m = 32,086.6 Hz = one spacing
+ 86.6 Hz** (f_m = 4583.8 against 32000/7 = 4571.4). The family therefore does not extend away from the line at all — it folds
onto **seven** positions spaced f_m apart, which is exactly the set that ±3 orders plus the line already masks. Verified
independently here rather than repeated:

| order M | folds to (mod 32 kHz) | distance to the nearest masked position |
|---|---|---|
| 1–3 | 4,583.8 / 9,167.6 / 13,751.4 | **0.0 Hz** (they *are* the masked positions) |
| 4–6 | 18,335.2 / 22,919.0 / 27,502.8 | 86.6 Hz |
| 7–10 | 86.6 / 4,670.4 / 9,254.2 / 13,838.0 | 86.6 Hz |
| 11–14 | 18,421.8 / 23,005.6 / 27,589.4 / 173.2 | 173.2 Hz |

— the wrap error accumulating 86.6 Hz per lap. So the coverage extends to **|M| = 14 within 173 Hz**, and it sweeps up cases my
weight argument had no business excluding: **ch7's M = 5 at −19.1 dBc** is four orders from that band's dominant, outside
"three either side" by weight, and lands 86.6 Hz from a masked position by wrap.

**And it is arithmetic peculiar to this adj, not a standing property** — at f_m = 5000 Hz order 4 folds to 20,000 Hz and sits
**2,000 Hz clear** of every masked position (checked). So the count of orders a mask needs is a function of the run's own adj
and must be **computed per run** (`unmasked_orders()` in `nightreduce`, 45c6b14, whose selftest asserts tonight's f_m misses
nothing to |M| = 14 and that f_m = 5 kHz misses order 4), never asserted in prose. The general form worth carrying: **in a
folded spectrum, coverage of a ladder is set by the WRAP — whether N·f_m falls near the fold spacing for small N — not by
where the weights decay.** The weights say what a masked position is *worth*; the wrap says *which positions exist*. I had
substituted the first question for the second.

⚠ Note also what the near-commensurability is: the servo happens to sit where f_m ≈ spacing/7. That is the second time this
week the bench has landed on a convenient operating point by accident (the ~800 Hz beat's null sat at the servo's own
+27.2 ppm, "parked on the null by luck, not design"). Both times the honest response was the same — compute it per run rather
than inherit the luck. **And a consequence she found that neither of us was looking for:** three orders put 0.688 of the
band behind the mask against 0.375 for one, and every floor-derived statistic (median, occupancy) is a function of which bins
survive — so masking each run *only* where its own satellites are would compare run6's floor measured one way against run7's
measured another and call the difference indoor repeatability. One comparison therefore masks **one union of offsets** across
every run in the group. Same family as *an aggregation chosen for readability removed the thing the check existed to find* —
here the mask itself is the aggregation, and correcting it per-run would have corrupted the comparison it was protecting.
