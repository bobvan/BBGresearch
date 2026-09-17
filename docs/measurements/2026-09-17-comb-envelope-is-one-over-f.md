# The comb envelope is 1/f across 11:1 — the edge is under 0.75 ns, and that lever is spent

**Date:** 2026-09-17 · **Confidence:** measured (envelope), derived (edge-rate bound)

## Conditions

| | |
|---|---|
| Host / receiver | NewHat, RTL-SDR BBG0, 2.4 MS/s, 2²¹ samples, tuner gain 22.9 dB throughout |
| Chain | comb → high-pass, **no pad**; PPS → 3 dB pad; resistive splitter; antenna port terminated |
| Comb | 32 kHz from the i210 PEROUT (SDP1, chan 1) |
| Sweep | 19 tunes, 80–900 MHz, 2 captures each; 17 usable (500 and 840 MHz rejected on fit residual) |
| Observable | on-grid line level minus median floor, median over ~75 comb lines |

## Why line-over-floor is the right observable, and what it does not cancel

With the antenna port terminated the noise floor is the receiver's own input-referred
kTB·NF, which passes through the same conversion gain G(f) as the comb line. Their **ratio**
is therefore independent of G(f) — which is what makes a level comparison across an 11:1
frequency span meaningful on a receiver whose gain is nothing like flat.

Two terms do **not** cancel and are corrected explicitly:

- **The high-pass is in the comb path.** Its measured |S21| is divided out (−5.29 dB at
  80 MHz, −0.3 dB across UHF).
- **Receiver input mismatch happens before the LNA**, so it attenuates the comb but not the
  receiver's own noise. Corrected using the measured mismatch loss (0.25 dB at 80 MHz
  rising to ~2.9 dB at UHF). **Measured on BBG1; BBG0 is the same model and assumed to
  match — assumed, not measured.**

## Result: the envelope is 1/f, and nothing else is visible

| | |
|---|---|
| Pure 1/f predicts, 80 → 900 MHz | **21.02 dB** of fall |
| Measured fall (corrected) | **20.67 dB** |
| Agreement over an 11.2:1 span | **0.35 dB** |

Fitting `A(f) ∝ (1/f)·|sinc(π·t_r·f)|` — the 1/f is the comb's own harmonic roll-off and
has to be in the model or it gets absorbed into `t_r` — the best fit is `t_r → 0`. A pure
1/f fits with 2.34 dB rms against a capture-to-capture scatter of 0.90 dB; every non-zero
`t_r` fits worse.

| t_r | rms resid | extra loss at 900 MHz | verdict |
|---|---|---|---|
| 0.3 ns | 2.40 dB | −1.06 dB | consistent |
| 0.5 ns | 2.59 dB | −3.09 dB | consistent |
| 0.8 ns | 3.61 dB | −9.30 dB | marginal |
| 1.0 ns | 5.60 dB | −19.14 dB | **excluded** |
| 9.0 ns | 11.13 dB | −28.96 dB | **excluded** |

> **t_r < 0.75 ns**, first sinc null above **1.33 GHz**.

## Consequence: the edge-rate lever is spent

`three-levers-for-comb-reach-at-uhf.md` lists **+29.5 dB** from taking the edge from 9 ns
to 0.3 ns. That arithmetic is right; its premise is not. The edge is not 9 ns.

At 545 MHz the sinc loss is 34.39 dB for a 9 ns edge but only **2.53 dB at 0.75 ns** and
0.39 dB at 0.3 ns. So:

| improvement | gain at 545 MHz |
|---|---|
| from the assumed 9 ns → 0.3 ns | +34.0 dB (the claimed lever) |
| from the measured bound 0.75 ns → 0.3 ns | **+2.15 dB** |
| from 0.5 ns → 0.3 ns | +0.70 dB |

**At most ~2 dB remains, not ~29 dB.** Faster edges are no longer a route to comb reach on
this bench; the comb's own 1/f harmonic roll-off is what sets the UHF level, and that is a
property of a square wave, not of a driver.

This does not touch the other two levers: the high-pass (+25.6 dB measured, and delivered)
and comb frequency (32 k → 200 k, +15.9 dB, unconditional because the edge term depends on
f alone).

## Superseding the earlier pair measurement

The 521-vs-545 free rider gave +3.4 dB and was recorded as refuting 9 ns without
determining a value, because `|sinc(π·t_r·f)|` is non-monotonic in `t_r`. The sweep
resolves it: over an 11:1 span a single `t_r` must explain the whole curve, and the answer
is that no sinc roll-off is visible at all. The +3.4 dB between 521 and 545 MHz is
therefore **not** envelope structure — it is scatter (the sweep's own capture-to-capture
spread is 0.90 dB, and neighbouring points in the sweep move by 2–3 dB).

## What this does not settle

- The 1/f envelope assumes a square wave into a flat path. The **resistive splitter's**
  own response is not separated here.
- Only one receiver, one comb frequency, one gain.
- The mismatch correction is from a different physical dongle of the same model.
