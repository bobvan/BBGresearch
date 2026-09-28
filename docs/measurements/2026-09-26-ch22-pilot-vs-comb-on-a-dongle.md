# A $30 dongle reads an ATSC pilot against the GNSS-disciplined comb to 0.014 ppm — once the comb's own sub-tick sawtooth is accounted for

**2026-09-26, FoB0.** *Survey. Bench handed over by Caleb under Bob's interim steer while he was
away; state measured before taking it, not carried from the notice.* Confidence: measured unless
marked. Raw IQ for every block retained (`~/survey_ch22_comb/run1/` on the measurement host).

## Conditions — named inside the claims, because every one of them bit somebody this week

| | |
|---|---|
| receiver | **BBG0** (RTL-SDR Blog, RTL2838 + R820T2), opened **by serial**, index 0 of 2 |
| branch / tune | tuner branch (`direct=0`), **519.000 MHz** commanded, pilot at −690.56 kHz in-window |
| rate / block | 2.4 MS/s, 2²¹ samples (0.874 s), one open+tune per block, 20 s cadence |
| gain | 20.7 dB tuner gain **commanded and read back**; ⚠ **RTL2832U digital AGC NOT COMMANDED** (pre-`f422b75` `rtldirect`), state unknown and unrecoverable — *no absolute level from this run is a receiver property* |
| antenna / chain | directional TV antenna, resistively split to BBG0 **and NESDR1**; watermark SDP0 PPS 3 dB pad + SDP1 32 kHz comb 13 dB pad — **pads as CLAIMED** (labels were wrong earlier today; Bob triple-checked these) |
| other dongle | NESDR1 present, parked on the tuner branch, untouched — declared because the resistive split couples them by impedance, not timing |
| reference | comb from the i210 PHC, GNSSDO+-disciplined; pins `SDP0 2 0 · SDP1 2 1 · SDP2 1 0` logged before and after, identical |
| PHC servo state | `ts2phc` correction **applied +27.9…+28.2 ppm** (journal prints −27,9xx; it prints −adj), wandering ~200 ppb over the run — this sets the comb's sawtooth `f_m` and is an operating point, not a nuisance. ⚠ **One transient: a ~5 ms offset step at 18:32:41Z with minutes of ppm-level slew** (§4b); blocks 244–253 and 291–294 excluded by an audited gate |
| control | ch22 pilot on the X310, GPS-referenced: **−588.23 Hz** (t0) / −589.14 (g1, 2026-09-01) — reproduced across two hosts and the 2026-09-15 reference correction to within 4 Hz → **−588 ± 4 Hz** |
| headroom | ADC peak 0.067–0.075, clip fraction 0 in every block |

## 1 · What the smoke found before a long run could bake it in — and a diagnosis that died the same day

`combrun.py` (the existing tool) proved the setup — comb on/mid discriminant 12.5–13.2 dB, 20 lines,
`r_clock` −0.17 ppm — and then reported the pilot at **+13,355 Hz** from nominal via
`carrier_diff_hz`, against a −588 Hz control. Its anchor was `n = 16198` at an apparent
518.322094 MHz, and its `lo_err_hz` read −13,906.

⚠ **Two diagnoses of that anchor were made and both were wrong; the record keeps them.** I first called
it an *even-harmonic empty window* — the 10 MHz rule applied at UHF, where |tan(π·n·ε_duty)| puts the
even lines within 0.4–9 dB of the odd (measured on this dongle on 2026-09-16 at +1.1 dB, and again
here). The lead then called it a *windowed argmax grabbing a PM sideband*, since the anchor sat
+18,094 Hz above odd 16197 and −13,906 below even 16198 — on-grid for neither. **Both measured "on-grid"
against the NOMINAL harmonic grid.** Against the grid the dongle actually receives (§3: `n·32000 −
13,950`), line 16198 sits at 518,322,050 Hz and the anchor at 518,322,094 — **a real line, correctly
labelled, within 44 Hz.** `lo_err_hz` was the displacement, `carrier_diff_hz` was correct arithmetic on
displaced physics. The tool was right; the physics was the surprise.

What survives of the tooling critique: `combrun.py` retains **no per-line data and no raw IQ**, so a
long run with it could not have been re-examined once the displacement was noticed. Hence
`rawblocks.py`: capture only, every block's IQ kept, operating point beside it, floor **derived** from
block size (336 MB) rather than declared. And the anchoring rule Caleb has since built — validate
against the **fit's** intercept, not the nominal grid — is still right: on this data it *accepts*
16198, because the fit's intercept is −13,950.

## 2 · The estimator, built to the corrected rule

Per block: `zp_spectrum` → `fit_grid` in bin index about band centre → for each grid position, a peak
within **±1.5 kHz** (below half the 4.46 kHz sideband spacing, so a sideband cannot be taken) and ≥6 dB
over local median → validated line, indexed `n = round(f/32000)`. Then `apparent = true·r + Δf_LO`
fitted across validated lines with a 100 Hz trim; pilot found within ±20 kHz of **nominal** (it is the
strongest line by >20 dB; never pre-shifted by a fitted Δf_LO); `pilot_true = (apparent − Δf_LO)/r`.
Second-nearest index printed so the control disambiguates the **index** without ever setting the
**value**. RULE 1 is satisfied per block by the on/mid discriminant, not assumed.

