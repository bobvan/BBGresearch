# GNSS failure is not one thing: local denial vs systemic loss

**2026-09-25.** *Bob's framing, and the project's central one. Written to `docs/` because it was
living only in the agent-facing memory index — where it is recorded as "the most important framing
in the document" and where the committed record could not see it. That gap caused a real error the
same day: the survey abstract argued that GNSS-disciplined transmitters are a liability for GNSS
backup, which is true of one failure class and backwards for the one BBG targets.*

**If `docs/charter/` lands, this belongs there** — it is directive project framing rather than an
emergent finding, and it should be Bob-governed.

## The two classes

| | **Local / sub-metro denial** | **Metro-wide or systemic loss** |
|---|---|---|
| examples | jamming, spoofing, urban canyon, **indoors** | systemic attack, Kessler, constellation failure |
| frequency | **the routine threat** | rare |
| is a reference available? | **yes — just not here.** Sites outside the affected area keep good GNSS | no. Every site loses reference together |
| what broadcast does | **time transfer across the denial boundary** | extends holdover only |
| is the circularity objection valid? | **no** — the reference exists, it is elsewhere | **yes**, and we concede it |

**This is the decomposition that answers the obvious objection to the whole project** — *"if your
transmitters are GNSS-disciplined, how is broadcast a GNSS backup?"* For systemic loss, it isn't,
and we say so. For local denial it plainly is, because **the reference is not gone; it is out of
reach.** Broadcast's job is to carry it across the boundary.

## Consequences for the survey, and the one that bit us

**Geographic dispersion is an ASSET, not an obstacle.** A transmitter's footprint is tens of km and
routinely spans both sides of a jamming footprint. Eleven NOAA weather transmitters over ~130 miles
cannot all sit inside a sub-metro event, so a healthy reference is *guaranteed* to exist somewhere
in the network. **A common local standard would be worse than per-site GNSS discipline for this
purpose** — one more clock not traceable to UTC, when UTC is the deliverable.

**⚠ And the sign of "is GNSS discipline good news?" INVERTS BY ROLE.** This is the error that
motivated the document:

| role | wants |
|---|---|
| **integrity cross-check** | **independence from GNSS infrastructure** — a GNSS-disciplined transmitter is useless, because it fails together with the thing it is checking |
| holdover extension · ambiguity bootstrap · outdoor→indoor transfer | **a transmitter whose time IS GNSS time**, sited outside the outage |

Integrity is the **only** role that wants independence. Applying its currency to the transfer roles
inverts the conclusion, and this survey's whole organising device is that *ranked by role, the
orderings invert* — including this one. **A property of a signal is not good or bad; it is good or
bad for a role.**

## Why the physics favours broadcast inside the local class

- **Link margin.** GPS L1 arrives at ~**−128 dBm**; a 5 kW FM transmitter at 3 km gives ~**−14 dBm**
  — about **114 dB** more. Building penetration costs 10–30 dB, which GNSS cannot afford and
  broadcast barely notices.
- **The geometry objection inverts indoors.** Horizon-level sources are poor for vertical DOP
  outdoors — but indoors the high-elevation satellites are precisely the ones that cannot reach
  you, while broadcast arrives horizontally through walls from many azimuths.
- **Jamming asymmetry.** The same ~114 dB (10¹¹ in power), and jamming a licensed multi-kW
  broadcast transmitter is conspicuous and direction-findable in a way GNSS interference is not.
- **A consistency check that needs no GNSS.** Two nodes observing a common transmitter can check
  each other, which is an integrity property that survives inside the denied area.

## What this does NOT license

- It does not make broadcast a substitute for GNSS under systemic loss. **It extends holdover and
  nothing more, and the circularity objection holds there.**
- It does not remove the need for per-transmitter correction streams: the survey's finding that
  **no two transmitters share a reference** stands, and a GNSS-disciplined network shares GNSS
  rather than a local standard, which is a different thing from the differential cancellation a
  common house clock would allow.
- It does not make a GNSS-disciplined transmitter usable for **integrity** — see the inversion above.

*Sources for the link-budget and jamming figures: Bob's additions to the broadcast-RTK argument,
recorded 2026-09-04 and carried here so they survive outside the capped index.*
