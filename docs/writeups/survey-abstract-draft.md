# Survey abstract — draft 1 (2026-09-22)

Companion to `ptti-abstract-draft.md` and non-overlapping with it by construction: that one is
**how to calibrate the receiver**, this one is **what to point it at**. Positioning follows
`survey-talk-proposal.md` — methods-and-criteria, not "a survey of Chicago" — because one site,
one antenna and hours-not-months cannot support a survey claim, while the *criteria* transfer.

Structured against the call: objectives, results, conclusions, innovative steps, significance.

---

## What observable does a broadcast station offer for timing? A cross-band survey of carriers, subcarriers and modulation features

**Objectives.** For backing up GNSS timing across a metropolitan area, the first question is not
which transmitters are strong or which channels are occupied. **It is which observable a station
offers, and at what precision and ambiguity.** Occupancy methodology answers presence above a
threshold; signals-of-opportunity navigation mostly assumes a signal and solves for position.
With one receiver chain and one analysis we measured every class audible at one site — VHF and
UHF television, FM, AM/MF, NOAA weather radio, VOR and airband, paging, cellular and HF time
stations — and found that **the carrier is frequently not the usable observable, and that the
reason it fails predicts what to use instead.**

**Results.** One rule organises the survey: **a carrier survives where the modulation is on
amplitude and dies where it is on frequency or phase.** AM/MF broadcast, VOR, airband and the
8VSB pilot — a deliberate residual in a vestigial-sideband system — all retain carriers;
frequency-modulated services destroy their own. Four failure modes follow. *Absent by
construction:* broadcast FM gave 47 channels above threshold and **no usable carrier**, because
β = 5–2500 across the audio band drives J0(β) through zero, and the transmitters' own centre
frequencies wander **127 and 367 Hz RMS** at sub-hertz rates, which no external reference
repairs; the fallback is a subcarrier the audio never touches, the **19 kHz stereo pilot**, at
**20 ns** differential. VOR shows the rule's other face — its 9960 Hz reference is
frequency-modulated onto a *subcarrier* which is then amplitude-modulated onto the RF, so the
carrier is untouched at **69 dB** while the subcarrier line is suppressed exactly as J0(16)
predicts. *Present but ambiguous:* the 8VSB pilot is the finest observable found, **TDEV
0.023 ns at τ = 1 s** and ADEV 9.3×10⁻¹² at τ = 30 s over six hours — implying re-observation
every ≈130 s for sub-nanosecond holdover — but its phase wraps every 5.2 ns at 518 MHz, and the
PN511 field sync at **28–31σ, coherent with the pilot**, resolves the cycle. *Intermittently
absent:* NOAA is frequency-modulated too and equally destroyed while speech is present
(β = 16.7 at 300 Hz), but deviation falls to zero between syllables and the carrier returns, so
availability governs — **28 % of 50 ms blocks, mean clean run 0.30 s**. Broadcast FM never gets
those gaps: audio processing pins its deviation near maximum continuously. *Phase destroyed in
the channel:* HF time stations are skywave-limited, leaving a coarse but UTC-traceable time mark
owing nothing to GNSS infrastructure. Counterintuitively the **low-power** VHF stations are
GPS-disciplined to −0.09 and −0.05 ppb while the full-power majors free-run; and across one
sunset the AM band **gained 2.4 dB of median SNR while losing 38 % of its usable carriers.**

