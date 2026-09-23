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
