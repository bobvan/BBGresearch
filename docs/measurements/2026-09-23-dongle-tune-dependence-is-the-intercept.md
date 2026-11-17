# The dongle's WWV tune dependence is REAL, and it is the comb INTERCEPT leaking through a slope-only correction

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** **SHOWN not to be WWV.** These are the captures examined there (BBG0, and BBG2's test and validation). The carrier was a steady unmodulated laboratory 10 MHz carrier. What stands, MEASURED: the tune dependence is real and is the tune rounding, predicted between the two tunes to 0.01 Hz; the sample rate and tune corrections bring both receivers to the same +15 ppb of nominal. What falls: "WWV", "caesium", and any reading of +15 ppb as a statement about WWV or its propagation. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**2026-09-23 · BBG0, RTL-SDR direct sampling on the Q branch (`direct=2`), usual RF chain
(single feed, antenna+comb+PPS), 2.048 MS/s, 32 kHz PEROUT comb, 1.6 s blocks, tunes
9.984 and 10.300 MHz INTERLEAVED block-by-block, 2 h, 601 blocks, ADC peak recorded per
block (median 0.26–0.27, max 0.285, 0 clipping) · Bob-authorised · Confidence: measured**

## The question

+0.12 ppb (BBG2, tune 10.300 MHz, n=8, 2026-09-11) against +280 ppb (BBG0/BBG1, tune
9.984 MHz, n=460/94, 2026-09-21/22). Dongle identity and tune move together; the RSPduo run
of 2026-09-22 could not separate them because it changed receiver class as well as tune.
This run holds the receiver fixed and alternates the tune.

## Result — all 601 blocks

| | 10.300 MHz (off-line) | 9.984 MHz (on-line) | between tunes |
|---|---|---|---|
| comb **intercept** `lo_err_hz` | +3.072 Hz | +4.168 Hz | **+1.096 Hz** |
| carrier, **uncorrected** | +3.171 Hz = +317 ppb | +4.304 Hz = +430 ppb | **+1.133 Hz** |
| corrected by **slope only** (what `wwvrun` reports) | +1.716 Hz = **+172 ppb** | +2.737 Hz = **+274 ppb** | **+1.021 Hz = +102 ppb** |
| corrected by **slope + intercept** | +1.631 Hz = **+163 ppb** | +1.749 Hz = **+175 ppb** | **+0.118 Hz = +12 ppb** |
| clock from slope | −154 ppb | −162 ppb | 8 ppb |

n = 300 / 301. IQRs on the uncorrected carrier are ~20 ppb wide, so the 113 ppb between-tune
difference is not a marginal call.

## What it means

**1. The tune dependence is real on this receiver class** — Caleb's hypothesis, on the right
instrument, at n=300 per arm. The 2026-09-22 RSPduo null (0.03 ppb) was correct *for the
RSPduo* and said nothing about dongles, exactly as Caleb argued.

**2. The mechanism is the DDC frequency offset, and the comb intercept measures it to
0.04 Hz.** The uncorrected carrier moves by +1.133 Hz between tunes; the comb intercept
moves by +1.096 Hz. Whatever the RTL2832's direct-sampling DDC does when programmed to
9.984 vs 10.300 MHz, it lands about 1.1 Hz differently, and the comb sees it.

**3. `wwvrun` corrects by SLOPE ONLY, so the intercept leaks straight into the reported
number.** Slope-only leaves +102 ppb between tunes; slope+intercept leaves +12 ppb. The
on-line arm's slope-only value is **+274 ppb — Caleb's +280.** The off-line arm's is +172.
Neither is a clock error; both are ~+170 ppb of real residual plus a tune-dependent
intercept that the correction did not remove.

**The PTTI abstract's own method statement already says how to do this** — *"the slope
yields the sampling-clock ratio while the intercept absorbs any fixed offset in the path."*
`wwvrun` implements half of it. That is a tool fix, and it is cheap.

**4. What survives correction is ~+170 ppb on BOTH tunes, and that is the real open
number.** Not +280 (that was +170 plus an intercept leak) and not +0.12.

## What it does NOT resolve

**+0.12 ppb on BBG2 at 10.300 MHz is still unexplained.** BBG0 at the same tune reads +163
to +172 ppb. Tune is now excluded as the cause of that gap; the remaining variables are
**BBG2 vs BBG0** and **the chain between 09-11 and 09-21**. Separating them needs BBG2
plugged in on the current chain — one dongle swap, not a rebuild.

The RSPduo's +53.35 ppb (2026-09-22) was also slope-only; its intercepts were ~+1.0 Hz at
*both* tunes, which is why it showed no tune dependence, and which is consistent with this
result rather than in tension with it. Its two-parameter value has not been computed.

## Two tool findings, both cheap

- **`MAX_FIT_RESID_HZ = 0.002` rejected 589 of 601 blocks.** The threshold was earned on a
  GNSS-disciplined X310; the dongle's median residual is 0.012–0.014 Hz with a 54.9 dB
  carrier and 21–22 dB discriminants — healthy fits, wrong yardstick. Every rejected block
  was still recorded (the gate is a flag), which is the only reason this analysis exists.
  CLAUDE.md already names this gate as the constant-threshold trap.
- **Apply the intercept.** `corrected = (apparent − lo_err_hz) / r_clock`, not
  `apparent / r_clock`. One line.

## Provenance, per the two-instrument rule

Receiver: BBG0, serial by `serial_of(0)`, direct sampling Q branch, no tuner gain exists in
this mode, ADC peak 0.26–0.29 recorded per block. Injection chain: single feed since
2026-09-22, PPS(SDP0)+comb(SDP1) resistively combined with the directional TV antenna,
comb armed once and toggle-proved at both tunes before the campaign (+39.32 / +34.09 dB,
bracket drift 0.064 / 0.155), then untouched. `~/NOTES/bbg0-tune-test.jsonl`.

---

## CORRECTED the same day, by the BBG2 run: the tune effect is REAL on both dongles; the "intercept" mechanism is NOT established, and my two-parameter formula is WRONG

**BBG2, same script, same feed, same tunes, 300 blocks, 1 h, ADC peak 0.32 on every block.**

| | BBG0 10.300 | BBG0 9.984 | BBG2 10.300 | BBG2 9.984 |
|---|---|---|---|---|
| clock from slope | −154 ppb | −162 | **+3590 ppb** | +3590 |
| comb intercept `lo_err_hz` | +3.07 Hz | +4.17 | **+38.53 Hz** | **+38.53** |
| carrier, uncorrected | +317 ppb | +430 | +3761 | +3873 |
| **slope-only (what `wwvrun` reports)** | **+172** | **+274** | **+169** | **+282** |
| between tunes, uncorrected | +113 ppb | | +112 ppb | |
| between tunes, intercept | **+1.10 Hz** | | **+0.005 Hz** | |

### What is settled

**1. The dongle is excluded as the cause of +0.12 ppb.** BBG2 on today's chain at 10.300 MHz
reads **+169 ppb slope-only — the same as BBG0's +172**, not +0.12. Tune was excluded by the
BBG0 run; dongle identity is excluded by this one. **What remains is the chain and
conditions between 2026-09-11 and 2026-09-21** — the Wilkinson was in circuit then, the pad
was 13 dB until 09-18, the antenna may have differed. That is the whole search space now.

**2. The ~110 ppb tune effect is robust — it reproduces on a second dongle to within 1 ppb**
(+113 on BBG0, +112 on BBG2, on the *uncorrected* carrier). Whatever the RTL2832's
direct-sampling DDC does between 9.984 and 10.300 MHz, it shifts the apparent frequency of a
fixed carrier by ~1.1 Hz on both units, and the slope-only comb correction does not remove
it on either. **Caleb's tune hypothesis stands, on two units.**

**3. The two dongles have very different clocks — BBG2 is +3.59 ppm, BBG0 is −0.15 ppm** —
and the comb slope measures both cleanly (discriminants 21–22 dB on all four arms).

### What I over-claimed, and retract

The section above says the tune dependence "IS the comb intercept leaking through a
slope-only correction," on the evidence that BBG0's intercept moved +1.10 Hz between tunes
while its carrier moved +1.13 Hz. **On BBG2 the intercept moves 0.005 Hz between tunes while
the carrier still moves 1.12 Hz.** The match on BBG0 was a coincidence on one unit, and the
hypothesis fails the second. **The mechanism of the tune effect is not established.** What
is established is only the effect itself.

**And the two-parameter formula I used — `(apparent − lo_err_hz) / r_clock` — is wrong.**
On BBG2 it returns +3500 ppb, which is absurd for a caesium-referenced carrier. The cause is
visible in the table: BBG2's intercept is +38.5 Hz, which is very nearly its clock error
times the tune (3.59 ppm × 10 MHz = 35.9 Hz). So `lo_err_hz` as `combrun` defines it
**already contains the clock-scaled displacement of the grid**, and subtracting it *and*
dividing by `r_clock` double-counts the clock. It looked fine on BBG0 only because BBG0's
clock is 25× smaller, so the double-count was ~1.5 Hz and hid inside the scatter.

I applied a formula to `lo_err_hz` without first establishing what `combrun` means by it.
That is the same error as last night — citing a comb-derived quantity without knowing its
definition — one level deeper, and this time I sent a peer a "one-line fix" built on it.
Retracted to Caleb the same hour.

### Where this leaves the abstract's number

- **+280 ppb** is `wwvrun`'s slope-only value at 9.984 MHz on BBG0/BBG1: reproduced today at
  +274 (BBG0) and +282 (BBG2). It is a real, repeatable *reading*, ~110 ppb of which is a
  tune effect of unknown mechanism.
- **+170 ppb** is the same reading at 10.300 MHz, on both dongles.
- **+0.12 ppb** (BBG2, 10.300 MHz, 2026-09-11) is reproduced by *neither* dongle at that tune
  today. Tune and dongle are both excluded; the difference lies in the chain or conditions
  of that day.

**The abstract cannot cite +0.12 ppb until the 09-11 conditions are recovered or the result
is re-derived on a chain we can describe.** The ~170 ppb reading is repeatable across two
dongles and two hours; it is not yet explained.

## The 09-11 run's TUNE is not in its measurement doc either (Survey, 2026-09-23)

Survey checked `2026-09-11-wwv-external-truth-and-comb-choice.md` for the +0.12 ppb run's
conditions: **no antenna, no pad, no splitter state** — and, on my re-check, **no tune
frequency**. The only source for "tune 10.3 MHz" is line 30 of the `wwv-external-truth`
memory note ("keep the carrier off DC — centre 10.3 MHz for a 10 MHz target"). A memory note
is not a measurement record.

Two things corroborate 10.3 without proving it:

- The doc's own line 16 says the DDC "mixed nowhere near where it was", i.e. the centre was
  off the carrier — consistent with 10.3, silent on the number.
- **10.000 MHz as a tune is the half-spacing degeneracy** (312.5 spacings): `wwvrun`'s
  measured table gives "10.0000 MHz (0.500 of a spacing) discriminant −24.4 dB, 0 lines,
  FAILS". The 09-11 run produced n=8 valid fits, which it could not have done at that tune.
  So the tune was *not* 10.000; that it was 10.3 rather than some other off-grid value rests
  on the memory alone.

**So "tune is excluded" should read: excluded, assuming the 09-11 tune was 10.3 MHz as the
memory states and as the fit's success implies.** Survey's proposed re-measurement at
10.000 MHz would not close this — it would return 0 lines by the degeneracy — and the direct
comparison at 10.3 is already done (BBG2 today: +169 ppb).

One consistency check that does hold: the 09-11 doc records BBG2's crystal as "3.6 ppm off";
today's comb slope on BBG2 gives **+3.59 ppm**. Same unit, same clock, twelve days apart.

**The antenna narrows to the pre-09-15 set** (6" whip, folded-T, rabbit ears, the 39.4/46 cm
dipole, or the VHF dipole) because the directional arrived 09-15 — and no further, because
the ledger's antenna table is indexed by result row rather than by date × receiver. Survey
is adding a date-indexed column. **A table you cannot query by "what was true on day X" is
the wrong shape for provenance**, and that is the same defect as the 10-of-91 audit above,
seen from the index side.

## MECHANISM ESTABLISHED (Caleb, from the code; verified by the lead): 22-bit DDC quantisation

`rtlsdr_set_if_freq` programs the RTL2832's DDC NCO into a **22-bit register** as
`if_freq = (f · 2²²) / xtal` by **integer division**. At 28.8 MHz that is a
**6.866455 Hz grid**, and the tune truncates onto it. Verified arithmetic:

| tune | truncation residual |
|---|---|
| 9.984 MHz | 2.655 Hz |
| 10.300 MHz | 1.526 Hz |
| **predicted carrier shift between tunes** | **+1.129 Hz** |
| measured, BBG0 | +1.133 Hz |
| measured, BBG2 | +1.120 Hz |

**Why two units with different clocks was the decisive design, not just twice the data.**
The rival mechanism — the clock-scaled shift of band centre, `fc·e` over the 316 kHz tune
step — predicts −0.049 Hz on BBG0 (e = −0.15 ppm) and **+1.134 Hz on BBG2** (e = +3.59 ppm).
On BBG2 the two mechanisms are degenerate to 5 mHz; **only BBG0 discriminates, and it picks
the register.** A single-unit result on BBG2 could not have told them apart.

**What this licenses:** the ~110 ppb tune effect is deterministic, computable from the
requested frequency alone, and identical across every RTL2832 with a 28.8 MHz crystal. It
is therefore **correctable without measurement**: `ddc_offset_hz = f_req mod 6.866455`
(sign per the DDC landing low). Caleb records it per block as `ddc_offset_hz` (`7991c74`).

**What it does NOT license yet:** applying it. `lo_err_hz` (combrun.py:258) is
`intercept − fc·(r_clock − 1)` — the synthesiser's landing error with the clock term
*removed* — so `(apparent − lo_err_hz)/r_clock` double-counts the clock, which is exactly
the +3500 ppb on BBG2 above. Caleb's raw-intercept form `(reported − intercept)·r` is
model-correct but validated on one unit; he has demoted it to a side column pending per-block
`intercept_hz` on ≥2 units. The sharp prediction for that run: **`intercept_hz −
ddc_offset_hz` is constant across tunes on any one unit.**

**Consequence for +280 ppb:** it is ~+170 ppb of real residual plus **+1.13 Hz (113 ppb) of
22-bit truncation at 9.984 MHz**. Deterministic, and now derivable from a datasheet-level
fact rather than fitted.

---

## RESOLVED: +0.12 and +280 are TWO ESTIMATORS, not two measurements (Caleb's claim, confirmed on both units)

Caleb found that `2026-09-11-broadcast-timestamped-against-comb.md` §"Why two parameters,
not one" states the model `f_true = A + B·f_baseband` (A = the LO actually mixed by,
B = R_true/R_reported), notes that scale-only leaves a 3.7 Hz residual because *"no scale
factor can absorb a constant offset"* — and that `wwvrun` fits only the scale. **So the
+0.12 ppb run used the two-parameter method and the +280 runs used half of it.**

