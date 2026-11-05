# ATSC ch23/ch24 pilot differential, overnight — conditions, and three targets it is not

**2026-09-24 23:20 CDT → 2026-09-25 10:05, 10.74 h. COMPLETE: 2565 blocks, 2565/2565 clean,
0 over the ADC ceiling.** A number without its conditions is not a result, and this run reached its target by
elimination, so the eliminations are part of the conditions.*

## What is running

| | |
|---|---|
| receiver | X310, **Radio#0, WBX-120 RX+GDB**, antenna `RX2`, gain **25 dB fixed** |
| reference | `clock_source` and `time_source` external; `ref_locked` true — **⚠ see the clock audit below** |
| tune | **527.309441 MHz**, one centre all night, never retuned |
| rate | **12.5 MS/s** — 6 MHz of channel separation plus margin, and this host's measured NIC ceiling (25 MS/s kills the link) |
| channels | **ch23 pilot 524.309441 MHz** and **ch24 pilot 530.309441 MHz**, both in one capture |
| cadence | 4 s blocks every 15 s |
| retained | reductions every block; **decimated pilot streams** 1-in-5 (1.28 MB, against 400 MB for raw IQ). *Archived 2026-10-07 off MadHat's card to `gt:~/bbg-archive/madhat-home/atsc_pilots.part1/` and `.part2/` (514 files, sha256 manifest identical).* |
| antenna | **VOR dipole cut for ~113 MHz** — ~5 wavelengths at 527 MHz, and the pilots are 60 dB anyway |
| comb | SDP1 armed at 32 kHz throughout. ⚠ **The injector is CONDUCTED INTO THIS PORT** — see the corrected condition below; it is not absent from the path, it is below threshold at this frequency |
| tool | `tools/noaa_pair_long.py --continuous` (misnamed for its origin; it is signal-agnostic) |

**Pre-flight gate, GREEN:** pilots at **60.94 / 60.12 dB**, `adc_peak` 0.0755 against a 0.40
ceiling, no clip, front end **linear to 0.37 dB** at the run's gain, comb grid excess **+0.12 dB**
over 176/176 points.

## RESULT: ch23 and ch24 do NOT share a reference

| | median | sd | drift over 10.74 h |
|---|---|---|---|
| **ch23** (524.309441) | **+5.273 ppb** | **0.0330 ppb** | −0.0152 ppb (−3.4×10⁻¹¹/day) |
| **ch24** (530.309441) | **−78.477 ppb** | **0.1977 ppb** | −0.0289 ppb (−6.5×10⁻¹¹/day) |
| difference | −83.696 ppb | 0.1993 ppb | −0.0140 ppb |

⚠ **The obvious statistic is trivially true here and must not be the argument.** `sd(diff)` /
quadrature-sum = 0.994 looks like a decisive "independent", but ch24's 0.198 ppb *dominates* the
quadrature sum, so `sd(diff) ≈ sd(ch24)` whether or not the pair shares a clock. Quoting it would
be reasoning from a ratio that cannot come out otherwise.

**The non-trivial argument: two channels on one reference cannot wander by different amounts.**
A shared clock's wander appears in *both* series identically. ch23 shows **0.0330 ppb** of wander
against ch24's **0.1977 — a factor of 6** — so at most 0.033 of ch24's 0.198 can be common, i.e.
**≥ 83% of ch24's wander is its own.** They are independent.

**And the contaminated estimator agrees, which is the direction that counts.** `r(ch23, ch24) =
+0.0352`. That estimator is biased *toward* +1 by the common receiver clock (an additive term in
both series), so a near-zero reading is a negative arrived at **against** its own bias rather than
with it. Had it returned +0.9 the result would have been uninterpretable; returning +0.04 is worth
more than the clean estimator's silence would have been.

**So the survey's standing negative now extends to a UHF television pair on adjacent channels,
measured across a full night at ~0.2 ppb resolution.** That is the strongest instance of it in the
record: previous tests were minutes-to-hours and at coarser resolution, and this one had 10.74 h to
find a common drift and found none.

### ⚠ What cannot be claimed: ch23's own stability

Each series is **(transmitter − receiver)**, and the X310 is locked to the M600 GPSDO. ch23's
0.0330 ppb is **3.3×10⁻¹¹ fractional**, and a GPSDO at τ = 30 s sits around 10⁻¹¹–10⁻¹². *Those are
the same order*, so ch23 is a **bound**: the transmitter is at least this good and the measurement
may be reading our own reference. **ch24 is resolved**, because its wander is 6× anything the
reference could contribute.

