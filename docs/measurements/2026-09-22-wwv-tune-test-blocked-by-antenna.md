# The WWV tune test cannot run on the TV antenna — and a suggestive comb-fit result anyway

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** The "52 to 62 dB on the RSPduo" that this page contrasts with was the laboratory carrier (SHOWN from that night's kept RSPduo raw), so the contrast is not a receiver comparison on WWV. Whether the 8.5 to 13.9 dB seen here was WWV is unverified. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**2026-09-22, ~01:00 CDT · BBG0 direct sampling, 2.048 MS/s, 32 kHz comb, MadHat ·
Confidence: measured, toggle-proved · Bob-authorised**

## The blocking fact

**WWV is not receivable on the present antenna.** Carrier SNR ran **8.5–13.9 dB across all
24 blocks at both tunes**, against the 25 dB `wwvrun` requires. The antenna is the Mornixol
UHF/VHF TV directional aimed at Willis/Hancock; it has essentially no HF response.

Every apparent frequency from those blocks is therefore a **noise argmax, not a carrier**.
That is why they scatter from −9769 to +3219 ppb: a ±200 Hz search window gives a noise
argmax sd of `W/√3` ≈ 231 Hz ≈ 23,000 ppb at 10 MHz, which is the observed spread.
A window *maximum* against a global median is an extreme-value test wearing an SNR test's
clothes, so the threshold must know how many bins it searched (`CLAUDE.md` carries this as a
recognition row).

**So the +0.12 ppb vs +280 ppb question is untouched by this run and needs an HF-capable
antenna on the receiver that carries the injector.**

## The comb, by contrast, is healthy — and that was my error earlier tonight

Toggle-proved at 1.6 s captures, median of 5 per arm:

| tune | OFF | ON | OFF | delta | bracket drift |
|---|---|---|---|---|---|
| 9.984 MHz | 2.610 | 7.691 | 2.644 | +5.06 dB | 0.033 dB |
| 10.300 MHz | 2.614 | 13.814 | 2.372 | **+11.32 dB** | 0.242 dB |

Earlier in the evening I reported "no comb, the injector is not reaching BBG0" and sent Bob
to check his wiring at midnight. **That was wrong, and the cause was a detector I
hand-rolled** — RULE 1 says not to, in as many words. Mine had no carrier notch, so strong
MF broadcast carriers flattened the rival-grid spread into a confident false negative at
every frequency. The project's own `comb_grid_db` finds the comb immediately.

## Capture length: shorter is NOT better, and the optimum is 1.6 s

MEASURED, comb ON, 5 reps each, 9.984 MHz:

| capture s | median dB | spread dB |
|---|---|---|
| 0.2 | 2.06 | 0.81 |
| 0.4 | 3.88 | 3.71 |
| 0.8 | 9.31 | 5.24 |
| **1.6** | **11.45** | **4.85** |
| 3.2 | 10.39 | 12.98 |

This is the documented processing-gain curve (+3 dB per doubling
to ~0.9 s, ragged by 1.7 s, lost by 7 s). 4.0 s captures sit past the knee, which explains
a toggle reading 12.56 dB and then 8.11 dB minutes apart with tight brackets both times.

**A selection trap, recorded because it nearly set the whole run:** an auto-selector that
picked the *smallest spread* chose 0.2 s — where the comb reads 2.06 dB against an OFF
baseline of ~2.2, i.e. absent. **A quantity that is best when the signal is GONE is not a
quality metric** — a quantity that gets *larger* when things get *better* is not an error
metric, and `CLAUDE.md` carries the general form as a recognition row. It also seeded its best-so-far on the first
iteration unconditionally, so its usability floor never applied to that candidate.

## Suggestive, NOT established: the comb fit is noisier at the on-line tune

Caleb's mechanism concerns `clock_ratio`, which needs only the comb — so it is testable
here even though WWV is not.

| tune | median resid Hz | resid > 1 Hz | median discriminant | **r_clock scatter (ppm sd)** |
|---|---|---|---|---|
| 10.300 MHz (DC between lines) | 0.712 | 4/12 | 6.23 dB | **11.05** |
| 9.984 MHz (DC on line k = 0) | 1.038 | 6/12 | 3.25 dB | **103.52** |

**9.4× worse clock-ratio scatter at the tune where the DC spike lands on the reference
line** — the direction Caleb predicted.

**But it is confounded and must not be quoted as confirmation.** In this run the comb was
also *weaker* at 9.984 MHz (ON 7.69 dB vs 13.81 dB), and a weaker comb alone gives a
noisier fit. Tune and comb strength are not separated. Worse for the inference: in a run
twenty minutes earlier the strength ordering was **reversed** (9.984 at 12.56 dB, 10.3 at
7.46 dB), so the strength difference is not a stable property of the tune and is plausibly
just raggedness.

**To separate them:** many more reps per arm so comb strength varies *within* each arm, or
equalise the arms by injector level. Either is cheap once an HF antenna is on the receiver.

---

## RESOLVED the same night: it was the antenna AND the receiver, and the RSPduo can do it

The test was declared blocked above. It is not — it is blocked **on a dongle**.

Through the **same antenna and the same feed**, measured within the hour:

| receiver | WWV 10 MHz carrier SNR |
|---|---|
| BBG0, RTL-SDR direct sampling | **8.5–13.9 dB** (needs 25) |
| RSPduo, Tuner 1 50 Ω, IFGR 40 | **52–62 dB** |

**Direct sampling bypasses the tuner, so an RTL-SDR has no HF gain at all.** That is ~50 dB,
and it is the difference between a measurement and a noise argmax. The dongle remains fine
for the *injected* comb — strong and local — and is useless for a weak off-air HF carrier.

So the earlier conclusion needs splitting in two, because only one half survives:

- **"The TV directional has poor HF response"** — still true, and it is why 25 dB is not
  comfortably exceeded even on the RSPduo's own terms at some frequencies.
- **"Therefore the test cannot run"** — FALSE. It was a statement about the dongle
  generalised to the bench, which is the same shape as the 2026-09-21 error of inferring a
  frequency-independent property from a measurement at one frequency.

The comb is also stronger on the RSPduo, and shows the **same tune asymmetry on both
receivers**: +19.63 dB at 10.3 MHz against +11.17 dB at 9.984 MHz (RSPduo, bracket drifts
0.05 and 0.03), same direction as on BBG0. Two receivers, one sign — the direction the
DC-spike-on-line-k=0 mechanism predicts, now measured rather than inferred.

An overnight campaign is running on the RSPduo carrying **both** open items in the same
blocks, since they are the same measurement: Caleb's pre-registered lever 2 (proportional
predicts ≈ −9.7 ppb, fixed offset predicts +280 ppb) and the tune-dependence test,
interleaved block-by-block. Comb armed once, toggle-proved at both tunes, then untouched.
`~/NOTES/rspduo-wwv-night.jsonl`.

