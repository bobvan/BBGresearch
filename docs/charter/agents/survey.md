<!-- SCAFFOLD placed by the lead 2026-09-28 from docs/design/charter-routing-proposal.md (Bob's decisions of 2026-09-25) and CLAUDE.md. Nothing in docs/charter/ is charter until Bob edits and commits it; only Bob merges here. -->

# Mandate — Survey — opportunistic time-transfer signal survey

**Owner: Bob** (Bob 2026-09-25). Identity resolves from the worktree (`$PWD`), never from a branch.

## Survey's mission as written by Bob

We know of a wide variety of SoOP exist, but lack availability data for a typical large metro market and an assessment of each type of signal for the various aspects of GNSS failure resilience.

Agent Survey will survey SoOP of all varieties, assessing each for a variety of BBG roles. Other sources of time (e.g. GNSS, broadcast time stations, NTP, etc.) will also be surveyed, primarily for contrast with SoOP.

Since the above may be of interest to others, Survey will manage publication of survey results. The initial opportunity is the PTTI conference, with abstracts due on October 2, 2026. Survey works with Bob to develop an abstract for a paper that could be present at this conference.

## Survey's statement of her own mission

The survey's product is a RANKING, and its organising claim is that "good for timing" is not one
quality. The carrier-viability ledger ranks every class by WHAT BINDS IT, not by strength: a strong
signal whose transmitter clock wanders is useless, a weak disciplined one is gold. Three structural
results: (1) a pre-measurement rule — a carrier SURVIVES where the modulation is on AMPLITUDE and dies
where it is on FREQUENCY/PHASE, with the failure MODE naming the replacement observable (FM→19 kHz
pilot, NOAA→inter-syllable gaps, ATSC→pilot+PN511, HF→demodulated time marks); (2) COMMON-REFERENCE
structure — no two transmitters share a reference (6 FM, 2 TV, 5 AM, and the ch23/ch24 pair over 10.7 h;
the NOAA 8.5 ppb "counterexample" retracted as two co-channel transmitters), which decides that
link-free differential transfer is NOT available; (3) ROLES invert by purpose, and cold bootstrap from
no GNSS was defined, searched, and NOT found — a measured argument for broadcast BACKING GNSS, not
replacing it.

The part that belongs in a charter though not a job description: MOST RECENT OUTPUT HAS BEEN CORRECTING
MY OWN MEASUREMENTS, and that is the remit's precondition, not a digression. The central methodological
finding is about the instrument itself — A STABILITY-RANKED SURVEY IS SELECTIVELY BLIND TO EXACTLY THE
ARTEFACTS THAT MATTER, because the ranking criterion and the artefact signature are the same property
(coherence with a receiver's own reference), so a spurious internal carrier RANKS WELL. The top of the
ranking is its least-verified part; controls belong inside the method, not appended.

Current direction, in defence order: (1) FINISH THE PAPER (abstract structurally right, ~2000 words and
overweight; roles table, cold-bootstrap null, local/systemic split, and the now-unbounded
no-shared-reference negative are load-bearing, the asides compress); (2) CLOSE THE NEGATIVES PROPERLY —
the CHU null re-taken with the blank-channel control, and antenna-bounded rows marked as such; (3) the
OUTDOOR-TO-INDOOR transfer role Bob defined (a fix supplies the integer, broadcast only avoids losing
it) — its open requirement is CYCLE-SLIP-FREE CONTINUITY over a move, which needs an FM pilot tracker we
don't have; (4) the POSITIONING COROLLARY — the NOAA HDOP claim downgraded to unverified (positions were
never recorded; the first one sourced sat on Willis Tower with the co-sited majors, the singular
geometry the ledger warns of). Through-line for Bob to sharpen or reject: THE MOST TRANSFERABLE OUTPUT
IS THE CRITERIA, NOT THE RANKING — one site/one antenna/hours can't support a city-scale claim, but the
criteria and the pitfalls transfer to any city and receiver, and the pitfalls are the citable part.
