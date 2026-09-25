# Formal bottom-up calibration — break the watermark/receiver circularity (Bob, 2026-09-24)

**The problem this fixes, in one line:** all session we tried to calibrate an *unmeasured
watermark* with an *unmeasured receiver* — two unknowns, one equation — and every "duty
error" number that produced was retracted. This protocol solves one unknown at a time,
starting from a known-clean input and adding exactly one variable per step, each through a
**defined load**.

**Why the design is right (not just cautious):**
- **X310 + LFRX is the correct first receiver** — it is the only one on the bench with *none*
  of the pathologies we catalogued: LO-free (no LO lag/offset like the Cloud-IQ/RSPduo),
  ~32 MHz analog LPF ahead of the ADC (32 MHz corner measured, not the nominal 30; no BasicRX-style aliasing), no tuner DDC truncation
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
   reports blank.) **SETTLED 2026-09-24: reports `LF RX (0x630f)`, a genuine Ettus ID —
   the MicroEmbedded label is a manufacturing mark, not a clone.**
2. `set_clock_source("external")` + `set_time_source("external")`, then **ASSERT
   `get_clock_source()=="external"`** — do NOT trust `ref_locked`, which reads true on the
   internal TCXO too (the +1.35 ppm trap, `x310-clock-source-not-set`). Record what the
   hardware says, per capture.
3. **Level reality (ANSWERED 2026-09-24, Caleb):** the board reports a **0–6 dB gain element
   (`gain 6.0 of 6.0 dB`)** even though `uhd_usrp_probe` prints `Gain Elements: None` — do NOT
   trust the probe here; set and record the gain explicitly. The terminator floor moves
   −145.7 → −151.5 dBFS/bin across the 6 dB step, i.e. it **tracks the gain**, so the floor is
   **input-noise-limited, NOT ADC-quantisation-limited: no external LNA is required.** Keep ADC
   peak in the linear region and record gain + ADC peak every capture. **Run the headroom/clip
   check TUNED TO DC, separately, and keep its numbers** (Caleb, 2026-09-24): a square wave's
   clipping flat top is low-frequency content, so a `clip_frac` measured at an offset tune reads
   0.0000% while the chain clips 3% at DC — the clip is upstream of the DDC, which then reports
   honestly on an already-destroyed signal. A clip gate at the measurement tune is blind to it.
4. Rate: the ADC runs at 200 MS/s but **we never stream it** — MadHat's NIC dies above
   12.5 MS/s (discipline block). Capture 12.5 MHz DDC-selected slices; the DDC decimation
   filter anti-aliases everything the LFRX's analogue LPF passed, and the LPF's own job
   (killing 32–100 MHz *before* the ADC, which no digital filter can undo) is untouched by
   the lower rate — so Phase 4's LFRX-vs-BasicRX still isolates exactly the aliasing term.

## Phase 1 — TERMINATOR: the receiver's own spectrum

50 Ω terminator on the LFRX input, nothing else. **Tile DC–32 MHz with 12.5 MS/s DDC-selected captures** (~5 overlapping 12.5 MHz slices) — NEVER a full-rate stream (see the discipline block; this is a safety cap, not just a throughput one).
**Catalogue every feature above the noise floor** — birdies/internal spurs, the DC spike,
clock-related lines — each with frequency, level, and whether it moves with ADC attenuation
(a real spur and a digital artefact scale differently). Record the floor. *This is a
RECEIVER-gain sweep and the discipline block's "vary level by the source" rule does NOT
apply here — cataloguing the receiver's OWN spectrum is legitimately a downstream question.
The source rule governs from Phase 2 on, where the watermark is the subject.*

*This is the baseline that makes everything after it attributable.* Any later feature that
coincides with a catalogued one is the receiver, not the watermark — which is exactly the
distinction the ±549 / +2247 Hz mystery lacked.

## Phase 2 — ONE PEROUT (comb) through a known attenuator, DIRECT to the LFRX

SDP1 (comb) → known attenuator → LFRX input. **No combiner, no antenna, no PPS.** Record
PEROUT frequency, attenuator dB, `adj` (ts2phc), ADC peak.

Measure and compare to expectation:
- line positions (exact multiples of the PEROUT frequency?), spacing (2× PEROUT if 50 % duty
  gives odd harmonics only — verify, don't assume; it's regime-dependent), 1/f envelope;
