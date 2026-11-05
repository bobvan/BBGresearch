# The number to keep in sight: time-transfer error bound under a LOCAL GNSS outage, given the SoOP we receive

**Bob, 2026-10-04 (research direction; recorded by the lead).** *"I don't want to get hung up on a gap-free ladder for a
cold-boot scenario we're unlikely to ever need. The common use case will be local GNSS outage time transfer via remaining
SoOP. The number I'd like to keep in sight is the time-transfer error bound given the SoOP we receive — based on
measurements of the signals today, but also with actual tests between FoB0 and FoB1 where we stop disciplining one clock
from GNSS and just watch the wander when only disciplined by SoOP."*

This reorders two things the record had been treating as central. The **ambiguity ladder** (the blob chart, the
cold-boot bootstrap from a millisecond mark) stays in the record as the cold-boot analysis and stops being the organising
question. The **executive's phase model** (`bbgld-process-architecture.md` §6) already names the case Bob means —
**HOLDOVER with warmed arms** — and the measurement below is what fills its "publish growing uncertainty" cell with a
number.

## 1 · The quantity

**E(τ): the error of a SoOP-disciplined BBG clock against UTC-via-GPS, as a function of time τ since its own GNSS was
lost, for a stated set of received SoOP, a stated pair of sites, and a stated receiver chain.** Reported as an RMS (the
charter's convention, gen-1 target 20 ns RMS) with its distribution's tails stated separately where they matter (an
ambiguity slip is not Gaussian). Every E(τ) carries its conditions inside the sentence: which arms, which sites, which
antenna/leg/pad, which servo, how long the arms were warm before the outage.

Three regimes of τ, because the dominant term changes:

| τ | what dominates E | where the number comes from |
|---|---|---|
| **seconds** | the phase handoff: the last GNSS-referenced phase plus the arms' biases as learned while GNSS was up | the KF's bias sd at outage — measured warm-arm numbers |
| **minutes–hours** | the SoOP arms' own precision and the **common-view** cancellation of transmitter wander between FoB0 and FoB1 (needs simultaneous captures — R2's UTC grid) | two-site measurements: PN511 differential, pilot differential |
| **hours–days** | **bias drift**: path/multipath and receiver-delay stability, antenna/thermal; plus ambiguity-slip risk if a fine rung must be re-acquired | the long runs; Caleb's receiver-delay stability; the thermal record |

## 2 · What today's measurements already bound (derived from the record, conditions attached; NOT the test)

