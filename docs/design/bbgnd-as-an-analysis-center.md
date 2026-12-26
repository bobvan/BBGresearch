# bbgnd as an analysis center for broadcast signals

**Status:** framing, for the PTTI presentations and both papers (Bob's question, the lead's write-up, 2026-12-19).
Nothing here is scheduled for implementation. What is MEASURED today is the clock half (station bias and rate
per SigClock, from GNSS-holding observation sites); the position half is a direction, with its limit named.

## The question

bbgnd now takes labelled marks from HD Radio and ATSC 3.0 stations observed at GNSS-holding sites, and
estimates each station's clock (its bias against UTC via GPS and its rate) from them. Bob asked whether the
right picture is the one the GNSS community already has: an **analysis center** (AC) processing a network of
observation sites against a set of sources, or **BIPM** forming a timescale from contributed clocks. The answer
is that the AC picture fits, closely enough to use on a slide, and that BIPM enters only for the network ensemble.
This page records the mapping and the places it bends, so the slides and the papers draw on one text.

## The mapping

| GNSS / IGS | BBG | what carries over |
|---|---|---|
| a tracking station: a receiver at a known position with a local clock, posting raw observations to a center it trusts with its coordinates | **bbgld**, a BBG clock with GNSS | the role, the trust model (the center holds the coordinates), the one-way flow of observations |
| an **analysis center**: takes the network's observations, estimates per-source parameters, publishes products | **bbgnd**, one per metro | the function. The mark intake is the AC's clock estimation; the network ensemble is its reference timescale |
| a satellite clock product: an offset and a drift per satellite, with an epoch and an uncertainty | a **SigNetCorr**: a station bias B and a rate per SigClock, with its epoch, its sd and its age | the product, including its ageing: a consumer propagates offset plus drift times age in both worlds |
| real-time SSR clock corrections streamed over NTRIP in RTCM messages | the 1313 SIGCORR frame over NTRIP | literal: same transport, same message family, same latency reasoning (the correction-latency budget) |
| the IGS timescale (IGST, IGRT): an ensemble of station and satellite clocks, steered to GPS time, that the clock products are referenced to | the **network ensemble**: a metro's SigClocks combined, its origin UTC via GPS through the GNSS-holding sites | this is the BIPM-like part, and it is the IGS version of it, not TAI: a steered ensemble, not an independent one |
| several ACs and a combination center | **at least two bbgnd per metro**: two detect a disagreement, three resolve it | the redundancy argument is the same one |
| clock-jump detection on a satellite clock | the station-bias **step detector** and its age on every published B | the ch22 re-reference and WBBM's 38 ms step are the events it exists for |
| PPP time transfer: a user at a KNOWN position applies the products and recovers time | a BBG clock without GNSS at a known position anchoring from SigNetCorrs (the cold start, then the KF) | geometry drops out at a known position in both; one source suffices for time |
| a user at an UNKNOWN position solving position from several sources | the positioning corollary | needs angular spread; Chicago's co-sited towers give a singular geometry from the suburbs (GLOSSARY *HDOP*) |
| satellite **orbits**, estimated by the AC from the network | transmitter **phase centers**, one per SigClock | the inverse problem exists in both; see the next section for why ours is harder, not easier, for being static |

Vocabulary that follows: bbgld is an **observation site** (or a station, where the GNSS reader will hear it
right); bbgnd is an **analysis center for signals of opportunity**; a SigNetCorr is a **clock product**; the network
ensemble is the **reference timescale** the products are expressed against.

## The clock decides: products are a witness, not an authority

Bob, 2026-12-20: *"If we think of bbgnd as an Analysis Center, then it's not authoritative, it's just a collection
and processing point for common view observations. So I think of bbgld as having a remote feed from bbgnd, along
with its own local observations, making independent decisions. I'm seeing the difference here between a frequency
ensemble, and a time anchor ensemble."*

The IGS picture already works this way. A PPP user is not commanded by an analysis center. It takes the clock products
as inputs beside its own observations, forms its own solution, and runs its own integrity checks (RAIM, residual
tests). A product that fails them is excluded, and the center is not consulted. A BBG clock stands in the same place,
and the two kinds of combination it meets are different in kind:

| | frequency ensemble | time-anchor ensemble |
|---|---|---|
| combines | members' RATES (and phase continuity) into one timescale | independent statements of WHICH second, and where in it |
| how | weighted by stability; every member contributes, and an error is diluted by the others' weight | by AGREEMENT within each member's bound (Marzullo); a member outside its bound is refused by name, a split is a detection; never averaged |
| members counted by | weight | PROVENANCE: the servers of one NTS operator are one witness, and every SoOP anchor resting on one bbgnd and its producers is one witness |
| who forms it | can be formed centrally: bbgnd's network ensemble (its ensemble rate); locally, the KF inside bbgld | each clock, for itself: `bbgld_coldstart.decide` |
| a bad member is | a weighting problem | a detection |

