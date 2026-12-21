# Should the PHC be phase-locked to GPS, or only syntonized?

**Decision record, 2026-09-12.** This choice has been made implicitly twice, in opposite
directions — the lab runs one design while the other is the one we proved — and it was never
written down. It needs to be, because it decides where absolute time lives.

## The setup, stated correctly

There is **one** GNSS reference. The M600's 1 PPS goes to the X310's time input *and* to
SDP2 on the i226, where `ts2phc` uses it to discipline the PHC. (Earlier notes in this repo
claimed the PHC ran on an independent M8T. That was wrong; there is no M8T. Anything that
compared "comb versus GPS" was therefore measuring the **PHC's servo**, not two clocks.)

From the PHC, two PEROUTs feed the injector:

| pin | signal | PEROUT mode | behaviour under correction |
|---|---|---|---|
| SDP0 | 1 PPS | ~~**target-time**~~ **FREQOUT on stock igb** (⚠ corrected 2026-12-21, MEASURED on MadHat) | follows the PHC's time, **including phase steps** (edges at fixed PHC times) |
| SDP1 | comb | **frequency** | ~~follows frequency only; ignores phase steps~~ → **also follows phase steps** |

> ## ⚠ CORRECTED 2026-12-21 — on stock igb the PPS is frequency mode too
>
> **Measured by Hardy** (`tools/tsregs.py`, read-only, MadHat's i210, kernel 6.18.39, in-tree igb): SDP0 armed at 1 Hz is routed to FreqClock0 with a 500 ms half-cycle, Target Time not enabled and its interrupt masked (`docs/reference/perout-on-the-i210.md`). So the table's "target-time" was wrong for this driver, and both pins are FREQOUT; TimeHat's patched igc does run 1 Hz in Target Time (MEASURED the same night). The row's behaviour column stands: both follow phase steps, as the 09-13 measurement below shows for the comb. What differs is a large forward step: after a FORWARD step Δ a FREQOUT output keeps its target in PHC time and catches up one half-cycle per 8 ns tick, so it emits nothing at its own frequency for about Δ × 8 ns / half-cycle, and its edges keep their PHC-time fraction [D, Caleb]. The 2026-09-28 step (+1,138,076.346 s) fits on both durations [D]: the comb dark for ~583 s (still dark at its re-arm 322 s later) and the PPS dark for ~18 ms (it "kept pulsing"). Where the PPS edge landed is OPEN (Hardy, Caleb, 2026-12-21): the datasheet's clock-output loop (I210 §7.8.3.3.3) toggles once per target passed, so the output keeps its PHC phase, polarity included. ~~Mod 0.5 s the landing fits if the pre-step reading (343.6 ms by TIM-TM2, Caleb's tm2servo readouts per the FoB1 checklist §2.2, walking later at 17.8 ppm on a free-running PHC) was ~2 min before the step, which no record says; mod 1 s it is half a cycle off (499.9 ms measured, ~0.1 ms predicted); a switch of readout edge is unlikely, since tm2servo as run that morning (5bd3540) read only TIM-TM2's rising-edge fields and skipped messages without a new rising edge. But **09-28 cannot test the landing at all** (Caleb, from the record): the readings follow a 494 ms tm2servo step and two re-arms (03:41:49Z, 03:43:04Z) whose order relative to the reading is not recorded, and 499.9 ms is also where that servo parked at its ±500 ms wrap. Only the non-production i210 test can: arm 1 Hz aligned, timestamp both edges, step forward, see which edge holds PHC x.000. The durations are unaffected: the comb was dark before any of those events~~ ⚠ **CORRECTED 2026-12-21 ~06:40Z (Caleb, from his 09-28 session log, NOTES; the struck bound was given from the docs without it):** the readings (Caleb's, a TIM-TM2 rising-edge decoder) were taken 2–12 s after the step, BEFORE tm2servo's step (03:40:58Z) and the re-arms (03:41:48Z, 03:43:04Z). The PHC ran ~24 ppm slow (edge walk, PHC − REALTIME and tm2servo's slope agree; '17.8 ppm' was µs per TM2 count, corrected on the 09-28 page that day). Mod 0.5 s the landing then fits the datasheet model to ~0.3 ms. Mod 1 s the reported rising edge sat half a cycle off, PHC-locked at x.5. But TIM-TM2's `count` field advanced 11,156–31,225 per message after the step, against 1–2 per message before it and after the re-arm [M]; the record shows that field is not a strict edge count on this firmware, so whether EXTINT saw extra edges is part of the [A] candidate below, and if it did the reported edge may not have been SDP0's: OPEN (reworded 2026-12-21 ~07:00Z, Caleb: the count is the measurement, the extra edges the inference). The non-production i210 test settles it: arm 1 Hz aligned, timestamp both edges, step forward, see which edge holds PHC x.000. The durations are unaffected. [A] **A candidate cause, and a test from kept data** (Hardy, Caleb, 2026-12-21): if the catch-up toggles once per 8 ns tick, SDP1 was not dark for those ~583 s but drove a full-swing square near 60.6 MHz (half-period ~8.25 ns), which, coupled into EXTINT, would explain the count's jumps. On Survey's run5 retained raw from the 28.8 MS/s direct-sampling dongles it aliases to ~3.0–4.9 MHz: a strong line there from 03:36:27Z to ~03:41:3xZ and none after 03:42Z settles the burst form (an absence does not exclude it: the alias moves with the catch-up step's exact period, Caleb). ⚠ **TESTED 2026-12-21 (Survey, from run5's stored PSDs, no hardware): the burst is CONFIRMED [M], and broadband.** The one capture cycle inside the window (03:38:07–03:40:15Z) carries new lines ≥ 10 dB over reference at 45–47 of 64 tunes, 0.3 MHz to 1.975 GHz, identical on both dongles (so in the RF): 4.899 MHz direct-sampled (62.5 MHz aliased) and a tuner-mode family on multiples of 1.5625 MHz displaced −24 ppm, i.e. timed by the PHC's clock; gone at 03:42:08Z. Source SDP1 by elimination [D] (Caleb). NOT the steady once-per-tick square above (lines off the 62.5 MHz grid): waveform and path open. So nothing from 03:36:27 to 03:43:04Z is a control. `docs/measurements/2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md`.

