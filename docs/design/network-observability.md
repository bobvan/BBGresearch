# What a network of BBG clocks can and cannot determine

**Date:** 2026-09-22 · **Confidence:** DERIVED — exact linear algebra on a stated
observation model, not a measurement. The model's terms are measured elsewhere and cited;
the rank and conditioning results follow from the model and hold only as far as it does.

## The question

A single BBG clock cannot separate a transmitter's clock offset from its own receiver and
path delay — they appear only as a sum. Does a network of clocks separate them? And if so,
how many, and does the geometry matter?

## The observation equation, and why it is the GNSS problem in disguise

For observer `j` watching transmitter `i`:

```
z_ij  =  tx_i  +  path_ij  +  rx_j          (clock_j = 0 for a GNSS-locked observer)
```

- **`tx_i`** — the transmitter's clock offset. **Shared down a column**: every observer
  watching transmitter *i* sees the same value.
- **`rx_j`** — observer *j*'s receiver delay. **Shared down a row**: it is the same for
  every transmitter that observer watches.
- **`path_ij`** — geometric propagation, a function of the transmitter's phase centre and
  the observer's known position.

That bipartite structure — one unknown per column, one per row — is **exactly the design
of GNSS satellite-clock plus receiver-clock estimation**, with satellites replaced by
transmitters. The literature and the failure modes transfer; so does the rank deficiency.

## Result 1 — the clocks separate, with one unavoidable datum

Solving `tx_i` and `rx_j` only:

| M observers | N transmitters | equations | unknowns | rank | deficiency |
|---|---|---|---|---|---|
| 1 | 4 | 4 | 5 | 4 | **1** |
| 2 | 2 | 4 | 4 | 3 | **1** |
| 2 | 4 | 8 | 6 | 5 | **1** |
| 4 | 6 | 24 | 10 | 9 | **1** |
| 8 | 12 | 96 | 20 | 19 | **1** |

**The deficiency is always exactly 1**, for any M, N ≥ 2. Add a constant *c* to every `tx`
and subtract *c* from every `rx` and not one observation changes. That is the **datum**,
and it is not a defect to be engineered away — GNSS has the identical one and fixes it by
declaring a reference clock. **BBG should fix a GNSS-locked observer.**

**M = 1 is the degenerate row and it is the case we are in today.** One observer can never
separate a transmitter's clock from its own receiver delay, however long it watches. That
is why `bbgkf` carries `tx_i` and `path_i` as separate states that are *locally
unobservable* and become observable when a peer reports — the tier boundary between
"remote GNSS" and "remote holdover" is this rank change, not a mode anyone switches.

## Result 2 — phase centres solve too, from four well-spread observers

The **phase centre** of a transmitter is not its map position: the exciter-to-antenna
delay is lumped along the line of sight. With transmitter positions unknown (2-D),
3 transmitters:

| observer layout | M | equations | unknowns | rank | deficiency |
|---|---|---|---|---|---|
| 2 observers, spread | 2 | 6 | 11 | 6 | 5 |
| **4 observers, spread** | 4 | 12 | 13 | 12 | **1** |
| 6 observers, spread | 6 | 18 | 15 | 14 | **1** |

**Four spread observers close the problem.** Note it closes *exactly*: 12 equations for 12
free unknowns after the datum, so **M = 4 buys a solution and no redundancy at all** —
nothing is left over to check it with. M = 6 leaves four spare equations, which is the
first configuration that can detect an inconsistent observer. For a network whose whole
premise is cross-checking peers, **six is the first useful number, not four.**

## Result 3 — rank is binary, conditioning is the quantity

This correction was made mid-analysis and is the most transferable part of the document.

| observer layout | cond(A) | position DOP | verdict |
|---|---|---|---|
| 4 spread over ~25 km | 2.94e+03 | 74.0 | usable |
| 6 spread over ~30 km | 1.05e+02 | 3.0 | usable |
| 6 **collinear** | 1.24e+17 | 4.5 | **ill-conditioned** |
| 6 **clustered within 30 m** | 3.13e+07 | 160.9 | **ill-conditioned** |
| 6 clustered within 3 km | 5.53e+03 | 108.2 | usable |

**The clustered and collinear layouts are FULL RANK and useless.** Six receivers in one
rack solve the geometry on paper while amplifying noise by 10⁷. A rank test says yes and
the physics says no.

This is `chicago-tv-geometry-hdop` **with observers and transmitters exchanged**: there,
co-sited full-power towers were a singular geometry for positioning a rover; here, co-sited
*observers* are a singular geometry for positioning a transmitter. The same theorem, read
from the other side — which is worth stating because anyone who internalised the first form
will not automatically see the second.

## Result 4 — transmitter HEIGHT does not solve, and this is the inverse of GNSS

3-D, six spread observers, mean DOP over three transmitters:

