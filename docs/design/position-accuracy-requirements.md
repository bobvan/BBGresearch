# What position accuracy does BBG actually need?

*2026-09-13. Written in response to a proposal to extract precise positioning from
PePPAR-Fix into a standalone service, with BBG named as a consumer. The requirement had
never been written down here, and deriving it turned up a second positioning problem we had
not separated from the first.*

## The conversion

Position error enters timing as range error, so the exchange rate is the speed of light:

> **1 m of radial position error = 3.336 ns of timing error.**

| contribution to the timing budget | receiver position must be known to |
|---|---|
| ≤ 1.0 ns | 30 cm |
| ≤ 0.3 ns | 9 cm |
| ≤ 0.1 ns | 3 cm |

Gen-1 targets 10 ns over PTP, and measured within-capture differential scatter is currently
1.4–3.0 ns. So **decimetre is the interesting target and centimetre is gravy** — a 30 cm
survey contributes 1 ns, which is invisible against a 10 ns product and merely noticeable
against our best measurements. This is comfortably inside what RTK or PPP delivers, which
means *receiver* position is not a hard problem. It is a solved one, provided somebody does it.

## The second problem: transmitter position

This one is easy to miss, because the differential architecture is usually described as
cancelling the transmitter. It cancels the transmitter's **clock**, not its **geometry**.

A single difference between base and rover leaves the geometric term
`|T − B| − |T − R|`. An error **d** in the transmitter position T perturbs that by roughly
`d · |û_B − û_R| ≈ d · (b/D)` for baseline b and range D. The sensitivity therefore scales
with **baseline over range** — it is *not* a fixed requirement:

| baseline | range | b/D | transmitter position needed for ≤1 ns |
|---|---|---|---|
| 20 km | 30 km | 0.667 | **0.5 m** |
| 10 km | 30 km | 0.333 | **0.9 m** |
| 5 km | 30 km | 0.167 | 1.8 m |
| 10 km | 60 km | 0.167 | 1.8 m |
| 1 km | 30 km | 0.033 | 9.0 m |

**Public records are not good enough for the metro case.** FCC antenna coordinates are
arcsecond-rounded in many records, and one arcsecond of latitude is ~30.9 m. That is fine for
a 1 km cluster and an order of magnitude short for a 10 km metro network — which is the
architecture BBG actually proposes. *(The arcsecond-rounding claim should be verified against
current LMS records before being leaned on; it is stated here as the reason to check, not as
an established fact.)*

You also cannot put a GNSS receiver on somebody else's tower. So transmitter positions have to
come from somewhere other than surveying them directly.

## The resolution, and why it makes receiver survey quality matter twice

**Invert the problem.** A network of well-surveyed BBG receivers observing a common
transmitter can solve for that transmitter's position, exactly as a set of known stations
solves for an unknown one. The transmitter positions are then a *product* of the BBG network
rather than an input to it.

That has a consequence worth stating plainly: **receiver survey error propagates into
transmitter position, which propagates back into everyone's timing.** The survey is not a
per-site convenience; it is load-bearing for the whole network. It also means the first
network deployment has a bootstrap phase in which transmitter positions are poor and timing is
correspondingly degraded, improving as the census fills in.

This is the quantitative underpinning of the tower-census idea, and it explains why co-siting
hurts twice: co-sited full-power transmitters give singular geometry for
position, *and* a transmitter-position solve from a co-sited cluster is correspondingly
ill-conditioned.

## Relative accuracy is what we consume, not absolute

What enters a differential solution is the **baseline** between two sites, not two independent
absolute positions. Two sites surveyed against each other can have far better relative accuracy
than either has absolutely, and the common-mode part of their error cancels in the difference
exactly as the transmitter clock does.

**So the quantity BBG needs is the covariance between sites, not a per-site σ.** A positioning
interface that returns each site's position independently has already discarded the correlation
that makes the difference good — and it is precisely what an RTK relative-baseline stage
computes internally and then throws away on its way to an absolute answer.

## What cannot be surveyed by GNSS at all

**A significant fraction of BBG clocks are indoor by design** — that is the project's whole
point. They have no sky view, so no amount of GNSS cascade will position them in place. Their
positions must come from a tape measure off a surveyed point, a total station, a floor plan, or
from the BBG network solving for them using broadcast observations.

Any position record that BBG relies on therefore has to be able to hold a position that did
*not* come from GNSS, carrying the same datum, epoch, uncertainty and provenance discipline, or
the project ends up maintaining two incompatible position systems.

## What a position record must carry

Ranked by how badly its absence would hurt:

1. **Uncertainty, honestly stated.** Position error becomes a *timing bias*, and a confidently
   wrong bias is worse than a loosely known one. An optimistic formal σ would launder directly
   into a claimed timing accuracy.
2. **Datum and epoch, explicitly.** Our measurements are timestamped and long-lived. Plate
   motion in the mid-continent is centimetres per year, which is a real effect at the accuracy
   that interests us, so a position without its ITRF realisation and epoch becomes unusable
   within a few years.
3. **Inter-site covariance**, per above.
4. **Provenance** — which method, how long, against which base.
5. **Immutable history.** When a site is re-surveyed, the previous value must survive, or every
   measurement taken under it becomes uninterpretable.

