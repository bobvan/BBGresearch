# Survey abstract — draft 1 (2026-09-22)

> **ION submission requirements (Bob, 2026-09-28): plain text only (no symbols/equations), 500–2,500 words, structured as objectives / methodology / results / conclusions / significance; the text is displayed publicly on the ION program page if accepted.** Details: `ptti-ion-venue-fit.md`, *Submission requirements*. **Plain-text submission draft 2 (2026-09-28): `review-copies/ptti-survey-abstract-draft2-plaintext.txt` — 2,449 words, `plaintext_check.py` = 0, ordered objectives / methodology / results / conclusions / significance, charter v1.0 terms (broadcast-backed GNSS, UTC via GPS, 20 ns), no positions.** This markdown remains the working draft with its notes.

Companion to `ptti-calibration-abstract-draft.md` and non-overlapping with it by construction: that one is
**how to calibrate the receiver**, this one is **what to point it at**. Positioning follows
`survey-talk-proposal.md` — methods-and-criteria, not "a survey of Chicago" — because one site,
one antenna and hours-not-months cannot support a survey claim, while the *criteria* transfer.

Structured against the call: objectives, results, conclusions, innovative steps, significance.

---

## What role can a broadcast signal play in broadcast-backed GNSS? A cross-band survey against six roles, and one with no complete ladder

*Terminology aligned to the v1.0 charter (2026-09-28): BBG = Broadcast-Backed GNSS — broadcast backs GNSS, it does not replace it; the deliverable is UTC via GPS; the earlier "backing up GNSS" title phrase is retired. Draft-1 review copy kept as reviewed.*

**Objectives.** Signals of opportunity are usually ranked as if "good for timing" were one
quality. It is not. **We define six roles a broadcast signal can play in broadcast-backed GNSS —
holdover extension, ambiguity bootstrap, positioning geometry, integrity cross-check, cold
bootstrap from no GNSS at all, and carrying a clock that *has* a fix from open sky into a place
that has none — and rank each signal class against each**, because the roles have different
currencies and a class can be excellent in one and useless in another. With one
receiver chain and one analysis we measured every class audible at one site: VHF and UHF
television, FM, AM/MF, NOAA weather radio, VOR and airband, paging, cellular and HF time
stations.

**Which observable, before how good.** One rule organises the survey: **a carrier survives where
the modulation is on amplitude and dies where it is on frequency or phase.** AM/MF, VOR, airband
and the 8VSB pilot — a deliberate residual in a vestigial-sideband system — retain carriers;
frequency-modulated services destroy their own. So broadcast FM gave **47 channels above
threshold and no usable carrier** (β = 5–2500 drives J0(β) through zero, and the transmitters'
own center frequencies wander **127 and 367 Hz RMS**), and the fallback is a subcarrier the audio
never touches — the **19 kHz stereo pilot**. NOAA is frequency-modulated too and equally
destroyed while speech is present, but its deviation falls to zero between syllables, so
availability governs: **28 % of 50 ms blocks, mean clean run 0.30 s**. VOR shows the rule's other
face — its 9960 Hz reference is FM'd onto a *subcarrier* that is then AM'd onto the RF, leaving
the carrier untouched at **69 dB**. **Where a carrier fails, the mode of failure names the
fallback.**

**Ranked by role, the orderings invert.** The 8VSB pilot is the best holdover source measured —
**TDEV 0.023 ns at τ = 1 s**, ADEV 9.3×10⁻¹² at τ = 30 s (⚠ *corrected 2026-11-05: ch26 is TDEV 0.013 ns @1 s and ADEV 5.0e−12 @30 s, bounds vs the M600; `2026-09-02-ch26-ch27-overnight-recomputed.md`*), implying re-observation every ≈130 s
for sub-nanosecond holdover — but its phase wraps every 5.2 ns at 518 MHz and the PN511 field
sync at **28–31σ** is what resolves the cycle. It is also among the *worst* for integrity,
because the disciplined stations are **GPS**-disciplined: a spoofed GNSS and a GPS-locked
transmitter fail together. HF WWV is the reverse — coarse and propagation-limited, and the only
source here sharing **no infrastructure with GNSS**. The FM pilot ranks poorly on stability
(13 ns at τ = 1 s, 157 ns at 100 s) and is the **best ambiguity rung in the survey**.
Counterintuitively the **low-power** VHF stations are GPS-disciplined to −0.09 and −0.05 ppb
while the full-power majors free-run; and across one sunset the AM band **gained 2.4 dB of median
SNR while losing 38 % of its usable carriers**. *A backup's value is not only its accuracy.*