| observer heights | horizontal DOP | vertical DOP | ratio |
|---|---|---|---|
| all at 0 m (flat metro) | 5.44 | 151.38 | 28× |
| spread 0–50 m (rooftops) | 5.44 | 197.00 | 36× |
| spread 0–300 m (towers) | 6.13 | 105.48 | 17× |

**Height is 17–36× worse than horizontal and rooftop diversity does not help** — the 0–50 m
row is *worse* than flat ground, because a little vertical spread adds geometry-free noise
without adding real leverage.

**And it is the inverse of the GNSS case.** There the satellites are above you, so the
vertical component is well determined; here every observer and every transmitter sits in
the same thin slab near the ground, so the vertical barely is. The practical consequence:
**solve transmitter phase centres in 2-D and take height from a map or a licence filing.**
Trying to solve it will spend conditioning for nothing.

## Result 5 — the RTK network analogy holds for aggregation and fails for interpolation

**What transfers.** Solving network-wide transmitter clocks from many known-position,
known-time stations is structurally identical to an RTK network solving satellite orbits
and clocks, including cross-checking stations for consistency. That cross-check is also the
answer to the peer-trust problem: a peer's *noise* is measurable from its own residuals,
but a peer's *constant bias* is not — it is absorbed into `tx` and leaves the residuals
clean. Detecting it requires two peers disagreeing, which makes trust a **quorum** property
rather than a pairwise one.

**What does not transfer: the virtual reference station.** VRS works because GNSS error
fields are *spatially smooth* — ionosphere and troposphere vary slowly over kilometres, so
a correction can be interpolated to a rover's position. **Terrestrial broadcast's dominant
path error is multipath, which decorrelates over a wavelength.** This project measured
exactly that: the PN511 two-transmitter differential retains **273.8 ns rms about a
quadratic**, and that residual is multipath — it survived differencing, so it is not
common-mode and it will not interpolate either. A virtual BBG station would be
interpolating a field with no spatial coherence to interpolate.

So the network model holds for **aggregation and consistency**, and should not be extended
to **spatial interpolation**.

## Result 6 — seeding is the strongest argument for bbgnd

A new node carries **2N** bias unknowns — `tx_i` and `path_i` for each of N transmitters.
Seeded with `tx` from the network it carries **N**, and the N that remain are `path`, which
are **static**: fixed cable, fixed geometry. Static states converge quickly and stay
converged, where `tx` drifts at each transmitter's own rate and must be continuously
re-earned.

That is not a marginal speed-up. It is the difference between needing a long GNSS-present
warm-up to learn drifting transmitter clocks, and needing only enough observation to pin
fixed delays. **For an indoor clock that may never see GNSS at all, `tx` is precisely the
half it could never determine alone**, so seeding is not an optimisation for that case —
it is the only path to being time-traceable.

## On widelane / narrowlane

WL/NL needs **two coherent frequencies from one transmitter**, and an ATSC transmitter
gives one pilot, so the technique does not transfer directly. But its *function* —
bootstrap on a long unambiguous wavelength, then transfer to a short precise one — is
already what this project does with the **frequency ladder**: AM rung → VHF → UHF, with
PN511 at ~250 ns used to resolve a pilot whose own period is 5.2 ns. The difference worth
keeping straight is that **our ladder is built from OUR comb, not from the transmitter's
signal structure**, so it resolves ambiguity within one receiver rather than across a
baseline.

The integer ambiguity itself remains the hard part and is not solved here: single-frequency
carrier phase gives one integer per observer-transmitter *pair*, M×N additional unknowns,
which destroys the overdetermination above unless they can be fixed. That is the same wall
RTK meets, and the ladder is our answer to it.

## What this says about the bbgld / bbgnd split

- **bbgnd owns the network solve**, because it is the only place with M > 1. Everything in
  Results 1–4 is unavailable to a single node by construction.
- **bbgnd's output is `tx_i` per transmitter, plus a phase centre** — and a trust weight
  per observer, which only a quorum can produce.
- **bbgld consumes `tx_i` as a bias observation** (`observe_tx`) and solves only its own
  static `path_i`. It does not need to replicate the network solve; it needs to be seeded.
- **Six observers is the first useful network size**, not four, because four has zero
  redundancy and cannot detect a bad peer.
- **Observer siting is a network design parameter.** Clustering is the failure mode, and it
  is invisible to a rank test. A metro deployment should be scored on conditioning before
  it is built, not after.

## Caveats

- Everything here is derived from the stated observation model. It assumes the split
  `z = tx + path + rx` with `rx` constant per observer across transmitters — **worth
  testing**, since a receiver delay that varies with frequency breaks the row structure
  that makes the bipartite solve work.
- 2-D and 3-D geometry treated with straight-line propagation. Real paths bend and reflect;
  multipath is the residual and it is not modelled here at all.
- `Q_BIAS` / `tx_q` — the rate at which `tx_i` goes stale — is still **unmeasured**. It
  sets how often the network solve must be refreshed, and no number in this document
  constrains it.