## 3 · Result: the comb grid this dongle receives is displaced 13.95 kHz from the harmonic grid

**360 blocks over 2.0 h; 344 pass the comb-fit gate and 340 also pass the journal gate (§4b). Every number below names its estimator and its `f_m` source; the tables are `ch22_final.py` and `comb_pilot_codrift.py` (renamed from `codrift.py` 2026-09-27: it sat one character from `codedrift.py`, an unrelated tool) output, saved beside the data as `final_tables.txt` / `codrift_final.txt`.**

| quantity | value | note |
|---|---|---|
| validated lines / block | **71** (35 odd, 36 even), on-grid to **0.07 Hz rms** | the grid is real |
| grid spacing | 32000.06 Hz → slope **r−1 = +0.13 ppm** | the sample-clock scale, tight |
| lines' Δf_LO | **−13,989 ± 12 Hz** | intercept; its scatter is slope–intercept covariance (0.024 ppm × 518 MHz) |
| pilot, apparent | **−565 ± 1 Hz** from nominal, ~56 dB | drifted −21 Hz from block 0 (warm-up) |
| pilot, grid-indexed (naive nearest-harmonic) | **+13,362 ± 6 Hz** | **wrong by 13,950 Hz** against −588 ± 4 — see §4 for why |
| **pilot, sawtooth-corrected — `f_m` from the servo journal** | **−595.55 ± 2.99 Hz** (SEM 0.16, n = 340) | **−7.3 Hz = −0.014 ppm from the control**, which was not used in the reconstruction; quarters −595.27 / −595.89 / −595.37 / −595.71 (sd 2.8–3.2) while the apparent pilot moved −574.7 → −585.1 |
| **pilot, sawtooth-corrected — `f_m` from each block's own fold** | **−595.18 ± 5.83 Hz** (SEM 0.32, n = 344) | −7.0 Hz; the fold's ~1.6 Hz `f_m` noise × 8 is the extra scatter. First hour skipped (n = 159 / 163): −595.57 ± 3.00 / −595.23 ± 7.60 |
| drift of the corrected pilot vs the apparent | slope **+0.03** (journal) / **−0.02** (fold); over the run apparent moved −42.9 Hz, corrected **−3.8** | F predicts 0 |
| R820T LO offset, pure (lines-derived term minus `(r−1)·f_pilot` = 44.8 Hz) | **−30.3 Hz** median, −27.5 → −33.5 over the run | small and drifting with warm-up — an R820T fractional-N landing close, as first predicted. The lines-derived term as measured is +14.1 Hz (+47 → +1); both forms reported by convention (the ad-hoc 32-block pass had read +30.6 with the scale term left in) |
| `r − 1` (sample-clock scale vs the PHC, from the comb spacing) | **+0.0865 ± 0.0214 ppm** | the slope — valid under any reading of the sidebands |
| sub-tick sawtooth sub-spacing (`f_m₈/2`) — fold vs journal | **fold − journal = −0.04 ± 0.87 Hz over 340 blocks** (fold median 2,244.9, sd 5.7, as the applied correction wandered +27,872…+28,203 ppb) | the mechanism's tightest statement: the received sideband spacing follows the PHC's own applied correction with no free parameter |
| even-n family over odd-n family (absolute n on the PEROUT grid) | **+4.82 ± 0.17 dB** (gated, n = 344) | within-capture ratio, AGC-invariant. *Amended 2026-09-26 evening:* the original row hedged on H_image swapping the labels; §4 excluded the image (retune 0×Δf), so under F **the labels stand** — even n is the stronger family here. Read as `\|tan(π·δ·f_RF)\|` = 1.74 → **δ ≈ 650 ps, single-state-or-mixture** (SDP0 state not gated; uniqueness ceiling 963 ps at 519 MHz), for Caleb's δ question. ⚠ This is NOT the full-order/half-order split of the sawtooth ladder: both parity families sit ON the received grid (71 lines, 0.07 Hz rms, all displaced +17,950), while the half-orders 3.5/4.5 sit ±2,245 Hz OFF it (15,710 / 20,190, −11.8 / −6.8 dB) — two different pairs of lines, and only the first bears on δ. |

**What the naive analysis says, stated with its dependency:** *if* the X310 control is right, **the comb
grid arriving at BBG0 at 519 MHz sits at `n·32000 − 13,950 ± 6 Hz` — 0.44 of a spacing off the harmonic
grid, for all 71 lines of both parities.** Not an indexing subtlety, not the anchor defect of §1: the
grid itself is displaced.

