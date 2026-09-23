# Survey abstract — draft 1 (2026-09-22)

Companion to `ptti-abstract-draft.md` and non-overlapping with it by construction: that one is
**how to calibrate the receiver**, this one is **what to point it at**. Positioning follows
`survey-talk-proposal.md` — methods-and-criteria, not "a survey of Chicago" — because one site,
one antenna and hours-not-months cannot support a survey claim, while the *criteria* transfer.

Structured against the call: objectives, results, conclusions, innovative steps, significance.

---

## What observable does a broadcast station offer for timing? A cross-band survey of carriers, subcarriers and modulation features

**Objectives.** Terrestrial broadcast is the leading candidate for backing up GNSS timing across
a metropolitan area, but the first question is not which transmitters are strong or which
channels are occupied. **It is which observable a station offers, and at what precision and
ambiguity.** Occupancy methodology answers presence above a threshold; signals-of-opportunity
navigation mostly assumes a signal and solves for position. With one receiver chain and one
analysis we measured every class of signal audible at one site — VHF and UHF television, FM,
AM/MF, NOAA weather radio, VOR and airband, paging, cellular and HF time stations — and found
that **the carrier is frequently not the usable observable, and that the reason it fails
predicts what to use instead.**

**Results.** Four failure modes emerged, each with its own fallback. *Absent by construction:*
broadcast FM gave 47 channels above threshold and **no usable carrier** — at modulation index
β ≈ 5–50 the Bessel term J0(β) passes through zero, and the transmitters' own centre frequencies
wander **127 and 367 Hz RMS** at sub-hertz rates, which no external reference repairs. The same
argument predicted the escape before measurement (narrowband FM at β ≈ 1–2 keeps its carrier;
NOAA returned **33.8 dB** against 3–5 dB for broadcast FM) and named the fallback: the **19 kHz
stereo pilot**, a deterministic subcarrier untouched by programme material, at **0.13–0.14°
differential ≈ 20 ns**.
*Present but ambiguous:* the 8VSB television pilot is the finest observable found, **TDEV
0.023 ns at τ = 1 s**, reaching ADEV 9.3×10⁻¹² at τ = 30 s over six hours before rising —
implying re-observation every ≈130 s for sub-nanosecond holdover — but its phase wraps every
5.2 ns at 518 MHz, and the PN511 field sync, recovered at **28–31σ and coherent with the
pilot**, supplies the coarse mark that resolves the cycle. *Intermittently corrupted:* NOAA's
peak is captured by speech sidebands, so the observable is gated on modulation state and
availability governs — **28 % of 50 ms blocks, mean clean run 0.30 s, no useful periodicity.**
*Phase destroyed in the channel:* HF time stations are skywave-limited, leaving a coarse but
UTC-traceable demodulated time mark that shares no infrastructure with GNSS. Counterintuitively
the **low-power** VHF stations are GPS-disciplined to −0.09 and −0.05 ppb while the full-power
majors free-run. Across one sunset the AM band **gained 2.4 dB of median SNR while losing 38 %
of its usable carriers.**

**Conclusions.** Selecting by received power selects the wrong signals, and selecting by carrier
alone discards stations usable one layer down; where the carrier fails, the *mode* of failure
names the fallback. The operational discriminant is carrier frequency repeatability across
successive short windows, which decides in seconds. Availability must be reported as duty cycle,
run length and predictability, not presence. Across every pair we could test — six FM
transmitters spanning 7 ppm, two television pilots, five AM carriers — **no two transmitters
shared a reference.** That is an architectural constraint rather than a performance result: it
forecloses cancelling a common clock by differencing two transmitters without a network link,
and it requires one correction stream per transmitter, which sizes base-station density.
Independence is otherwise an asset, since multi-arm averaging depends on it.

**Key innovative steps.** A failure-mode taxonomy mapping *why* a carrier is unusable onto
*which* observable replaces it; a predictive rule from J0(β) deciding a whole signal family
before measurement; the coarse/fine pairing of pilot with field sync — the same relationship as
an injected comb with its pulse, one layer up (cf. Rabinowitz & Spilker); availability as a
duty-cycle statistic; pairwise reference-independence testing; and the self-interference
discipline a survey needs when run with an injected **timing watermark**. Grid collisions recur
every f/gcd(f, s) channels, but **the watermark's reach is wider than its grid**: the comb's
phase-modulation sidebands at ±k·4.46 kHz spoil a neighbourhood ±16 kHz wide around every line,
so a collision table from grid arithmetic alone is a *lower bound*. **Only an on/off toggle is
proof.** A 41 dB "carrier" that had been ranked third in our own viability ledger for three
weeks proved to be our own comb, removed by a single toggle read against a real transmitter
occupying a mid-grid control position in the same capture.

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
