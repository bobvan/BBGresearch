# Formal bottom-up calibration — break the watermark/receiver circularity (Bob, 2026-09-24)

**The problem this fixes, in one line:** all session we tried to calibrate an *unmeasured
watermark* with an *unmeasured receiver* — two unknowns, one equation — and every "duty
error" number that produced was retracted. This protocol solves one unknown at a time,
starting from a known-clean input and adding exactly one variable per step, each through a
**defined load**.

**Why the design is right (not just cautious):**
- **X310 + LFRX is the correct first receiver** — it is the only one on the bench with *none*
  of the pathologies we catalogued: LO-free (no LO lag/offset like the Cloud-IQ/RSPduo),
  ~30 MHz analog LPF ahead of the ADC (no BasicRX-style aliasing), no tuner DDC truncation
  (the dongles' 22-bit grid), PPS-disciplined timestamps, and it takes the lab 10 MHz
  reference (traceable, not free-running). Bob's pick is the trustworthy anchor.
- **Physical defined loads (terminator, attenuator) replace software toggling.** This is the
  quiet fix: `func=NONE` LATCHES to an undefined state (measured 2026-09-24, 12 dB across
  runs) so it was never a valid "off". A 50 Ω terminator IS a defined state. Starting from a
  terminator sidesteps the trap that invalidated the PPS-suppression number entirely.

## Phase 0 — LFRX bring-up (GATE: if this fails, stop here)

1. Seat the LFRX on the X310. `uhd_usrp_probe --args addr=192.168.10.2` — confirm the RX
   daughterboard **binds and reports an ID**. (Also settles the "MicroEmbedded" provenance:
   a genuine-design LFRX identifies as LFRX; a clone either matches the ID electrically or
   reports blank.)
2. `set_clock_source("external")` + `set_time_source("external")`, then **ASSERT
   `get_clock_source()=="external"`** — do NOT trust `ref_locked`, which reads true on the
   internal TCXO too (the +1.35 ppm trap, `x310-clock-source-not-set`). Record what the
   hardware says, per capture.
3. **Level reality:** the LFRX has NO gain (Ettus: "use an external LNA"). Calibration inputs
   (comb through a modest attenuator) should be strong enough not to need one; if the
   terminator scan floor is ADC-quantisation-limited, an LNA is required and that is itself a
   finding. Keep ADC peak in the linear region and record it every capture.
4. Rate: 200 MS/s ADC, but the LFRX LPF removes >30 MHz *before* the ADC, so the aliasing
   that spoiled the BasicRX is suppressed — verify that in Phase 1/2 rather than assume it.

## Phase 1 — TERMINATOR: the receiver's own spectrum

50 Ω terminator on the LFRX input, nothing else. Full-band capture (DC→Nyquist).
**Catalogue every feature above the noise floor** — birdies/internal spurs, the DC spike,
clock-related lines — each with frequency, level, and whether it moves with ADC attenuation
(a real spur and a digital artefact scale differently). Record the floor.

*This is the baseline that makes everything after it attributable.* Any later feature that
coincides with a catalogued one is the receiver, not the watermark — which is exactly the
distinction the ±549 / +2247 Hz mystery lacked.

## Phase 2 — ONE PEROUT (comb) through a known attenuator, DIRECT to the LFRX

SDP1 (comb) → known attenuator → LFRX input. **No combiner, no antenna, no PPS.** Record
PEROUT frequency, attenuator dB, `adj` (ts2phc), ADC peak.

Measure and compare to expectation:
- line positions (exact multiples of the PEROUT frequency?), spacing (2× PEROUT if 50 % duty
  gives odd harmonics only — verify, don't assume; it's regime-dependent), 1/f envelope;
- **even/odd structure WITH its n-dependence** — the validity check: a real duty error makes
  the split fall ~20 dB/decade of harmonic number; flat means it is not duty. Sweep n.
- the PM sidebands — are they at ±f_m(`adj`)? Steer the PHC frequency: a real PM sideband
  moves with f_m, a fixed beat does not. This is where the +2247 Hz (≈ f_m/2) and the
  unexplained ±549 Hz finally get attributed against a clean receiver.
- group delay across the band (the dispersion question, now on a filtered receiver where a
  wide sweep can't alias).

**Calibration comb frequencies need not be air-watermarking frequencies** (Bob) — choose
spacings that sample DC–30 MHz densely and that separate the duty structure from the PM
sidebands. The point is characterising the receiver and the watermark, not the deployment.

## Phase 3 — the PPS, same way

SDP0 (PPS) → known attenuator → LFRX, comb physically disconnected (not NONE). Measure the
PPS spectrum (1 Hz harmonics, edge structure) and, using the X310 timestamps, its absolute
timing. This is where "the PPS is not neutral to the comb evens" gets re-measured cleanly —
but only in Phase 5, when both are present through the combiner.

## Phase 4 — second receiver, chosen to ISOLATE one variable

Repeat Phases 1–2 on the **BasicRX** (same X310, same clock, LO-free — differs from the LFRX
*only* in the absent 30 MHz LPF). The LFRX-vs-BasicRX difference is then a clean measurement
of the aliasing/filter contribution, nothing else. A dongle third isolates the DDC
truncation. Pick the comparison receiver to isolate a specific effect, not at random.

## Phase 5 — combiner, then the second PEROUT: IN / OUT / FLOAT

1. SDP1 → attenuator → resistive combiner port A; **port B terminated (50 Ω)**. Measure:
   what does the combiner do to the comb (loss, reflections/ripple)?
2. Add SDP0 → attenuator → combiner port B. Run the **IN / OUT / FLOAT** test on the second
   branch — driven (IN), removed-and-terminated (OUT), connected-but-undriven (FLOAT) —
   against the known receiver. This characterises how one PEROUT's state moves the other
   through the combiner (the load-dependence and the NONE/float effect), now with a defined
   receiver and defined loads instead of the latching software toggle that confounded it.

## Discipline that applies to every phase

- Full two-instrument provenance per capture: receiver (serial, **asserted** clock source,
  rate, ADC peak) AND injector (which SDP, PEROUT freq, attenuator dB, combiner config).
- Defined loads only — terminator/attenuator, never `func=NONE` as a control.
- Vary LEVEL by the known attenuator (the SOURCE), not receiver gain — a receiver-gain sweep
  bounds only downstream nonlinearity.
- Report no n-dependent quantity (duty, even/odd) without an n-sweep in the same run.
- Index comb harmonics by absolute number, never by offset from a fitted grid origin.

## Ownership

Caleb runs it (SDR-calibration remit); Bob is the hands (terminator, attenuator, combiner,
pad changes are physical). Phase 0 is the gate — if the LFRX doesn't bring up, the protocol
pauses there and that is the finding.