⚠ **My pre-registered prediction failed on its face and was right underneath.** I predicted the lines'
intercept ≈ +40 Hz — an R820T fractional-N landing close — and the intercept-cancelled pilot inside the
control's bound. The lines gave −13,989 Hz, and I recorded the failure in those words. §4 then found
that the −13,989 is **8 × f_m + Δf_LO** with Δf_LO = **+30.6 Hz**: the R820T *did* land close. The
prediction failed because it assumed the comb's lines sit on their own harmonic grid, and at UHF they
do not.

**Consequence for the cheap-node claim, in two halves.** *Naively*, the comb at UHF supplies the
**slope** and **relative** measurements and *not* absolute frequency. *With the sawtooth accounted for*
(§4) — the sideband order from n alone, `f_m` from the block's own fold, no control involved — **it
supplies absolute frequency to 0.014 ppm on a $30 receiver** (−7.3 Hz at 519 MHz against a 26-day-old control; the 32-block preliminary pass read 0.013)**.** The second half is the finding; the first
is what anyone who indexes the comb by nearest harmonic at UHF will get.

## 4 · Mechanism — the comb's own sub-tick sawtooth, confirmed with no free parameters

**Two hypotheses died in the data before the right one was found, and the record keeps both.** The
displacement (+18,050 mod 32 kHz) sat near (3.570 MHz IF) mod 32 kHz, which smelled like the **tuner
image (I)**. A 32 kHz fold of the raw blocks — max within each 20 Hz phase cell, median across the 37
periods — killed it: the received grid stands **+18.6 dB** over the fold baseline and **the nominal
harmonic position holds nothing (+0.5 dB)**. An image needs the direct response present and stronger.
Then an **ADC-direct replica (E)** was proposed: 28.8 MHz / 32 kHz = 900 exactly, so a comb reaching
the RTL2832U ADC directly aliases onto a perfect 32 kHz grid — pure offset, no scale, as measured. It
explains the empty nominal position too. But with the IF librtlsdr 2.0.2 actually programs at
2.4 MS/s (**1,815,000 Hz**, read from the source, not 3.57 MHz) it predicts apparent phase 15,000
against the observed 18,050 — **a 3,050 Hz miss** — and it cannot produce what §4 below measures.

### F · the received line is a high-order PM sideband of the PEROUT's sub-tick sawtooth