| arm, two-site | precision measured | what limits it | E it supports (derived) |
|---|---|---|---|
| **ATSC PN511 field sync**, dongles both sites, TV antennas | arrival jitter 95–187 ns MAD per field; two-transmitter differential **TDEV flat 127–172 ns, 46 s → 25 min** (`2026-09-13`) — flicker PM = **multipath**, does not average down | multipath at each site; the correlation peak's width at 2 MS/s | **~150–250 ns, flat in τ** — the coarse transfer that exists at both sites **today** (run11: ch19/24/33/34 at 14–17σ at FoB0, the same at FoB1) |
| **ATSC pilot carrier**, X310, **common view** (both sites see the transmitter, its clock cancels) | single-site TDEV ~~0.023~~ 0.013 ns @1 s (ch26), 0.275 ns @1 s (⚠ ch24 on an RTL-SDR vs its own TCXO, not a median of 23 pilots on the X310; see `2026-08-29-fm-band-and-pilot-survey.md` §4); ADEV ~~9.3e-12~~ 5.0e-12 @30 s over 6 h (⚠ *corrected 2026-11-05 (the lead's recompute, `2026-09-02-ch26-ch27-overnight-recomputed.md`): the 09-02 analysis slipped 15 cycles on ch26 and used a non-standard TDEV; corrected ch26 TDEV **0.013 ns @1 s**, ADEV **5.0e-12 @30 s**, both BOUNDS against the M600 reference*) — but the transmitter **wanders at hours**: corrected ADEV 1.7e-9 @7.7e3 s, uncorrected 9.2e-9 (⚠ *corrected 2026-10-28, the lead, at Caleb's audit:* that pair is **NOT an X310 result** — it is **BBG0, an RTL-SDR, on ch22 518.3 MHz**, 8 h on NewHat, comb-corrected by the harmonic-fit slope; `docs/measurements/2026-09-18-overnight-comb-crossover.md`; raw `overnight.jsonl`, sha256 `cb575b6d…6680e`, archived on gt `~/contobs_archive/legacy/2026-09-18-overnight-comb-crossover/`. The wander inference stands; the receiver this row names did not produce it), so a SINGLE-site arm against the transmitter carries that in E and only the second site removes it | **ambiguity**: 1.93 ns cell at UHF, held continuously (re-observe ≈~~130 s~~ ~150 s to hold a ns — `role-signal-matrix` (⚠ *corrected 2026-11-05: from the recomputed ch26 TDEV (`2026-09-02-ch26-ch27-overnight-recomputed.md`) the 1 ns crossing is ~150 s and the 10 ns crossing ~1,700 s, log-interpolated; DERIVED, and TDEV rather than holdover error, so orders of magnitude only*)); and **absolute receiver delay**, three different numbers (Caleb, 2026-10-04): the DDC group delay **+1767.2 ns at 12.5 MS/s**, repeatable ±1.3 ns by ONE method; a **cross-method spread of ~33 ns** (+1770.7/+1795.8/+1800.5 vs +1767.2 by another script, the SAME retired M600 pulse — see the 2026-10-05 amendment below) — so the honest absolute uncertainty TODAY is **~30 ns**; and an RF-path group delay varying **30–65 ns across 8.75 MHz**, a bias at any offset from the tune unless the matched-filter correction is applied. (2.6–3.3 ns is the run-to-run SCATTER of one capture timestamped two ways with the DDC delay removed — a consistency check, not an accuracy.) | **calibration-bound under common view** — and today that bound is **~30 ns absolute, above the 20 ns target on its own**, until the cross-method spread is resolved. Precision ns-class if the cell is never lost; a slip is a 1.93 ns error, so E's tail is quantised |
| **FM 19 kHz pilot** | ~13 ns @1 s precision; 26.3 µs half-cell | transmitter wander (the carrier itself is unrecoverable; the pilot is deterministic); VHF multipath untested two-site | **tens of ns** if common-view cancels the transmitter; no two-site number yet |
| **AM/MF carrier** | ~60 ns precision; 694 ns half-cell | skywave at night (the day/night terminator), correction latency ~66 s | **~100 ns-class by day**; night unquantified two-site |
| **no SoOP, the clock alone** | i210 XO **+239 ppb/°C** vs the HAT thermometer; attic kicks ±60 ppb at 10–25 min (NewHat, 2026-10-02/03) | temperature | E grows at **µs per minute** in an unconditioned attic — the case every arm above has to beat, and the reason a frequency-class SoOP (a stable carrier) has value even with no phase |

**The honest summary of "today":** a dongle-only two-site network delivers **~200 ns** under a local outage with no
ambiguity risk (PN511); the pilot carrier's *precision* is ns-class under common view if its cell is held, but its
*accuracy* is capped by an absolute receiver delay known to **~30 ns** today (cross-method spread), which alone exceeds
the 20 ns RMS target — the two things Survey's and Caleb's remits are respectively about. **Assumed, not measured:**
the receiver DELAY's temperature coefficient (DDC chain, LNA, cable, antenna) — no delay tempco exists in the record; the
+239 ppb/°C is the i210 XO's FREQUENCY tempco, removed by the servo while GNSS is applied and the bare-XO holdover term
when it is not. Caleb is adding a delay-tempco step (comb-derived group delay logged against the DS3231 over a day)
because E needs it. Two more terms E(τ) inherits: a fine-arm receiver's **first ~10 min after any open** is degraded
(crystal warm-up +136 ppb unsettled on BBG0; `f_sb` sweeping the slow-beat regime), so an E measured from a cold open
includes it; and **under outage `adj` is frozen or coasting and `f_m` moves with `adj`**, so the comb mask must follow
the APPLIED adj, never the last servoed value.

## 3 · The test Bob asked for: shadow-GNSS, SoOP-only steering, FoB0 ↔ FoB1

**Design principle: stop *applying* GNSS, never stop *measuring* it.** The clock under test keeps its GNSS receiver
running and its EXTINT/TIM-TM2 observations logged every second; bbgld's executive is put into a **test phase —
`SOOP_ONLY`** — in which the servo is driven by the SoOP arms alone and EXTINT is folded into the record (and a shadow
KF) but **never into the steering**. Then E(τ) is read directly: the EXTINT innovation against the SoOP-steered clock is
the error against UTC-via-GPS, per second, with no reconstruction. This is the same shape as the per-second
`tm2servo` CSV that turned the servo excursion from a guess into a measurement on 2026-10-03.

| step | what | needs |
|---|---|---|
| **T0 baseline** | both sites GNSS-disciplined; the two-site SoOP differential (PN511 now, pilot when held) measured against GNSS-vs-GNSS = 0 → the transfer's **precision floor** and the arms' biases | run11's data for PN511 (the double differences across channels within a cycle: the next build, Survey); R2 simultaneity for the pilot |
| **T1 outage at FoB1** | FoB1's bbgld → `SOOP_ONLY`; FoB0 keeps GNSS; FoB0's observations of the same transmitters reach FoB1 (bbgnd later; a file/scp path first) so the transmitter term cancels | bbgld `SOOP_ONLY` phase (policy, not code: the executive's `steer_from`); at least one `bbgad` arm (PN511 first, pilot second); the inter-site observation path |
| **read E(τ)** | EXTINT innovation vs τ, per second, for hours; repeat with different arm sets (PN511 only; + FM pilot; + ATSC pilot) and different warm-up times | the dense CSV bbgld already writes for EXTINT; a checkpoint so the test survives a restart |
| **T2 recovery** | GNSS re-applied: the RECOVER gate's validation of GNSS against the arms is itself a measurement of how far the SoOP clock had drifted and whether it would have *caught* a spoof of that size | the executive's RECOVER phase (exists) |

What this test cannot do, stated: it measures E under *our* multipath, *our* antennas and *this week's* temperature,
at one pair of sites — the conditions go into the sentence. It also measures the **wrong thing for a metro-wide outage**
(both sites lose GNSS; the circularity objection), which the charter says is not BBG's claim.

## 4 · What this reorders in the hive's work

- **Survey**: the ledger's ranking target becomes **E(τ) per arm under common view**, not single-site stability or the
  ladder height. The two-site field-sync differential from run11 is the first E(τ) at the ~200 ns rung; the pilot's cell-
  holding (re-observation cadence vs ADEV) is the second.
- **Caleb**: the absolute receiver delay and its *stability* are the floor of E at the pilot rung under common view —
  today ~30 ns absolute (cross-method spread, to be resolved: which method and why), the matched-filter RF-path correction
  (30–65 ns across the band), and a delay tempco that is **unmeasured** (assumed; a calibrated delay that moved 1 ns with
  temperature would be a 1 ns E term — the form is right, the number does not exist yet).
- **Lead**: bbgld's `SOOP_ONLY` test phase (policy: `steer_from: ["soop"]`, EXTINT logged not applied; a shadow KF), the
  first `bbgad` arms (PN511, then the pilot), and the inter-site observation path; the per-second E record is the deliverable.
- **Parked, not dropped**: the gap-free ladder / cold boot; the intermediate rung; the blob chart as an organising figure.

## Confidence

Bob's direction: his, recorded as given. Section 2's table: every precision is **measured** on the cited pages; the
"E it supports" column is **derived** and carries the conditions named; the calibration numbers and their status
(repeatability vs accuracy, tempco unmeasured) are Caleb's corrections of 2026-10-04 applied in place. Section 3:
**design**; nothing run.


## ⚠ AMENDED 2026-10-05 — the "~30 ns cross-method spread" was mislabelled

All four readings behind it (+1767.2 ns on 08-31; +1770.7 / +1795.8 / +1800.5 ns later, another script) locate the
**same pulse — the retired M600 PPS** — in X310 captures at 12.5 MS/s. So it is **one source × two scripts × several
dates**, not two calibration methods disagreeing. Candidate causes: the M600's own two-level PPS (45–49 ns steps; a
33 ns spread fits inside them), cabling between dates, or the scripts. The test is one session: GNSSDO+ PPS into the
X310, both scripts on the same captures (Caleb's plan, `papers/calibration-writeup`). Until it runs, the "~30 ns,
above the 20 ns target" statement above stands as an **upper bound on our ignorance, not a measured disagreement**; if
the session collapses the spread to a few ns, the X310 rung's floor returns to its 1–3 ns repeatability. It bears on
X310 arms only: at the dongle sites each receiver's delay is calibrated against its own PHC by the injected watermark.

**CLOSED 2026-10-05 (Bob):** the M600's PPS is known to misbehave at the 30–50 ns level, so the spread is attributed to
the retired reference and the "~30 ns, above the 20 ns target" concern is withdrawn. The X310 rung's floor is the
1–3 ns repeatability; the GNSSDO+ both-scripts session remains a cheap confirmation, not a gate.
