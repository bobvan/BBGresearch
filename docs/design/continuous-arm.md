# The continuous arm: PN511 tracked without gaps, as a bbgld arm

*Lead: BBGresearch, 2026-11-08 (Bob's go to design it). Builds on [continuous-observation.md](continuous-observation.md),
which holds the measurements; this page is the integration. Tags: **[M]** measured, **[D]** derived, **[A]** assumed.*

## Why now

The pn511 arm observes three stations in one ~2 s session per slot on one dongle, then sits idle. Between sessions it knows
each station only modulo a 15,625 ns cell, and it has to guess the cell. That guess has now failed three ways:

- **Cadence.** At 240 s (adopted 11-06 for the SD write budget) a rate error over ±32.6 ppb wraps. NewHat cannot measure
  ch19/ch24's rate in-session at all (rate_fields 2 and 0), and MadHat's in-session rates moved ~30 ppb together overnight
  with the dongle crystal. The shadow-KF time transfer degraded from ~1 µs to tens of µs at 4 h [M, 11-07/08].
- **bbgld's own moves.** A +34 µs re-acquire slew between two sessions put MadHat's unwrap exactly 2 cells off [M, 11-08].
  (Fixed in code for slews and steps, `fix/pn511-unwrap-across-slew`; a fix for a symptom of the gap, not the gap.)
- **As a witness.** On 11-08 pn511 TRACKED a slow PHC ramp (its steps were under half a cell) and then slipped exactly
  2 cells across an unmodelled commanded slew [M]. A tracked integer is safe only while every move between observations is
  under half a cell (7.8 µs), and nothing guarantees that; the phase-move cross-check needs a witness that does not depend
  on it.

A receiver that never stops tracking never guesses a cell. contobs has run that way on both hosts since 10-11. Its
two-site time transfer (run5, Survey 10-16) [M]:
- **raw** (row D, the PHCs' own wander included): TDEV 12.1 / 16.0 / 20.6 / 20.2 ns at 2 / 4 / 8 / 16 min;
- **with the measured PHC terms subtracted** (row E): 11–12 ns over 2–16 min;
- **1.3–1.4× better than duty-cycled at 2–4 min only.** Above ~5 min both share the same ties and no gain is claimed.
- Its closures are dominated by PHC wander (corr −0.91 / −0.92) [M]; "limited by the HF-epoch tie" is **derived**.
A KF arm sees row-D-like data until the KF models the PHC. It is research data today; nothing feeds it to the clock.

## What the arm delivers

One observation per tie interval (default 30 s) per continuous station:

> **z = (transmitter field-sync time) − (PHC time), in ns, with the whole-cell integer resolved INSIDE the stream.**

- **Field sync:** every field (41.3/s) placed on the stream's sample axis (contobs `fields.jsonl` today). Averaged over the
  interval: ~1,240 fields per 30 s against ~81 for a pn511 session [D].
- **PHC time, at a tie:** the watermark's comb gives PHC time mod 15.625 µs at a reference sample; SDP0's 1 s transition in
  the same samples gives the cell. ⚠ `contobs_tie` (Survey's tie5) does not time a PPS edge: it folds the comb's ENVELOPE on
  1 s at 2-sample resolution (977 ns at 2.048 MS/s) and takes the transition, the comb-level step that SDP0's state imposes
  (GLOSSARY δ, the two-state loading). Its quantization floor alone would be 977/√12 ≈ 280 ns sd [D], but **measured it is
  ~1.7 µs sd with heavy tails** [M, post hoc, Survey 11-08]: tie5 on run5, MadHat sd 1.81 µs (max 3.27, n 138), NewHat
  sd 1.62 µs (MAD 0.41, max 6.92, n 140); the LIVE contobs_tie rows, NewHat 10-29..11-08, sd 1.64 µs, **max 7.48 µs against
  the 7.81 µs half-cell** (one tie within 0.33 µs of a wrong cell), 6.9 % beyond 3.91 µs; MadHat max 4.45 µs (n 81).
  **0 of 941 live ties picked a wrong cell**, but the margin is not comfortable. ⚠⚠ **WITHDRAWN 2026-11-09 by Survey:**
  these figures measured where the RETUNE landed (sdp0_rise_sample is the epoch start), not the cell; they say nothing
  about cell resolution and must not be cited (continuous-observation.md carries the same dated withdrawal). ⚠ **UNDER REVIEW, 2026-11-09 (Caleb,
  partial [M]):** on current kept epochs the SDP0 level step is NOT detectable (step_t 0.8–2.0 against a gate of 8), and
  tie5's sdp0_rise_sample sits at a 16-sample power dip at the epoch start, which looks like the retune transient, not the
  PPS. Do not cite the scatter or the 0/941 until that is settled. ⚠ An impulse threshold (> 25 dB) catches ~1,700 COMB edges per epoch
  (Caleb, corrected the same day); what survives is that the STRONGEST impulses (33–36 dB on NewHat, against ~22 dB for comb
  edges) repeat at exactly half a PHC second and land ON a comb edge, so they identify which comb edge is the second to
  ±1 sample [M, NewHat]. That is the observable rev A needs; MadHat's margin (26–29 dB, with comb edges and interference
  near) is thinner and unmeasured. Caleb's fold fix reports rise = −1 (absent) rather than the epoch-start sample until the
  impulse observable lands. **Settled 2026-11-09 [M] (pn511c replay, 11-08 21:00–04:04Z, 81 ties per host):** sdp0_rise_sample
  sits at the fold's first bin (contobs_tie adds +200 samples; MadHat modes 200–224, NewHat 220), i.e. the EPOCH START, not
  the PPS. So tie5's rise never located the PHC second, the "1.7 µs scatter" measured something else, and **no tie so far
  has placed an absolute cell**. Continuous chaining within a block is unaffected. On NewHat two kept epochs, the PPS impulses
  sit within ±0.5 µs of comb phase 0 (Caleb [M]), so the impulse observable is the anchor that will. Likely cause:
  the envelope is folded on NOMINAL 1 s in dongle samples, ignoring eps (~−3 ppm, ~6 samples/s of smear), with a boxcar
  and a median threshold. Two conditions (Caleb): the transition must be detectable on THAT chain at the tie tune (a
  property of the injector and combiner, not a law: NewHat's even family was flat in n), so measure its contrast in dB on
  each tie dongle beside f_sb; and the 1 s fold must use the tie's own eps (a 30 ppm crystal smears 1 s by 30 µs). **No integer is carried across a gap or predicted** [D]. The arm's remaining ambiguity is then the
  ATSC **field period, 24.2 ms (half 12.1 ms)**, not the comb cell: it can vouch for any PHC move under ~12 ms, and the NTP
  witness covers the moves above that (Caleb). **Step-3 precondition (Caleb, Survey):** refold at the eps-corrected period
  fs·(1+eps), sign pinned by a test that fires, edge located by a fit with a per-tie σ; THEN set a per-tie cell-confidence
  gate from that method's rows (reject a tie whose transition sits more than ~half the half-cell from its tau-predicted
  position, count rejections in health, never use a rejected tie as resolving evidence). A resolving witness that is
  occasionally wrong by exactly one cell is the worst kind. The contobs_tie change is a tool push to the hosts: change
  notice and Bob's go.
- **Between ties** (option 2 below, HF epochs), the 30 s z values are field time minus PHC time EXTRAPOLATED from the last tie at its
  rate: independent of the KF but blind to any PHC motion since that tie (an 11-08-style XO pulse, a commanded slew). So
  **only TIE observations are tagged as resolving evidence** for the cross-check (latency ≤ the epoch period, 300 s, which
  fits the deployed wait-for-arm rule); intermediate z are ordinary KF observations.
- **σ:** from the interval's field scatter. Floor: run5's per-field sd of the time-transfer residual was **46 ns on ch33**
  [M]; the 95–176 ns MAD figure is the session dongle's, a different population. Which one floors this arm is a step-1
  measurement.

## The PHC tie: two options, one now and one for the board

*Numbered as in [continuous-observation.md](continuous-observation.md) § Tying a continuous stream to the PHC, so the two
pages agree.*

1. **Watermark at UHF on the continuous leg (the design answer).** No retune: comb and PPS in band, so every 30 s z is a tie.
   MadHat's NANO1 sees the comb at UHF [M, 10-05]; FoB1's leg does not today. Rev A puts a UHF-only comb branch on every
   U leg (Hardy, I-WM-4) and carries the PPS to both legs (I-WM-2). **Open, unmeasured:** whether a tuner-mode dongle
   locates the 1 Hz transition at UHF to ≪ 7.8 µs. Cheap to settle on NANO1 under its lock before step 3 counts on option 1.
   ⚠ **Rev A designs out today's tie signal** (Hardy): I-ISO-3/5 require the comb level independent of PPS state to
   ≤ 0.01 dB and δ to ≤ 20 ps, so the comb-envelope step contobs_tie uses will vanish. On rev A the tie must locate the PPS
   EDGE itself, which is in the same samples. Do not build anything (a tie, a pin-state detector) that relies on the level step.
2. **HF epochs inside the stream (the bench workaround, used for step 1).** Retune for ~1 s every N min to 30.048 MHz.
   **Configuration:** BBG2 (MadHat) and BBG0 (FoB1), RTL-SDR Blog V3, direct sampling `direct=2`, where comb and PPS are
   strong. NOT NANO1, which has no HF path (R820T2, both direct branches unwired; its epoch tune is low VHF in tuner mode).
   The ADC keeps running, so the sample count and field timing stay continuous; the retune costs a counted 2 samples
   [M, run5]. This is contobs v6 with `contobs_tie` [M]. Costs: the pilot's cycle count does not survive a retune; and the
   tie crosses tuner mode (UHF) ↔ direct sampling (HF), so the arm's bias includes that path-delay difference -- constant
   per dongle, but it changes with the station, the gain or the branch.
   **f_sb (Caleb, 2026-11-09).** ~~BBG0 54.9 ppm clear; BBG2 0.22 ppm from its null~~ (**RETRACTED by Caleb the same
   day: hosts reversed by a peak search that found other features**). With the PHC locked, the distance from the null is
   abs(eps_tie) from the tie row itself [D, from the 09-30 closure]: **NewHat BBG0 0.152 ppm (predicted f_sb 4.4 Hz, the
   CROWDED regime, the dongle to watch; its crystal moves ~0.8 ppm/day, so it will cross); MadHat BBG2 3.19 ppm (91.8 Hz,
   separated).** f_sb is not yet confirmed in the spectra on either dongle (MadHat's unexplained ±6.3 Hz pair at −35 dBc;
   NewHat's ±3 Hz pair is confounded with the PPS square's 3rd harmonic). **The standing monitor needs no spectra:**
   alarm when abs(eps_tie) < ~0.05 ppm (f_sb < ~1.4 Hz); below ~0.017 ppm (slow-beat) the tie is invalid.
   ⚠ **f_sb hazard (Caleb).** Every direct-sampling comb line carries the f_sb sideband pair, f_sb = 28.8 MHz ×
   abs(adj + ε_XO − ε_d) (GLOSSARY). With ~1 s tie windows, f_sb under ~1 Hz (within ~0.035 ppm of the null) stops averaging
   and biases the comb epoch; NewHat sat at BBG0's null on 09-28. **Before step 1's gate is read: measure f_sb on each tie
   dongle at its host's current adj, and log adj with every tie**; near the null, lengthen the window or park the SDR clock off it.

Step 1 uses option 2; it needs no hardware.

## Where it lives in bbgld

bbgld owns radios and the PHC; arm daemons produce observations over its socket (`bbgld-process-architecture.md`). A
continuous radio does not fit the capture-file interface, so:

- **A new radio class, `continuous`, in bbgld's radio manager.** bbgld leases the dongle to one long-lived worker and
  never schedules captures on it. The worker is contobs's core (`pn511_core`, the async librtlsdr path, which is gap-free
  where SoapySDR is not [M]).
- **The worker reduces in RAM and writes observations, not samples** (`sd-write-budget.md`: spend CPU to save writes;
  stream through shared memory, never through files on the card). Writes: the observation rows (~kB/min) plus the
  budgeted raw sample (1 chunk/h, 1-in-K epochs) [D: well inside 0.2 MB/s].
- **`bbgad@pn511c`, an arm daemon, turns the reduced stream into arm observations** over the existing socket protocol
  (`arm` registration with `bias: True`, then joint observations with `t_obs`). Restartable on its own, like every bbgad.
- **pn511 (sessions) keeps running** on bbgld's scheduled dongle for the other stations and as the comparison. The KF sees
  two arms per shared station; their disagreement is a check on both.

## Robustness the stream must own

- **USB drops.** Invisible to the sample count; detected as a PPS edge jumping by the lost count, host time running ahead
  of index/rate, and the PN511 field grid (contobs `drop` / `drop_verdict`) [M]. A drop invalidates the stream's integer
  until the next tie: the arm reports nothing, never a guess. Two bounds (Survey): with HF epochs the PPS check exists only
  at ties, so between them detection rests on host time and the field grid; and the field grid cannot see a drop that is a
  near-integer number of fields (49,560 samples each at 2.048 MS/s) -- check the USB buffer size against that.
- **Pin events.** z assumes the armed comb-to-PPS relation. do_step, bbg-startup and any RULE 2 establish re-arm both
  pins: the arm treats every re-establish as a **new bias epoch**, flagged, never silently continued, and logs the pin state
  with each tie (RULE 1 step 3).
- **Reference steps.** Stations re-reference (ch22 +857.5 ppb; ch24's 89 ppb two-state switch) [M]. Rate state resets on a
  detected step; carried in the bias's rate state, not hidden.
- **bbgld's own PHC moves.** Ties are taken against the PHC as it is, so a slew or step is simply seen. No prediction
  crosses it, so nothing slips.
- **Health.** `pn511c:<station>` FAIL when no valid tie for 2 intervals, on a drop, or when z leaves the KF's prediction by
  more than its gate without a commanded move to explain it.

## Radios

One dongle follows one station: a TV channel is 6 MHz and an RTL-SDR sees ~2 MHz. Today each host already has a second
dongle running contobs on ch33 (MadHat BBG2, NewHat BBG0), so **step 1 needs no new hardware**: one continuous station per
host. More continuous stations mean more dongles (the HAT plan already expects at least two per clock).

**Station choice (Survey).** ch33 is the only feasible common station: at FoB1 it is the only strong one (per-field SNR
13.8, against ch24 4.6 and ch19 6.1) [M]. But at FoB0 ch33 has carried an **episodic echo structure** since 11-01, never
resolved (`NOTES/ch33-*`): 4–17 dB in-band ripple, a correlation peak wandering ±100–200 ns between 0.2 s blocks, and on
BBG2's 488 ns samples a merged peak that can SHIFT up to ~90 ns, a bias rather than noise [M]. So the arm logs an
echo-quality metric per interval (secondary amplitude at lags ±2–3 of the folded profile) to flag or deweight episodes.

**⚠ One continuous station per host cannot separate a station step from PHC drift in holdover** (Survey): both are a slope
change in z. With EXTINT up, EXTINT separates them; without it, a second independent station must (the common mode is the
PHC, the differential a station). The pn511 session arms can witness RATE, which needs no integer. So **step 3 requires
either a second continuous station** (planned: a second FoB0 dongle on ch24, single-peaked on all 14 X310 epochs, with its
own 89 ppb two-state switch to model) **or the stated rule that a slope change is attributed to a station only when the
session arms agree.** 11-08 was exactly a PHC frequency excursion in holdover.

## Rollout

| step | what | gate to the next step |
|---|---|---|
| 1 | **(Bob's go, 2026-11-08)** a causal per-host reducer (Survey: tt5's map, segment by segment as each closing tie arrives, cell from the SDP0 transition) writes the tie-resolved z every 30 s to `/var/lib/bbgld/pn511c-obs.csv`; **no bbgld change** (bbgld has no observe-only arm mode; the socket feed is step 2); reads contobs's files only, touches no radio or pin; f_sb measured on each tie dongle first (Caleb) | 3 days on both hosts, judged PER SITE (Survey, 11-09): **MadHat** z against EXTINT within run5's row-D TDEV; **NewHat** within its own replay baseline (~190–220 ns at 1–4 min, set by FoB1's ch33 channel wander, not the arm); both: no unexplained cell changes, abs(eps_tie) clear of the f_sb alarm. Reducer `tools/pn511c.py` (feature/pn511c-reducer, Survey signed off 64817bd) |
| 2 | the reducer feeds bbgld over the socket as an arm (KF weight 0 until step 3, which needs an observe-only arm mode in bbgld); bbgld's radio manager owns the continuous radio (lease, radiolock, restart); contobs's standing loop retires | a bbgld restart and a dongle replug both recover with no operator |
| 3 | weight in the KF; its TIE observations count as resolving evidence in the phase-move cross-check (also before it: the unexplained-change threshold scaled to each site's measured two-end scatter, ~16 ppb at NewHat, still tripped by an 11-08-size 50 ppb excursion; NewHat's hop-gate drops split into real 1.03 µs hops vs wander; a synthetic mid-pair slew test for the split path) | a second continuous station or the session-arm attribution rule (above); the transition-location scatter stated [M]; a replayed 11-08 holdover confirmed by the arm's own integer |
| 4 | shadow-KF time transfer re-measured against the 10-16 campaign (window rms at 1/2/4 h) | report to Bob |

Each step needs Bob's go before it touches a host. Step 1 adds a reducer beside contobs and changes neither contobs nor bbgld.

## Open questions

- **Tie interval and HF-epoch period.** 30 s observations from a 300 s epoch period carry the PHC forward on the field
  train between epochs; the run5 closure failure was PHC wander, not the carry [M]. Whether a shorter epoch period buys
  anything is a measurement for step 1.
- **Pilot flywheel.** Carrier-smoothed code needs no retune (option 1, UHF watermark); with option 2 (HF epochs) it restarts each epoch.
- **Which station per host.** ch33 now. The strongest stable station at each site is the choice; Survey's ledger decides.

## Confidence

The run5 TDEVs (both rows), gap-free capture, drop detection and the tie method are **measured** (contobs run5, both
hosts); that the tie limits run5 is **derived**. The arm design, the 12.1 ms witness ambiguity, the interval and the write
rates are **derived**. Nothing here has run as a bbgld arm yet. Reviewed by Survey and Caleb, 2026-11-08.
