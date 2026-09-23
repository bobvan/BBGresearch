# The 2.8 ns floor survives the active test that destroyed the 51 ns one

**2026-09-14, 07:20–08:20 UTC.** A pre-registered active test of the flat-TDEV floor reported in
[the corrected baseline](2026-09-14-corrected-baseline.md), repeating the method that exposed the
51 ns comb-equalisation "floor" as largely environmental.

**Why it was needed.** A stationary interferer produces a flat TDEV. The baseline streamed
continuously at 12.5 MS/s on a constant 4 s cadence, so host load was stationary *by
construction* — the exact condition under which pickup imitates a floor. And its reproduction
across days (2.78 vs 2.74 ns) does not discriminate: **reproducibility separates a real effect
from noise, not a real effect from a constant artifact.**

**Method.** Identical to the baseline (X310 + WBX, 192.6 MHz, 12.5 MS/s, 18 dB, 32 kHz comb,
comb armed once, re-latching, divisor assertion) with one variable added: genuine busy loops on
`ncpu − 1` cores, **5 minutes on / 5 minutes off, interleaved, six cycles**. CPU temperature
logged every measurement, because load and temperature are unavoidably confounded and only their
*time constants* separate them. Failed captures logged rather than dropped. **907 measurements,
12 phases, zero failed captures.**

> ## ⚠ MEASURED ON A BENCH THAT IS NO LONGER THE BENCH
>
> Everything here was measured on an **Intel i226** (`igc`). The live measurement chain moved to a
> reworked **Intel I210-T1** (`igb`) on 2026-09-14, on a different host. What carries
> over is not uniform, and one result **inverts**:
>
> | result | transfers? | why |
> |---|---|---|
> | the divisor rule, `1e9 % per_ns == 0` | **yes** | integer-ns PEROUT periods are a PTP-API property |
> | ζ = 0.639, N ≈ 0.9 (no noise averaging) | **yes** — verified | linuxptp 4.2 defaults; the new host sets no PI constants either |
> | the closed-loop standing-bias mechanism | **yes** | general to any servo on a quantized measurement |
> | the stale `set_time_next_pps` latch | **yes** | a property of the capture script, not the NIC |
> | the 8 ns tick | **probably** | i210/i225/i226 share a timing core — but unverified on the i210 |
> | the 2.78 / 3.36 ns floor | **no** | capture-path noise is physical: different silicon, board, routing |
> | −0.085 ns/°C thermal coefficient | **no** | physical |
> | **"`--align` is a no-op"** | **NO — IT INVERTS** | on the i210 an **unaligned PEROUT never starts at all**: 32 kHz unaligned gives nothing, ever |
>
> **The borrowing rule** (PePPAR-Fix, via Survey): **quantization is architectural; path noise is
> physical.** Share a timing core and the tick transfers; capture-path figures do not.
>
> `phcout.py` on the new host has already been reworked — alignment is the default there and an
> unaligned start is refused — so the tool is safe. This banner exists because **the prose was
> not**, and someone reading the `--align` result without the part name could have stripped it.

## Pre-registered predictions and the outcome

| hypothesis | prediction | observed |
|---|---|---|
| **pickup** | scatter steps up within ~1 sample of each edge; precedent 2.9× | **no** |
| **thermal** | slow rounded drift with temperature, no step at edges | **partly — in the mean, not the scatter** |
| **real floor** | no step; loaded scatter = idle scatter | **yes** |

## Result: no load effect on the scatter

| | epoch sd | CPU temp |
|---|---|---|
| load **off** (6 phases) | **3.208 ± 0.292 ns** | 50.8 °C |
| load **on** (6 phases) | **3.360 ± 0.397 ns** | 60.8 °C |

Difference **+0.152 ± 0.201 ns = +0.76 σ** — consistent with zero. Ratio **1.047×**.

