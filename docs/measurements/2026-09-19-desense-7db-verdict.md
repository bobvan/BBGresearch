# 7 dB pad is TOO HOT on the dongle's UHF tuner path — but the rule's "safe" branch was unreachable

**Date:** 2026-09-19 21:12–22:12 CDT · **Instrument:** RTL-SDR (BBG0) through its
**R820T tuner**, 518 MHz, gain 40.2 dB, 2.4 MS/s, 2^18 samples, 25 s cadence ·
**Design:** Survey's pre-registered check, ch26 measurement / ch22 control, with a
3-block comb-OFF bracket · 150 records · **Confidence:** measured.

## Verdict

| channel | comb | best-σ (median) | slots over threshold | clean |
|---|---|---|---|---|
| **ch26** (measurement) | **ON** | **5.45** | **0/328 = 0.0%** | 10/72 |
| ch26 | OFF | 9.44 | 8/15 = 53.3% | 2/3 |
| ch22 (control) | ON | 11.23 | 326/327 = 99.7% | 12/72 |
| ch22 | OFF | 11.27 | 14/14 = 100% | 3/3 |

**The comb costs ch26 3.99 σ and costs ch22 0.04 σ.** The control behaving as a
control is what makes this a measurement of the comb rather than of the evening's
propagation. With the comb on, **zero of 328 ch26 slots cleared threshold**; with it
off, 8 of 15 did. By the pre-registered rule (below ~10 σ → too hot) **7 dB fails**.

## A limitation of the rule itself, which the data exposes

The rule reads: *above ~12 σ with no lost blocks → 7 dB safe; below ~10 → too hot.*
**Tonight the "safe" branch was unreachable.** With the comb OFF, ch26 reached only
**9.44 σ** — already below 10. So ch26 was weak for reasons unrelated to the comb,
and *any* comb cost, however small, would have been reported as "too hot".

This does not overturn the verdict: the **differential** is 4 σ, it is large, and the
control pins it to the comb. But it means the absolute threshold conflates "the comb
is too hot" with "the channel is weak tonight", and only the differential is sound.
**The rule should be restated on the comb-ON minus comb-OFF difference, not on the
absolute σ**, so that it can return "safe" on a night when the channel is poor.

## Scope — this does NOT automatically condemn tonight's phase 2

The measurement is the **RTL-SDR through its R820T tuner at 518 MHz**. Tonight's
phase 2 runs on two different paths:

* **WWV on the dongle at 2.5/5/10 MHz in DIRECT SAMPLING** — which bypasses the
  R820T tuner entirely ([direct sampling on the dongle](../design/lo-free-hf-timestamping.md)). The compression point that
  desensed ch26 is inside a tuner that is not in that signal path.
* **The AM census on the X310 BasicRX** — a different receiver, different front end,
  different gain.

So this is a finding about the dongle's UHF tuner path — Survey's ATSC territory —
and phase 2's data must be judged on its own evidence, not condemned by inheritance.
Whether 7 dB is also too hot for direct-sampling HF is a **separate, unrun test**.

## Capture cleanliness: 123/150 not clean, and it does not affect the verdict

82% of captures failed a loss check, which is worth chasing on its own. It does not
change this result:

* σ is the same clean or not: ch26 **5.37 vs 5.46**, ch22 **11.23 vs 11.22**.
* The apparent "comb ON is dirtier" correlation (22/144 vs 5/6) is **confounded**:
  all six comb-OFF blocks ran at minute 0.0–0.1, and the clean rate in the first
  10 minutes was 8/30 against 19/120 afterwards. It is a run-start effect, not a comb
  effect. Not reported as a comb finding.

## The null detector's first live outing

Every phase-2 record carried a `comb_null` stamp, as intended: **91/91 WWV and 5/5
census records `OK`**, `adj` 28.64–28.67 ppm, f_m ≈ 4418 Hz, 35.3 ppm from the
nearest null. The non-root log fallback worked in the capture process as an ordinary
user, which was the thing most likely to have silently degraded to `UNKNOWN`.