> ## ⚠ CORRECTED 2026-09-13 — the comb does NOT ignore phase steps
>
> **Measured by Caleb, directly.** With `ts2phc` stopped so nothing could absorb it, a
> deliberate **−5265 ns** step (deliberately non-integer, −0.1685 comb periods, so a residue
> could not hide) gave:
>
> | quantity | before | after | change |
> |---|---|---|---|
> | pps−gps | 1680.3 | −3650.1 | **−5330 ns** — matches the applied step |
> | comb−pps | 16.2 | 23.1 | **0 ns** — inside the ±10 ns scatter |
>
> **Both PEROUTs moved together.** The i226's frequency-mode output is referenced to SYSTIM in
> hardware, so a SYSTIM step carries it along exactly as it carries the target-time pulse.
>
> **And a second mechanism keeps them pinned in steady state:** `phcout` programs the period as
> an integer number of nanoseconds, so the comb walks against the second by `1e9 mod per_ns`
> ns/s. For 32 kHz that is `1e9 mod 31250 = 0` — **a comb edge lands on every whole PHC
> second**, re-establishing the offset each second regardless of what happened to the clock.
>
> That single arithmetic fact explains three separate null results in one night: re-arming does
> nothing, `--align` does nothing, and a phase step does nothing. **comb−pps is structurally
> pinned at zero**, and cannot drift.
>
> **This makes design A stronger, not weaker.** The "robustness" row below lists "a phase step
> breaks comb↔PPS alignment" as design A's cost. That cost does not exist. The decision stands
> and one of its caveats evaporates.
>
> **The rule that replaces it:** the comb frequency's period must be an exact integer-nanosecond
> divisor of one second. 32, 50, 64 and 500 kHz qualify; **450 kHz does not** — `per_ns = 2222`,
> `1e9 mod 2222 = 10`, so it walks 10 ns/s and saw-tooths through its 1111 ns ambiguity every
> ~111 s. That is a *startup assertion*, not a continuous monitor.

> ### ⚠ SCOPE CORRECTION 2026-09-14 (later the same day) — "`--align` does nothing" is true of PHASE only
>
> The sentence above — *"re-arming does nothing, `--align` does nothing, and a phase step
> does nothing"* — was measured on the **i226**, and it is a statement about the comb's
> **phase**. It is still correct in that scope. It says nothing about whether the output
> **starts**, because on the i226 it always did.
>
> **On the i210 it does not.** An unaligned arming (`start = 0`) puts the target time
> ~1.79×10⁹ s in the PHC's past, and the part walks to the present one period per 8 ns SYSTIM
> tick: **14 s at 1 Hz, 29 s at 2 Hz, 5.3 days at 32 kHz.** The pin is muxed and the channel
> is programmed the whole time, so every remote "is it armed?" probe reports success while
> nothing toggles. `--align` is therefore **mandatory on the i210**, and `phcout.py` now
> aligns by default.
>
> Full account, including the second difference (`PTP_PEROUT_DUTY_CYCLE` returns `EOPNOTSUPP`
> on `igb`) and how a correct measurement became an incorrect rule:
> [driving PEROUT on the i210](../reference/perout-on-the-i210.md).

> **See also, 2026-09-14:** [comb phase and PPS phase, bench to field](comb-phase-tracking-bench-to-field.md)
> — what tracks what, why it costs nothing, and why design B's retention rationale weakened when
> the phase-step cost was measured away.

