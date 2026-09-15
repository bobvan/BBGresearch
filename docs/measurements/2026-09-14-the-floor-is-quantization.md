# The floor is EXTTS quantization, and it is correlated — which is why averaging fails

> ## ⚠ ATTRIBUTION DOWNGRADED 2026-09-14 — the title is stronger than the evidence
>
> Prompted by the lead agent's toy PI-loop simulation, which predicted our bench should
> *dither* where we measure flat TDEV. Chasing that contradiction against our own numbers:
>
> - **The bench is not in the no-dither limit.** Per-sample phase wander is ~3 ns against an
>   8 ns tick (**wander/tick ≈ 0.38**), and the identical-adjacent fraction is ~15% — the
>   reading **moves 85% of the time**. That is a quantizer crossing bin boundaries constantly,
>   not a frozen one.
> - **A dithering quantizer contributes white PM, and white PM is excluded by our own TDEV.**
>   A 2.31 ns white term on top of *any* flicker floor forces a visible fall over τ×256:
>   1.83× under a 1.5 ns floor, 1.36× under 2.5 ns, 1.29× under 2.8 ns. **We measure 1.00×,
>   flat to ~2%.** There is essentially no white component at the level quantization would
>   contribute.
>
> So the two legs of the argument below pull against each other: the **magnitude** match wants
> a non-dithering quantizer, and the **flatness** we measure is inconsistent with a dithering
> one contributing at that magnitude. Both cannot be satisfied by the simple model.
>
> **What survives:** 8 ns quantization is real (PePPAR-Fix measured it on this part family) and
> it bounds a term of order 2.3–3.3 ns. **What does not:** that it *is* our 2.8 ns floor. The
> magnitude agreement may be coincidence, and the flat TDEV may belong to an unidentified
> flicker source. *Attribution: plausible, not established.*
>
> ### The magnitude argument is weaker still — there are FOUR candidate values, not one
>
> *Added 2026-09-15, from a PePPAR-Fix correction relayed by Survey.* Their docs carried two
> unlabelled i226 figures, now reconciled at their end (`36cd8ac`): the capture path **adds
> ~1.7 ns**, and the "~2.9 ns" elsewhere is an **RSS total**, not an addition —
> `hypot(2.3, 1.7) = 2.86`, where 2.3 ns is the F9T's *real* PPS movement on a 2 h TICC
> baseline. A third of their docs had attributed the 2.9 to 8 ns quantization, which is wrong
> twice: quantization alone is `8/√12 = 2.31`, and the 1.7 is a separate capture-path term.
>
> So the numbers now available to "match" against are:
>
> | value | what it is |
> |---|---|
> | 1.70 ns | i226 capture-path addition |
> | 2.31 ns | 8 ns quantization alone |
> | 2.86 ns | RSS total, **including real PPS movement** |
> | **2.78 / 3.36 ns** | **our floor** |
>
> They span a factor of two, so **any of them "matches" our floor to within the spread of the
> others.** Three plausible values within a factor of two is precisely the situation in which a
> coincidence gets promoted to a mechanism — which is what happened here the first time.
>
> And PePPAR-Fix's own caution argues against their number mattering, which is why it is worth
> repeating: their 2.9 ns is a **TDEV(1 s) that includes real PPS movement**, while ours is **a
> floor that does not average down**. Different quantities. A match between them would not mean
> what it appears to.
>
> *They also note the withdrawal was right for a better reason than either of us gave: their
> prediction of a high identical-adjacent fraction assumed a loop tight enough to freeze the
> sub-tick phase, and `ts2phc` steering **frequency** does not do that. Our measured ~15%
> falsified it.*
>
> **This is the same failure I spent the night documenting** — a confirming test read for its
> headline and not its shape. "Everything now fits" below was assembled without checking that
> the dither and TDEV legs were mutually consistent.
>
> ### A candidate resolution, which reduces the tension without closing it
>
> The lead agent proposes that the two legs *can* both hold: dithered quantization enters as
> white PM **at the quantizer**, but what reaches our epoch is the **loop's output**, and a servo
> that averages N samples emits w₀/√N. At N ≳ 16 the quantization becomes invisible under a
> 2.8 ns flicker floor (fall 1.021×), which would reconcile "the bench dithers" with "TDEV is
> flat". The mechanism is correct and I had ignored it — I compared the quantizer's white noise
> to our output as though the loop were not between them.
>
> **But it does not close with the loop we appear to have.** Measured on the load-run offset
> series (n = 4201): **integrated correlation time 5.7 samples**, lag-1 +0.213. At N = 5.7 the
> predicted fall is **1.058×** against a measured **1.000×** with 1.1% scatter across the nine
> τ points — roughly a 5 σ shortfall. The resolution needs N ≳ 16.
>
> *Caveat that cuts both ways:* the integrated correlation time of the **offset** series is a
> proxy for the loop's noise-to-output transfer, not that transfer itself — and it errs in a
> specific direction, since the error signal carries the high-pass `(1−H)` path while the clock's
> phase carries the low-pass `H`. A short correlation time in the error is therefore consistent
> with a *slow* loop and a *large* N.
>
> **Settled from the servo's own constants instead.** `ts2phc.conf` sets none, so linuxptp 4.2
> defaults apply. Its documented formula, at the 1 s sync interval, with hardware timestamping:
>
>     kp = min(0.7 · sync^−0.3, 0.7/sync) = 0.700
>     ki = min(0.3 · sync^+0.4, 0.3/sync) = 0.300
>     damping ζ = kp / (2√ki) = 0.639        <- UNDER-damped, from the constants
>
> Simulating that loop's measurement-noise-to-clock-phase impulse response gives
> **Σh² = 1.11**, i.e. **N ≈ 0.9** — the loop provides **no averaging at all**, and slightly
> *amplifies*, which is what ζ = 0.64 means. Against N ≳ 16, the resolution fails by more than a
> decade.
>
> **And that makes the original contradiction worse, not better:** at N ≈ 0.9 a dithering
> quantizer should put ~2.44 ns of white PM on the clock and force a **1.325×** TDEV fall. We
> measure **1.000 ± 0.011** — a **30 σ** discrepancy.
>
> **A 30 σ contradiction is a wrong premise, not a discovery.** The most economical candidate is
> the one the banner already states: the 8 ns quantization does not reach our epoch at the
> ~2.3 ns level at all, and the magnitude agreement that started this was a coincidence. Further
> modelling cannot settle it — every route now runs through a quantity we have not measured.
>
> *Caveat on my own model:* the impulse response is from my transcription of linuxptp's PI
> update, not from its source. ζ = 0.639 follows from the documented formula alone and is solid;
> N ≈ 0.9 depends on the transcription.
>
> *Also worth flagging on its own:* lag-1 is **+0.213** here against **+0.572** quoted in the
> design note from an earlier run. The loop's behaviour is not stationary between runs, which
> matters for anyone planning to tune it.
>
> **The decisive measurement is now necessary rather than confirmatory:** the
> identical-adjacent fraction on **raw** EXTTS timestamps, and a TDEV comparison against an
> external reference that is not itself quantized.
>
> The **design** consequence in
> [quantization in a closed timing loop](../design/quantization-in-a-closed-timing-loop.md) is
> **not** affected: it rests on the mechanism and on clock-rate arithmetic, not on this
> attribution.

