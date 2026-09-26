# The degenerate branch is the agreeing one

**2026-09-26. Observed by Survey after three instances turned up in one day**, extended here.
The pattern is general, it is not about combs, and it explains why a particular class of error
survives review while its mirror image does not.

## The pattern

A **degeneracy** is two hypotheses predicting the same observable. Everyone knows to look for
those. What makes this family dangerous is narrower: **in each case the degenerate outcome is
the one that looks like agreement.**

| instance | the degeneracy | why it read as corroboration |
|---|---|---|
| **double-naming** (δ and ε_duty) | one quantity in two units — `ε_duty = δ·f_comb` | two documents reporting "212 ps" and "6.78 ppm" read as **two independent findings agreeing**, when they were one measurement quoted twice |
| **aliasing** (a δ at 1.2 GHz) | \|tan(πδf_RF)\| is two-to-one, so 231 ps and 602 ps give an identical observable | the two solutions *were* the two competing hypotheses — the datum silently **agreed with whoever reached for it** |
| **same-architecture pair** (BBG0 vs NESDR1) | a term at the *architecture* level gives agreement, exactly as a *source-side* term does | two different receivers agreeing reads as **independent confirmation** of a source-side cause |

## Why this class survives and its mirror image does not

**A contradiction is self-announcing; a confirmation is not.** Two numbers that disagree force a
resolution — somebody has to go and find out why. Two numbers that agree require no action at
all, so nothing ever examines them.

That asymmetry is structural rather than psychological, and it has a consequence worth stating
plainly: **a degeneracy that manifests as agreement is systematically more likely to end up as an
accepted finding than as an open question.** The same degeneracy manifesting as a contradiction
would have been caught the same afternoon.

And it inverts the information content. Counting explanations:

- **disagreement** has one explanation — something differs.
- **agreement** has at least two — they are the same thing, *or* two different things coincide.

So agreement is intrinsically the **less** informative outcome, and it is routinely treated as
the more conclusive one.

## The detection heuristic

Before reading an agreement as confirmation, ask: **what free parameter could make both
hypotheses produce this?** In all three instances a parameter was unfixed and nobody had said so.

| instance | the free parameter |
|---|---|
| double-naming | **the unit** — ps or ppm, with no statement of which was canonical |
| aliasing | **the fringe index** — no unambiguous range had been written down |
| architecture pair | **the level the term lives at** — unit or architecture, never specified |

Each was fixable in one sentence, and the sentence was never written because nothing forced it.

## The control: pre-register which branch is decisive

**This is the only point at which the agreeing branch gets examined at all.** Once an agreement
is observed it is too late — it will be read as support by whoever it favours. So state, before
the measurement, which outcome would decide and which would not:

> BBG0 ≠ NESDR1 → a receiver-side term at unit level. **Decisive.**
> BBG0 = NESDR1 → source-side **or** dongle-architecture-side. **Not decisive**, and neither
> party may claim it.

An **asymmetric** test is still worth running — a disagreement settles it outright — but the
asymmetry has to be on the record beforehand, or the uninformative branch will be spent as
though it were informative.

**Corollary: name the receiver, the unit, and the level in the claim.** This is the
already-standing rule about naming the configuration inside the sentence, arriving from a
different direction — a claim that names its level cannot be degenerate about its level.

## Related

The same shape recurs in this repo wherever agreement was mistaken for evidence:
`trust a number that agrees with a previous one → suspect it` (25× → 34.8× → 49× all agreed and
all were wrong), and a **deterministic** selftest agreeing with itself across repeat runs, which
is the limiting case — disagreement is impossible, so agreement proves nothing.