**⚠ One role we defined, searched for, and did not find.** Cold bootstrap — absolute time to
nanoseconds with no GNSS ever — requires every rung to resolve the next one's integer. Against
our own figures **one of four rungs closes**: a ms-class time code misses the FM pilot's 26.3 µs
cell by 38×; the FM pilot resolves an AM carrier with **53× margin**; AM misses a VOR carrier by
13×; VOR misses the 8VSB pilot by 4×. **Cold bootstrap is not available from broadcast signals of
opportunity alone** — not because any class is poor, but because the ladder breaks at top, middle
and bottom. A network that can get time *in*, by sky view or by link, then holds and extends it
very well; a receiver that has never had time cannot climb. **That is a measured argument for
broadcast BACKING GNSS rather than replacing it.**

**And one role that turns the null around.** The motivating indoor case can be served by
*carrying* a clock rather than by pulling time through a wall: stand it where the sky view is
good, join it to the network, then move it inside on battery. **This needs no ladder at all** —
the fix supplies the integer and the broadcast signal only has to avoid losing it, so the gap
that defeats cold bootstrap is simply not in the path. Its currency is the **ambiguity cell
against the displacement delay**, and it inverts the ranking a third time: a 2000 ft move changes
the path by **2.03 µs**, which is 3.9% of the **FM pilot's** 26.3 µs half-cell — a **26× margin**
for the worst-ranked holdover signal in the survey — while the 8VSB pilot, the best, loses the
integer after **11 inches** (0.29 m). Tracked continuously the limit becomes a speed rather than
a distance, and at a 10 Hz update every signal here follows a walk except the UHF pilot, which
needs ~100 Hz. **What binds is not the ambiguity but the displacement**: a 10 ppb TCXO permits a
1 s coast at 10 ns, so the signal must be tracked *through* the move, and then 2000 ft of
displacement is indistinguishable from 2033 ns of clock error at a single transmitter — the
position must be known to **3 m**, or resolved by **two transmitters with angular separation**,
which makes this role depend on the geometry column where co-siting is a singular case.

**Conclusions.** Rank on **fractional** stability, never on absolute frequency scatter: `TDEV =
τ·σ_y(τ)/√3` contains no carrier frequency, so ranked in Hz an AM carrier beats a VOR carrier by
46× and ranked fractionally VOR wins by 3× — the same two measurements, opposite verdicts. What
carrier frequency *does* set is the ambiguity, from **52.6 µs at 19 kHz to 1.9 ns at 518 MHz**.
Availability must be reported as duty cycle and run length, not presence. And across every pair
we could test — six FM transmitters spanning 7 ppm, two television pilots, five AM carriers, and a
pair of **adjacent-channel UHF television pilots measured continuously for 10.7 h** — **no two
transmitters shared a reference**, foreclosing link-free cancellation of a common clock and
requiring one correction stream per transmitter. The television pair is the strongest instance: the
two channels wander by **0.033 and 0.198 ppb**, a factor of six, and *a shared clock's wander
appears in both series identically*, so at least 83% of the noisier channel's wander is its own —
while the deliberately **clock-contaminated** estimator, biased toward finding correlation, returns
**r = +0.035**.

**We previously bounded this negative by detectability and now withdraw that bound.** The one
apparent candidate — two weather-radio channels 8.5 ppb apart — was not a weak measurement but an
**ill-defined** one: the published transmitter list shows the upper channel is shared by **two
transmitters** 300 W each at different distances, so its "frequency" was an argmax over two beating
carriers rather than any transmitter's. **Four of the seven weather frequencies in this market are
re-used by two sites**, which is a confound for any carrier measurement on them and one we had not
accounted for.