**2026-09-14.** Resolves the 2.8–3.4 ns floor left open by
[the baseline](2026-09-14-corrected-baseline.md) and
[the load test](2026-09-14-load-test-the-floor-survives.md). **It is not the servo.** The load
test's closing line — that priority 7 had become the leading candidate — is withdrawn below.

Most of the answer came from the PePPAR-Fix agents, who have measured this directly on the same
part family; the rest is arithmetic and a re-reading of data already in hand. No hardware was
perturbed.

## The mechanism

**Intel i225/i226 EXTTS timestamps quantize at 8 ns** — a 125 MHz SYSTIM — measured by PePPAR-Fix
across i226 and E810 and recorded in their `ticc-baseline-2026-04-01`. That sets a floor by
arithmetic:

```
one quantized event        q/√12   = 8/3.464 = 2.31 ns
difference of two events   √2 × 2.31         = 3.27 ns
```

against our measured 2.78 ns (baseline) and 3.21–3.36 ns (load test). The magnitude matches.

## But the usual model is wrong here, and our own data says so

The 3.27 ns figure assumes **independent uniform** quantization error. That model makes a second
prediction, and it fails:

> Independent uniform quantization is **white PM**, so TDEV must fall as τ^−½ — a factor of
> **16 across our measured span** (τ = 4 s to 1024 s). We measure it **flat**: 2.82, 2.77, 2.83,
> 2.80, 2.74, 2.80, 2.78, 2.77, 2.82 ns.

That is about as clean a falsification of the independent model as the data could give.

**Why it fails is structural**, from PePPAR-Fix's `two-clock-agreement-forward-model.md` §4.1:
σ_q/√N assumes the quantizer **dithers**, and **1 s is an exact integer multiple of 8 ns**
(125·10⁶ × 8), so whole seconds never walk the grid on their own. The only thing that walks it is
the source oscillator's independent wander. Remove that and the grid becomes coherent with the
signal, dither stops, and the quantization becomes a standing bias of up to ±4 ns that no
averaging removes.

