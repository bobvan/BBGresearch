# The ~45 ns two-level effect was the M600's PPS

**2026-09-13. Matched before/after runs of `refbase.py` across a GNSSDO swap.** The effect
documented in [the M600 characterisation](2026-09-13-forty-nine-ns-two-level.md) does not
survive replacing the reference. The pre-registered decision rule said:

> If the two levels vanish or change separation → it was the M600's PPS.
> If they persist at ~45 ns → it is the i226's EXTTS timestamping or PEROUT.

**They vanished.**

## Conditions

Identical script (`refbase.py`), identical X310 tune and rate, identical comb (32 kHz PEROUT,
frequency mode, armed once), WBX at 18 dB, 12.5 MS/s. One reference feeds both the X310's time
input and SDP2, so the swap moves both arms together. The RF side was untouched.

| | M600 | AtomiChron |
|---|---|---|
| window | 12:47:10–13:06:39 UTC | 13:25:00–17:10:01 UTC |
| measurements | 66 | 751 |
| duration | **19 min** | **225 min** |

The AtomiChron needed to settle: `ts2phc`'s frequency correction was still swinging by
8×10⁵ ppb until 13:25, so everything below starts there. That is the GNSSDO settling trap again — the servo reports small offsets while tracking a
reference that is still acquiring, and readiness has to be judged on the frequency's drift.

## The result

Epochs are unwrapped modulo the comb ambiguity first — see the slip section below.

| | M600 (19 min) | AtomiChron (225 min) |
|---|---|---|
| epoch sd | 19.97 ns | **2.74 ns** |
| epoch peak-to-peak | 57.73 ns | **15.43 ns** |
| best 2-means split | 53 / 13 | 729 / 6 |
| low level | 1838.05 ± 2.92 ns | 10444.70 ± 2.65 ns |
| high level | 1887.41 ± 2.26 ns | 10452.40 ± 0.57 ns |
| **separation** | **49.35 ns** | **7.70 ns** |
| separation ÷ within-level sd | **17.84** | **2.92** |
| verdict | **bimodal** | **single level** |

A 2-means split always returns *something*; the discriminant is separation against
within-group scatter. Unimodal noise splits at around 1.6. The M600 sits at 17.84 — and
reproduces the documented 43.8–47.0 ns separation **in 19 minutes with the matched script**,
which is the control that makes the comparison worth anything. The AtomiChron sits at 2.92,
with a "high" group of six points 7.7 ns away: a tail, not a level.

**The dwell-time objection is answered.** Documented M600 dwell was 22–41 minutes. The
AtomiChron ran 225 minutes — five to ten transitions' worth — and showed none, while the M600
showed the effect in a window shorter than a single dwell.

## Everything else, for attribution

| | M600 | AtomiChron |
|---|---|---|
| comb jitter (median) | 0.529 ns | 0.809 ns |
| ts2phc offset sd | 3.52 ns | 3.23 ns |
| ts2phc freq sd | 14.34 ppb | 21.46 ppb |
| ts2phc freq drift | −137.8 ppb/h | **−15.2 ppb/h** |
| ATSC ch10 pilot (external truth) | −0.0140 ± 0.0814 Hz | −0.0149 ± 0.1114 Hz |
| pulse detection sigma (median) | 20.0 | 16.8 |
| comb coherence (median) | 0.9934 | 0.9878 |

The pilot is the arm that tests the reference's 10 MHz against a GNSS-locked transmitter
rather than against ourselves: **unchanged at −0.014 Hz**, so both references' frequency is
right and the swap did not buy or cost accuracy there.

> **Do not read the ts2phc frequency rows as error.** They are the servo's *control signal*,
> not its residual. A larger frequency sd with a smaller offset sd means the loop is working
> harder and succeeding — it is not a cost. Comparing references on frequency-correction
> scatter is a category error, and one made in this project's own correspondence before it
> was caught.

**On residual-error measures the comparison is τ-dependent, and not in the obvious direction:**

| timescale | measure | M600 | AtomiChron | better |
|---|---|---|---|---|
| ~5 ms blocks | comb epoch jitter | **0.529 ns** | 0.809 ns | **M600** |
| ~70 s | ts2phc offset sd | 3.52 ns | **3.23 ns** | AtomiChron |
| whole run | epoch sd (unwrapped) | 19.97 ns | **2.74 ns** | **AtomiChron** |

So the M600 is marginally better at millisecond scales and the AtomiChron is decisively better
from minutes upward, which is the sensible shape: short-term is dominated by the local crystal
and servo, long-term by the reference's own stability and — here — by the bimodal defect.

**The millisecond row is not yet even a hypothesis.** Three confounds — time of day, RF
conditions, and a lower pulse detection sigma on the AtomiChron run (16.8 vs 20.0) — any one
of which could produce 0.28 ns, and **sequential runs cannot separate them.** It is reported
because it points the opposite way to everything else, not because it is established.