## The dichotomy, sharpened

The intuitive framing — "ts2phc keeps PPS on GPS but leaves the comb merely syntonized" — is
not quite the mechanism, but the correction above shows the original sharpening was wrong too.
Under **frequency-only** steering both outputs integrate the same rate, so their mutual phase
offset is rigid — *and it stays rigid under a phase step as well*, because both outputs are
SYSTIM-referenced. There is no correction the two modes treat differently.

So the real choice is not "aligned or not". It is **what the PHC's phase is locked to**:

| | **A — phase-locked (ts2phc today)** | **B — syntonize only, bias PTP** |
|---|---|---|
| PHC phase | driven to GPS phase | free; drifts by the integral of frequency error |
| injected PPS marks | **true GPS seconds** | PHC seconds, offset from GPS by a measured amount |
| comb ↔ PPS | **rigid always** (corrected — both outputs are SYSTIM-referenced) | rigid always, by construction |
| PTP clients | correct with no trick | need `egressLatency`/`ingressLatency` bias, updated as the offset drifts |
| absolute time for a receiver | free | must carry the measured PHC−GPS offset in software |
| robustness | **no comb↔PPS cost** — a phase step moves both together (measured 2026-09-13) | immune: the servo can never step what it does not touch |

Design B is not hypothetical — it is proven here: frequency-only steering held +106.096 µs
against a grandmaster to 361 ns sd, and the interface-bias trick cancelled it to 0.964 ns at
25 σ.

## What the measurements say

- **ts2phc never steps.** 28800 samples over 4 h, every one `s2`. It holds PHC−GPS phase to
  **4.14 ns sd** (min −47, max +53) using frequency alone. So design A is *currently*
  preserving comb↔PPS alignment, and design B's headline advantage is not being exercised.
- **But the steering is loose.** The applied correction swings **52.6 ppb sd** and 320 ppb
  over 4 h, with single steps up to 53 ppb, and the offset autocorrelation at lag 1 is
  **+0.572** — a visibly under-damped loop on stock linuxptp defaults with no servo tuning in
  the config. That wander is what degrades the comb's epoch from **0.8 ns in a 5 ms window to
  9 ns over 1.5 s**.
- **The comb↔PPS offset held** to within our ability to measure it (±250 ns, which is the
  pulse-edge location noise, not movement) over 20 minutes with the comb armed once.

## The point that dissolves most of the argument

**The comb-to-PPS offset is an observable, not an assumption.** Both signals arrive in the
same capture, and every measurement we make already recovers their relationship rather than
trusting it. The pulse only has to land within ±7.8 µs — half the comb's ambiguity — for the
right comb cell to be chosen, and it is inside that by four orders of magnitude.

So a phase step would not corrupt a measurement. It would change an offset we re-measure
anyway. That removes the main stated risk of design A.

## Decision

**Use design A — phase-locked via frequency-only steering — as the default**, because:

1. The injected PPS marks true GPS seconds, so a receiver's absolute time needs no extra
   bookkeeping and no shared state with the injector host.
2. PTP clients are correct without the bias trick, which has its own update-rate limits.
3. Alignment survives, and a step is survivable anyway because the offset is measured.

**Retain design B for the case A cannot cover:** a deployed clock whose GNSS drops out and
recovers, where the servo may want to step by a large amount. There, isolating the injector
from phase corrections is worth the bias machinery — and we have already shown it works.

### Consequences to implement

- **Forbid silent stepping.** Set `step_threshold` explicitly in `ts2phc.conf` so a step
  cannot happen unnoticed, and log it if one does.
- **Tune the servo.** Lag-1 autocorrelation of +0.572 on stock defaults says the loop is
  sluggish for this TCXO. Tightening it attacks the 52.6 ppb wander directly, which is the
  thing limiting the comb's epoch over long spans.
- ~~**Stop re-arming the comb.**~~ **REFUTED 2026-09-14 — re-arming does not re-randomise
  anything.** Arming is deterministic for any period dividing one second. What the scripts
  should assert instead is `1e9 % per_ns == 0` at startup. *(The 1 Hz pulse on pin 0 is a
  separate, untested case that empirically does need `--align`.)*
  **AMENDED 2026-09-14:** on the **i210**, `--align` is required at *every* frequency, not
  just on pin 0 — without it the output does not start for `phc_seconds × 8 ns ÷ period`.
  And the pin-0 note above may have a different cause than assumed: an undisciplined PHC sits
  799.33 s from UTC, so a whole PHC second is ~330 ms from a whole UTC second, which is the
  right order for the "395 ms off the second" that prompted the special case. Unresolved; see
  [driving PEROUT on the i210](../reference/perout-on-the-i210.md).
- **Measure in matched short windows.** Independent of the design choice: taking the comb and
  the signal over the same short window makes the servo's wander common-mode, which is worth
  an order of magnitude on its own.