**Verified from the code, not from memory.** `wwvrun.py:165`: `corrected = apparent × rr`,
scale only. `combrun.py:253`: `f_app = [LO_rep − LO_act/r] + (32000/r)·n`, which for any
true frequency F is `f_app = LO_rep + (F − LO_act)/r`, inverting to

    F = (fc − lo_err_hz) + (f_app − fc) · r_clock        (LO_rep = fc; LO_act = fc − lo_err, line 258)

That is the 09-11 model exactly. Applied to today's data — 601 + 300 blocks:

| | `wwvrun` (scale only) | **combrun's full model** | lo_err | fc·(r−1) |
|---|---|---|---|---|
| BBG0 10.300 | +171.6 ppb | **+15.3 ppb** (IQR +11..+19) | +3.072 Hz | −1.590 Hz |
| BBG0 9.984 | +273.7 | **+14.0** (IQR +10..+18) | +4.168 | −1.621 |
| BBG2 10.300 | +169.1 | **+16.8** (IQR +13..+20) | +38.533 | −37.008 |
| BBG2 9.984 | +281.9 | **+16.2** (IQR +13..+20) | +38.528 | −35.871 |

**Four arms, two units with clocks 25× apart, a 110 ppb tune term — all collapse to
+14–17 ppb.** Tune-independent to ~1 ppb on each unit; unit-independent to ~2 ppb.

