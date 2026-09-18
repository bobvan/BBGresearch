# Pre-registered: does comb+PPS recover a reference we deliberately broke?

**Date:** 2026-09-18, written BEFORE the measurement · **Status:** prediction

## Why this one is different from everything before it

Every demonstration of comb+PPS in this project has removed an error **we did not control**:
a dongle's TCXO drifting on its own, an LO landing where it pleased. A referee can always
attribute that to luck or to selection — we corrected something that happened to be wrong,
and we chose which wrongness to report.

This experiment **sets the error**. The USRP X310 can run its RX chain from its internal
TCXO or from an external GNSS-disciplined 10 MHz. `x310-clock-source-not-set` measured the
internal TCXO at **+1.35 ppm** on every absolute frequency. So we can hand the receiver a
known-bad reference on purpose, of known size, and ask whether comb+PPS recovers the same
answer it gives with the good one.

**That is a control arm, and we have not had one.**

## The trap that must be recorded, not just avoided

`ref_locked` reads **true in both states**. A receiver reporting a locked reference is not
reporting a *correct* one. This is recorded here because it is part of the result: an
operator following the obvious indicator would not know which state they were in.

The artefact must capture `ref_locked`, `clock_source` and `time_source` in **both** arms.

## The predictions, written first

Same antenna, same injected comb, same analysis, only the X310's reference changed.

| | uncorrected | comb-corrected |
|---|---|---|
| external GNSS 10 MHz | near nominal | near nominal |
| **internal TCXO** | **offset ≈ +1.35 ppm** | **recovers to the external arm** |

1. **The uncorrected internal-TCXO arm shifts by ≈ +1.35 ppm** relative to the external arm.
   At 518.3 MHz that is ≈ **+700 Hz**. If the shift is not within a factor of ~2 of that,
   the +1.35 ppm figure or our understanding of the clock path is wrong, and that is the
   result.
2. **The two comb-corrected arms agree** far better than the two uncorrected arms — the
   whole claim of the technique. Quantitatively: agreement to **better than 0.05 ppm**,
   which is where the dongle work lands, would be a clear pass; agreement no better than
   the uncorrected difference would be a clear failure.
3. **The comb-derived clock ratio in the internal arm reads ≈ +1.35 ppm** relative to the
   external arm — i.e. the correction is not a black box, it *measures* the error we
   introduced, and the measured value should match the independently-known one.

Prediction 3 is the sharp one. Predictions 1 and 2 could both be satisfied by a method that
merely regresses everything toward a common answer; 3 requires the method to report the
right magnitude for an error whose size was established by other means.

## What a failure would mean

- **1 fails, 2 and 3 pass**: the +1.35 ppm figure is stale — the TCXO has aged or the
  measurement conditions differed. The technique is unharmed.
- **2 fails**: comb+PPS does not remove a reference error of this size at this frequency.
  That is a substantive limit on the technique and must be reported as one.
- **3 fails while 2 passes**: the correction is working for a reason we do not understand,
  which is worse than it sounds and blocks any claim that the method *characterises* a
  receiver rather than merely improving it.

## Conditions to hold fixed

One antenna, one injected comb, one splitter; both arms captured in the same session with
the same comb pad and the same analysis code. **Interleave the two reference states rather
than running them in sequence** — this project's standing rule, and the rule I violated
last night by splitting an 8 h run into two 4 h halves, which left two candidate
explanations for an anomaly and no way to separate them.