**Conclusions — and the ranking axis, because it inverts.** Candidates rank on **fractional**
stability, never on absolute frequency scatter. Time error is `τ·σ_y(τ)/√3`, which contains no
carrier frequency: a transmitter at σ_y = 10⁻⁸ delivers 115.5 ns at τ = 20 s whether it sits at
720 kHz or 518 MHz. Ranked in Hz, AM at 720 kHz (0.008 Hz) beats VOR at 110 MHz (0.370 Hz) by
46×; ranked fractionally, **VOR wins by 3×** — the same two measurements, opposite verdicts,
because the Hz column reports the carrier frequency rather than the transmitter. What carrier
frequency *does* set is the **ambiguity**: one cycle is **1389 ns at 720 kHz against 1.9 ns at
518 MHz**, so AM earns its place in a coarse-to-fine ladder through its long cycle and not
through its stability. Every candidate therefore carries **two independent numbers**, and the
8VSB pilot wins by being good on both — high frequency *and* GPS-disciplined. **The FM 19 kHz
stereo pilot is where the two axes disagree most, and it is the only rung-to-rung step in the
survey that closes**: a poor precision observable, `observable-limited` at 13 ns because 1° of
phase at 19 kHz is 146 ns — but with a **52.6 µs cycle, a 9.8-mile ambiguity cell**, it resolves
an AM carrier's 1389 ns cycle with 53× margin. Beyond that the natural ladder breaks, AM falling
short of a VOR carrier and VOR short of an 8VSB pilot by more than an order of magnitude each,
which is the gap an injected timing watermark exists to bridge in one step. Selecting by
received power selects the wrong signals, and selecting by carrier alone discards stations
usable one layer down; where the carrier fails, the *mode* of failure names the fallback. The operational discriminant is carrier frequency repeatability across
successive short windows, which decides in seconds, and availability must be reported as duty
cycle and run length rather than presence. Across every pair we could test — six FM transmitters
spanning 7 ppm, two television pilots, five AM carriers — **no two transmitters shared a
reference**: an architectural constraint rather than a performance result, foreclosing
link-free cancellation of a common clock and requiring one correction stream per transmitter.
**That claim is bounded by detectability.** Our population is selected by received strength,
which preferentially discards the low-power co-sited stations where a shared reference is most
plausible — and the single candidate anywhere in the record, two weather channels **8.5 ppb
apart against 6.7 ppm across their neighbours**, sits among the *weakest* signals. The
defensible form is therefore *no two transmitters strong enough to measure here share a
reference*, and the untested remainder decides whether differential transfer is available at
all.

**Key innovative steps.** A failure-mode taxonomy mapping *why* a carrier is unusable onto
*which* observable replaces it; a predictive rule — carriers survive amplitude modulation and die
under frequency modulation — that decides a whole signal family before any of it is measured; the coarse/fine pairing of pilot with field sync — the same relationship as
an injected comb with its pulse, one layer up (cf. Rabinowitz & Spilker); availability as a
duty-cycle statistic; pairwise reference-independence testing; and the self-interference
discipline a survey needs when run with an injected **timing watermark**, whose **reach is wider
than its grid**: beyond collisions recurring every f/gcd(f, s) channels, the comb's
phase-modulation sidebands at ±k·4.46 kHz spoil a band ±16 kHz wide around every line, so a
collision table from grid arithmetic alone is a *lower bound*. **Only an on/off toggle is
proof** — a 41 dB "carrier" ranked third in our own ledger for three weeks proved to be our own
comb, removed by one toggle read against a real transmitter at a mid-grid control position in
the same capture.

**Conditions and limits.** One site, one receiver chain, one metropolitan area. Levels are
relative — dB over a local spectral median, not dBµV/m, with no calibrated antenna factor — so
comparisons between channels sharing one capture are meaningful and absolute field strength is
not claimed. Campaigns run hours where an occupancy survey would run weeks. Several rows are
bounded by our antenna rather than by the signal and are marked as such: the MF and HF work used
a VHF dipole, and the best non-broadcast candidate has never been measured on an antenna cut for
it. These are the reasons the contribution is the *criteria* rather than a characterisation of
this particular metro.

**Significance.** These observables are ~10⁶ finer than the broadcast-timecode literature's
sub-millisecond figures, and the taxonomy tells a network designer which stations to build
against and what each costs in ambiguity. The holdover cadences size the node; the pitfall
catalogue transfers unchanged to another city and receiver.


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