### What this settles

- **The abstract's +280 ppb is an artefact of a half-applied model**, not a property of the
  dongle, the chain, or the day. The same data, corrected by the model the project already
  had on 2026-09-11, reads ~+15 ppb.
- **The "~+170 ppb unexplained residual" reported earlier in this file is withdrawn.** It
  was `−(lo_err + fc·e)` on both units.
- **The 22-bit DDC term is inside the intercept**, as the mechanism section says. On BBG0
  `lo_err` carries the 1.1 Hz between tunes; on BBG2 `fc·e` carries it (and the two are
  degenerate there, which is why only BBG0 discriminated the mechanism). The model uses the
  sum, so it works on both.
- **The morning's retraction was right about its specific claim and wrong about the
  conclusion.** "The tune dependence IS `lo_err` leaking through" was false on BBG2 — but
  "the tune dependence is the *intercept* leaking through," with the intercept properly
  defined as `lo_err + fc·e`, is true on both. I retracted the variable, not the mechanism,
  and should have said so.

### What it does not settle

**+15 ppb today against +0.12 ppb on 2026-09-11 — a 0.15 Hz question, not a 28 Hz one.**
That residual is now small enough that chain, antenna, and day are all plausible, and the
09-11 run's unrecorded conditions (antenna, pad, splitter, tune) are exactly what would
decide it. Caleb owns that reconstruction.