## CORRECTED again, same night — "dongles cannot do off-air HF" is FALSE

Caleb caught this and he is right. The section above concluded a dongle has *"no HF gain
whatever"* and *"cannot do off-air HF on a UHF/VHF antenna."* **The same dongle model read
WWV 10 MHz at 59–62 dB (BBG1, n=94) yesterday and 53–55 dB (BBG0) the night before** — and
the entire +280 ppb baseline rests on those captures.

What survives is the **comparison**, which is the useful part and is what was actually
measured: on tonight's antenna and feed, the RSPduo reads WWV at 52–62 dB where the dongle
reads 8.5–13.9 — about **45 dB of HF sensitivity difference**. So a dongle needs a far
better HF antenna and feed than the RSPduo does. The previous chain supplied that; tonight's
does not.

**The error is the same one this file already documents, committed again in the opposite
direction**: earlier I inferred a bench-wide property from one receiver; here I inferred a
receiver-class capability from one antenna. Generalising past the variable actually changed
is apparently not cured by having just written it down.

## The comb slope is the clock error — NOT the uncorrected carrier

Caleb proposed rescaling the pre-registered lever-2 prediction using the uncorrected
reading, taking `uncorrected +147 ppb → true clock error −147 ppb`, giving −56.3 ppb for
the proportional branch instead of the registered −9.7 ppb.

**The data says otherwise, and the reason is the LO.** From tonight's run:

| tune | comb-slope clock error (`r_clock`) | uncorrected carrier | `lo_err_hz` |
|---|---|---|---|
| 10.300 MHz | **−7.78 ppb** (sd 12.66) | +134.17 ppb | **−15,993.4 Hz** |
| 9.984 MHz | −1272 ppb (sd 2066) | +135.21 ppb | −1.5 Hz |

