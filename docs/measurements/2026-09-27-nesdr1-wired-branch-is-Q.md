# NESDR1's wired direct-sampling branch is Q, not I — and a dead constant is exactly what an unwired pin looks like

**2026-09-27, NewHat.** An ADC-liveness sweep settled in three minutes what a day of
estimator-based comb tests had confused, and it **retracts two claims of mine plus one standing
entry in the project record.** Confidence: **measured**.

## The sweep

`nh_adcsweep.py`. Distinct ADC codes (min over I and Q), 2.048 MS/s, 1 s per point. **No comb and
no antenna are required**, because the thing to explain is a *dead constant* and a live
direct-sampling front end returns noise regardless of what is on the connector. A quiet band is
still many codes; a stuck converter is one.

| tune MHz | BBG0 `direct=2` (wired) | BBG0 `direct=1` (**known unwired**) | NESDR1 `direct=1` | NESDR1 `direct=2` |
|---|---|---|---|---|
| 0.5 | 170 / 20.9 LSB | **2 / 0.71** | 10 / 6.7 | **191 / 113.9** |
| 1.0 | 191 / 23.1 | **1 / 0.71** | 5 / 3.2 | **191 / 93.3** |
| 2.0 | 185 / 21.4 | **1 / 0.71** | **1 / 0.71** | **88 / 10.1** |
| 3.0 | — | **1 / 0.71** | **1 / 0.71** | **67 / 6.5** |
| 5.0 | — | **1 / 0.71** | **1 / 0.71** | **55 / 4.5** |
| 7.0 | 29 / 3.2 | **1 / 0.71** | **1 / 0.71** | **37 / 3.5** |
| 10.0 | 34 / 3.1 | **1 / 0.71** | **1 / 0.71** | **38 / 3.9** |
| 12.0 | 24 / 2.2 | **1 / 0.71** | **1 / 0.71** | **33 / 3.6** |
| 14.0 | 25 / 2.0 | **1 / 0.71** | **1 / 0.71** | **31 / 2.3** |

## Finding 1 — NESDR1's wired branch is **Q (`direct=2`)**, the same as the Blog units

Live at every tune from 0.5 to 14 MHz. And at MF it is **hotter than BBG0** — 114 and 93 LSB rms
against BBG0's 21 and 23 — which is the direction the vendor claims (*"compared with RTL-SDR v3, HF
SNR is improved by up to 15dB"*, doclib `nesdr-smart-sdr`).

**RETRACTED: `CLAUDE.md`'s row and `GLOSSARY.md` both said NESDR1 = `direct=1` (I), "the
OPPOSITE" of the Blog units**, citing a 2026-09-26 measurement (I giving MF 8.0 / HF 7.4 dB comb, Q
reading 2.5 dB). That is backwards. The sweep is far more direct evidence than a comb-detection
comparison: raw converter liveness at nine frequencies, no estimator in the path.

**Consequence: every NESDR1 measurement I took on 2026-09-27 before this sweep used `direct=1`** —
the dead branch — **and is void.** That includes "NESDR1's leg shows no comb" and the stronger claim
that *"as fitted there is no band in which NESDR1's watermark can be verified."* Its Q branch gives
it 0.5–14 MHz.

## Finding 2 — ⚠ a dead constant is exactly what an UNWIRED pin looks like

I was ready to call NESDR1's path **faulty** on the grounds that `rms = peak = envelope median =
0.00555` (±0.5 LSB on every sample) is something "no working receiver produces."

**The control refuted it.** BBG0's I branch is *known unwired* (+1.29 dB against a +3.00
between-bins control, `docs/design/lo-free-hf-timestamping.md`) and reads **1 code, 0.71 LSB, peak
0.0055 at every tune** — bit-identical to the NESDR1 readings I was calling a fault. **So the
signature cannot separate "unwired" from "faulty" and my fault claim had no support.**

The script says `INCONCLUSIVE` rather than implying a fault when its control reads near-constant,
and that is the branch that actually executed.

**What does separate them is the FREQUENCY DEPENDENCE, not the signature.** An unwired pin is
uniformly stuck (BBG0 I: 1 code at 0.5 MHz *and* at 14 MHz). NESDR1's I branch is live at 0.5,
marginal at 1.0, stuck from 2.0 — a connected-then-cut-off pattern, which is a filter or a partial
connection, not a floating input. **The transition is the evidence; the dead reading never was.**

## Finding 3 — an earlier reading the same day is superseded

Before the reboot I measured NESDR1 at 6.432 MHz reading 0.00555 on **both** branches and reported
the identical values across branches as proof no real receiver behaves that way. This sweep shows
`direct=2` live at 5 and 7 MHz. The earlier reading predates a reboot and several USB re-plugs
during which the DVB/usbfs fault was being cleared, so it is **superseded, not reconciled** — the
dongle was very likely still in a bad state. Kept because the inference drawn from it was wrong in a
way worth recording.

## Why this test worked when a day of comb tests did not

It removes the estimator. Every earlier NESDR1 conclusion came through `comb_grid_db` or
`pps_parity_db` — detectors with grids, medians, notches and gates, each with its own failure modes,
run against a signal that was itself absent or in doubt. **Counting distinct ADC codes has no free
parameters and no reference signal**, so it answers "is this converter sampling anything" without
depending on anything else being right. When a chain has several suspects, measure the one that
needs no other part to be working.

## Conditions

NewHat, PHC `001b21f04ae4`, pins established via `require_signals.establish()` and recorded
(`SDP0 2 0`, `SDP1 2 1`) though the test needs neither. 2.048 MS/s, 1 s per point, no gain control
in direct sampling. Dongles by **serial** — BBG0 index 0 and NESDR1 index 1 at the time of this run,
reversed from earlier the same day. Whips as fitted: 72 cm on BBG0, 14.4 cm on NESDR1 (claims). The
comb was **absent** throughout and is not used.