Latency is not on that list. Site position is a one-time pin for a fixed installation, so a 24 h
post-processed solution is not a compromise — it is the preferred answer.

## Open, and honest about it

- **No receiver in our chain today is a suitable observation source.** The GNSSDOs are timing
  receivers, and the M600 is L1-only. Whether either can emit usable RINEX is unknown and
  untested. Sky-view BBG clocks are specified to carry an integrated GNSS receiver, but the
  part is not chosen, and decimetre work wants dual-frequency.
- **The relevant point is the antenna phase centre, not the mounting point**, and for our SDR
  chain the position couples to the cable-delay calibration. Those are separable — position
  plus a stated offset — but only if the record can hold the offset alongside.
- **A transmitter's phase centre may not be a point.** A large panel array's radiation centre
  can vary with azimuth, which puts a floor on how well the inverted solve can ever do.

---

## How much anchor dispersion does the transmitter solve need?

*Added 2026-09-13, answering Bob directly. Anchors survey themselves to centimetres; the
transmitter solve is then the **dual** of ordinary GNSS DOP — the anchors are the "satellites",
seen from the transmitter, and the transmitter's clock is the nuisance parameter that the
receiver clock usually is.*

Design-matrix row per anchor: the unit vector from transmitter toward that anchor, plus 1 for
the clock. HDOP for N anchors spread uniformly over an azimuth span, **as seen from the
transmitter**:

| span | N=3 | N=4 | N=6 | N=8 | N=12 |
|---|---|---|---|---|---|
| 10° | 322 | 296 | 269 | 248 | 218 |
| 30° | 36.1 | 33.1 | 30.1 | 27.8 | 24.4 |
| 60° | 9.25 | 8.52 | 7.74 | 7.14 | 6.25 |
| 90° | 4.30 | 3.98 | 3.60 | 3.32 | 2.89 |
| 120° | 2.58 | 2.40 | 2.17 | 1.99 | 1.73 |
| **180°** | **1.41** | **1.32** | **1.17** | **1.06** | **0.91** |
| 240° | 1.15 | 1.03 | 0.88 | 0.78 | 0.66 |
| 360° | 1.15 | 1.00 | 0.82 | 0.71 | 0.58 |

**Span dominates count, and not by a little.** Going from 3 anchors to 12 buys ~1.5×. Going
from 30° to 180° buys ~25×. **Three anchors spread over 180° beat twelve packed into 30°** by
a factor of 17. Anchor siting is a geometry problem, not a headcount problem.

**It saturates around 180–240°.** Past that there is essentially nothing left to win, which is
fortunate here: Lake Michigan removes roughly the eastern half of the azimuth circle around
the downtown towers, so **~180° is Chicago's practical ceiling — and 180° already gives
HDOP ≈ 1.** The lake costs us almost nothing.

### Two structural points that fall out

**Height is unobservable; do not solve for it.** Every anchor sits at essentially zero
elevation angle from a tower a few hundred metres up, so the vertical is ill-conditioned no
matter how many anchors there are. Constrain height from tower records and solve the
horizontal only. This is the one place the satellite analogy breaks down — GNSS gets its
vertical from elevation diversity we structurally cannot have.

**Equal ranges make radial position degenerate with the transmitter clock.** Move the
transmitter along the mean line of sight and a clock shift absorbs it exactly. Azimuth spread
breaks the degeneracy along with everything else — condition number of the design matrix runs
5615 at 5° span, 155 at 30°, 16 at 90°, **3.6 at 180°.** Range diversity helps too, but wide
azimuth makes it unnecessary to engineer separately.

### The binding constraint is not geometry

With HDOP ≈ 1, transmitter position error ≈ the per-anchor **range** error. That is where the
problem actually lives:

| term | current value |
|---|---|
| needed for a 10 km metro baseline (see above) | **0.9 m** |
| within-capture timing, best channel | 1.4 ns = **0.4 m** |
| capture-to-capture, measured | 250 ns = **75 m** |

**The geometry requirement is nearly free and the per-anchor multipath is ~80× too large.**
Worse, [the 250 ns is flicker-PM with flat TDEV](../measurements/2026-09-13-pn511-two-transmitter-differential.md)
from 46 s to 25 minutes, so it does not average down on any timescale we have tested.

There is one important caveat that could shrink it a lot: **a transmitter's own clock wander is
common to every anchor and is absorbed by the clock parameter**, so only the *site-specific*
part of that 250 ns maps into position error. We cannot separate the two with one receiver.

> **The experiment that matters, therefore, is two receivers on one transmitter, differenced.**
> That isolates per-site multipath from transmitter wander, and it decides whether the
> transmitter census is limited at 75 m or at something far better. It needs the second
> receiver chain arriving this week, and it should come before any census attempt.

Note the asymmetry this creates with our own timing use: a per-anchor multipath **bias** that is
static does not hurt that anchor's timing (it calibrates out with everything else in the path)
but **does** bias the transmitter solve, because it is not common to the other anchors. Clean
line of sight matters more for a census anchor than for a timing-only node.
