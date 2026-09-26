# The comb's period-2 edge structure: ~0.3 ns between alternate edges, and it is what made 8 ns read as 16

**2026-09-26.** Survey's post-tests settled the PEROUT tick at **8 ns on both hosts**
([the tick record](2026-09-26-perout-edge-granularity-is-16ns.md)), and left one open item:
**the half-order sideband lines, which no single ramp can produce.** This is that item.

## The measurement, and what it is not

Relative level of the strongest **half-order** line to the strongest **full-order** line, from
Survey's folds:

| f_RF | n | half/full | β from J₁/J₀ | τ = β/(2π·f_RF) |
|---|---|---|---|---|
| 190 MHz | 5,938 | −12.8 dB | 0.447 rad | **374 ps** |
| 519 MHz | 16,219 | −6.8 dB | 0.833 rad | **255 ps** |
| 700 MHz | 21,875 | −0.8 dB | 1.363 rad | **310 ps** |

Reading it as a small **period-2 phase modulation** — alternate PEROUT edges displaced by ±τ/2
— the index at harmonic n is β = 2π·f_RF·τ, so **β must be proportional to f_RF if τ is a fixed
time.**

**Fitted: β ∝ f^0.80, residual 11 % in β.** Mean τ = **313 ps**, spread 255–374 ps.

**So it is much closer to a fixed TIME than to a fixed PHASE** — a constant β would require τ to
fall by 3.7× across this span and it varies by 1.47× — but **p = 0.80, not 1.00**, and that gap is
the whole content of what is still open.

## ⚠ The bias that would rescue it, and why it must be tested rather than assumed

Survey flagged that the 190 MHz half-order may be **lifted by the fold's max-in-cell floor bias**
— the same statistic that inflated the even-minus-odd residual in her ladder work. If so, its true
level is *below* −12.8 dB, β there is **over**estimated, and its 374 ps is an **upper bound** whose
correction moves the outlier toward the other two and pushes p toward 1.

**That is a bias pointing in exactly the direction that saves the hypothesis, which is why it
cannot be assumed.** The test is specific: **does the 190 MHz half-order stand clear of the fold
floor, or sit on it?**

- **On the floor** → its level is a bound, p is better than 0.80, and a fixed τ ≈ 270–310 ps stands.
- **Clear of the floor** → p = 0.80 is a measurement, and a fixed time is only approximate. Then
  something makes the modulation index grow slightly *slower* than the harmonic number, which is
  not what a pure edge displacement does.

Either way, **three points over 3.7× in frequency cannot carry an exponent very far** — this is the
bound-it-don't-project-it rule, and p = 0.80 ± something-not-yet-computed is the honest form.

## What it means for the comb's edge error

The comb's edge error is **the 8 ns sawtooth plus ~0.5 ns pk-pk of period-2 structure** — *not*
16 ns pk-pk. **So the jitter figures stay at 8 ns / 2.31 ns rms**, with the period-2 term as a
footnote rather than a doubling. Every "16 ns / 4.62 ns" figure from earlier today is retracted.

**And the period-2 term is deterministic**, like the sawtooth: it lands in identifiable half-order
lines, not in a noise floor. So it does not degrade a timing floor so much as put energy where an
analysis that assumes a single ramp is not looking — which is exactly the failure it caused.

## Why this is the thing that defeated eight amendments

**Its sideband strength grows with n.** At 190 MHz the half-orders sit 12.8 dB down and the true
8 ns ladder shows plainly; by 700 MHz they are within 0.8 dB of the full orders and the ladder
reads as a 16 ns one. **An 8 ns ramp therefore looks like a 16 ns ramp at UHF and like an 8 ns ramp
at VHF** — so measurements at different harmonic numbers genuinely disagree about the tick, and
each reader sampling one n got a self-consistent wrong answer.

That is the missing half of the four-factor finding: the factor structure explains why the
arithmetic could not adjudicate, and **this** explains why the data looked contradictory.

## Candidate mechanisms — named, none established

1. **Alternate-edge asymmetry in the PEROUT engine** — rising and falling edges taking different
   paths to the same comparator, which would be a fixed time and fits p ≈ 1.
2. **Parity of the 8 ns tick across the toggle** — if the two half-periods round to different tick
   counts, the residual alternates. This is the duty term the lead identified when refuting the
   toggle-interval mechanism, arriving as a *real* effect at a much smaller amplitude.
3. **The injector**, not the i210 at all — a rise/fall asymmetry in the comb path would produce
   alternate-edge structure downstream of a perfectly symmetric PEROUT.

**Candidate 3 is separable without the i210:** it predicts the structure survives when the comb is
taken from a *different* source, and that it scales with the injector's drive rather than with adj.
Candidates 1 and 2 predict the opposite.

**Note the relationship to δ.** This is an alternate-edge (period-2) term; the established
**δ = 212 ± 20 ps** edge asymmetry is a rising-versus-falling *duty* term. They are different
quantities of similar size, and conflating them is the obvious next error — δ appears in the
even/odd ratio, this appears in half-order sidebands.

## Open

- **Does the 190 MHz half-order sit on the fold floor?** Decides whether p → 1.
- **Is τ stable against adj?** The sawtooth's f_m moves with adj; if this term does too, it is
  coupled to the servo rather than to the edges.
- **Which of the three candidates**, with candidate 3 separable by source substitution.
- A fourth frequency would constrain p far better than three points over 3.7× can.