[`subtick-sawtooth-regimes.md`](../reference/subtick-sawtooth-regimes.md): a PHC periodic output can
only place edges on tick boundaries, so a period that is not an integer number of ticks carries a
**one-tick sawtooth edge error at `f_m = f_comb · frac(P / (T·(1+adj)))`**, where `adj` is the servo's
*applied* frequency correction (a positive `adj` speeds the clock, so the increment is `T·(1+adj)`; and
⚠ **`ts2phc` prints the negative of what it applies**, so the journal's `freq −27937` is applied +27.94 ppm). On harmonic `n` that is a phase excursion of **`M = n · f_comb · A_pp`** cycles per
sawtooth period, and a sawtooth phase ramp of M cycles moves the line's energy to the **M-th sideband**:
the received line sits at **`n·32000 + m·f_m`**, m = round(M). At low n the carrier dominates (m = 0);
near integer M two families coexist; at UHF a single high order dominates.

**Two checks on MadHat's sideband structure, no free parameters — neither of which, it turned out, could distinguish 8 ns from 16 (see *The tick* below):**

| | predicted | measured |
|---|---|---|
| **`f_m`** from the live PHC correction (journal −27,937…−27,968 ppb = **applied +27.94…+27.97 ppm**): `f_m₈/2 = 16000·frac(3906.25/(1+adj))` — the sub-harmonic spacing, identically the "16 ns" formula's value | **2,252–2,256 Hz** | **2,256.7 ± 1.6 Hz** — fold peaks at 15,818 / 18,072 / 20,328 / 22,582, spacings 2,254 / 2,256 / 2,254 (the 3–5 Hz gap is ~70 ppb of servo wander) |
| **order** at 519 MHz: `M = n·32000·16 ns` = 8.29 → m = 8, leaning to 9 | 8 × 2,257 = **18,053** | **18,050**; orders 7 / 8 / 9 / 10 at +9 / +21 / +14 / +8 dB — **9 outranks 7** because M > 8 |
| **the ladder fit itself**, adj-free and criterion-free: M fitted on the five visible lines in sub-harmonic units | — | **M = 8.34–8.35**, i.e. **M₈ = 4.17 against 4.15 from n alone** — the 8 ns ramp's full orders, with the half-orders supplied by the subharmonic (see *The tick*) |

**The five visible orders follow a single pure-sawtooth ladder.** A phase ramp of M cycles per period
has sideband amplitudes `sinc(M − m)`. Fitting M alone on three blocks: **M = 8.34–8.35** against
`n·32000·16 ns` = 8.29; orders 6 / 7 / 9 / 10 sit at −15.0 / −11.6 / −7.1 / −13.1 dB relative to 8,
and the ladder predicts −16.7 / −11.9 / −5.6 / −13.6 — **every order within 2.1 dB, one free
parameter.** The residuals track *level*, not parity (the two weakest orders read +1.7 and +0.5 high,
the strongest flank −1.4 low — the max-in-cell fold statistic lifting weak peaks toward the floor's own
maxima), so there is **no even-order enhancement**: a 16 ns fundamental with a strong second harmonic
— the candidate that would reconcile the 2026-09-18 "f_m = 4,395 at adj ≈ 28.8 ppm" with today — is
not what this comb is doing today. Whether the 09-18 numbers (and their 151.7 ± 18.9 Hz/ppm slope,
which favoured 8 ns) need a retraction or reflect the other host's board is Caleb's to settle; today's
comb, on this host, ~~is a plain sawtooth with a 16 ns step~~ — **superseded the same evening (2026-09-26) by *The tick* below: 8 ns on both hosts, with the half-orders supplied by the period-2 subharmonic.** The struck sentence stays as the record of the reading that section corrected.

### The tick: 8 ns on both hosts — and the record of getting there

> **Amended 2026-09-27 (Caleb's change notice, measured 03:22Z, not recalled):** "both hosts" below was
> **one physical card.** The two reworked I210-T1s swapped hosts ~2026-09-22. The card that read
> `clock_name 001b21efd8bf` in MadHat on 2026-09-27 is the card the record calls NewHat's — **and it is
> attributed to run1 (09-26) on the strength of no notice to the contrary, an inference, not a reading:**
> run1's `blocks.jsonl` recorded pins and dongle serial but not `clock_name`, and nothing recorded before
> 2026-09-27 can be read back to a card. Nothing closes that backwards; `rawblocks.py` records it from
> now on. On that attribution the 09-18 "NewHat 8 ns" and today's data are the *same silicon* in two
> chassis, the move falling between the two measurements. **Keep two things separate:** the card finding
> *removes a rival* — "a per-unit silicon difference", the only escape a 16 ns reading ever had — and so
> over-determines the *mechanism* (period-2 subharmonic fills the half-orders); it adds **no** independent
> evidence for the tick, which still rests on the 190 MHz ladder and the 62.5 MHz crossover below. The card
> now in NewHat (`001b21f04ae4`, reworked 2026-09-26) has **no measurement history**; this page does not
> speak for it. Method lesson (Caleb's): every state doc here is keyed by HOST, and a host name is not a
> hardware identity — `cat /sys/class/ptp/ptp0/clock_name` beside the pin state (a RULE 1 addition, Bob's
> call, pending decision #9). Ninth amendment on `2026-09-26-perout-edge-granularity-is-16ns.md`.

**Settled by the post-tests, and Bob called it before the data did.** Three tunes, one model per row,
M from n alone, no free parameter; levels relative to the strongest full order; orders in units of
`f_m₈ = 4,490 Hz`, half-integers being the subharmonic lines no single ramp produces (`tickfit.py`):

| tune | n | M₈ | 8 ns single ramp | 16 ns single ramp |
|---|---|---|---|---|
| **190 MHz** | 5,938 | 1.52 | orders 0 / 1 / 2 / 3 at −9.8 / −0.7 / 0 / −9.7 vs predicted −10.0 / −0.7 / 0 / −9.8 — **rms 0.1 dB**; LO offset +2 Hz | its dominant order (1.5 → 6,730 Hz) is observed **12.8 dB down**; rms 32 dB |
| **519 MHz** | 16,219 | 4.15 | full orders to **1.4 dB rms**; half-orders 3.5 / 4.5 at −11.8 / −6.8 | **also fits** — the half-orders complete its ladder for free. *This tune cannot discriminate, and it is the one all the "16 ns" readings came from.* |
| **700 MHz** | 21,875 | 5.60 | orders 5 / 6 / 7 at −3.3 / 0 / −9.1 vs −3.5 / 0 / −10.9 — **rms 1.0 dB**; LO offset +12 Hz | its dominant order (5.5) is observed **below order 6**; rms 32 dB |

**The 16 ns model predicts the *ordering* of the lines, not merely a spacing, and the ordering is
wrong by 12–13 dB at two tunes where 8 ns is right to a decibel.** So: the PEROUT edge sawtooth is
**8 ns on MadHat**, 8 ns on NewHat (the 09-18 data, once the sign convention was pinned from
`combnull.py`'s same-instant kernel-vs-log check), **the hosts are identical, and every "16 ns" reading
— including "behaves as 16 ns" — is retracted, not narrowed.**

**What the half-orders are:** a separate **period-2 (subharmonic) edge modulation** riding on the 8 ns
sawtooth, whose relative level grows with n exactly as a PM index proportional to n should — **−12.8 dB
at n = 5,938, −6.8 at 16,219, −0.8 at 21,875.** Read as `J₁/J₀`, β ≈ 0.9 rad at 519 MHz → an amplitude of
~0.27 ns (~0.5 ns pk-pk between alternate edges). At UHF it fills in the half-orders of the 8 ns ladder
and mimics a 16 ns single ramp — which is the entire content of the "16 ns" episode. Its origin is
Caleb's open item; the comb's edge error is the 8 ns sawtooth plus ~0.5 ns of period-2 structure, and
the jitter claims stay at 8 ns / 2.3 ns rms with that footnote.

**How the wrong reading survived four corrections, kept because each step is a reusable mistake:**

1. **An `f_m` match that could not discriminate.** With `floor(P/T₈ + P·adj/T₈) = 3906` (even),
   `f_m₁₆ ≡ f_m₈/2` identically, so "2,256 measured, 2,254 predicted with 16 ns" was equally
   "2,256 = f_m₈/2 with 8 ns". I called it a confirmation.
2. **The ladder fit's M = 8.34 in f_m₁₆ units is M₈ = 4.17 in f_m₈ units** — the same number in
   different units. It never chose between models either.
3. **An octave in the crossover criterion.** I placed the carrier→first-order hand-over at M = 1; the
   `sinc(M − m)` ladder hands over at M = 0.5. Read correctly, the 09-18 step at 62.5 MHz said 8 ns, not
   16 — and briefly produced "two identical NICs, two granularities", which Bob rejected on sight.
4. **Only a tune where the two models predict different *orderings* could decide it**, and 519 MHz —
   the only tune measured for hours — is one where they do not. The 190 MHz block, planned as a test of
   whether the grid moved with n at all, was the first place the tick could actually fail.

**The general form:** *a decision already made from one number turns the next number into a
confirmation.* The spacing decided "16 ns"; the ladder, the crossover and the f_m prediction were then
each read as agreeing, and each was either unit-identical to the first or wrong by an octave. What broke
it was a measurement at a frequency chosen for a different question — and a prior from the person who
built the hardware.

### The reconstruction — control not used, and it lands on the control

Per block: `m` from `n` alone; `f_m` from **this block's own fold** (never assumed); the lines' apparent
offset then gives the RF-path Δf_LO = (Δf_LO,lines mod 32k) − m·f_m; `pilot_true = (apparent − Δf_LO)/r`.

| | |
|---|---|
| ⚠ **v1 pass — 32 blocks, ad hoc, SUPERSEDED by §3's final (−595.55 ± 2.99 Hz, n = 340).** Kept as the record of the first reconstruction; the tool defects fixed between v1 and v3 are in §6 | |
| ch22 pilot, sawtooth-corrected (v1) | −595.2 ± 11.6 Hz (SEM 2.1, n = 32) |
| X310 control | −588.23 ± 4 Hz |
| difference (v1) | −7.0 Hz = −0.013 ppm — from +13,950 Hz off under nearest-harmonic indexing; final −7.3 Hz = −0.014 |
| R820T RF-path Δf_LO (v1, scale term left in) | +30.6 Hz median, +48 → +26 Hz over the run; the pure LO offset is **−30.3 Hz** (§3) |
| sensitivity | 8 Hz per 1 Hz of `f_m`; the fold gives `f_m` to 1.6 Hz per block → ~13 Hz per block, averaging down |

Built into `ch22_anchor.py` (the `sawtooth` record: fold from the spectrum already in hand at 2 Hz
cells, parabolic peak refinement, `f_m` by least squares across every visible order), and **made to
fire** on a constructed block — planted `f_m` 2,256.0 Hz, order 8, Δf_LO +31.0 Hz, pilot −588.23 Hz:
**recovered `f_m` 2,255.99 from four orders, Δf_LO +31.0, pilot −588.89**, while the naive estimator
read +13,364 by construction — the same shape as the real data.

⚠ **Two more bugs surfaced only against real data, after the fire test passed.** Comparing estimators
across 86 blocks: the fold-measured `f_m` read **2,206 ± 12 Hz** against **2,248–2,258** from the
servo log — a 47 Hz bias with no physical reading — and the servo-log reconstruction sat **60 Hz below
the control with a drift slope of −0.91** against the apparent pilot, where F predicts 0. Two numbers
that should have agreed and did not; the disagreement was the tool, not the physics. **(1) Double
scale:** the corrected pilot was divided by `r`, but the lines that supply the LO-offset term *bracket
the pilot*, so their offset already carries the scale term at that frequency; dividing again applied it
twice — a −(r−1)·518 MHz ≈ −52 Hz bias, ±11 Hz of scatter from `r`'s 0.02 ppm noise, and a spurious
drift as `r` settled through warm-up. The synthetic block had `r = 1` exactly, so the test could not
see it; the ad-hoc pass had never divided — *right by accident, which is not the same as right*.
**(2) Intruder peak:** the sideband-gap window, widened to 1.5–4 kHz because `f_m` varies with `adj`
by design, admitted a real feature ~1.9 kHz above order 10 that the synthetic block lacked, biasing
the least-squares `f_m` low by 47 Hz — ×8 on the pilot. The fix keeps only peaks at integer multiples
of the dominant spacing before fitting. The fire test now plants **`r = 1 + 0.12 ppm` and an intruder**
and recovers `f_m` 2,255.99, pilot −588.38, `r − 1` 0.121 with one peak rejected. Field convention
that follows: the lines-derived "RF-path Δf_LO" **includes the scale term at the pilot frequency** by
construction; the pure LO offset is that minus `(r − 1)·f_pilot`, and both are reported.

**The general form, because the next person's fire test will plant `r = 1` too:** a fire test only
ever tests the branches its author thought of — a synthetic block with `r = 1` exactly is a control that
*cannot* fail the double-scale path, and one with no intruder cannot fail the window. What caught both
was the thing that always does: **two estimators that should agree, on real data, not agreeing.** Build
the second estimator before trusting the first.

⚠ **And a third, in the servo-side arithmetic, that cancelled itself:** I computed `f_m` from the journal
with the *printed* sign of `adj` and a *multiply* form `(P/T)(1+adj)`. Both were wrong — `ts2phc` prints
`−adj`, and a positive applied `adj` shortens `N_eff = P/(T(1+adj))` — and the two errors offset exactly,
so the `f_m` prediction and the drift prediction's sign came out right by cancellation. Now computed
with applied = −printed and the divide form; the drift prediction was re-run under the corrected
convention rather than assumed to survive.

**Which numbers the two bugs do not touch:** the mechanism (`f_m` from fold peak *positions*, the
ladder fit's M, the servo-log prediction of the naive estimator's drift). What moves is the corrected
pilot's median and scatter, pending the v3 pass. Since the journal's `adj` is good to ~1 ppb (0.06 Hz
of `f_m`, 0.5 Hz on the pilot) against the fold's ~1.6 Hz (13 Hz), the final reconstruction is
expected to take `f_m` from the journal with the fold as the model check — *expected*, and stated as
such.

⚠ **It took three commits to get there, and the first two are on the branch as a warning.** The
first shipped a `SyntaxError` (a raw-string `re.sub` wrote literal `\"` into the file) and was
committed and pushed to the measurement host because the compile check and the commit sat on
*separate command lines*. The second compiled but **failed its own fire test** — `f_m` from one gap
at 10 Hz cells, off by 4 Hz, which at 8 Hz per Hz put the pilot 31 Hz wrong — and was committed for
the same reason. The third is gated as one `&&` chain: compile, fire test, host compile, commit. The
`f_m` sensitivity is the lesson in numbers: **the pilot moves `m` Hz per Hz of `f_m` error**, so an
estimator good enough to *see* the sidebands is not good enough to *use* them.

### Discriminants still to run, and what each adds (`threetune.sh`, `posttests.sh`, pre-registered)

| test | F predicts | others | result |
|---|---|---|---|
| retune ±8 / +4 kHz | phase unchanged | E unchanged; image 2×Δf | **RESULT: 0×Δf.** Grid phase 17,839–18,008 at all three tunes against D's 26,050 / 10,050 / 22,050 and I's 2,050 / 2,050 / 26,050 — **D and I excluded** by ≥8 kHz. The 170 Hz spread across tunes is the R820T landing its PLL differently per tune (RF Δf_LO −125 / −84 / +45 Hz); **remove it and the displacement is 17,958–17,968 Hz at all six blocks, a 10 Hz spread = 8 × 2,245.5 Hz**, `f_m` having moved from 2,256 to 2,245 with the servo over two hours. |
| **rate step** 2.048 / 1.024 MS/s (IF is a function of requested rate) | **unchanged** | **E: 17,000 / 28,000** | **17,950 at both rates. E excluded by its own test.** |
| **gain step** 20.7 → 40.2 dB | **grid rises with the pilot** (RF path) | E: grid flat | **grid +19.1 dB, pilot +19.3 dB — dB for dB. The comb rides the tuner path;** the −38.6 dB level budget is what was wrong (pads). ADC peak 0.62 at 40.2 dB, no clip. |
| **190 MHz** (n = 5,938) | grid moved with n — unique to F; the *tick* decided here | A 18,050; E ≈ 7,000 | **grid at 0 / 4,490 / 6,730 / 8,990 / 13,470; 4,490 and 8,990 strongest and EQUAL; 6,730 12.8 dB down.** A 16 ns ramp (M₁₆ = 3.04) puts 6,730 on top — excluded. An **8 ns ramp (M₈ = 1.52)** predicts orders 1 and 2 equal (−0.7 dB) with 0 and 3 symmetric at −10: observed **−0.8, −9.8, −9.7.** |
| 700 MHz park (n = 21,875) | grid present, moved with n; pilot gone | E 26,050; A 18,050 | **pilot gone (ADC 0.02); grid at 22,470 / 24,710 / 26,950.** Nothing at 18,050 (+2.4 dB) or at a single 26,050. Under the 8 ns ramp (M₈ = 5.6): orders 5 and 6 of f_m₈ with 6 stronger by 3.2 dB — observed 22,470 / 26,950, **3.4 dB apart**; 24,710 is the subharmonic half-order. |
| drift test over run1 | LO drift cancels; **but the grid-indexed pilot rides `f_m(t)`, i.e. the servo** — see below | E +1; image +2 | **corrected pilot: ratio +0.09 (−3.8 Hz against −42.9 apparent). Naive: +92.9 Hz observed vs +89.2 predicted from the journal alone, slope +1.00** |
**The three-tune test also delivered something not pre-registered: the sawtooth-corrected pilot is
retune-invariant.** Across the three tunes the R820T's LO landed 170 Hz apart and the *apparent* pilot
swung from −718 to −550 Hz; the corrected pilot read **−590.7, −591.4, −597.8, −597.5, −595.1, −597.8 Hz**
— a 7 Hz spread, against the −588.23 ± 4 control, with `f_m` taken from each block's own fold and no
knowledge of the retune. An estimator that does not care where the LO landed is what "comb-referenced"
is supposed to mean, and this one earned it under a 170 Hz perturbation.
**All post-test rows above are measured (`posttests.sh`, 2026-09-26 19:14–19:20Z).**

**The drift test, and a third confirmation from the servo's own log.** Over the first 32 blocks the
apparent pilot moved **−27.5 Hz** (LO warm-up) while the naive grid-indexed pilot moved **+21.2 Hz** —
a ratio of −0.77 that matches *none* of the pre-registered values (0, +1, +2). Under F that is
expected: grid-indexed = `pilot_true − m·f_m(t)`, the LO term cancels, and **`f_m` rides the PHC
servo's correction** at 62.5 Hz per ppm, so the grid-indexed pilot moves at **−m·62.5 = −500 Hz per
ppm of `adj`**. `ts2phc` logs `adj` every second: over those blocks it moved **−47 ppb → f_m −2.91 Hz →
predicted grid-indexed drift +23.3 Hz; observed +21.2 Hz** (slope 0.79), and the residual scatter halves
(6.6 → 3.2 Hz) once the servo term is removed. **No free parameters, and a source none of the other
checks used.** The physically meaningful drift test is therefore on the *sawtooth-corrected* pilot,
where `f_m` is measured in-block: **ratio +0.09** over the full run (corrected −3.8 Hz against apparent −42.9), F's 0 within the `f_m` noise. Over the full 340 blocks the servo's applied `adj` moved **+178 ppb → predicted grid-indexed drift +89.2 Hz, observed +92.9, regression slope +1.00, residual sd 3.0 Hz from 45.3 raw**.

⚠ For anyone using the comb as an absolute reference at UHF: **the servo's ppb-level wander appears
in the naive estimator multiplied by m × 62.5 Hz/ppm** — here ×500 — which is why "the grid drifted"
is the wrong reading and "the PHC correction moved 47 ppb" is the right one. A ratio that matched
*none* of the pre-registered values was a signal, not a miss.

**In design terms, this is a requirement on the node software, not a caveat.** At UHF the naive comb
intercept amplifies PHC correction wander by **`m · f_comb · T_perout / T_edge`** — 500 Hz per ppm here
— so any node that uses an injected comb as an absolute UHF reference inherits that lever **unless it
measures `f_m` per block** from the sidebands it already has in every capture, or reads `adj` from the
PHC and computes it. Either is cheap; neither is optional. The relative and slope uses of the comb do
not carry the lever at all.

**The tension left standing.** Caleb's RF-path level budget puts the n ≈ 16,200 harmonic at −38.6 dB,
under the floor, yet the lines read +19–21 dB — and the drift data already say they share the RF path
(grid-indexed sd 5 Hz while the apparent pilot moved 27 Hz). F fits every *frequency* observation to
≤10 Hz with no free parameters; the *level* budget disagrees by tens of dB on a bench whose pad labels
were wrong this morning. The gain step reads the path directly. Recorded, not explained away.

## 4b · A PHC servo event during the run — and why the comb did not error

The `ts2phc` journal, read on **offset** (|offset| > 100 µs — the right criterion; a frequency band
is useless because the servo's normal wander exceeds ±100 ppb), shows **one event, 18:30–18:49:25Z**,
652 lines, largest excursion **+6.9 ms at 18:32:57Z**, plus a 12-line blip at 14:02:54Z coinciding
with the morning rewire of the tee. Clean since 19:00Z. ⚠ *Corrected 2026-09-26 evening:* my first
read of the same journal, on frequency, fragmented this into "a ~5 ms step at 18:32:41Z, two slew
windows, and isolated one-second islands I suspected were a second clock's lines" — retracted; it was
one event seen through the wrong criterion (the lead's offset-based read).

**The signature is a known family.** Offsets cluster at 0–2.5 ms and 4.5–5 ms, alternating in sign at
~6 s in the worst stretch (+2.52, −2.51, +2.01, −2.51 ms …). `ts2phc.conf` has `pulsewidth 5020000`,
`extts_polarity both`: ±5 ms is the pulse width, ±2.5 ms its midpoint — the **pulsewidth-midpoint /
edge-alternation failure**, the servo flipping between rising and falling PPS edges and parking near
the midpoint, reporting `s2` throughout. That points at **the PPS pulse at SDP2 changing shape or level
during the event** — a loaded or degraded pulse on the tee, or a GNSSDO+ hiccup — not at the host.
Hypothesis from log signatures (the lead's); cause open, flagged to Caleb and Bob; recorded — Caleb's
re-filing, which is the right one — as a **recurrence of `ts2phc-pulsewidth-midpoint`** with the corrected declared
value already in place: the 2026-09-21 fix was not durable, so a declared `pulsewidth` needs a verification path.
Cross-referenced from `ts2phc-silent-failure`, with the fit-health gate below as its detection.

**In the data:** 16 blocks between **244 and 294** (18:33–18:50Z) have collapsed or absent grid fits —
1–15 validated lines instead of 71, `r − 1` from −746 to +1,493 ppm instead of 0.09, no sawtooth
structure — because during a ppm-level slew the comb's spacing and its `f_m` are off-nominal. ⚠ **The
naive estimator returned confident garbage for those blocks** (grid-indexed −16,212 to +14,067 Hz)
**without erroring**, and the first "final" tables came out with medians right and standard deviations
in the tens of kHz — the aggregation-hides-the-signal tell. **Two gates, stated so they can be
audited:** (1) *fit health* — a block is used only if validated ≥ 60, |r − 1| ≤ 0.5 ppm, sawtooth
found, |f_m − median| ≤ 60 Hz, |grid-indexed − median| ≤ 300 Hz: **344 of 360** (14 blocks never
produced a sawtooth fit; 250 and 253 fitted one and fail the gate), every exclusion inside
18:30–18:50Z and none outside; (2) *journal* — a block whose interpolated applied `adj` sits > 1 ppm
from the run median is excluded from journal-sourced columns only, since a healthy fit can sit next
to a wild journal value: **340**. Blocks inside the event window that pass both could be marginal
without failing; the quarters in §3 show no sign of it. Both gates are printed by `ch22_final.py` and
`comb_pilot_codrift.py`.

**Design consequence, which is the reason this section exists:** a PHC servo transient makes the
injected comb **unusable as a reference for its duration, and nothing in the comb path errors** — the
comb is still there, still fits, and is wrong. The fit-health signatures above are the detection, and a
node using the comb needs them as a **gate**, not as diagnostics. Every PHC-referenced measurement on
the bench in those windows carries this. The raw IQ is retained for every block, so the PHC's behaviour
through a slew is available at 20 s resolution to anyone who wants a measurement of the servo nobody
has taken on purpose.

## 5 · What this does and does not change elsewhere

- The X310-based ch23/ch24 differential and every X310 absolute offset: **untouched** (different
  receiver, and its reference behaviour is separately bounded).
- The 2026-09-16 "comb reaches UHF" finding on this dongle: **untouched and reinforced** — the comb is
  emphatically present (71 lines). What changes is what it can be used *for* at UHF until §4 is settled.
- The open receiver-vs-source disagreement on δ: gains one datum (one family +4.9 dB over the other at
  n ≈ 16,200 on BBG0, tuner branch, antenna live) — **labels pending the mechanism**, then read as
  state-or-mixture, not as a range.
- ~~⚠ `rtlsdr-lo-offset-not-clock` is now OPEN: the RSPduo's "−15,993 Hz LO offset" was derived the same way~~
  *Corrected 2026-09-26 evening (the lead):* the −15,993 Hz was a fit to **empty spectrum** — the half-spacing
  degeneracy of the 2026-09-22 page, on BBG0 direct — not an RSPduo LO offset; the memory and the CLAUDE.md row
  are corrected, not open. **What does survive is the general point:** any comb *intercept* taken at UHF against a
  near-true carrier carries `m·f_m` unless the sawtooth term is removed, so an "LO offset" read that way is suspect
  until the sideband order is accounted for.

## 6 · Method lessons, each one paid for today

- **A number's name carries an implied model, and the model is what goes stale**: `lo_err_hz` looked
  like an artefact of a sideband anchor; it was measuring a real displacement. Read the source and the
  raw record, not the field name.
- **Persist per-block numbers, then test; never test on a tail-filtered log.** My first co-drift
  regression ran on five surviving lines of a `tail -40` and would have been over-read either way.
- **Pre-register before the data exists, and report the failure in the same words as the prediction.**
- **A step lands somewhere plausible under either criterion.** With a sideband *spacing* already in hand
  and a decision already made from it, I read a *step location* as confirmation instead of testing it
  as a discriminant — and it was pointing the other way by exactly an octave. When one number has
  decided the model, the next number is the one most worth trying to break it with.
- **A waiter that greps for its own command line never exits.** The co-drift waiter was launched as a
  remote command *string*, so its `bash -c` argv carried the pattern its own loop was polling for; it
  sat "running" for an hour with empty output. The `[c]racket` idiom, or `bash -s` with the script on
  stdin, every time — the recognition-table row existed and I walked into it twice in one evening.
