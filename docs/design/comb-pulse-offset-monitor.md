# A procedure assertion for the injector: the comb–pulse offset monitor

> ## BUILT 2026-09-14 — `tools/combcheck.py`
>
> Specified here, implemented there, and **validated against five datasets whose answers were
> already known**. Two things in this spec were wrong and the validation is what found them.
>
> **1. The assertion belongs on the LEVEL of `m`, not on individual samples.** A per-sample
> limit at ~15 ns — a reasonable 3.5 σ of the measured 4.31 ns scatter — fired on **38 of 3321**
> samples in a run with **zero** slips. `m` is Gaussian to 2 σ (158 observed against 151
> expected) and then grows heavy tails: **24× Gaussian at 3.5 σ, 119× at 4 σ**. A monitor whose
> entire value is failing loud cannot have a 1.1% false-alarm rate.
>
> The tails are not grid instability. Those outliers carry **pulse σ median 17.7 against 26.4**
> for the rest, and they are isolated across 19 of 22 blocks — pulse-*location* error on weak
> pulses, the same mechanism as a cell slip. Meanwhile the **level** is superb: per-block
> medians span −1.53…−0.42 ns, **sd 0.29 ns**, across 22 blocks. So the implementation asserts
> on a windowed median with a 5 ns limit, which is ~17 σ of that.
>
> **2. That gives A2 a better form than "margin".** The outlier *rate* is driven by the same
> weak-pulse mechanism as slips, so it is **predictive** in the way the margin was meant to be —
> and unlike the margin it moves long before a slip occurs. The check reports it against the
> 1.1% baseline and pairs it with the pulse-σ gate.
>
> **A slip cannot appear in `m` at all**, because `m` is wrapped to ±A/2. It has to be found in
> the *epoch* series as an integer multiple of A. The spec's table implies this; the
> implementation has to act on it, and takes both series for that reason.
>
> **Validation — five datasets, answers known in advance:**
>
> | dataset | expected | result |
> |---|---|---|
> | 2026-09-13 AtomiChron run | FAIL — 16 slip pairs + one 8530 ns fractional step | **FAIL**, 31 slips + 3 fractional steps |
> | 2026-09-13 M600 run | PASS — no jumps | **PASS** |
> | 3.7 h corrected baseline | PASS — zero slips | **PASS**, level span 1.41 ns, outliers 0.9% |
> | load test | PASS — zero slips | **PASS**, level span 2.76 ns, outliers 0.1% |
> | 25005 Hz walking run *(failure built on purpose)* | FAIL — walks 40 ns/s | **FAIL**, level moved 1872 ns |
>
> The last is the one worth having: a deliberately broken run, and the check names the right
> cause. Run as `python3 tools/combcheck.py <logs...>`; exits non-zero if any run fails.

*2026-09-13. Specified, not built. Prompted by three separate results in one day whose
apparent physics turned out to be our own method — a brick-wall spectral mask, a float64
epoch, and an unaligned comb re-arm — and by a
[PePPAR](../reference/agent-handoff-gotchas.md) monitor called **qVIR** that exists for no
purpose except to prove that a correlation is still working.*

## The gap this fills

Every quality indicator we have watches **the signal**: pulse detection sigma, comb coherence,
fringe jitter, ts2phc offset. Not one of them watches **the procedure**.

That is exactly how tonight's 8.6 µs got through. An unaligned comb re-arm between two runs
moved the reported epoch by 8596.96 ns — and pulse detection stayed at 17σ, coherence stayed
at 0.99, ts2phc stayed `s2` at ±5 ns. **Every light stayed green while the instrument's zero
moved by half a comb cell.**

qVIR's shape is the one to copy: cheap, continuous, fails loud, measures nothing about signal
quality, and carries a categorical rule rather than a judgement call.

## The observable

Both signals are already in every capture, so this costs nothing to compute:

    m  =  ((t_comb − t_pps) + A/2) mod A  −  A/2        A = 15.625 µs

the comb grid's phase relative to the pulse, reduced to ±A/2. **It should be a constant.**

It is constant under everything the system is supposed to do — including frequency steering,
because both PEROUTs integrate the same rate, so their mutual offset is rigid and diverges
only under a phase *step*, which `ts2phc` does not perform while in `s2`.