**And geography makes a common *local* standard implausible for that service, which matters less
than it first appears.** Its eleven transmitters occupy eleven distinct sites spanning ~130 miles;
distributing one physical reference across that to 300 W unattended sites is not credible, so the
only mechanism that scales is **per-site GNSS discipline**. That is not a weakness, and saying so
requires subdividing GNSS failure — which is the distinction the whole case rests on:

**Local, sub-metro denial is the routine threat, and it is what BBG targets.** Jamming, spoofing,
urban canyon, indoors: transmitters outside the affected area keep good GNSS, and the broadcast
carries that time **across the denial boundary**. The reference is not gone, it is *elsewhere*. For
this class, **a geographically distributed, GNSS-referenced transmitter network is exactly what is
wanted**, and the ~130 mile dispersion is the **asset** — no sub-metro event covers eleven sites,
so a healthy reference is guaranteed to exist somewhere in the network. A common *local* standard
would be **worse** here, not better: one more clock not traceable to UTC, when UTC is the
deliverable. **Metro-wide or systemic loss is the other class**, every site loses reference
together, broadcast only extends holdover, and we say so.

**The sign of "is GNSS discipline good news?" therefore inverts by role** — which is the same
inversion this abstract is built on, applied to infrastructure rather than to stability.
Independence from GNSS is what **integrity cross-check** needs and the only role that needs it;
holdover, ambiguity bootstrap and outdoor→indoor transfer all want a transmitter whose time *is*
GNSS time, sited outside the outage. A shared *local* standard remains predictable where it could
exist — co-sited or campus-scale transmitters, which is also where received strength makes them
hardest to separate — but that is a rarer and narrower benefit than intra-metro transfer needs.

**Key innovative steps.** Fitness-for-role as the organising frame, with a distinct ranking
currency per role; a failure-mode taxonomy mapping *why* a carrier is unusable onto *which*
observable replaces it, rooted in the amplitude-versus-frequency rule that decides a whole class
before measurement; the coarse/fine pairing of pilot with field sync — the same relationship as
an injected comb with its pulse, one layer up (cf. Rabinowitz & Spilker); pairwise
reference-independence testing; and the self-interference discipline a survey needs when run with
an injected **timing watermark**, whose **reach is wider than its grid** — phase-modulation
sidebands at ±k·4.46 kHz spoil a band ±16 kHz wide around every line, so a collision table from
grid arithmetic alone is a *lower bound*. **Only an on/off toggle is proof**: a 41 dB "carrier"
ranked third in our own ledger for three weeks proved to be our own comb.

And the discipline generalises into the survey's central methodological claim: **a
stability-ranked survey is selectively blind to precisely the artefacts that matter, because the
ranking criterion and the artefact signature are the same property — coherence with a receiver's
own reference.** A spurious internal carrier does not merely intrude on such a survey; *it ranks
well*, inheriting the stability of whatever generated it. So the top of the ranking is its
least-verified part, and controls belong inside the ranking method rather than appended to it.
Three measured instances: a **48 dB, 0.18 Hz-stable** 20 MHz "carrier" that was the *flattest* of
eight bands across 68 minutes and grouped with the non-detections — not the time station, and
ranked second-best on stability while it lasted; an SNR whose noise floor is an annulus median
**that structurally excludes its own search window**, so the statistic *rises* as in-window
interference worsens; and a per-band gain calibration that drove the weakest bands into
compression, because maximising signal and preserving headroom pull in opposite directions and
neither errors when the wrong one wins. Each inverts a naive procedure: **fading is a free
liveness test** that outperforms an expensive terminated control because it needs only the
variance of data already taken; a ratio measured *within* one signal must be taken at the
**highest** level the converter accepts, not padded down, since a fixed-scale nonlinearity's
relative contribution grows as the signal shrinks; and two interleaved conditions need **coprime
periods**, or one nests silently inside the other and a cell of the design is never sampled.

