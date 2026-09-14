# Driving PEROUT on the i210 — what differs from the i226

**2026-09-14.** The i210 was brought up as a candidate for the BBG hardware design, and its
PTP capability bits are *identical* to the i226's. That identity is misleading. Two
differences cost most of a day, and both are invisible to `caps`.

## The headline

> **An unaligned PEROUT (`start = 0`) does not fail on the i210. It starts — eventually.**
> At 1 Hz "eventually" is 14 seconds. At 32 kHz it is **5.3 days**.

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

Stop-and-wait: one arming, then stop touching the hardware until the observer reports.

| armed | aligned? | observed |
|---|---|---|
| 32 kHz | no | nothing — "a mess", indistinguishable from leakage |
| 2 Hz | no | **nothing for >30 s**, then a clean 2 Hz |
| 1 Hz | yes | clean 1 PPS |
| 2 Hz | no | **nothing for >30 s**, then a clean 2 Hz (reproduced) |
| **32 kHz** | **yes** | **clean 32 kHz, immediately** |

## Two candidate mechanisms, and the test that separates them

**The observation is solid. The mechanism is not, and there are two live candidates.**

### A — catch-up from a start time in the past

The i210 fires when SYSTIM reaches the target, then adds the period and re-arms. With
`start = 0` the target is the PHC's seconds-since-epoch in the *past*, and the part walks that
gap one period per SYSTIM tick. SYSTIM runs at 125 MHz, so a tick is 8 ns:

> **catch-up ≈ (PHC seconds) × 8 ns ÷ period**

| freq | period | predicted catch-up |
|---|---|---|
| 0.5 Hz | 2 s | 7 s |
| 1 Hz | 1 s | **14 s** |
| 2 Hz | 500 ms | **29 s** |
| 10 Hz | 100 ms | 2.4 min |
| 1 kHz | 1 ms | 4 h |
| **32 kHz** | 31.25 µs | **5.3 days** |

Fitted to two points: 2 Hz predicting 29 s against an observed ">30 s", and 1 Hz predicting
14 s, short enough that nobody ever noticed a delay. Under this model the delay is **smooth in
frequency** — every rate is affected, just by wildly different amounts.

### B — the `use_freq` branch in `igb_ptp.c`

Recorded in our own memory on **2026-09-06**, eight days before it was needed, and not
connected to today until the write-up:

```c
if (on && ((ns <= 70000000LL) || (ns == 125000000LL) ||
           (ns == 250000000LL) || (ns == 500000000LL))) { use_freq = 1; }
```

`use_freq = 1` takes the **FREQOUT hardware path**, which honours `TRGTTIM` and so cares
whether the start time is sane. `use_freq = 0` takes the **Target Time path**, where the
driver re-arms in software from the *current* time each interrupt — and a start of 0 would be
harmless.

If `ns` is the full period, then **1 Hz (10⁹ ns) is the one rate among those we tried that
falls through to Target Time**, while 2 Hz (5×10⁸, an exact match) and 32 kHz (≤7×10⁷) both
take FREQOUT. Under this model the delay is **not smooth** — there is a cliff, and 1 PPS
really is special, just not via a `PTP_CLK_REQ_PPS` fast path.

### The discriminating test

The two models disagree sharply either side of the 70 ms threshold:

| test | period | model A (catch-up) | model B (`use_freq`) |
|---|---|---|---|
| **10 Hz unaligned** | 100 ms — *above* threshold, not 125/250/500 ms | delayed ~2.4 min | **starts immediately** |
| **20 Hz unaligned** | 50 ms — *below* threshold | delayed ~4.8 min | delayed / never |

**10 Hz unaligned is the whole experiment.** If it appears at once, model B is right and the
branch is the cause. If it takes about two and a half minutes, model A is right. Two armings,
one scope, and it is settled.

Also untested and cheap: **0.5 Hz unaligned predicts ~7 s under A**, and under B should start
at once (2 s period, above threshold, not an exact match).

**Neither model changes the operational rule**, which rests on the measured table above and
not on any mechanism: **always align.**

### One piece of independent corroboration

The 62.5 MHz signal seen on the pin with the mux *released* is 125 MHz ÷ 2, and it tracked the
PHC's −29.9 ppm. That is the SYSTIM clock leaking, confirming the 8 ns tick model A assumes —
though it says nothing about which path the driver took.

## Why this looked like a driver special case for 1 PPS

It was reported as "1 PPS is the only clean signal; everything else shows only leakage," with
the reasonable suspicion of a `PTP_CLK_REQ_PPS` fast path in `igb`. There is no such special
case. **1 Hz is simply the only rate whose catch-up is shorter than human patience.**

This is worth keeping because of what it did to remote diagnosis. Two proxies were built to
answer "is the pin toggling?" from the far end — leak level, and in-band edge-rate power — and
**both returned flat readings across 1 Hz to 32 kHz**. They were not broken. They were
answering the question they could answer: *is the pin muxed?* The pin was always muxed, the
channel was always programmed, and the output was genuinely not running. No remote probe of
pin state can separate "armed" from "armed and counting down for five days."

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
5. **Stop-and-wait with a human observer**, one change at a time, when the only instrument is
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

## What this does not say

It says nothing about the i210's *quality* as a timing source — no jitter, no stability, no
comparison of PEROUT edge placement against the i226. Those are open. This document is about
two API behaviours that silently produce no output, and about how a correct measurement
became an incorrect rule.