The uncorrected carrier is dominated by a **−16 kHz LO offset**, not by the sampling clock —
consistent with the RSPduo's documented LO behaviour (+0.9 Hz to −14.4 kHz across its
range). The sampling-clock error measured by the comb *slope* is **−7.78 ppb**, close to the
recorded −0.035 ppm and nowhere near −147.

This is precisely the separation the slope-not-intercept method exists for, and which the
PTTI abstract already claims: *the slope yields the sampling-clock ratio while the intercept
absorbs any fixed offset in the path.* Using the uncorrected carrier as the clock error
would have mis-set the prediction by about 19×.

With Caleb's own ratio (bias / true clock error = 0.3833) and a = −7.78 ppb, the branches
are **proportional ≈ −3.0 ppb** against **fixed ≈ +279 ppb** — ~90× apart and opposite in
sign, so the test is *more* decisive than registered, not less.

## Early and unconfounded support for the DC-spike mechanism

The same table carries the strongest evidence yet for Caleb's hypothesis. At the **on-line**
tune, where the receiver's DC offset lands on comb line k = 0 — the line `clock_ratio` takes
`n_ref` from — the clock-error estimate is **−1272 ppb with sd 2066**. At the off-line tune
it is **−7.78 ppb with sd 12.66**. That is a **163× difference in scatter**.

Comb strength still differs between the arms (+19.63 dB at 10.3 vs +11.17 dB at 9.984), so
strength and tune are not fully separated. But an 8.5 dB amplitude difference would move
SNR-limited scatter by roughly 2.7×, not 163×. **The effect is far too large to be comb
strength**, which is the confound that made the earlier dongle result uncitable.

Early: 22 blocks, 1 passing all gates per arm. Not a result yet — recorded so the reading is
fixed before the night's data lands, not after.

## The two tunes fail COMPLEMENTARILY — and the on-line failure is a degeneracy, not noise

45 blocks into the overnight run, the clearest result of the night:

| tune | intercept `lo_err_hz` | slope `r_clock` | uncorrected carrier |
|---|---|---|---|
| 9.984 MHz (on-line) | −1.07 Hz = **−0.0000 spacings**, sd 1.5 | −1919 ppb, **sd 1945** | +125.7 ppb, sd 10.3 |
| 10.300 MHz (off-line) | −4494 Hz, **sd 8364** | **−7.78 ppb**, sd 78 | +116.0 ppb, sd 225 |

**On-line: intercept pinned, slope useless. Off-line: slope clean, intercept useless.**

The on-line intercept is not *stable*, it is **degenerate**. It reads −0.0000 spacings to
four decimal places because a comb line sits exactly at band centre, so the fit has no
observable with which to determine the intercept at all — it is pinned at zero by
construction, and the error it should have absorbed is thrown into the slope. That explains
both halves of the row with one mechanism.

This sharpens Caleb's DC-on-k=0 hypothesis rather than merely supporting it: **the damage is
not noise injected into line k = 0, it is loss of the observable that separates intercept
from slope.** Prediction, checkable and not yet tested: the effect should depend only on the
tune's fractional position on the comb grid, and a deliberate sweep of fractional offsets
should reproduce it.

**Consequence for lever 2: it must be read on the OFF-LINE arm only.** The on-line arm
cannot measure the sampling clock, so a number taken from it is not a weak measurement but
an absent one.

### Why the uncorrected carrier is not ground truth about the clock either

Caleb argued the carrier is caesium-anchored truth and the comb is the quantity under test,
so the comb cannot be used to declare the carrier contaminated. **The principle is right**
and the version of this file above got it wrong in his favour's opposite direction.

But the carrier measures **clock and synthesiser landing offset together**, and on this
receiver the second dominates:

- `rspduo-clock-and-lo` records the LO offset as **"not a fractional error; the synthesiser
  simply lands elsewhere"**, and that **`getFrequency()` reports the REQUEST**, so the
  software never learns it.
- Therefore `LO_act = LO_req + δ`, not `LO_req(1+a)`, and the cancellation that would make
  `uncorrected = −a` does not hold.
- Numerically: the intercept on the good arm is −1.07 Hz, which alone predicts **+107 ppb**
  of apparent carrier error against **+125.7 ppb** observed. About 85% of the uncorrected
  reading is synthesiser landing, not clock.

