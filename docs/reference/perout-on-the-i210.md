# Driving PEROUT on the i210 — what differs from the i226

**2026-09-14.** The i210 was brought up as a candidate for the BBG hardware design, and its
PTP capability bits are *identical* to the i226's. That identity is misleading. Two
differences cost most of a day, and both are invisible to `caps`.

## The headline

> **An unaligned PEROUT (`start = 0`) on the i210 either never starts, or starts after a delay
> of minutes to days — decided by a period threshold in the driver.**
>
> **Always align.** There is no frequency for which an unaligned arming is safe.

Everything else in this document follows from that.

## Conditions

| | |
|---|---|
| host | Pi-class research host, fresh build, 2026-09-14 |
| NIC | Intel **i210**, `igb` driver, `/dev/ptp0`, 4 SDPs |
| PHC | **free-running** — nothing disciplining it, 799.33 s from UTC, drifting −30.3 ppm |
| observer | oscilloscope directly on SDP0 through the injector attenuator |
| tool | `phcout.py`, arming one channel at a time, stop-and-wait with a human observer |

The free-running PHC matters twice over: it sets the size of the catch-up gap (the PHC's
seconds-since-epoch), and it means a whole *PHC* second is **not** a whole *UTC* second here.

## What was measured

Stop-and-wait: one arming, then no further contact with the hardware until the observer
reported. A scope on SDP0, a human watching, and a time mark on every change.

| armed | aligned? | observed | elapsed |
|---|---|---|---|
| 32 kHz | no | nothing | ~2.5 min, abandoned |
| 2 Hz | no | clean 2 Hz | ">30 s" |
| 1 Hz | yes | clean 1 PPS | immediate |
| 2 Hz | no | clean 2 Hz (reproduced) | ">30 s" |
| 32 kHz | **yes** | **clean 32 kHz** | **immediate** |
| 10 Hz | no | **nothing** | 4.7 min, null |
| **4 Hz** | no | **clean 4 Hz** | **118.1 s** |
| **0.5 Hz** | no | **nothing** | **3.6 min, null at 15× prediction** |

The two nulls are what make this conclusive. 0.5 Hz has a *longer* period than 4 Hz, so any
model in which delay grows smoothly as the period shrinks must predict 0.5 Hz appears
**sooner** than 4 Hz's 118 s. It never appeared at all.

## The mechanism — two paths, and a threshold that chooses between them

`igb_ptp.c` routes a PEROUT request down one of two paths. The constant had been sitting in
this project's memory since **2026-09-06**, eight days before it was needed:

```c
if (on && ((ns <= 70000000LL) || (ns == 125000000LL) ||
           (ns == 250000000LL) || (ns == 500000000LL))) { use_freq = 1; }
```

| | `use_freq = 1` — **FREQOUT** | `use_freq = 0` — **Target Time** |
|---|---|---|
| taken when | period ≤ 70 ms, or exactly 125/250/500 ms | everything else |
| unaligned start | **catches up, slowly** | **never starts** |
| re-arm | hardware auto-reload | driver, from a stored target that stays in the past |

### Every observation, against the model

| freq | period | branch | path | predicted | observed |
|---|---|---|---|---|---|
| 0.5 Hz | 2 s | no match | Target Time | **never** | **null at 15×** |
| 1 Hz | 1 s | no match | Target Time | **never** | only ever run aligned |
| 10 Hz | 100 ms | no match | Target Time | **never** | **null** |
| 2 Hz | 500 ms | exact | FREQOUT | 57.3 s | ">30 s" |
| **4 Hz** | 250 ms | exact | FREQOUT | **114.5 s** | **118.1 s (+3.1%)** |
| 32 kHz | 31.25 µs | ≤ 70 ms | FREQOUT | 5.3 days | never observed |

### The catch-up rate, on the FREQOUT path

> **catch-up ≈ (PHC seconds) × 8 ns ÷ (period ÷ 2)**

`FREQOUT` holds the **toggle interval — half the period**, which is the physically right thing
for a 50% square. The first version of this formula used the full period and was wrong by
exactly 2×. SYSTIM ticks at 125 MHz, hence 8 ns, corroborated independently by the 62.5 MHz
(= 125 MHz ÷ 2) SYSTIM leak seen on the pin with the mux *released*.

Fitted across a 40:1 span of half-periods, the one measurement precise enough to test it lands
at **+3.1%**.

## Why this looked like a driver special case for 1 PPS

It was reported as "1 PPS is the only clean signal; everything else shows only leakage," with
the reasonable suspicion of a `PTP_CLK_REQ_PPS` fast path in `igb`. **That instinct was right
in substance and wrong in detail.** There is no PPS fast path — but 1 Hz *does* land on a
different code path than 2 Hz or 32 kHz, because 10⁹ ns matches none of the four branch
conditions. 1 PPS worked because it was the one signal always armed *with* `--align`, which
the old `phcout` docstring says outright: *"it is still passed for pin 0."*

This is worth keeping for what it did to remote diagnosis. Two proxies were built to answer
"is the pin toggling?" from the far end — leak level, and in-band edge-rate power — and **both
returned flat readings across 1 Hz to 32 kHz**. They were not broken. They were answering the
question they could answer: *is the pin muxed?* The pin was always muxed and the channel always
programmed. **No remote probe of pin state can separate "armed" from "armed and never going to
fire."**

## The second difference: duty cycle

```
PTP_PEROUT_DUTY_CYCLE  ->  OSError [Errno 95] Operation not supported
```

