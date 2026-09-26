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
| examples | jamming, spoofing, **meaconing**, urban canyon, **indoors** | systemic attack, Kessler, constellation failure |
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
| **integrity cross-check, against SYSTEMIC loss** | **independence from GNSS infrastructure** — a GNSS-disciplined transmitter is useless here, because it fails together with the thing it is checking |
| **integrity cross-check, against LOCAL denial** | ⚠ **a GNSS-disciplined transmitter is FINE, and this row was missing** — see the correction below |
| holdover extension · ambiguity bootstrap · outdoor→indoor transfer | **a transmitter whose time IS GNSS time**, sited outside the outage |

> ### ⚠ CORRECTION 2026-09-25 — this document applied the integrity currency without subdividing it by its own two classes
>
> The row above originally read, without qualification, that a GNSS-disciplined transmitter is
> useless for integrity *"because it fails together with the thing it is checking."* **That is true
> only for systemic loss.** A local jammer, spoofer or meaconer has a sub-metro footprint and
> **cannot reach a transmitter 30 km away**, so the transmitter does *not* fail together with the
> local attack — it is an independent witness to it, and an attacker would have to compromise both
> the site and the transmitter.
>
> So integrity splits the same way everything else in this document splits, and **the error is the
> one this document exists to prevent, committed inside the document itself**: the integrity column
> was carried across intact while every other column was subdivided. A framing that decomposes a
> concept still has to be applied to the framing's own claims.

Integrity is the **only** role that wants independence from GNSS infrastructure, and it wants it
only against the systemic class. Applying its currency to the transfer roles inverts the conclusion, and this survey's whole organising device is that *ranked by role, the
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

## Spoofing and meaconing have a TEMPORAL signature, and that changes what integrity needs

*Bob, 2026-09-25.* Both deception threats must either **step the time** or **change the frequency**
of the clock they attack. Neither is a quiet change to a clock that has been running.

**So the discriminator is CONTINUITY against a local flywheel, not absolute precision.** A meacon's
time error equals the relay's path excess — 0.33 µs at 100 m, 3.3 µs at 1 km, 33 µs at 10 km — and
it arrives as a *step*. You catch it if the step exceeds what your own frequency model predicts over
the comparison interval. Longest interval that still catches a given meacon, using **our measured**
free-running TCXO figures:

| relay excess | time offset | cold, ±2 ppm unknown | hour 0, 14.49 ppb | warm, 1.81 ppb |
|---|---|---|---|---|
| 100 m | 0.33 µs | 0.2 s | 23 s | 3.1 min |
| **1 km** | **3.3 µs** | **1.7 s** | 3.8 min | **30.7 min** |
| 10 km | 33 µs | 16.7 s | 38.4 min | 5.1 h |

**Cold, an unknown ±2 ppm crystal offset swamps a 1 km meacon inside 1.7 seconds — it is invisible.
Warm, the same meacon stands out for half an hour — it is trivial.** The ppb column headings are the
dongle's measured hourly within-hour sd (14.49 ppb in hour 0, 1.81 ppb by hour 5,
[the overnight dongle run](../measurements/2026-09-16-overnight-atsc-on-a-dongle.md)).

### ⚠ THE VULNERABILITY IS STARTUP, AND IT IS NOT CLOSABLE BY ADDING SOURCES

A running clock with a converged frequency model calls these threats out easily. A clock **starting
up** cannot: it does not yet know its own crystal's offset, and ±2 ppm of self-ignorance hides every
plausible meacon. **Adding more sources does not fix this** — the missing quantity is a local
frequency estimate, which only time produces.

**Therefore, the design rule:** a high-integrity clock **must not claim accuracy** until it holds
**≥3 independent sources** *and* has run long enough to be confident in its local reference's
frequency offset. This is a `clockClass` statement and needs no new vocabulary — see the
**Time-source tiers** entry in `GLOSSARY.md`.

**Both thresholds are the right number for a nameable reason:**

- **≥3 sources** is the *falseticker-identification* threshold. With two you can detect that they
  disagree but not say which one lies; with three you can outvote and reject. This is why NTP's
  selection algorithm wants three or more.
- **"long enough" is hours, and it is measured.** With ms-class NTP/NTS as the only independent
  source, reaching 100 ppb takes a **~2.8 h** span; a 100 µs path gets there in ~0.3 h and to
  10 ppb in ~2.8 h. Independently, the dongle's own warm-up converges over about five hours.

⚠ **The warm-up curve is the startup blind window** — the same measurement, read twice. It was first
recorded as a *measurement-hygiene* directive ("discard the first hour of any cheap-node run or
accept a factor of two"). Under this framing the identical curve is a **security** property: the
first hour is when the clock cannot defend itself.

**And the independent sources need not be precise.** NTP over the Internet is ms-class, which is
useless as an absolute reference at our target and *entirely sufficient* both to estimate frequency
over hours and to witness a µs-class step. **Even a few Internet NTP servers clear this bar provided
NTS is used**, which asserts source identity and rules out in-flight corruption — without NTS the
attacker who controls your network path controls your integrity check as well.

**Candidate mitigation, not yet a decision:** persist the last known crystal offset across restarts,
so a warm restart begins from a frequency prior instead of ±2 ppm of ignorance. ⚠ Thermal state and
aging make a stored value a **prior, not a measurement**, so it should shorten the blind window
rather than remove it, and it must never let a clock claim accuracy it has not re-earned.

## What this does NOT license

- It does not make broadcast a substitute for GNSS under systemic loss. **It extends holdover and
  nothing more, and the circularity objection holds there.**
- It does not remove the need for per-transmitter correction streams: the survey's finding that
  **no two transmitters share a reference** stands, and a GNSS-disciplined network shares GNSS
  rather than a local standard, which is a different thing from the differential cancellation a
  common house clock would allow.
- It does not let a clock claim integrity it has not earned: the temporal discriminator above works
  only for a clock that has been running with multiple sources, and **a starting clock is blind to
  both deception threats.**
- It does not make a GNSS-disciplined transmitter usable for integrity **against systemic loss** —
  see the inversion above. Against **local** denial it is perfectly usable, and saying otherwise was
  the correction recorded above.

*Sources for the link-budget and jamming figures: Bob's additions to the broadcast-RTK argument,
recorded 2026-09-04 and carried here so they survive outside the capped index.*