**The load was real**: +9.9 °C, reproduced on all six cycles. Pickup at the 2026-09-09
magnitude (2.9×) would have put the loaded scatter at **9.30 ns**; it is 3.36. The **95% upper
bound on any load-induced increase is +17%**, against the +190% the precedent showed.

### The edge-step test, which is the fast discriminator

The 2026-09-09 finding turned on scatter stepping **within a single sample** of the load edge —
too fast for anything thermal. Binning by time since the edge:

| | 0–20 s | 20–60 s | 60–150 s | 150–300 s |
|---|---|---|---|---|
| off | 3.82 | 3.24 | 3.09 | 2.88 |
| on | 3.39 | 3.15 | 3.29 | 3.30 |

**No step.** The first bin after an edge is, if anything, *higher* in the idle phase than the
loaded one — i.e. noise, not a mechanism.

## What did move: a small thermal coefficient in the mean

| | epoch mean |
|---|---|
| load off | 1845.14 ns |
| load on | 1844.29 ns |

**−0.85 ns under ~10 °C of heating**, about **−0.085 ns/°C**, consistent across cycles. This is
the same structure the precedent found, with the roles swapped: there, load added noise without
biasing; here, load **biases slightly without adding noise**. It is far too small to matter at
the current 3 ns floor, but it is real and it will matter if the floor is ever pushed below a
nanosecond.

*Confidence: measured.*

## What this means

**The 2.8–3.2 ns floor is not host CPU switching noise.** The one mechanism that has previously
masqueraded as a floor in this project has been driven directly and does not account for it.

> **WITHDRAWN 2026-09-14, same day.** The paragraph below names the servo as the leading
> suspect. That was wrong: a third mechanism — **EXTTS quantization at 8 ns** — had never been
> on the list, and it explains the floor's magnitude, its flat TDEV, and its immunity to this
> test at once. See [the floor is quantization](2026-09-14-the-floor-is-quantization.md). The
> error is kept because its shape is instructive: having eliminated one of two hypotheses I
> promoted the other, instead of asking what was missing from the list.

**So the servo becomes the leading suspect**, and the `ts2phc` coincidence looks less like a
shared cause and more like a causal link: the servo's own offset sd was 2.77 ns against a
baseline epoch sd of 2.78 ns, and 4.14 ns against this run's 3.36 ns. Both moved in the same
direction. That is not proof — the two could still share an upstream cause — but the economical
alternative has just been eliminated, and the test that settles it is a deliberate loop change.
**This promotes priority 7 (servo design) from "limits everything beyond a few ms" to "the
leading candidate for the floor we actually have".**

## A positive result hiding inside the null (added 2026-09-14)

The load test's headline is a null — load does not change our epoch scatter. But the servo's own
statistics are **not** null across the same phases:

| | ts2phc offset lag-1 | our epoch sd |
|---|---|---|
| load off | +0.112 | 3.208 ± 0.292 ns |
| load on | **+0.243** | 3.360 ± 0.397 ns |

**CPU load changes the loop's character while leaving our measurement untouched.** That is a
clean separation of two things this project has been conflating since the 2026-09-09 pickup work
— "the host affects the servo" and "the host affects our numbers" are different claims, and here
the first is true and the second is not.

## Limits, stated plainly

- **Only CPU switching noise was driven.** Other environmental mechanisms — the splitter's
  placement, PoE converters, the load on other rails — are untested here. "Not pickup" means
  "not *this* pickup".
- **This does not contradict 2026-09-09.** That was a two-receiver RF *differential* through a
  splitter sitting beside the host; this is a single-receiver measurement of injected signals.
  Different topology, different susceptibility. The null says this measurement is not
  susceptible, not that the earlier one was not.
- **The floor is not perfectly constant.** This run sits at 3.2 ns against the baseline's
  2.78 ns, with pulse σ 21 against 26.4 — a different part of the night with a different RF
  environment. The floor tracks pulse σ somewhat, which is itself worth chasing.
- **Still no external standard.** Nothing here touches absolute delay; the TICC is undiminished.