- **even/odd structure parametrised as an ABSOLUTE EDGE OFFSET (`delta`, in seconds), NOT a
  duty fraction** — the split follows the harmonic's FREQUENCY: `even/odd = |tan(pi*delta*f_n)|`.
  At a SINGLE comb frequency f is proportional to n, so an n-sweep CANNOT separate a duty error
  from anything else (the trap that produced a retracted "not-duty" claim, 2026-09-24). **The
  validity check is to sweep the COMB FREQUENCY at a fixed band:** a fixed `delta` holds the
  band-median split constant while n ranges ~100x; a true duty fraction cannot. Measured
  `delta = 329 +- 46 ps` (direct, no combiner, no PPS) is NOT "the" delta -- it is a 1 s average
  over a ~50/50 mixture of TWO STATES. **delta is SLAVED TO SDP0's LOGIC LEVEL** (Caleb,
  2026-09-24, a sound within-capture control: SDP0 drives both arms itself, 8x interleaved, 500 ms
  each, differing only in its level; floor-subtracted, 400 ms windows, all evens >=15 dB clear):
  - **SDP0 LOW: delta CONSTANT at 235-248 ps (+-6 ps) across 1.3-5.0 MHz (3.9:1), slope +1.083.**
    fixed-time-not-fraction is here MEASURED DIRECTLY, not inferred from a slope -- the strongest
    form of that result on this bench.
  - **SDP0 HIGH: delta FALLS with frequency (881 -> 573 -> 440 ps, slope +0.50) -- NOT a time
    offset at all.**
  - +7.11 dB even/odd step and +0.054 dB ODD step between the states (duty cannot move the odd
    family, so the load really changes). SECOND finding: the noise FLOOR is modulated 2.25 dB the
    OTHER way (quieter when HIGH) -- SDP0's driver noise differs between on-states -- and it had
    biased the first (un-subtracted) measurement AGAINST the effect, so the earlier 6.18 dB
    understated it.
  The whole 246-372 ps family the bench produced was different 50/50 mixtures of the two states --
  not the load, gain, combiner or hour. So an absolute delta is meaningless without SDP0's STATE
  (or a window averaging both at a stated duty). Mechanism, now PARTLY established: SDP0's output stage IS a nonlinear
  element in the comb's path (Caleb, 2026-09-24, pad sweep 13/23/33 dB): the SDP0 HIGH-LOW odd
  step grows with comb level (+0.054 -> +0.424 -> +1.670 dB, monotonic but non-geometric), and a
  linear resistance cannot have a level-dependent loss -- higher comb current drives the two logic
  states closer. This family is clean (60 dB above the spur forest, within-run differential so the
  pad cancels). RESOLVED (Caleb, 2026-09-24, comb moved 32->100 kHz): the even family is
  COMB-DERIVED (it follows the comb -- at 100 kHz only the 3 predicted 64k*k coincidences remain on
  the 64 kHz grid), made by a FIXED-KINK I-V nonlinearity in SDP0's stage (switching threshold /
  subthreshold / body diode), whose RELATIVE contribution GROWS as the comb shrinks (ratio ~
  level^-1.69). Two terms add in the even/odd ratio and CROSS OVER just above the 13 dB pad: the
  genuine edge asymmetry (level-independent, slope +1 in frequency, delta ~236 ps) dominates at low
  comb level, the distortion dominates above. That is why delta_LOW is clean at 13 dB (slope +1.05),
  degrades at 23 (slope -0.23, scatter explodes) and reads a meaningless 3060 ps at 33 dB; the LOW
  side is the strongly nonlinear one (NMOS conducting). A pre-registered like-for-like 13 dB point
  (slope +1.0 +-0.15 predicted) CONFIRMED it 2026-09-24 (73d362e): SDP0-LOW split +54.36 dB, delta 212.3 ps slope +1.123, ODD step +0.040 dB, scatter +-19.5 ps -- all four pre-registered predictions passed.
  **delta is a ratio WITHIN the comb signal, so MEASURE IT AT THE HIGHEST COMB LEVEL THE ADC WILL
  TAKE (ceiling = the DC clip check), never a comfortable padded-down one:** padding for headroom
  moves the measurement INTO the distortion-dominated regime and destroys the quantity. (This is the
  WITHIN-signal case; the opposite holds for a BETWEEN-signal ratio like the comb desensing an AM
  carrier, which you pad DOWN -- see the CLAUDE.md level-setting row.) And the clean 13 dB
  `delta = 236 ps` still carries ~1 dB of distortion in the ratio, ~12% of delta -- a FLOOR on how
  well delta is knowable in this configuration, not a number more averaging improves. **Report picoseconds** --
  "duty in ppm" is comb-frequency-dependent (one 329 ps offset = 2.6 ppm at 8 kHz, 10.5 at
  32 kHz, 32.9 at 100 kHz) and is NOT comparable between runs.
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
timing. **Phase 3 measures the PPS ALONE and cannot produce a PPS↔comb interaction number** — that
effect is an interaction through the combiner and belongs to Phase 5. Expect no interaction
result here; this phase characterises the PPS spectrum in isolation.

## Phase 4 — second receiver, chosen to ISOLATE one variable

Repeat Phases 1–2 on the **BasicRX** (same X310, same clock, LO-free — differs from the LFRX
*only* in the absent 32 MHz LPF). The LFRX-vs-BasicRX difference is then a clean measurement
of the aliasing/filter contribution, nothing else. A dongle third isolates the DDC
truncation. Pick the comparison receiver to isolate a specific effect, not at random.

## Phase 5 — combiner, then the second PEROUT: IN / OUT / FLOAT

