# Commissioning an indoor BBG clock — flight vs in-place, decision pending experiment

*Design note, 2026-09-25. Two commissioning alternatives, presented as alternatives; the
choice between them is deferred to experiments at real datacentres. Confidence marked inline.
Alternative A's full mechanics live in [flight-procedure.md](flight-procedure.md); this note
adds Alternative B and frames the comparison.*

## What commissioning has to deliver (common to both)

An indoor BBG clock never sees GNSS. It takes GNSS time from broadcast signals timestamped by
sky-view metro nodes, which supply everything except **one local constant** — the lumped
geometric delay to the rack, the indoor multipath, and the node's own hardware delay (`bias`
in flight-procedure.md). Commissioning exists to establish that constant **once**; after it,
the carrier carries the time and oscillator drift stops mattering. The framing that matters:
the commissioning event delivers **an integer — one epoch good enough to fix the carrier
ambiguity — not time itself** (derived; see flight-procedure.md and the datacentre-timing
case).

Two properties both alternatives must satisfy regardless of method:

- **Fix the integer** at the working rung — the reference error at the commissioning epoch
  must be under half a cycle of the carrier being resolved (3.09 ns at 162 MHz; sub-nanosecond
  for an ATSC pilot).
- **Then hold it** through holdover plus continued indoor reception. At the gen-1 10 ns / PTP
  target a TCXO is adequate *for steady state* — the harder oscillator demand, if there is one,
  falls at commissioning, not after it.

## Alternative A — commission outdoors, then fly indoors

Full mechanics: [flight-procedure.md](flight-procedure.md). In brief: mount the clock in its
final rack and survey the spot, then take a GNSS-disciplined **oven** to the car park,
discipline it to UTC, carry it inside without powering down, and on arrival fix the integer and
form `bias`. The oven is the fine UTC reference that walks through the door.

- **Unique virtue — self-contained.** Needs no other node and no radius assumption, so it is
  the only path that works for the *first* node in a metro or for an isolated install.
- **Demonstrated at the fine rung only with rubidium** (11 h at 162 MHz, measured/derived).
  A free-running OCXO breaks the VHF integer at ~38 min, and datacentre security makes the
  flight 30–60 min — so a cheap-oscillator flight must either track a tower through the walk
  (unproven) or commission on AM and inherit the unclosed climb to VHF.
- **Costs.** An oven and battery good enough to hold the integer across transit; loss of the
  integer if the oven is interrupted or the dark gap exceeds holdover; and a re-flight to
  recover it.

## Alternative B — install indoors, commission from a second outdoor clock within a radius

The clock is mounted in its final indoor position and **never leaves it**. A nearby outdoor
clock — one that has GNSS, asserted within radius R — transfers the commissioning epoch to it
*in place*, over **common view** of a shared broadcast transmitter, with a low-rate
Internet/PTP link carrying the coarse handshake and corrections.

**The FM stereo pilot is the natural coarse rung, and R is exactly what resolves its integer:**

- Common view of the *same* transmitter cancels that transmitter's own clock — mandatory here,
  because the FM carrier is otherwise unusable: its frequency wanders **127–367 Hz RMS** and
  **no two FM transmitters share a reference** (both measured). The 19 kHz pilot is the
  deterministic, recoverable component that survives this.
- The differential geometric delay between the two receivers is at most baseline / c. The
  pilot wraps every **52.6 µs** (half-ambiguity 26.3 µs ≈ **7.9 km** of path), so **any pair
  within ~8 km baseline has an unambiguous pilot integer by geometry alone** — no precise
  ranging, only the assertion that R < ~8 km. That is the sense in which the radius is "easily
  resolved by an FM stereo pilot."
- The pilot then carries the outdoor clock's UTC to the indoor node at its measured resolution
  — differential **TDEV ~13 ns @1 s, ~157 ns @100 s** (measured).

- **Unique virtues.** No oven-hold-through-transit (the transfer is an in-place common-view
  measurement, not a journey); **no battery**; and **commissioning and recovery are one
  procedure** — a lost integer is re-established by re-contacting the neighbour, never a
  re-flight. Being installed and networked, the node also contributes its own observations
  continuously.
- **Costs.** It needs a neighbour within R — supplied *by design once the metro network
  exists*, but absent for the first or isolated node, which is exactly where A wins. And a
  **wrong radius mis-resolves the integer silently**: mitigate by over-determining with a
  second transmitter or rung, so the integer is checked rather than merely computed (a
  differential cannot audit its own estimator).

## The problem both share, stated honestly

Neither alternative escapes the **coarse→fine ladder climb**. A's cheap-oscillator variants and
*all* of B commission on a coarse rung (AM ~60 ns, FM pilot ~13 ns) and must then climb to the
fine integer of the working carrier. That climb is recorded as **not yet closed** — the AM
caveat in flight-procedure.md: AM carrier phase measured at ~60 ns is 20× too coarse for the
162 MHz integer's 3.09 ns. Where a fine rung is directly receivable indoors — an ATSC pilot,
measured at **TDEV 0.275 ns @1 s** — the climb is short or unnecessary; where only analog rungs
penetrate, it binds. **So the ladder is a property of what the indoor site can hear, not of the
commissioning method** — which is the core reason the decision is empirical.

The rubidium-oven flight is the exception that proves the point: the oven *is* the fine
reference, so A-with-Rb fixes the fine integer directly and is currently the only demonstrated
full path — at the cost of the oven, its power, and its weight.

## The decision is experimental — real datacentres

A and B are not strictly either/or: A is the bootstrap and the isolated-install fallback, B is
the default once a neighbour exists. But which dominates in practice, and whether B suffices on
its own, is a deployment question. Discriminating measurements, at real sites:

1. **Indoor reception availability** — is a maintenance rung (FM pilot / comb / ATSC pilot)
   *continuously* trackable at the rack, or only in intermittent runs? This gates both
   alternatives' steady state and B's transfer. It is the same measurement flight-procedure.md
   already names as *the crux, not yet done*: fixed-point carrier-phase stability over 24–72 h.
2. **Does the climb close indoors?** Whether a fine rung (ATSC pilot) reaches the rack, or an
   intermediate rung bridges AM/FM up to it. Decides whether either method reaches 10 ns
   without an Rb oven.
3. **Neighbour availability** — do real datacentre sites have, or can they host, an outdoor
   GNSS node within R? B's precondition.
4. **Flight feasibility** — the observed oven slip rate and the dark-gap distribution along
   real entry routes. A's precondition (flight-procedure.md open items).
5. **Commissioning-time budget** — how long B's common view needs to reach a confident integer
   plus 10 ns at a real site, against the flight's 30–60 min plus security.

An honest outcome could be *both*: B wherever a neighbour and the reception allow it (most racks
in a built-out metro), A as the bootstrap and the fallback for sites B cannot serve.

## Fail loudly applies unchanged

Whichever path commissions the clock, the steady-state rule from flight-procedure.md stands: if
the integer is lost or unverifiable, **demote `clockClass` and clear `timeTraceable`** rather
than serve a confident wrong answer. A BBG clock that quietly serves bad time is the adversary
its own threat model exists to catch — and B's silent-wrong-integer failure, from a mis-asserted
radius, is precisely such a case. That is why B's integer must be over-determined, not trusted.