**Our bench is the coherent case twice over.** One reference feeds both the X310's time input and
SDP2, and `ts2phc` disciplines the PHC *from the very PPS it is timestamping* — actively holding
that pulse at a near-fixed sub-tick position. There is very little left to walk the edge.

## How much dither is left: measured, from data already collected

PePPAR-Fix's cheap diagnostic is the **fraction of identical adjacent timestamps** — near 0% is
healthy dither, high means a dead zone (their E810: 77%; their i226: 0%). Computed on `ts2phc`'s
own per-second offsets across two independent windows:

| window | n | identical-adjacent | mean \|Δ\| | median \|Δ\| |
|---|---|---|---|---|
| load test | 4201 | **14.5%** | 3.77 ns | 4 ns |
| reference swap | 16164 | **15.4%** | 3.82 ns | 4 ns |

**Partial dither — intermediate, and reproducible to 1%.** The phase moves between seconds 85% of
the time, so this is not a frozen dead zone; but it is far from the free-running case. That is
precisely the middle regime: a **slow** walk gives correlated, flicker-like quantization noise
and **flat TDEV**, which is what we observe.

*Caveat: these are the servo's reported offsets, not raw EXTTS timestamps, so the statistic is
indicative rather than the literal one PePPAR-Fix defines.*

## What was claimed to fit — see the banner, these legs conflict

| observation | explained by |
|---|---|
| floor magnitude 2.8–3.4 ns | 8 ns quantization, ~3.27 ns unaveraged |
| TDEV flat over 256× in τ | correlated (slow-walk) quantization, not white |
| averaging does not help | the grid is near-coherent with the signal |
| unmoved by an active load test | quantization is not environmental |
| reproduces across days (2.78 / 2.74) | it is a property of the clock, not the night |

## What this withdraws

**"The servo is now the leading suspect" — withdrawn.** The load test eliminated host pickup and
I treated the servo as what remained, without noticing that a third mechanism had never been on
the list. `ts2phc`'s offset sd tracking our epoch sd (2.77 vs 2.78; 4.14 vs 3.36) is not the
servo driving our floor: **both are reading the same quantized clock**, which is a shared cause —
the reading I had already offered for the *host-noise* hypothesis and failed to re-apply once
host noise was ruled out.

**Priority 7 is not retired, but it changes shape twice over.** Servo tuning still governs
behaviour beyond a few milliseconds and the loop is still visibly under-damped — and loop
*bandwidth* will not move this floor, because you cannot average a standing bias.

But there is an intervention that would, and it follows directly from the mechanism: **deliberately
break the coherence.** If the floor exists because the PPS arrival is held at a near-fixed
sub-tick position, then dithering that arrival phase against the 8 ns grid restores the
averaging the independent model assumes. That is still a servo/architecture change — just not
the one the priority was written for. It should be attempted only after the identical-adjacent
fraction is measured on *raw* timestamps, since that says how much dead zone there actually is
to break; at the ~15% we see indirectly, there may be less to win than the E810's 77% case would
suggest.

## What would confirm it directly, and why it was not run

Reading ~500 **raw** EXTTS timestamps and taking the GCD would confirm the 8 ns grid on our own
part. It was not run because it requires stopping `ts2phc` (sharing the pin splits its event
queue and starves the servo), PePPAR-Fix has already measured it on this part family, and the
indirect evidence is consistent across five independent observations. If it is ever run, note:

- **Take the GCD over random subsets, not once over everything** — a single non-conforming
  sample collapses a global GCD to 1.
- **With `ts2phc` stopped the PHC free-runs at ~11 ppm**, so tv_nsec moves ~11 000 ns/s. That
  dithers the grid nicely for a GCD test but makes the identical-adjacent statistic trivially
  zero. The two tests want opposite conditions.

## Where the 15 ns budget stands

3.3 ns against 15 ns is **22% of budget**, from a mechanism that is understood, bounded by
arithmetic, and not going to drift. Not worth pushing further here.

## Two corrections to the record from PePPAR-Fix, both unresolved

- **`SDP2` is confirmed correct** — `ts2phc.conf` carries `ts2phc.pin_index 2` explicitly, not a
  tool default. Worth stating because they warn that on some boards SDP0 is PPS *out* and SDP1
  PPS *in*, and tools defaulting to pin 0 silently watch the output and see nothing.
- **The 25-hour silent-servo incident may have been misattributed.** The igc driver has a
  TX-timestamp wedge that stops EXTTS delivery — MTBF as short as ~44 minutes, no self-recovery —
  and they say a servo reporting healthy for 25 hours while servoing nothing is that wedge's exact
  signature. Our record blames a `phcout` pin grab. Counters are clean right now
  (`tx_hwtstamp_timeouts 0`, `tx_hwtstamp_skipped 0`), so there is no wedge in progress, but the
  attribution should be marked uncertain rather than settled.