Recording ch23 as a bound rather than a result is not caution for its own sake — an ADEV of
4.85×10⁻¹² at τ = 30 s would be the best transmitter figure in this survey (better than ch26's
9.3×10⁻¹² (⚠ *corrected 2026-11-05: ch26 is TDEV 0.013 ns @1 s and ADEV 5.0e−12 @30 s, bounds vs the M600; `2026-09-02-ch26-ch27-overnight-recomputed.md`*; ch23's 4.85e−12 bound and ch26's corrected 5.0e−12 are now the same order, and both are bounds)), and that is exactly the circumstance in which a reference-limited number gets quoted
as a source-limited one. Separating them needs a better reference than the one we measured against.

## The measurement, and its two estimators

The question is the ledger's oldest structural one: **do two transmitters share a reference?** No
pair tested in this survey ever has. Both pilots sit in **one capture**, so the LO offset, antenna
response, multipath and any compression are common-mode and cancel in the difference.

⚠ **But the receiver's CLOCK does not cancel, and all three agents asserted otherwise until a
selftest refused it.** An *additive* common error cancels exactly; a **sample-clock scale error**
does not, because the channel separation scales with it and the residual carries `separation × ε`:

| receiver clock error | leak | vs the signal |
|---|---|---|
| 1 ppb (GPS-referenced) | 0.0006 ppb | invisible |
| 1.35 ppm (the internal-TCXO failure) | **1.04 ppb** | ~1% of the 84 ppb separation |
| 20 ppm | 12.3 ppb | would swamp an 8.5 ppb question |

**Two estimators are recorded separately and neither may stand alone** — the instantaneous
differential (both channels in one sub-segment, receiver clock cancels) and the two independent
series (high yield, clock-contaminated as a *common additive* term, which inflates a correlation
toward +1 and would produce a shared-reference answer by construction).

## ⚠ The clock audit is UNAVAILABLE, and that is recorded rather than assumed

`ref_locked` reads true — and this X310 has run on its **internal TCXO at +1.35 ppm with
`ref_locked` true in both states**. The intended proof was a comb bracket on Radio#1 before and
after. It reports **comb NOT DETECTED** (grid excess −0.25 and −0.86 dB), independently confirmed:
Caleb found the comb absent from **all four LFRX inputs**, 70 dB below a pre-registered
expectation, with the noise floor *falling* to −148…−152 dBFS/bin as the "comb is 87% of floor
power at 2 MHz" figure requires.

So **absolute frequencies from this run are unverified**; the differential is not, for the reason
in the table above. **Do not mine this run for an absolute ATSC pilot frequency.**

## Three targets this run is not, and why each was eliminated

1. **NOAA 162.425/162.525** — the intended run, and the ledger's then-*only* shared-reference
   candidate (8.5 ppb). Eliminated on the night by two arguments, and **the first of them turned
   out to be right for the wrong reason:**
   - *On the night:* 162.525 swings only **2.4 dB** between repeats where a real NBFM channel must
     swing ~14 dB (speech collapses the carrier), and 162.425 swings 22.8 dB. I read that as
     "not a live channel".
   - *⚠ Corrected 2026-09-25, from the NWS transmitter list:* **162.525 is TWO co-channel
     transmitters** — Dixon and Kankakee, 300 W each, at different distances. A **beat between two
     carriers does not track either one's modulation**, so it reads steady. The observation was
     sound; the explanation was wrong, and the channel is live. The liveness test also needs its
     sensitivity condition stated — it discriminates only where the carrier dominates its own
     measurement, which a 300 W site at 60–95 miles does not.
   - *And the real disqualifier is stronger than either:* the pair was never a comparison between
     two **transmitter** frequencies, so **retiring this target was right and the 8.5 ppb candidate
     is now retracted outright** rather than deferred.
   - *Independently:* **the comb is in that RF path at 162 MHz** — grid excess **+12.78 dB** over
     138 points against a null validated at −0.19 dB *with a strong station sitting exactly on a
     harmonic*. A 20–28 dB carrier cannot be measured against that.
