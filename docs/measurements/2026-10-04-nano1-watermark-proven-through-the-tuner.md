# The watermark proven from the RF on NANO1, through the tuner, 50–519 MHz — and a verdict rule that could never pass

*Caleb, 2026-10-04 00:44–00:49Z, MadHat (FoB0). First injected-signal measurement on a tuner-only receiver.*

## Chain (Bob, 2026-10-04): watermark through the resistive divider, antenna port TERMINATED

SDP0 PPS → 3 dB pad, SDP1 32 kHz comb → 13 dB pad (Bob's values as carried for BBG1, **not stepped**), resistive
combiner, combiner's antenna port under a 50 Ω load, output straight into NANO1 (NESDR Nano 3, tuner-only). So the
only RF in the capture is the watermark. Pins read `2 0 / 2 1` before and after; nothing was armed by the proving
tool. `tools/combprove.py`: 2.4 MS/s, 6 s per tune, tuner gain 29.7 dB, raw int8 IQ kept per tune on MadHat.

## 1. Three statistics at five tunes

| tune MHz | ADC peak | comb on/mid, median fold, notched | rival grids: 8 / 16 / **32** / 64 kHz | 12.5 / 25 / 50 / 100 kHz | PPS parity (odd−even) |
|---|---|---|---|---|---|
| 50.000 | **0.884** | +33.95 dB | 42.9 / 43.1 / **44.6** / 42.0 | 30.9 / 31.1 / 31.5 / 31.5 | +0.81 |
| 100.000 | **0.798** | +47.27 | 46.9 / 47.0 / **47.0** / 44.4 | 34.1 / 34.4 / 34.5 / 34.6 | +0.07 |
| 162.550 | 0.637 | +49.54 | 44.7 / 44.8 / **44.9** / 42.4 | 31.0 / 31.5 / 31.8 / 32.0 | **+20.82** |
| 300.000 | 0.341 | +42.50 | 32.8 / 32.9 / **32.9** / 33.1 | 23.8 / 24.0 / 24.1 / 24.0 | **+12.67** |
| 519.000 | 0.189 | +42.68 | 32.2 / 32.2 / **32.3** / 30.4 | 21.3 / 21.4 / 21.4 / 21.4 | +1.80 |

**Comb: proven at every tune.** On/mid in a *median* fold — immune to a handful of carriers by construction — reads
+34 to +50 dB. And the rival-grid pattern is the structured one: the four spacings that are divisors or multiples
of 32 kHz tie within 2 dB, the four that are not sit **11–13 dB lower**.

**PPS: proven at 162.55 and 300 MHz** (parity +20.8 and +12.7 against a 12 dB gate); **not detected at 50, 100 and
519 MHz** on this receiver at this gain and pad (≤ +1.8). Not "absent": at 50 and 100 MHz the comb alone drives the
converter to 0.80–0.88 of full scale, and a 1 Hz click riding under a comb at −1 dBFS is not what the parity test
was validated on; at 519 the PPS's own harmonics are weak. One detection per capture plan is what the ambiguity
needs; this says which tunes supply it on NANO1.

## 2. The verdict rule in `combverify` could never pass on a real comb — and why the tie is the signature

The tool reported **NOT PROVEN** at every tune while on/mid read +47 dB, because its rule demands the declared grid
beat *every* rival by 6 dB. It cannot: a line at an odd multiple of 32 kHz lands in **one phase bin** of any fold
whose spacing divides 32 kHz (8, 16) or is a multiple of it (64), so those rivals **tie by construction**. The
discriminating rivals are the non-divisors — 12.5, 25, 50, 100 kHz — which scatter the lines across phase bins.
Corrected rule in `combprove.py`: declared must beat the best **non-divisor** by ≥ 6 dB *and* the divisor family
must tie within 4 dB. Re-evaluated on tonight's captures: **COMB PROVEN at all five tunes** (margins +11.3 to
+13.0 dB, divisor spread 1.0–2.6 dB).

⚠ The CLAUDE.md RULE 1 row quotes a *different* structured pattern from 2026-09-20 ("32 k +10.5, 16 k +5.1,
64 k +0.0") in which 16 kHz did **not** tie. That came from the earlier on/mid scorer at HF, not from
`combverify`'s fixed-bin fold, and the two patterns are not in conflict: each scorer has its own signature. The
durable rule is the one the physics gives: **a lone carrier scores every rival alike; a comb separates divisors
from non-divisors.** Measured both ways tonight (§3).

## 3. The proof the glossary names: a driven → driven toggle at 100 MHz

SDP1 re-armed 32 kHz → **1 Hz** (driven, never `func=NONE`) → 32 kHz with `--align`; three 6 s captures.

| SDP1 | sysfs pins | ADC peak | on/mid | 32 k | 50 k / 100 k / 25 k | PPS parity |
|---|---|---|---|---|---|---|
| 32 kHz, as found | `2 0 / 2 1` | 0.790 | **+47.66 dB** | +47.06 | 34.7 / 34.7 / 34.5 | +2.38 |
| **1 Hz** (off-arm) | `2 0 / 2 1` | 0.804 | **+2.51 dB** | +8.29 | 11.7 / 11.8 / 10.6 | +9.98 |
| 32 kHz, re-armed | `2 0 / 2 1` | 0.749 | **+47.34 dB** | +46.92 | 34.5 / 34.5 / 34.5 | +1.76 |

**A 45 dB toggle contrast through the tuner, with the pin dump reading `2 1` all three times** — sysfs cannot tell
1 Hz from 32 kHz, which is RULE 1's whole point. With SDP1 at 1 Hz the rivals go *flat* (+8.3 vs +11.7, no
structure): the carrier signature, from the crystal lines and the residual. The ADC peak barely moved (0.79 → 0.80),
so at 100 MHz the converter is being driven mostly by something other than the comb lines' power — the 1 Hz square's
own broadband edges and the crystal harmonics — which is also why PPS parity *rose* to +10 with a second 1 Hz square
on SDP1. **MadHat's comb epoch moved at 00:48:23Z and 00:48:40Z** (nothing was live; change notice sent).

## Level-budget input (BETWEEN-ratio, for the antenna-leg work)

With the 13 dB comb pad set for BBG1's direct-sampling MF rail, **the comb alone drives NANO1 to 0.88 of full scale
at 50 MHz and 0.80 at 100 MHz** at gain 29.7 — the tuner path at VHF is far hotter than the direct path at MF. On
this receiver the VHF comb needs either more pad on the comb leg or less gain, before any antenna is added; at UHF
(0.19) there is room. Pads are claims until stepped.

## Not established

- The comb's *level* in dBm (pads not stepped); the PPS at 50/100/519 (not detected ≠ absent); whether the toggle
  contrast holds at UHF (done at 100 MHz only); any harmonic-fit quantity (this proves presence, it does not fit —
  and a fit on this receiver must exclude n ≡ 0 (mod 900), the crystal's own harmonics).