Testing it needs an **interleaved** A/B: alternate the references on a short cycle so both
arms see the same conditions, rather than running one then the other.

> **This project already had that rule and still missed it.** `docs/research/comb-disciplined-sdr.md`
> has carried *"interleave every condition — a sequential sweep attributes drift to whatever
> was being swept"* since 2026-09-12, written after a paired test overturned an apparent gain
> effect. The reference comparison was then run sequentially anyway, because a hardware swap
> does not *look* like a swept condition. **A rule written down is not a rule applied**, and
> the gap between them is widest when the new situation does not resemble the one that taught
> the lesson.

## Two things this run does NOT settle

**1. The absolute epoch moved 8.6 µs — RESOLVED 2026-09-13, and it was us.**

*Original text: "not explained… an 8.6 µs step was observed during acquisition while `ts2phc`
was still pulling in, which is the likely cause… check the AtomiChron's cable-delay setting
first." **Both halves of that were wrong.** Found by Caleb, from the record, with no hardware
touched.*

- **`ts2phc` never stepped.** The whole window 07:00–13:00 CDT is 43,378 entries, **all `s2`,
  zero `s0`, zero `s1`**. The PHC's phase never moved, so "a step during acquisition" is
  eliminated outright.
- **`refbase.py` re-arms the comb on every invocation, unaligned.** Line 67 arms the comb with
  **no** `--align`; line 68 arms the PPS **with** it. The script ran twice — once per
  reference.
- **The number is an ordinary uniform draw.** 10444.73 − 1847.77 = 8596.96 ns, which is
  **0.5502** of the 15.625 µs comb ambiguity and sits 7028 ns from the nearest integer
  multiple — so not a cell-selection slip either.

**The AtomiChron's cable-delay setting is innocent.** The shift is our own arming phase.

**Why this doc's conditions line was misleading:** it says the comb was "armed once", which is
true *within* each run and false *across the pair* — and the entire before/after comparison
rests on the pair.

**The two-level conclusion is unaffected**, because it is a statement about *spread*, and
spread does not care about a constant offset. Everything in the table above stands.

### The reasoning error worth keeping

The objection raised against this — that an arbitrary comb phase at arming is *designed for*,
since the pulse need only land within ±7.8 µs to pick the right cell — **is wrong, and
instructively so.** The fringe peaks at `φ + n·A`. The pulse picks **n**. It does not touch
**φ**, which survives into the reported epoch untouched. So a re-arm moves the answer by Δφ
while every quality indicator stays perfect: the pulse still lands, the coherence is still
0.99, nothing flags it.

The design note's line that *"the comb-to-PPS offset is an observable, not an assumption"*
remains true and still does not rescue the comparison — **comb−PPS is an observable that
contains φ.** The comb is a valid *relative* instrument within a single arming and an invalid
*absolute* one across two.

That makes this the third result today whose apparent physics turned out to be our own
procedure, after the brick-wall mask and the float64 epoch. The common shape: **a defect in
method leaves every health indicator green**, because the indicators were designed to catch
the signal going wrong, not the procedure.

**2. A quiet interval is still not proof.** The M600 should get a matched *long* run to
confirm the effect reappears with the old reference and is not something that merely stopped
happening on its own this afternoon. That is the remaining control.

## New: comb fringe slips, and what causes them

16 of 751 AtomiChron measurements (2.1%) landed a whole number of comb ambiguities away —
1, 5 and 7 × 15.625 µs. The M600 run had none in 66. These are not reference behaviour and
not a comb failure:

| | slipped (n=16) | clean (n=735) |
|---|---|---|
| **pulse detection sigma** | **11.56** | **19.49** |
| comb coherence | 0.9870 | 0.9875 |
| comb jitter | 0.760 ns | 0.819 ns |

The comb is indistinguishable between the two groups; the pulse is not. Every slipped point
had pulse sigma between 9.5 and 14.4.

> **slip rate with pulse sigma in the lowest decile: 20.6%. Otherwise: 0.3%.**

So the ambiguity is resolved by the *pulse*, and when the pulse is weak the wrong comb cell
is chosen. Two consequences, both actionable:

- **Gate on pulse sigma.** Any measurement below ~15 σ should be rejected rather than
  trusted; unwrapping after the fact only works when the slip is obvious.
- **The lever is PPS drive**, consistent with the [injector level budget](2026-09-13-injection-level-sweep.md)
  — and note the AtomiChron run's median pulse sigma is 16.8 against the M600's 20.0, which
  is why the slips appeared now.

## Standing conclusion

The 45 ns two-level systematic belonged to the **M600's PPS output**, not to the i226's EXTTS
timestamping and not to PEROUT. The calibration work does not carry an unexplained 45 ns step
provided the reference is a GNSSDO of at least the AtomiChron's quality — and the residual
single-level scatter is **2.74 ns over 225 minutes**.
