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

> ⚠ **CORRECTED 2026-12-21 (Caleb), DERIVED from the upstream driver source, not yet measured.** The threshold is
> applied to the **HALF-period**, not the period: `igb_ptp_feature_enable_i210` does `ns = ns >> 1` before the test
> below (torvalds master, `drivers/net/ethernet/intel/igb/igb_ptp.c`, quoted in full under *The mechanism*; `igc_ptp.c`
> does the same). So **1 Hz (half-period 500 ms) and 10 Hz (50 ms) are FREQOUT**, like 2 Hz (250 ms), 4 Hz (125 ms) and
> 32 kHz; of the rates tried here **only 0.5 Hz (1 s) is Target Time**. The page's headline and its rules stand (an
> unaligned arming still starts late or never, and "always align" is still the rule). What changes is the branch named
> for 1 Hz and 10 Hz, the 10 Hz null (it ended at the FREQOUT catch-up time and cannot decide anything), and the
> explanation of why 1 PPS looked special. Every MEASURED row in *What was measured* stands as measured. ⚠ **The
> corollary that 1 PPS on an i210 is a target-time output is therefore unsupported** wherever this page was its source
> (it is repeated across `docs/`; the list is in the commit that added this note). **The test that settles it** differs
> in kind: arm 1 Hz on an i210 with `--start-in-past`; FREQOUT shows its first edge after about 29 s at today's PHC
> seconds (catch-up formula below, half-period 500 ms), Target Time never does. Not run as of this note; the lead has
> scheduled it for an i210 that is not in production. Found while reviewing H-SW-12 (TimeHat's i226 lost its
> time-sync interrupt on 2026-12-20, and with it a 1 Hz PPS that its PATCHED igc runs in Target Time:
> `docs/design/rev-a-requirements-hat.md`).
>
> ⚠ **MEASURED 2026-12-21 05:07Z on MadHat (Hardy, `tools/tsregs.py` at d1c9139, read-only, one run): stock 1 Hz on
> igb IS FREQOUT.** The i210's own registers, read through BAR0 mapped read-only (BDF 0001:01:00.0, 8086:1533; kernel
> 6.18.39+rpt-rpi-2712, in-tree igb; no `link lost` in dmesg before or after), with SDP0 armed at 1 Hz and SDP1 at 32 kHz:
> `TSSDP 0x00000f86` routes SDP0 to **FreqClock0** and SDP1 to FreqClock1; `TSAUXC 0x000001b4` has EN_CLK0, ST0, EN_CLK1
> and ST1 set and **EN_TT0 = EN_TT1 = 0**; `FREQOUT0` holds a half-cycle of **500,000,000 ns**, `FREQOUT1` 15,625 ns;
> `TSIM 0x00000022` leaves **TT0 and TT1 masked**. All four predictions of the FREQOUT reading held (written beside the
> result before the read), and the Target Time reading fails on every discriminator. The register read decides the
> branch directly, so the `--start-in-past` test is not needed. **Scope:** one host and one kernel; NewHat
> (6.18.50, same source lines) and every other rate, 10 Hz included, are still DERIVED. Also read: SDP2 routed to AUX0
> with EN_TS0 and TSIM.AUTT0 set (bbgld's EXTINT), SYS_WRAP masked, TXTS unmasked. TimeHat's PATCHED igc (i226,
> 6.18.50) was read separately at 05:16:35Z (Hardy, same tool): `TSSDP 0x0003811d` puts SDP0 on **TargetTime0** and the
> comb on FreqClock1 (SDP3), `TSAUXC 0x000001a1` has EN_TT0 set, `TSIM 0x0000002a` unmasks TT0: its 1 Hz is Target Time,
> as that patch intends, and so depends on the time-sync interrupt where stock igb's does not.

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

⚠ **CORRECTED 2026-12-21 (Caleb):** the excerpt above leaves out the line before it, and that line decides which
rates take which branch. Upstream, verbatim (`igb_ptp_feature_enable_i210`, case `PTP_CLK_REQ_PEROUT`):

```c
		ts.tv_sec = rq->perout.period.sec;
		ts.tv_nsec = rq->perout.period.nsec;
		ns = timespec64_to_ns(&ts);
		ns = ns >> 1;
		if (on && ((ns <= 70000000LL) || (ns == 125000000LL) ||
			   (ns == 250000000LL) || (ns == 500000000LL))) {
			if (ns < 8LL)
				return -EINVAL;
			use_freq = 1;
		}
```

`ns` is the **half-period**, the same quantity FREQOUT holds (the catch-up section below already uses it). DERIVED,
and narrowed to the hosts' kernel branch: MadHat runs 6.18.39+rpt-rpi-2712 and NewHat 6.18.50+rpt-rpi-2712, and
raspberrypi/linux `rpi-6.18.y` (fetched by the lead 2026-12-21 01:10Z) has the same lines in
`igb_ptp_feature_enable_i210` (`ns = ns >> 1;` then the 70 ms / 125 / 250 / 500 ms test), and `igc_ptp.c` the same.
The BUILT modules were not read (no `modinfo` on either host), so it stays derived until the hardware test. ⚠ **MEASURED 2026-12-21 05:07Z for 1 Hz on MadHat** by reading the routing registers
(note at the top of this page): SDP0 on FreqClock0 with a 500 ms half-cycle, no Target Time enabled or unmasked.

| | `use_freq = 1` — **FREQOUT** | `use_freq = 0` — **Target Time** |
|---|---|---|
| taken when | ~~period~~ **half-period** ≤ 70 ms, or exactly 125/250/500 ms (corrected 2026-12-21) | everything else |
| unaligned start | **catches up, slowly** | **never starts** |
| re-arm | hardware auto-reload | driver, from a stored target that stays in the past |

### Every observation, against the model

| freq | period | branch | path | predicted | observed |
|---|---|---|---|---|---|
| 0.5 Hz | 2 s | no match | Target Time | **never** | **null at 15×** |
| 1 Hz | 1 s | ~~no match~~ **half 500 ms, exact** | ~~Target Time~~ **FREQOUT** | ~~**never**~~ **28.6 s** | only ever run aligned |
| 10 Hz | 100 ms | ~~no match~~ **half 50 ms, ≤ 70 ms** | ~~Target Time~~ **FREQOUT** | ~~**never**~~ **286 s** | ~~**null**~~ **ended at ~250–282 s: undecided** |
| 2 Hz | 500 ms | exact (half 250 ms, exact) | FREQOUT | 57.3 s | ">30 s" |
| **4 Hz** | 250 ms | exact (half 125 ms, exact) | FREQOUT | **114.5 s** | **118.1 s (+3.1%)** |
| 32 kHz | 31.25 µs | ≤ 70 ms | FREQOUT | ~~5.3 days~~ **10.6 days** | never observed |

⚠ **CORRECTED 2026-12-21 (Caleb), DERIVED:** the "branch" column tested the full period. On the half-period, the 1 Hz
and 10 Hz rows move to FREQOUT; struck values kept above. Their predictions use this page's own formula at the
2026-09-14 PHC seconds (the 2 Hz and 4 Hz rows' basis). 0.5 Hz stays Target Time (half-period 1 s matches nothing), so
its null still stands and is now the ONLY measured Target Time result here. 2 Hz, 4 Hz and 32 kHz were on FREQOUT
under either reading, so their rows and the +3.1 % fit are unaffected.

⚠ **CORRECTED 2026-12-21 (Caleb), arithmetic:** the 32 kHz prediction read 5.3 days, which is this page's formula with
the FULL period, the 2× error the catch-up section below records as fixed. With the half-period (15.625 µs) at the same
PHC seconds as the 1, 2 and 4 Hz rows it is 10.6 days; the same correction is made under *Side-by-side*.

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

⚠ **CORRECTED 2026-12-21 (Caleb), DERIVED:** "1 Hz lands on a different code path … because 10⁹ ns matches none of
the four conditions" is wrong: the driver tests 10⁹/2 = 5×10⁸ ns, which matches, so 1 Hz is on the SAME (FREQOUT) path
as 2 Hz and 32 kHz. What survives: 1 PPS worked because it was always armed with `--align`; and aligned, FREQOUT starts
at once, as the aligned 32 kHz row shows. Unaligned, FREQOUT 1 Hz would have started after about 29 s (28.6 s at that day's PHC seconds), which nobody
waited for or tried.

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
| unaligned arming (`start = 0`) | starts promptly | **walks the gap; ~~5.3~~ 10.6 days at 32 kHz** (corrected 2026-12-21: half-period) |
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

⚠ **CORRECTED 2026-12-21 (Caleb), DERIVED:** step 3 does not reinstate the 10 Hz null. On the half-period, 0.5 Hz
(1 s) is Target Time and 10 Hz (50 ms) is FREQOUT, so they are on DIFFERENT branches and a Target Time null cannot
confirm a FREQOUT one. Step 2 was right: the 10 Hz test ended at or just before its FREQOUT catch-up (286 s; the observer
had waited ~250 s, the table says 4.7 min), so it is undecided, not a null. `tools/sdpout.py` had already recorded this
in its `catchup_seconds` docstring ("abandoned 24 s before it would have fired"). The lesson the section draws (wait
several times a predicted delay; prefer tests that differ in kind) is unaffected, and is stronger for it: the
"reinstatement" was a model confirming itself on a point it did not cover.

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