1. SDP1 → attenuator → resistive combiner port A; **port B terminated (50 Ω)**. Measure:
   what does the combiner do to the comb (loss, reflections/ripple)?
2. Add SDP0 → attenuator → combiner port B. Run the **IN / OUT / FLOAT** test on the second
   branch — driven (IN), removed-and-terminated (OUT), connected-but-undriven (FLOAT) —
   against the known receiver. **Specify the pin's FUNCTION during FLOAT** (a defined physical
   condition: connected, undriven, presenting its physical impedance) — do NOT leave it
   `func=NONE`, which latches. FLOAT and NONE are both "undriven" but only FLOAT is controlled. This characterises how one PEROUT's state moves the other
   through the combiner (the load-dependence and the NONE/float effect), now with a defined
   receiver and defined loads instead of the latching software toggle that confounded it.

## Complementary instruments (added 2026-09-24)

Two pieces of bench gear supplement the receivers, and their limits are as important as their
uses (both land on `main` with the caleb integration):

- **An independent spectrum analyzer (tinySA Ultra, `tools/tinysa.py`, kind `analyzer` in
  `radios.json`; the tool takes the bench lock in `__enter__` because two openers of its single
  serial port get a misleading "device disconnected" error, not a clean one).** It attacks
  attribution the way a second receiver cannot: put it at the input connector and it tests
  whether a catalogued line is present *at the connector* (external pickup, or reverse leakage
  out the RX port) versus *generated downstream* inside the receiver — a one-directional
  discriminator (doesn't-see-it is a clean "made inside"). It is also the second front end for
  any slope/ratio: on the comb envelope the tinySA and the X310/LFRX agreed to 0.9 dB/decade,
  which puts the slope in the signal, not either receiver. Caveat: min RBW ~200 Hz resolves
  sideband families but NOT sub-Hz offsets — keep those on the X310.

- **A broadband noise source is a complementary check, not a core step.** An *uncalibrated*
  source (the common AliExpress unit) has only one informative outcome: FLAT bounds the chain's
  contribution, but SLOPED is unattributable between the source's own rolloff and the chain —
  measured here at −12.8 dB/decade, 3× the effect it was brought in to resolve. So do NOT use it
  to measure receiver frequency response. Its one earned use is a **notch/continuity check** (no
  traps or suckouts above 25 MHz), which no comb can give because a comb only samples its own
  harmonics. For a slope or ratio, prefer two independent front ends over one uncalibrated
  reference. Full detail: `docs/reference/noise-source-what-it-can-and-cannot-settle.md`.

## Discipline that applies to every phase

- Full two-instrument provenance per capture: receiver (serial, **asserted** clock source,
  rate, ADC peak) AND injector (which SDP, PEROUT freq, attenuator dB, combiner config).
- Defined loads only — terminator/attenuator, never `func=NONE` as a control.
- Vary LEVEL by the known attenuator (the SOURCE), not receiver gain — a receiver-gain sweep
  bounds only downstream nonlinearity.
- Report edge-asymmetry / even-odd as an absolute time (`delta`, seconds), never a duty fraction or ppm; validate by sweeping the COMB FREQUENCY at fixed band, not n at one comb frequency (f is proportional to n there, so an n-sweep cannot separate the two).
- An absolute delta needs SDP0's LOGIC STATE inside the sentence, plus configuration and window
  length: delta is a two-state quantity slaved to SDP0's level (SDP0 LOW delta constant 235-248 ps;
  HIGH falls with frequency and is not a time offset -- Caleb 2026-09-24, floor-subtracted), so a
  window that averages both gives neither state's value. Report SDP0 state (or a window averaging
  both at a stated duty) and n. (Same gain and same source impedance per port is good hygiene but
  does NOT explain the spread.)
- Index comb harmonics by absolute number, never by offset from a fitted grid origin.
- Interleaved arms/conditions must have COPRIME periods (rule of thumb: an ODD cadence against any
  A/B), and PRINT THE DESIGN-MATRIX CELLS looking for a zero -- the failure is invisible in ordinary
  output (Survey, 2026-09-24): gcd>1 silently empties a cell (a blank every 4th cycle vs a gain A/B
  every cycle put all 30 blanks on one arm), and counting totals or per-band sees nothing wrong.
- **NEVER exceed 12.5 MS/s on this host.** 25 MS/s kills the NIC link in ~3 min, and its
  documented recovery is an `ip link` bounce on eth1 — which silently kills `ts2phc` for
  EVERY agent, the one prohibited action. So a high-rate capture's *recovery* forces the
  prohibited action: the failure path leads somewhere worse than the failure. Tile instead
  (Caleb, 2026-09-24). This is a stronger reason than packet loss.

## Ownership

Caleb runs it (SDR-calibration remit); Bob is the hands (terminator, attenuator, combiner,
pad changes are physical). Phase 0 is the gate — if the LFRX doesn't bring up, the protocol
pauses there and that is the finding.
