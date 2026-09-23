# Survey abstract — draft 1 (2026-09-22)

Companion to `ptti-abstract-draft.md` and non-overlapping with it by construction: that one is
**how to calibrate the receiver**, this one is **what to point it at**. Positioning follows
`survey-talk-proposal.md` — methods-and-criteria, not "a survey of Chicago" — because one site,
one antenna and hours-not-months cannot support a survey claim, while the *criteria* transfer.

Structured against the call: objectives, results, conclusions, innovative steps, significance.

---

## Which broadcast signals can carry GNSS time? Stability, availability and reference independence across seven bands

**Objectives.** Terrestrial broadcast is the leading candidate for backing up GNSS timing in a
metropolitan area, but the question a designer must answer first is not which transmitters are
strong or which channels are occupied. It is **which signals present a carrier whose phase can
be tracked, how often, and referenced to what.** Spectrum-occupancy methodology answers
presence above a threshold; signals-of-opportunity navigation mostly assumes a signal and
solves for position. We set out to measure, with one receiver chain and one analysis, the
*timing* suitability of every class of signal audible at one site — VHF and UHF television, FM,
AM/MF, NOAA weather radio, aeronautical VOR and airband, paging, cellular and HF time stations
— and to extract selection rules that transfer to another city.

**Results.** Stability and strength proved independent, and frequently opposed. Broadcast FM
gave 47 channels above threshold and **not one usable carrier**: at modulation index β ≈ 5–50
the residual carrier is physically absent, and the transmitters' own centre frequencies wander
**127 and 367 Hz RMS** at sub-hertz rates, which no external reference can repair. The same
Bessel argument *predicted* the escape before it was measured — narrowband FM at β ≈ 1–2 keeps
its carrier, and NOAA weather radio duly returned a **33.8 dB** carrier line against 3–5 dB for
broadcast FM. The 8VSB pilot of digital television is the best observable found: **TDEV
0.023 ns at τ = 1 s**, with a six-hour record reaching ADEV 9.3×10⁻¹² at τ = 30 s before rising
— the signature of a good free-running oscillator, implying re-observation every ≈130 s for
sub-nanosecond holdover and ≈900 s for 10 ns. Counterintuitively the **low-power** VHF stations
are GPS-disciplined (−0.086 and −0.047 ppb) while the full-power UHF majors free-run, with an
undisciplined station 5,700× further off nominal in the same capture as control. AM/MF carriers
span ADEV 3.2×10⁻⁹–2.0×10⁻⁸ across five transmitters, giving a **~66 s correction-latency
budget**, ten times FM's; across one sunset the AM band **gained 2.4 dB of median SNR while
losing 38 % of its usable carriers**, the two axes moving in opposite directions in a single
dataset. VOR is SNR-limited rather than stability-limited — its ADEV was still falling at
τ = 30 s on an antenna four-fifths of an octave off-band — and is the row most likely to be
re-ranked by proper hardware. Paging, airband and cellular are disqualified with stated reasons.
**Across every pair we could test — six FM transmitters spanning 7 ppm, two co-channel-adjacent
television pilots, five AM carriers — no two transmitters shared a reference.**

**Conclusions.** Selecting by received power selects the wrong signals. The operational
discriminant is carrier frequency repeatability over successive short windows, which is cheap
and decides in seconds; availability must be reported as duty cycle, run length and
predictability rather than presence, since our best non-broadcast candidate is usable in **28 %
of 50 ms blocks in unpredictable 0.3 s runs**; and reference independence must be measured, not
inferred from co-siting or common ownership. The one candidate shared reference anywhere in the
record — two weather channels 8.5 ppb apart against 6.7 ppm across their neighbours — sits among
the *weakest* signals, and our selection by detectability preferentially discards exactly the
low-power co-sited transmitters where sharing is most plausible. The defensible claim is
therefore "no two transmitters strong enough to measure here share a reference", and the
untested remainder is a real gap rather than a quibble, because it decides whether differential
transfer is available at all.

**Key innovative steps.** Carrier-phase stability as the selection criterion rather than
occupancy; a *predictive* class rule from J0(β) that decides an entire signal family before
measurement; availability expressed as a duty-cycle and run-length statistic; pairwise
reference-independence testing as a first-class survey product; a coarse-to-fine ambiguity
ladder that fixes the integer cycle of a fine carrier from a coarser band, with the conditions
under which each rung closes; and the self-interference discipline a survey needs when it is run
with an injected calibration comb — collisions with a channel grid recur every f/gcd(f, s)
channels, and an on/off test is the only proof, six apparently stable airband carriers here
having been our own comb.

**Significance.** These measurements are ~10⁶ finer than the sub-millisecond figures of the
broadcast-timecode literature and address a different observable, and they bear directly on
whether a metro-area backup network is feasible: the absence of shared references rules out one
architecture and forces another, while the holdover cadences size the node. The pitfall
catalogue — a dozen ways a confident wrong answer is produced — is the part that transfers
unchanged to a different city and a different receiver.

---

## Prior-art search

`prior-art-soop-timing-surveys.md` (2026-09-19) establishes the genre and the gap. Two items it
listed as unchecked were searched **2026-09-22** and both close in our favour:

- **Kassas's selection criteria are geometric, not stability-based.** The published selection
  work is satellite/LEO selection by **elevation, observable time and PDOP**, and cellular
  assessment for navigation — criteria for *positioning geometry*. Nothing selects candidate
  signals by clock stability for *timing*. Our contribution 1 does not collide with it.
- **ITU-R SM.1809** is a comma-separated exchange format for **channel-occupancy** results:
  per-scan level readings against frequency points, with header fields for date, location and
  band limits. It has **no field for stability, phase observable, or reference independence**,
  which confirms the schema gap — extending an occupancy schema with timing-suitability fields
  remains a concrete, citable contribution. (`SM.2117` covers I/Q exchange and is adjacent.)

Also checked 2026-09-22: recent work on broadcast carrier phase for synchronisation is largely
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