So bbgnd's SigNetCorrs enter a clock's time-anchor ensemble as one witness among the clock's own: its NTS reads (at
least two operators agreeing) and, when it has one, its own GNSS. The clock refuses a product its own evidence
contradicts. MEASURED in the selftest, live as a dry run on TimeHat from 2026-12-20: a SigNetCorr 38 ms off is refused
by NTS by name, and the other stations carry the step. "Remote" in bbgld's REMOTE mode and in `bbgad@remote` names
the FEED, not who decides. The decision runs on the clock.

## Where the analogy bends

**The sources do not move, and that is the central difference.** In GNSS, satellite motion decorrelates orbit
from clock from station position, and it averages multipath down over minutes. A broadcast transmitter is
static and so is the observation site, so:

- **A transmitter's position and the constant part of its clock bias are degenerate** along the line of sight from
  any one site. Separating them needs several sites with angular spread around the transmitter, each with a
  known position. From the suburbs, Chicago's full-power stations are 2 to 3 degrees apart on two downtown towers,
  so the spread has to come from sites placed around the city, not from sources.
- **Multipath at a static site against a static source is a constant bias that never averages.** It is
  indistinguishable, from one site, from a transmitter position error. MEASURED instance, 2026-12-19: a
  reconnection of TimeHat's dipole added a path about 360 ns longer that the detector locked to, with a minority of
  marks arriving on the direct path. A transmitter phase-center solve therefore needs each site's delay calibrated
  to the nanosecond (30 cm), and this, not GNSS positioning, is its limit.
- **A phase center is per signal, not per tower.** An FM main antenna, the HD Radio sidebands (sometimes on a
  separate or interleaved radiator) and an ATSC 3.0 antenna sit at different heights, and main-to-auxiliary
  switching moves the center. The SigClock-per-signal discipline already handles this: the solve would gain a
  position per SigClock and a step detector on it, parallel to the one on B.

**The sources' clocks are mostly free-running.** This is not a problem for the AC role (satellite clocks are also
estimated epoch by epoch) but it sets the products' lifetime: a GPS-locked ATSC 3.0 station's B is usable for
days, an HD exciter at a 50 ppb rate uncertainty for minutes. The consumer's uncertainty window (Bob, 2026-12-19:
anchoring within an uncertainty window, independent of the absolute offset) is the AC-world rule that a product
is used while its propagated uncertainty is inside tolerance, not because of the class of its source.

**Station coordinates are private here and public in IGS.** The center holds them; the products do not reveal them;
a station-biased theta at nanosecond precision is a delay to the producer's site and stays on the private caster.
Same architecture, inverted publication rule.

**BIPM does not fit as the whole.** TAI is independent of GNSS by construction; the charter is explicit that BBG is
not (`docs/charter/project.md`). The network ensemble is a steered one whose origin is UTC via GPS, which is what
the IGS timescales are. Say "an analysis center for broadcast signals", not "a BIPM for Chicago".

## Raw GNSS observations from the sites

bbgld does not send its GNSS receiver's raw observations to bbgnd today. It could, over the same private upload
mount its marks use, and it is consistent with the trust model (the center already holds the site positions).
What it buys, and what it does not:

- **Centimeter positions for every site**, by PPP or network RTK at the center. For TIME this is more than the
  budget needs: 1 ns is 30 cm, so a 20 ns clock needs its antenna to about a meter, which averaged code solutions
  give. For the transmitter solve it matters, because site position errors add across the network and a solve
  limited by nanosecond delay calibration should not also carry meter-level site errors.
- **The lever arm from the GNSS antenna to the SoOP antenna** is a fixed term, surveyed once with a tape measure,
  and enters the site's delay calibration as a constant. It is not where the difficulty is.
- **Commissioning without a survey.** A new site posting raw GNSS observations gets its position from the center,
  which is what the outdoor-to-indoor role needs (`indoor-commissioning-alternatives.md`): a clock carried indoors
  knows its position from its last outdoor fix to the meter.

## For the slides

One sentence: *bbgnd is an analysis center for broadcast signals: it publishes transmitter clock products over
NTRIP in an RTCM-style message, the way a real-time IGS analysis center publishes satellite clock corrections, and
a BBG clock at a known position recovers time from them the way a PPP user does.* Then the two qualifications, so
the claim cannot be over-read: the clock half is measured (per-station bias and rate, with steps detected); the
position half, transmitter phase centers as the AC's orbits, is a direction whose limit is static multipath at
the sites, not GNSS.

## Related

- `bbg-time-distribution-and-trust.md`: the two roles and the trust model this page re-describes in AC vocabulary.
- `inter-clock-exchange-over-ntrip.md`: the 1313 SIGCORR frame, now version 3 (theta as whole seconds plus ns).
- `timehat-cold-start-from-bbgnd-experiment.md`: the consumer that applies the products, and the experiment running it.
- `network-observability.md`: what the center can and cannot see.
- `gnss-failure-classes.md`: why the ensemble transfers UTC via GPS across a denial boundary and does not replace it.
- GLOSSARY: *Network ensemble*, *SigClock · SigLocalCorr · SigNetCorr*, *Time mark · label · tie · station bias*, *HDOP*, *TDOP*.