`igb` does not implement it. **50% is the only duty the i210 will give you**; `igc` on the
i226 does support the flag. This was found the hard way, and it fails *after* the ioctl has
already muxed the pin — the same shape as the divisor bug fixed earlier, where a refusal left
a walking comb running.

Consequence for the injector: any comb design that relies on a non-50% duty to fill in the
even harmonics is not available on this part. A 50% square carries **odd harmonics only**, so
a 32 kHz comb has 64 kHz line spacing and the ambiguity is the *half* period.

## Side-by-side

| | i226 / `igc` | i210 / `igb` |
|---|---|---|
| `max_adj` | ±62,499,999 ppb | identical |
| `n_per_out` / `n_ext_ts` / `n_pins` | 2 / 2 / 4 | identical |
| `adj_phase` | supported | **0 — not supported** |
| `PTP_PEROUT_DUTY_CYCLE` | supported | **`EOPNOTSUPP`** |
| unaligned arming (`start = 0`) | starts promptly | **walks the gap; 5.3 days at 32 kHz** |
| EXTTS single-edge | needs a patch | native |
| external flash | required | none (iNVM flashless) |

The first three rows are why `caps` cannot warn you: **the capability bits are the same, and
the behaviour is not.**

## Operational rules

1. **Always align.** `phcout.py` now aligns by default; `start = 0` requires an explicit
   `--start-in-past` and prints the predicted catch-up bill first.
2. **Never `--duty` on `igb`.** Refused before the mux is touched.
3. **Every refusal must be pure** — no ioctl, no mux change — and any ioctl failure *after*
   the mux restores the pin's previous function. A failed arming must leave no trace.
4. **A pin-state probe is not an output probe.** "Muxed and programmed" and "toggling" are
   different claims, and only an observer on the wire distinguishes them.
5. **Wait several times any predicted delay before calling a null**, and prefer tests
   whose outcomes differ in kind rather than in duration. See the retracted null below.
6. **Stop-and-wait with a human observer**, one change at a time, when the only instrument is
   a person at a scope. Overlapping commands and observations produced two hours of apparent
   irreproducibility that was entirely an artefact of the protocol.

## How the wrong conclusion was reached

This is the part worth carrying forward, because the measurement behind it was correct.

**What was measured, on the i226:** does `--align` change the comb's *phase*? No — and the
reasoning is sound: when `1e9 % per_ns == 0`, every whole-second start is phase-identical.
There is hard data, 15 interleaved armings giving a `comb_pps` range of 6.8 ns with uniformity
rejected at p = 1.8×10⁻⁵.

**What was recorded:** "`--align` is a measured NO-OP." The qualifier *for phase* was dropped.
The tool's own docstring carried the correct scope in a parenthetical — "(both whole-second
starts give the same phase)" — and generalised in the next clause. The parenthetical *was* the
finding.

**The question nobody asked:** does the output *start*? On the i226 it never failed to, so the
question never arose. And that same 6.8 ns dataset is the proof it never failed — you cannot
measure `comb_pps` on a comb that is not running.

**Then it crossed hardware.** A conclusion measured on the i226 was applied to the i210
without re-measurement, in the one respect the two parts differ.

So the failure was not a bad measurement. It was **a conclusion applied outside the scope it
was measured in, and then carried across a hardware change** — which is the same shape as the
interleaving lesson in [the reference swap](../measurements/2026-09-13-atomichron-reference-swap.md):
a rule written down is not a rule applied, and the gap is widest when the new situation does
not resemble the one that taught the lesson.

### A clue that was explained away

`phcout.py` carried this note: *"the 1 Hz pulse … has been seen 395 ms off the second until
re-armed aligned."* That was treated as a pin-0 quirk and special-cased.

There is now a competing explanation that costs nothing to prefer: on this host the PHC sits
**799.33 s** from UTC, so a whole PHC second is ~330 ms from a whole UTC second, drifting at
30 ppm. The pulse may have been exactly where it belonged, on an undisciplined clock, and
measured against the wrong second. **Unresolved** — it needs a matched check on a disciplined
PHC, and is recorded here so the special case is not inherited as fact.

### A null retracted, then reinstated

The 10 Hz null was reported correctly, then talked out of by the author of this document, then
confirmed by an independent route.

1. 10 Hz unaligned showed nothing after 4.7 minutes. **Correct.**
2. The 4 Hz result then exposed a factor-of-2 error in the catch-up formula. Recomputed, 10 Hz
   should have fired at 286 s — and the observer had waited ~250 s. On that evidence the null
   *was* premature, and it was retracted.
3. 0.5 Hz then gave a null at **15×** its prediction, which no rescaling of catch-up can
   explain, confirming the branch — and with it, the original 10 Hz null.

**Step 2 was a reasonable inference from the evidence available, and it was still wrong.** The
useful part is not "don't retract things"; it is that a *quantitative* model built on two
fitted points was confident enough to overturn a direct observation. The observation won.

Practical consequence, added to the rules above: **when a model predicts a delay, wait several
times the prediction before calling a null** — and prefer a test whose two outcomes differ in
*kind* (fires vs never) over one where they differ only in *duration*. The 0.5 Hz test settled
in 3.6 minutes what the 10 Hz test could not settle in 4.7, purely because its predictions were
14 seconds against never.

## What this does not say

It says nothing about the i210's *quality* as a timing source — no jitter, no stability, no
comparison of PEROUT edge placement against the i226. Those are open. This document is about
two API behaviours that silently produce no output, and about how a correct measurement
became an incorrect rule.