**Confidence on the correction:** derived from `combrun`'s own stated model and reproduced
against the 09-11 method by two independent routes (doc text; code), then confirmed on 901
blocks across two units. Not yet: validated with per-block `intercept_hz` recorded by the
tool itself — Caleb's `7991c74` now does that, and the NooElec/BBG2 run is the confirmation
with a sharp expected value: **~+15 ppb on both tunes.**

---

## VALIDATED 2026-09-24, with the tool's own per-block observable (BBG2, 300 blocks)

The run the previous section called for: same script, `wwvrun` now recording `intercept_hz`,
`ddc_offset_hz` and `xtal_hz` (28.8 MHz, read from the device) on every block. Two
predictions were written before the data; here is what each did.

| | 10.300 MHz (n=150) | 9.984 MHz (n=150) |
|---|---|---|
| ADC peak median / max | 0.324 / 0.384 | 0.323 / 0.430 |
| `wwvrun`, scale only | +168.8 ppb | +281.3 ppb |
| **full model, `(f_app − intercept_hz)·r`** | **+16.3 ppb** (IQR +14..+21, sd 5.2) | **+15.7 ppb** (IQR +12..+19, sd 5.8) |
| full model via `lo_err` (cross-check) | +16.3 | +15.7 |
| `intercept_hz` (measured by the fit) | **+1.524 Hz** | **+2.654 Hz** |
| `ddc_offset_hz` (computed from the register) | **−1.526 Hz** | **−2.655 Hz** |
| `intercept_hz + ddc_offset_hz` | −0.002 Hz (sd 0.004) | −0.001 Hz (sd 0.008) |