**Conditions and limits.** One site, one receiver chain, one metropolitan area. Levels are
relative — dB over a local spectral median, not dBµV/m — so comparisons between channels sharing
one capture hold and absolute field strength is not claimed; and that median is measured in an
annulus *outside* the search window, so it estimates noise and not the discrete-spur background,
which on an adjacent chain sits 11–14 dB higher. Blank-channel offsets now measure that background
per band rather than inheriting it. Campaigns run hours where an
occupancy survey runs weeks. Several rows are bounded by our antenna rather than by the signal
and are marked as such.

**Significance.** These observables are ~10⁶ finer than the broadcast-timecode literature's
sub-millisecond figures, and the role table tells a network designer which stations to build
against for *which purpose*. The holdover cadences size the node. And the blindness result is
transferable in a way a list of mistakes is not: any survey that ranks candidates by stability
will promote its own instrument's artefacts first, so the controls above are a requirement of the
method rather than local hygiene.


---

## Terminology

Per `docs/design/timing-watermark-term.md` (Bob): **the composite injected into the
antenna-to-SDR path — comb, PPS, filtering, dynamic attenuation — is the "timing watermark."**
"Comb" and "PPS" remain the names of the components where a component is what is meant, and
"injector" remains the hardware. This abstract uses the term for the composite and keeps "comb"
for the grid-collision rule, which is a property of the comb specifically.

Worth noting for a survey paper: the choice also avoids a live collision, since **"RF
fingerprinting" already means identifying a transmitter by its own impairments** — the opposite
of what we do, and in a paper about distinguishing our own signals from transmitters' the wrong
word would have been actively confusing.

## Prior-art search

`prior-art-soop-timing-surveys.md` (2026-09-19) establishes the genre and the gap. Two items it
listed as unchecked were searched **2026-09-22** and both close in our favor:

- **Kassas's selection criteria are geometric, not stability-based.** The published selection
  work is satellite/LEO selection by **elevation, observable time and PDOP**, and cellular
  assessment for navigation — criteria for *positioning geometry*. Nothing selects candidate
  signals by clock stability for *timing*. Our contribution 1 does not collide with it.
- **ITU-R SM.1809** is a comma-separated exchange format for **channel-occupancy** results:
  per-scan level readings against frequency points, with header fields for date, location and
  band limits. It has **no field for stability, phase observable, or reference independence**,
  which confirms the schema gap — extending an occupancy schema with timing-suitability fields
  remains a concrete, citable contribution. (`SM.2117` covers I/Q exchange and is adjacent.)

Also checked 2026-09-22: recent work on broadcast carrier phase for synchronization is largely
**patent literature on deliberately locking transmitters to GNSS** — subcarriers phase-locked to
GPS, leader/follower stations with caesium holdover. That is the *opposite* problem: it
engineers a shared reference in, where we measure whether one exists in the wild. Worth one
sentence of contrast in the paper, because it explains why our negative result is not already
known: nobody who builds the shared reference needs to ask.

## Weaknesses to state rather than let a reviewer find

- **One site, one metro, one antenna** — and for much of the MF/HF work the wrong antenna.
- **No calibrated field strength.** dB over a spectral median, not dBµV/m.
- **Hours, not months**, against an occupancy literature that runs for weeks.
- **The population is conditioned on detectability**, which biases the shared-reference claim in
  a stated direction.

## What would most improve it

1. **The NOAA 162.425/162.525 shared-reference test** — the only candidate in the record, never
   tested directly, and the single result that could change an architecture.
2. **VOR on an antenna cut for it.** The row is SNR-limited, so the measurement is a lower bound.
3. **A calibrated antenna factor**, converting the ledger to field strength and making it
   comparable with ITU-R-style reporting.
4. **A non-co-sited television pair**, to test the co-siting hypothesis behind the anomalous
   differential.
5. **Days rather than hours** on the two best rows, for TDEV at the τ this venue expects.
