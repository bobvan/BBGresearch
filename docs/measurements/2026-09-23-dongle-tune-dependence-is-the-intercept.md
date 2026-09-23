# The dongle's WWV tune dependence is REAL, and it is the comb INTERCEPT leaking through a slope-only correction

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