**Prediction 1 — "~+15 ppb on both tunes" — CONFIRMED.** 15.7 vs 16.3, on the tool's own
recorded intercept with no reconstruction. The two algebraic forms of the model agree to
the last digit.

**Prediction 2 — "`intercept − ddc_offset` constant across tunes, ≈ 0" — FAILED AS WRITTEN,
and the failure is a sign convention.** The difference reads +5.31 vs +3.05 Hz. But the
*pairs* are equal and opposite to 2 mHz on both tunes: the fitted intercept is
`−ddc_offset_hz` because `wwvrun.rtl_ddc_offset_hz` returns `(floor(ex) − ex)·xtal/2²²`,
negative when the DDC lands low, while the fit's intercept `LO_rep − LO_act/r` is positive
for the same event. **The invariant is the SUM, and it holds at −0.002 and −0.001 Hz with
sd < 0.01 Hz.** Reported as a failed prediction first, per the agreement with Caleb; the
explanation is arithmetic, not a story.

**What the sum being zero means:** the comb fit's measured intercept — an observable — equals
the 22-bit truncation residual computed from nothing but the requested frequency and the
crystal. **The register model predicts the tool's own observable with no free parameter.**
That is the third and strongest leg of the confirmation: the 09-11 document's method, the
model line in `combrun.py:253`, and now the instrument's own per-block recording, all
agreeing. On this unit and this crystal, `ddc_offset_hz` could replace the fitted intercept
outright; on a receiver with an unknown or drifting DDC it could not, which is why
`comb_scale.correct()` prefers the measured intercept where one exists.

**Gates:** 212 of 300 pass all gates. The new `adc_headroom` gate flagged blocks above 0.4
(max 0.430 on the on-line arm); the `fit_resid` gate remains uncalibrated for dongles.
Both are flags; every block is recorded.

*Records note, 2026-10-07: the MadHat `~/NOTES/` and `~/combprove/` files cited on this page were moved off MadHat's SD card to `gt:~/bbg-archive/madhat-home/` under the same relative paths, verified identical by a full sha256 manifest.*