2. **162.425/162.550** (Bob's retarget; both confirmed live by their 11 dB swing) — same comb
   problem, which is band-specific and not channel-specific.
3. **FM stereo pilots** — eliminated by a **conceptual** error, not a bug: at RF there is **no
   discrete line at carrier + 19 kHz**, because wideband FM smears it. That is exactly why this
   survey's own rule says to take the pilot *after demodulation*. Measured as a spectral peak it
   gave 10 dB and a ±280 Hz wandering offset, i.e. noise. A live scan also showed the comb spoils
   the strongest channels' pilots (90.9 at 7 kHz, 90.7 at 1 kHz) while only 90.1 was clear.

**The 8-VSB pilot is a deliberate residual carrier, so it needs no demodulator** — which is what
made it the one target reachable tonight, at 30 dB more signal than NOAA and 50 dB more than FM.

## ⚠ CORRECTED 2026-09-25 — what "comb absent" actually means here

**This run captured `antenna="RX2"` on the WBX-120, and Bob confirms the comb+PPS injector is
conducted into WBX RF A, RX 2 — the same port.** He moved it there for the 162 MHz work the hive
asked him for. So the comb is **in this RF path**, not elsewhere, and the recorded condition
"comb absent at 527 MHz, +0.12 dB" must be read as:

> the comb **is** conducted into the port being captured, and its on-grid excess at 527 MHz is
> +0.12 / +0.23 dB — i.e. **below the 3 dB detection bar because of its 1/f envelope**, not
> because it is switched off or on another input.

**That is a materially different claim** and a reader would otherwise assume the comb was
elsewhere. **It does not invalidate anything**: the ATSC pilots at 60 dB prove the sky reaches the
port (the injector is a combiner *in* the antenna path, which is its design), and a comb 0.1–0.2 dB
above a mid-grid control is not competing with a 60 dB pilot.

### And the two bands now reconcile, which settles a separate question

The comb's envelope is 1/f, flat to 0.35 dB over 11:1 at the source. Because the path is now
**known** to be conducted, the envelope is a *check* rather than an assumption — last night the
same comparison was **circular**, since it required the path and the path was the hypothesis.

| | |
|---|---|
| measured grid excess at 162 MHz | **+12.78 dB** |
| 1/f prediction at 527 MHz (−10.3 dB) | **+2.5 dB** |
| measured at 527 MHz | **+0.12 and +0.23 dB**, two independent captures |

Same order, and lower — the right direction, since at 527 MHz the ATSC carriers raise the floor the
comb is being measured against. **One conducted comb with a 1/f envelope explains both bands.**

That also retires a live caveat: the +12.78 dB at 162 MHz was questioned as possibly a strong
carrier faking a comb (a real trap — at 519 MHz a raw score of +29…+33 dB fell to +1.6…+2.6 dB once
the eight strongest carriers were notched). **A carrier artefact would not fall by exactly the
comb's own envelope between two bands.** The detection was real.

## Why running with the comb armed is defensible here

**Not by arithmetic.** The ledger claims ATSC pilots are structurally comb-immune (always 5440.6
or 10559.4 Hz from a line); that counts only the grid, and with SYSTIM PM sidebands at
±k·4457.1 Hz the real clearance is **983.5 Hz**. The justification is **empirical and measured
twice**: the grid excess at 527 MHz is +0.12 and +0.23 dB over 176 points, and the 8-hour ch22 run
of 2026-09-20/21 had the comb *proved present* all night and still returned PN511 σ 20.93 at 100%
field-sync availability.

## Interruption at block 46, and the bound it establishes

The run was stopped at 46 blocks to give Caleb a 60 s window, and restarted. Part 1 median
−83.647 ppb, part 2 −83.728, **difference 0.081 ppb**. ⚠ That is **1.4 σ against the 0.059 ppb SEM
of the difference** — consistent with no step, but the honest statement is a **bound**: any step
from the stop/restart is **below 0.12 ppb at 2 σ** on 11 blocks. *Comparing it against the 0.18 ppb
per-block sd, as this file first did, uses the wrong denominator.* The bound tightens to ~0.05 ppb
by morning with no action, so **re-derive it then rather than quoting tonight's.**

The stop also exercised the SIGTERM unwind handler on the real tool for the first time:
`KeyboardInterrupt` from inside the measurement, stack unwound, pin state printed unchanged,
`radiolock` released.

## Open for the morning

- **Did the injector move when the dipole was connected to Radio#0?** One word from Bob settles it;
  per `wiring-history-is-the-suspect` his recall of a *new* connection is the reliable kind. If no,
  the well-posed test is the comb's envelope **shape** across 100–300 MHz — conducted preserves the
  source envelope times a flat loss, radiated multiplies by coupling × antenna response, which
  cannot be flat over an octave. *Reconciling levels across the two receivers via the 1/f envelope
  is circular: it requires dividing out the path, which is the hypothesis.*
- ~~The 8.5 ppb candidate needs re-measuring on a comb-clean path.~~ **CLOSED 2026-09-25, and not
  by measurement: RETRACTED.** The NWS transmitter list shows 162.525 is **two** co-channel sites
  (Dixon and Kankakee, 300 W each), so it was never a transmitter frequency and no re-measurement
  could rescue the comparison. Four of the seven weather frequencies here are re-used by two sites.
- ~~`KWO39` unverified.~~ **SOURCED**: KWO39, 162.550 MHz, **atop Willis Tower**, 300 W, ~40 mi
  nominal range — `weather.gov/lot/KWO39`. Note it is **co-channel with WNG-536 DeKalb**, also
  300 W, so 162.550 carries the same two-transmitter confound.
- **⚠ The liveness test needs its sensitivity condition attached wherever it is cited.** It
  discriminates only where the carrier dominates its own measurement; at ~20 dB over floor from a
  distant 300 W site it does not, and a *beat between two carriers* reads steady for a
  reason that has nothing to do with the channel being absent.
