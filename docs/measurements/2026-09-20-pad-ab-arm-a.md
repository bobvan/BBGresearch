# Pad A/B, arm A: the 7 dB flat pad costs ch26 4.94 σ — and the capture path was fixed underneath it

**Date:** 2026-09-20 11:54–12:57 CDT · **Arm A of a two-arm A/B**: 7 dB flat pad in
the comb path (PPS 3 dB), against arm B's high-pass with no pad, to be run after a
hardware swap · RTL-SDR BBG0, 2.4 MS/s, 2^18 samples, ch26 measurement / ch22 control,
25 s cadence · 168 records · **Confidence:** measured.

## Result

| ch | phase | n | best-σ (median) | slots over threshold |
|---|---|---|---|---|
| **26** | start bracket (comb off) | 6 | 10.53 | 26/27 = 96% |
| **26** | **comb ON** | 72 | **5.47** | **0/330 = 0.0%** |
| **26** | end bracket (comb off) | 6 | 9.86 | 21/27 = 78% |
| 22 | comb ON | 72 | 11.17 | 325/325 = 100% |
| 22 | brackets | 12 | 11.26 / 11.23 | 100% |

**The comb costs ch26 4.94 σ and the ch22 control 0.09 σ.** Stated as the controlled
difference, per the restated decision rule — an absolute threshold cannot separate
"the comb is hot" from "the channel is weak tonight"
(`selecting-on-a-two-cause-statistic`).

Larger than 2026-09-19's 3.99 σ, and consistent with it: propagation is better today
(ch26 comb-off 10.41 σ against 9.44 σ), so there is more signal for the comb to take.

## Bracketing both ends earned its keep immediately

Bob's call, and the first thing it showed:

| ch | start | end | drift over the hour |
|---|---|---|---|
| **26** | 10.53 | 9.86 | **−0.67 σ** |
| 22 | 11.26 | 11.23 | −0.02 σ |

A start-only bracket — which is what `desense7` does natively, and what 2026-09-19
used — would have measured the final blocks against a reference an hour stale. Here it
is 14% of the effect, not enough to move the verdict, but exactly the magnitude that
would matter in a closer comparison, which arm B may be. **The end bracket was obtained
without modifying the tool**, by a second invocation with `--hours 0
--comb-off-blocks 6`, tagged by `--config`.

## The capture path was silently fixed underneath this measurement

| run | clean captures |
|---|---|
| 2026-09-19 (old `rtldirect`) | **27/150 = 18%** |
| 2026-09-20 arm A (fixed) | **168/168 = 100%** |

Same `--nsamp`, channels and gain; the only change is this morning's `rtldirect`
cancel/copy fix. In hindsight it follows: the old callback made three copies into a
growing bytearray **and** called `rtlsdr_cancel_async()` from libusb's own event
thread, both of which make the event loop fall behind and produce the short/irregular
buffers the loss check was catching.

So the 82% not-clean rate flagged on 2026-09-19 as "worth chasing separately" is
resolved, and it was the same root cause as the 2^19 capture cap. **It also means the
2026-09-19 numbers came from a path dropping samples 82% of the time while today's do
not** — a further reason the A/B must be same-day arm-to-arm, not against last night.

## One anomalous block, examined and not a settling artefact

End-bracket block #1 (ch26) read 5.71 σ with a **19.0 dB noise floor against ~14 dB**
on every other ch26 comb-off block, and its grid fit failed (`mid` = None). The obvious
hypothesis — settling after the comb-off transition — is **wrong**: the start bracket's
first blocks are entirely normal (10.50 σ, floor 14.7). It is a single transient
interference burst.

Dropping the first block after each transition moves every median by ≤0.20 σ, so the
verdict is insensitive to it either way. Recorded rather than removed.

## Status

Arm A only. **This does not decide anything on its own** — the 7 dB pad was already
known to cost ~4 σ. The comparison is against arm B (high-pass, no pad) on the same
day through the same chain, and the prediction under test is that shaping the comb
beats attenuating it flat, because the 1/f envelope makes the UHF lines the scarce ones
while the low-frequency energy is what drives compression.
