# Proposal: merge RULE 1 and RULE 2 into one rule (for Bob to apply to `docs/charter/rules.md`)

**Bob's ask, 2026-09-28:** *"Can we combine and simplify RULE 1 & 2 with something like: verify hardware state by both
readback and measurement wherever possible? Measurement scripts must set the hardware state needed to make their
measurements, read back that state where possible, and measure the effects of the state changes where possible."*

Proposed text — one rule, three verbs, in the order they must happen:

> ## RULE 1 — Set it, read it back, then measure it (Bob, 2026-09-20 / 2026-09-27, merged 2026-09-28)
>
> A measurement script owns every hardware state its result depends on. It **SETS** that state itself, idempotently, at
> the top — never assumes the previous user left it (the previous user is usually you, minutes earlier) and never aborts
> instead of setting. It **READS BACK** the state where the hardware allows (pins, gain, branch, rate, tune, PHC offset
> and rate) and logs the readback beside the data. And it **MEASURES THE EFFECT** of the state where it can — a comb
> proved from the RF, a gain proved from the data, a PPS proved by its timestamp — because readback is *driver* state and
> the driver has lied on this bench: pins read armed after an igb reset or a PHC step had un-armed them, a gain getter
> returned a value that never took, a tune readback lagged the request. A constant in a script (`COMB = 32000`) is a
> claim about hardware, and only the measurement checks the claim. Both failures are silent in the direction that
> produces a number: an unarmed comb fits noise and returns a plausible spacing.
>
> Tools: `tools/sdpout.py` to set; `/sys/class/ptp/ptp0/pins/*` and the device getters to read back;
> `tools/require_signals.py::require_comb_pps` to measure (arms, then proves both references in a live capture, fails
> loudly naming which is absent). Notch dominant carriers first; score grids with a median.

What this keeps from the two rules: RULE 1's "prove from the RF" and its evidence; RULE 2's "establish, don't abort".
What it adds: readback as an explicit middle step, logged — the thing every state doc and provenance record needs and
that neither rule named. What it drops: the numbering of two rules whose only difference was *whose* claim they
distrust — the merged rule distrusts all three (the script's constant, the previous user, the driver's readback).

If applied, `CLAUDE.md`'s RULE 1 section should carry the same heading and a pointer here for the evidence; RULE 0
stays as the meta-rule.