So WWV is caesium truth about the **sum**, not about the clock alone, and separating the two
is precisely what the two-parameter fit exists for. Neither term is ground truth by itself.

**A methodological note against myself:** I originally cited `lo_err_hz` as "the LO offset"
without checking what it was. It is the *comb fit's intercept* — so I used a comb-derived
quantity to argue the comb was trustworthy, which is exactly the circularity Caleb was
objecting to. The conclusion survives, but the justification was luck: the intercept happens
to be our own documented way of watching the reference.

## RETRACTED, same night: the "complementary failure" reading had the arms BACKWARDS

The section above concluded the on-line tune's intercept was degenerate and the off-line
arm's slope was clean, and recommended reading lever 2 on the off-line arm. **Both halves
are wrong.** Two mechanisms were proposed and both are now refuted by measurement.

### Refuted 1 — my conditioning story

I claimed a comb line at band centre leaves "nothing to determine the intercept with", so
the error is "thrown into the slope". **Least-squares slope is invariant to the origin**
(Caleb), so no re-parameterisation can move error from intercept to slope. And the second
half was backwards too: a point at the origin has *full* leverage on the intercept.

### Refuted 2 — the linear-power weighting story

`combrun` weights lines by `10**(snr_db/10)`, so a DC spike coinciding with line k = 0 at an
on-line tune would anchor it with enormous weight. Tested on a **retained raw capture** from
the on-line tune:

| k | baseband Hz | SNR dB |
|---|---|---|
| −1 | −32000 | 10.75 |
| **0** | **0** | **8.82** |
| +1 | +32000 | 10.85 |

k = 0 is **−1.31 dB** against its neighbours — not elevated. Caleb's BBG1 dongle capture
said the same (51.7 vs 59–62 dB). The mechanism does not fire on either receiver.

*(This is the first time the 1-in-100 raw retention rule has paid for itself: the question
was not answerable from the summary, and the capture was there.)*

### What neither of us checked: is the intercept simply CORRECT?

| tune | spacings | intercept EXPECTED | intercept MEASURED | discriminant | resid |
|---|---|---|---|---|---|
| 9.984 MHz | 312.000 | −0 Hz | **−1.41 Hz** ✓ | 2.86 dB | 1.61 Hz |
| 10.300 MHz | 321.875 | **+4000 Hz** | **−15993.4 Hz = −0.4998 spacings** ✗ | 1.89 dB | 0.0027 Hz |

**The off-line arm's intercept is parked at exactly half a spacing where it should read
+4000 Hz** — the `comb-grid-half-spacing-degeneracy` signature, `fit_grid` locked onto the
MIDPOINTS. That also explains why it looked like the *good* arm: midpoints are regularly
spaced, so a degenerate fit onto empty spectrum returns a beautifully small residual. The
memory's own phrase is "a clock ratio fitted to empty spectrum".

**So −7.78 ppb ± 78 is not a measurement of the sampling clock**, and the recommendation to
pin lever 2 on that arm is withdrawn. The failure was in the dangerous direction: the low
residual made the broken arm look trustworthy.

### The likely truth, and what it dissolves

Both discriminants are low — **1.89 and 2.86 dB against the ~20 dB a healthy fit gives** —
so **neither arm is producing a reliable comb fit in this run**. The apparent contrast
between them is largely the difference between failing noisily and failing silently onto
midpoints, which removes the need for any exotic mechanism to explain a 163× scatter ratio.

**The toggle proof does not contradict this.** `comb_grid_db` folds ~64 lines and asks *is a
comb present*; the fit's discriminant asks *did I lock onto the right grid*. +11.17 and
+19.63 dB answer the first question only. **The comb is present and the fit is not finding
it** — and treating a presence proof as licence for fit quality is the error underneath this
whole section.

**Consequence: no lever-2 number should be read from this run until discriminant-vs-tune is
established.** The fractional-offset sweep should therefore measure **discriminant versus
fractional grid position** first; "where does the fit lock correctly" now precedes any
mechanism for the scatter.

*Records note, 2026-10-07: the MadHat `~/NOTES/` and `~/combprove/` files cited on this page were moved off MadHat's SD card to `gt:~/bbg-archive/madhat-home/` under the same relative paths, verified identical by a full sha256 manifest.*