## Two assertions, both procedural

**A1 — STABILITY. `m` must not move.** A jump means a procedural event, and its *size*
classifies it:

> **Scale corrected 2026-09-14, from a 3321-measurement baseline.** `m`'s own scatter is
> **4.31 ns**, and it is **mostly pulse-location noise rather than grid instability**. Both
> `pps−gps` and `comb−pps` are measured against the pulse's *located* position, so a location
> error moves them oppositely: sd 4.15 and 4.31 with correlation **−0.784**, giving an `epoch`
> sd of **2.78 ns** — the sum is tighter than either part, and the arithmetic closes exactly.
> So **do not quote `m` as a 4 ns measurement of the grid.** It is not. Slip detection is
> untouched: a slip is 15625 ns, or **3625×** this scatter.

| jump in `m` | meaning | action |
|---|---|---|
| ≲ 5 ns | nothing; that is pulse-location noise, not the grid | — |
| a **fraction** of A | something moved the comb grid. **Not a re-arm** — arming is deterministic (corrected 2026-09-14) | check the divisor assertion; nothing else we have tried can do this |
| an **integer multiple** of A | not `m` at all — see A2 | |

This is the `mod A` histogram used to diagnose the 8.6 µs, run continuously instead of
forensically.

**A2 — MARGIN. `|m|` must stay well below A/2.** *(Measured margin is excellent: `m` sits at
−1.9 ns against A/2 = 7812.5 ns, and a 3321-measurement run produced **zero** slips at pulse
sigma median 26.4 — where 16 of 751 slipped at median 16.8. The alarm is real but it is not
close to firing when the pulse is healthy.)* A cell-selection slip happens when pulse
detection error exceeds the distance to the cell boundary. So

    margin = A/2 − |m| = 7812.5 ns − |m|

is the **slip headroom**, and it is *predictive* rather than diagnostic: it says slips are
becoming likely **before** any occur. Pair it with the measured driver — slip rate was 20.6%
in the lowest pulse-sigma decile against 0.3% elsewhere — and the alarm is a joint one: small
margin **and** low pulse sigma.

## The categorical rules

Stated as rules, not guidance, because that is what makes qVIR work:

1. **If `m` moves by more than a few ns inside a campaign, the campaign's absolute epochs are
   void across the jump.** Spreads computed within each segment survive; anything comparing
   across it does not.
2. **Never compare absolute epochs from two invocations without asserting `m` matched.** A
   campaign that spans two invocations is still one campaign.
3. **If `margin` falls below ~1 µs, stop trusting cell selection** and fix the pulse before
   continuing.

## Why this is the right shape

- **It is an observable, not bookkeeping.** An arming counter in a file would also catch a
  re-arm, but only one we performed ourselves through our own wrapper. `m` catches a re-arm
  from any cause, including one nobody logged.
- **It separates the two failures that look identical in the output.** Both a re-arm and a
  slip move the reported epoch by comb-ambiguity-sized amounts. Fractional versus integer
  distinguishes them, and they have entirely different fixes — one is an arming discipline
  problem, the other a pulse-drive problem.
- **It cannot be satisfied by a healthy signal.** That is the whole point, and it is why no
  existing indicator substitutes for it.

## Handover

**`refbase.py` and the injector scripts belong to Caleb**, who holds the radio and is running
a pre-registered arming experiment tonight on precisely this question. This is a
specification for him to implement, adapt, or reject on the evidence — tonight's unaligned
versus `--align` arms will say what the arming call actually does, which is a better basis
than this note's assumptions.

Two things that note deliberately does not decide:

- **Whether `--align` on a *frequency-mode* PEROUT does what it does on target-time mode.**
  Our own record says frequency mode ignores phase steps and follows frequency only, so the
  flag may not mean what it appears to.
- **Whether the real fix is to stop re-arming entirely.** Our standing rule is never to re-arm
  inside a campaign, and `refbase.py` violates that rule on every invocation. A monitor that
  reliably detects a thing we should not be doing is a weaker fix than not doing it — but it
  is still worth having, because the rule has now been broken by our own code while every
  indicator read healthy.
