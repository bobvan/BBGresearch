# TimeHat cold-started from bbgnd, scored: the observations were right to 0.38 µs, and the steering ran away on a sign

*The lead, 2026-12-20, scored after the blind ended at 17:19Z on Bob's word. Confidence: [M] measured, [D] derived,
[A] assumed. The experiment plan is `docs/design/timehat-cold-start-from-bbgnd-experiment.md`; this run used bbgld (the
plan's Phase 2) rather than the London loop.*

## The run

TimeHat (Pi 5, Intel i226, no GNSS) sat indoors at FoB0 on an indoor whip, through the one-line V1 injector, to an
Airspy Mini (one schedule item every 300 s: 30.048 MHz anchors, HD at 105.5 MHz, RF12 at 207 MHz, 6 MS/s), with SDP0 = 1 Hz PPS and SDP3 = 32 kHz comb. MadHat, at the same site, was the bbgnd producer for the station
biases TimeHat consumed. Software: bbgld on TimeHat's prod checkout 47763a8, host policy `gnss: none` (the REMOTE
executive in `src/bbg/bbgld_remote.py`), and arms `bbgad@hdradio`, `bbgad@atsc3` (RF12, an ATSC 3.0 station) and
`bbgad@remote`. The remote arm's anchor rule needs at least two NTS operators for the second and one signal of
opportunity for the fine time.

- **Truth** [M]: `truthlog.py` timestamps the lab PPS (the GNSSDO+ second) on SDP1's EXTTS, one event a second, with no
  gap over 4.9 s in 237,354 events. The PHC's offset from TAI is E = PHC reading at the edge − (UTC second + 37 s). The
  logger gives the sub-second. The whole second comes from the host clock at the read, corrected by REALTIME's offset
  from UTC as the measure-only ntpsec measured it (eight NTS servers agreeing to ±4 ms; REALTIME was 342 to 452 ms behind
  UTC over the run, because timesyncd was stopped for the blind). The cable and EXTTS-pin delay of the truth path was
  never measured (the plan's Phase 0 did not run) [A: a few ns to a few tens of ns].
- **The blind** [M]: at 12-17 23:31:05Z the PHC was stepped by a sealed random X. Opened at scoring: **X = +8.457974830
  s**. Truth's own jump across that step is +8.457973 s, within 2 µs of X, which checks truth's whole seconds.
- ⚠ **Blind exposure, found later (the lead, 2026-12-21)** [M]: the sealed step was sealed in its file and NOT in the journal. `blindstep.py` ran `phc_ctl adj X` without `-q`, and phc_ctl writes "adjusted clock by X seconds" to the system journal, so X stood in TimeHat's journal, readable with sudo, for the whole of this run. It was found on 2026-12-20 during run 3, whose X was seen while diagnosing that run's failure, after it had already ended with no decision. No one is known to have read this run's line, and nothing that steers the clock reads the journal, so the scored result does not rest on the blind having held; but for this run the blind was a convention, not a seal. TimeHat's journal is volatile and the reboot at 2026-12-21 00:39Z erased it, so whether the line was ever read cannot now be checked on the host. Fixed 2026-12-21 for run 3b on: `phc_ctl -q` throughout, and `blindstep.py` counts phc_ctl journal lines from the step on and refuses the run if there are any (run 3b's count: 0).
- **The step** [M]: at 12-20 02:24:39Z, bbgld in REMOTE stepped the PHC by −8.434853058 s on its first accepted decision
  (NTS + RF12, claimed sd 145 ns, 6 NTS operators). Bob then asked for a day's run before scoring. It was scored after
  15 h, at his request.

## 1. The cold start's observations were right: 17 of 17, to −0.38 µs [M]

Each decision the remote arm accepted is a measurement of the PHC's phase at its marks' capture time. All 17 in its log
(`remote-decisions.jsonl`), against truth at that capture time (truth indexed by PHC time):
- the first 7 come from the NTS dry run (until 02:19:05Z), computed and never sent;
- 10 were sent by the armed arm;
- bbgld applied 9 of those, the step and 8 steers;
- it ignored the one at 02:30:05Z, because its capture fell inside the post-step quiet window.

| decided (Z) | capture (Z) | decided phase | truth | error | claimed sd | what bbgld did |
|---|---|---|---|---|---|---|
| 01:45:03 | 01:40:26 | +8,435,180.756 µs | +8,435,181.058 µs | −302 ns | 145 ns | dry run |
| 01:49:37 | 01:45:25 | +8,435,139.916 µs | +8,435,140.251 µs | −336 ns | 145 ns | dry run |
| 02:00:34 | 01:55:25 | +8,435,057.812 µs | +8,435,058.154 µs | −342 ns | 145 ns | dry run |
| 02:04:40 | 02:00:26 | +8,435,016.300 µs | +8,435,016.642 µs | −343 ns | 145 ns | dry run |
| 02:09:38 | 02:05:25 | +8,434,975.049 µs | +8,434,975.388 µs | −339 ns | 145 ns | dry run |
| 02:15:04 | 02:10:25 | +8,434,933.696 µs | +8,434,934.040 µs | −344 ns | 145 ns | dry run |
| 02:19:04 | 02:15:25 | +8,434,892.257 µs | +8,434,892.610 µs | −353 ns | 145 ns | dry run |
| 02:24:39 | 02:20:25 | +8,434,850.985 µs | +8,434,851.317 µs | −331 ns | 145 ns | the STEP |
| 02:30:05 | 02:25:26 | −46.898 µs | −46.533 µs | −365 ns | 145 ns | ignored (quiet window) |
| 02:35:21 | 02:30:25 | −88.181 µs | −87.818 µs | −363 ns | 145 ns | steer |
| 02:45:23 | 02:40:25 | −232.699 µs | −232.357 µs | −343 ns | 148 ns | steer |
| 02:55:03 | 02:50:25 | −511.176 µs | −510.809 µs | −367 ns | 279 ns | steer |
| 03:15:05 | 03:10:25 | −1,766.209 µs | −1,765.861 µs | −348 ns | 453 ns | steer |
| 03:30:17 | 03:25:26 | −3,808.572 µs | −3,808.192 µs | −380 ns | 145 ns | steer |
| 04:40:20 | 04:35:25 | −13,022.516 µs | −13,022.161 µs | −355 ns | 144 ns | steer |
| 05:04:08 | 05:00:26 | −31,216.294 µs | −31,215.923 µs | −371 ns | 145 ns | steer |
| 06:14:07 | 06:10:25 | −134,280.978 µs | −134,280.608 µs | −370 ns | 153 ns | steer |

RF12 was the fine-time station in every one.

- **Every decision had the right second**, from an 8.43 s error, with no GNSS on the host.
- The error is a **constant −348 ns (median; −302 to −380 ns, sd 18 ns)**. It holds across 5.3 decades of offset (8.44 s
  to 47 µs), and across PHC rates from adj 0 to the −18.7 ppm holdover. No decision capture was taken at −48.7 or
  −155.7 ppm, so the rates measured span about 19 ppm. Over that range, whatever the chain does to the phase does not
  depend on the offset or on the PHC's rate.
- The claimed sd (145 ns) is too SMALL for the bias (2.4 sd) and far too LARGE for the scatter (8×).
- The bias is not decomposed [D]. The candidates are:
  - the indoor building excess at TimeHat's whip against MadHat's outdoor antenna;
  - the two receivers' band delays at the RF12 tune;
  - the unmeasured truth-path delay.
- The producer and the consumer share one site, so the transmitter path is common to them, and this residual is not a
  path delay. Under the site-privacy rule, a receiver or chain residual is published at full precision.

## 2. The steering ran away, on a sign [M, D]

From the step, the PHC's true offset went −40.6 µs (02:24:42Z), −84 µs (02:30), −1.7 ms (03:10), −10.2 ms (04:00),
−31 ms (05:00), −138 ms (06:14), −278 ms (06:29), −985 ms (10:00), **−2.454 s (17:18Z)** [M, truth]. Each accepted
decision correctly reported the PHC BEHIND. Each steer then made the PHC SLOWER: applied adjfine −0.20, −0.45, −1.06,
−2.80, −4.68, −17.9, −48.7 and −155.7 ppm, with the slew at its 100 ppm cap at 06:14Z, and the PHC's true rate followed
(−155 ppm from 06:14 to 06:29, −55.9 ppm in holdover against a held −55.7 ppm) [M].

**The cause** [M, by reading the deployed code against truth]. In `bbgld_remote.RemoteClock.steer` the phase x0 is PHC −
reference (the step goes by −phase, and it landed on the right second). The law is `f_nat = f + x1/G` ("positive rate,
phase growing, raise f") and `slew = +(x0/tau)/G`. But a positive ADJ_FREQUENCY speeds a PHC (CLAUDE.md: measured
+1.005; here −155.7 ppm applied gave −155 ppm), so a growing phase needs f LOWERED. Both terms have the wrong sign, and the
loop is positive feedback. `_f_nat` (used to hold the natural frequency in holdover) and the KF re-anchor in `steer` and
in holdover carry the same sign.

**Why the selftest passed** [M]. Its simulated PHC advances `phase += (drift − G·f)·dt`, so in the simulator a positive
adjfine LOWERS the phase: the plant was written with the inverted sign and the controller matched it. This is the
*defects that cancel in the checker* pattern. The step's sign was MEASURED on the host (`BlindStepper.measure_sign`);
adjfine's sign never was. **main still carries both** (checked at 78a6c0e). The LOCKED/EXTINT servo on MadHat and NewHat
is separate code and is not affected.

**Fixed 2026-12-20, main 0644a0c (bugfix/remote-steer-sign a9726ea; reviewed by Caleb).**
- The law is written for the physical plant, d(phase)/dt = natural + S·G·f.
- S is MEASURED on the host at start: ±10 ppm for 2 s each way against CLOCK_MONOTONIC_RAW, the frequency restored. A
  failed probe blocks every decision.
- adjfine is ESTABLISHED at 0 before the probe, never inherited (RULE 2).
- The first step is carried to now by the decision's own PHC rate, and that rate seeds the KF.
- The selftest's plant is physical, and the old law on it must diverge (it does).
- Deployed on TimeHat for the 1 h rerun at 18:05:42Z, which measured S = +1.

**The step itself** [M; closure by Caleb]. Truth went from +8,434,816.213 µs to −40.201 µs across it. Truth's own rate
was −138.97 ns/s before the step and −138.1 ns/s after. The −40.20 µs left over closes exactly:

| term | µs |
|---|---|
| the decision's observation error at its capture | +0.33 |
| the capture's age: the phase moved at the PHC's natural rate from the 02:20:25Z capture to the last pre-step second, and the step did not propagate it, because the KF had no rate at the first decision | −35.10 |
| the step overshooting: asked −8,434,850.985 µs, realised −8,434,856.27 µs by truth | −5.29 |
| the last second before the step | −0.14 |
| **sum** | **−40.20** |

bbgld's own check of the step against MONOTONIC read 2.1 µs over. That check is ONE sandwich read on each side, so it
carries the asymmetry of a PHC read across the Pi 5's PCIe. Its 3.2 µs disagreement with truth is the check's
resolution: the check does its job (refusing a step off by more than a quarter) and is not a µs measurement.

[D, untested] Both steps of this run used ADJ_SETOFFSET (`phc_ctl adj` for the blind step, `_adjoffset_raw` for bbgld's),
and both left the PHC BEHIND where it was asked to be:
- the blind +X came up 1.77 µs short (truth +8,457,973.06 µs against X = +8,457,974.83 µs);
- bbgld's −step went 5.29 µs over.

A scale error would give opposite signs; time lost inside the driver's read-add-write gives "behind" for either sign. The
sizes differ, so it is not a constant. The next decision measures whatever the step leaves, so it is recorded with its
bound and not chased (Caleb).

## 3. A second defect: the stations' cross-check does not allow for the PHC's own rate [M]

Between the accepted decisions, 19 were refused as a "detection": two stations each agreed with NTS but disagreed with
each other. Those refusals are what sent the clock to HOLDOVER six times.
- In every one, both marks came from ONE capture.
- 16 pairs were HD against RF12, with the HD mark 17 to 19 s earlier. That is the spacing, within one sequence, between
  the FM excursion where HD is decoded and the RF12 excursion.
- 3 pairs were HD against HD, 0.7 to 3.7 s apart: frames within one excursion.
- The disagreements ran from about 20 µs at −1.1 ppm applied to about 0.35 ms at −18.7 ppm, about the applied rate × 19 s.

Survey then took truth's PHC error at each mark's own PHC time [M, from the frozen archive]. In all 19 pairs, the change
in it between the two capture times accounts for the refused disagreement, at every rate from −1.2 to −18.8 ppm. The
remainder is under 0.1 ms. It is a two-transmitter difference at one site, so it is withheld at finer precision under
the site-privacy rule.

**The code** [M, by reading]. In `bbgld_coldstart.decide` each mark's E is PHC − GPS at that mark's OWN capture time, and
the pairwise check compares the E values directly, without carrying them to a common epoch. `bbgad_remote.decide_set`
then stamps the set's weighted mean at the LATEST capture time. Even an un-slewed free-running PHC breaks this:
- this i226's natural −0.135 ppm gives 2.6 µs over 19 s;
- a crystal tens of ppm off gives hundreds of µs.

The accepted decisions came out right, to about 15 ns, because RF12 was both their fine station, whose 4 ns marks
dominate the weighted mean, and their latest mark, so the stamp fell on RF12's own capture time. The three with HD marks in
their evidence carried a +14 to +15 ns bias from those marks, taken at their own times (see *Fixed* below).

**So the sign fix alone is not enough**: with a correct sign, any slew of more than a few ppm would still have every
decision refused.

**The rate the fix needs is already inside every mark** (Survey, MEASURED on the frozen archive). Each arm's mark carries
`frame_rate_ppb`, the station's frame rate measured against the watermark, which is PHC time. So −frame_rate_ppb is
the PHC's rate against that station, measured in the same capture.
- At all 19 detections, RF12's matched truth's PHC rate to 12 to 20 ppb (−1.18 to −18.8 ppm). HD's matched to 33 to 90 ppb.
- Carrying each pair to one epoch at RF12's rate leaves residuals within 0.3 µs of carrying it at truth's rate.
- The 12 to 20 ppb gap has one sign and size across two days, also at 0.13 ppm. **It is wms's own rate, not the
  station's** [M, Caleb]. `comb_rate` reads the receiver-to-PHC rate from the first 2^21 samples of an anchor (0.35 s at
  6 MS/s), while the Mini's rate drifts through each capture, and each arm converts its frame rate with the NEAREST anchor's
  `comb_rate` (RF12 uses Q2 or Q4, HD uses Q0, the stream's first). On 90 TimeHat captures (12-18 14:35Z to 12-20 02:25Z,
  adj 0), `comb_rate` minus the anchor's own fine-time walk is −50 to −60 ppb at Q0 and a few ppb at Q2/Q4. With the
  anchors' walk rate interpolated to the mark instead, −frame_rate − p_truth becomes:
  - RF12 via Q2: +9.6 → +2.3 ppb (n 24);
  - RF12 via Q4: −4.6 → +2.4 ppb (n 8);
  - HD fac25053 via Q0: −51.4 → −3.8 ppb (n 47).
  RF12's B is flat to about 15 ns rms over 5 h, so its own rate is far under 1 ppb, and omega cannot be 12 to 20 ppb. The
  carry's cost from the gap is unchanged: tenths of a ns. (p_truth here is the slope of truth's EXTTS fraction against the
  edge's own PHC time over ±40 s; no second assignment is involved.)

Why this beats the KF's rate or successive RF12 marks:
- it exists before the first decision;
- it does not depend on the steering law, and this run's failure was a consumer-side sign;
- it needs no second mark across a steering change.

Two conditions on it:
- **It exists only while the watermark passes,** which is the envelope of section 4.
- **It needs plumbing:** `bbgad_remote.to_obs` drops `frame_rate_ppb` today, so the rate and its sd must be carried through.

Once the marks are carried to one epoch, they should be carried to the stamp's epoch explicitly, without relying on the
fine station being last [D].

**Fixed 2026-12-20, main 0644a0c (bugfix/coldstart-epoch-carry 80a758a; Survey, reviewed by the lead and Caleb).**
- decide() carries every mark to ONE epoch, with p = −(frame_rate_ppb + omega) per mark, before any check or mean. The
  epoch is the most precise mark's own time, and decide_set stamps the decision with it.
- It returns `phc_rate_ppb`, or None when no mark carried a rate.
- **The omega sign is pinned on data, not assumed** [M]. On fac67073, which is off frequency, the desk's B fitted
  dB/dt = +590 ns/s, against −(fr + p) = +479 from 27 TimeHat marks. MadHat, GNSS-locked, reads the same station at
  −525 ppb. The selftest plant is built from the physics, with sign and scale mutants that must refuse.
- **Replay** [M, approximate: per-station sds from a desk rebuilt from bbgnd's cache with today's code]:
  - 18 of the 19 detections pass once carried. One fac28621–RF12 pair is still refused beyond its limit, which is the
    check working.
  - 14 of the 17 accepted decisions are unchanged.
  - The 3 with HD marks in their evidence (02:45, 02:55, 03:15Z) move by −14 to −15 ns. That is the HD marks' 18 s epoch
    bias.

**HD's frame rate reads about +60 ppb high at TimeHat, and it is the same wms rate** [M, Caleb; corroborated by Survey].
- HD's marks are converted with Q0's `comb_rate` (830 of 869 marks), the stream's first anchor, which the Mini's rate drift
  biases by −50 to −60 ppb. RF12's are converted with Q2's (338 of 346), which reads a few ppb.
- With the walk rate interpolated to the mark, against truth: fac25053 goes from −51 to −4 ppb, and RF12 from +9.6 to +2.3.
- Survey's corroboration: TimeHat minus MadHat, in the same-capture HD − RF12 frame rate, is uniform at +49 to +75 ppb
  across all four stations with a MadHat point, including the strongest, fac67073.
- So it is not HD's own rate and not signal level. ⚠ An earlier reading here, that the excess depends on level and that the
  strong station carries about +12, is WITHDRAWN (Survey): it compared an OLS intercept with medians, and like for like
  that station carries +75.
- The carry's 130 ppb floor on HD covers it. The fix is a rate at the mark, `wms.rate_at(rec, n)`: the receiver-to-PHC
  rate at any sample from the anchors' walk, used by the arms in place of the nearest anchor's `comb_rate` (Caleb,
  proposed). The floors could then tighten.

## 4. The runaway took out its own watermark, and the clock could not return [M]

After the 100 ppm slew at 06:14Z, the watermark solution refused every TimeHat capture: 260 refusals by 17:17Z, for
fine-time coherence 0.51 to 0.72 against 0.9, anchor-fit rms up to 1.4 µs, and "no coherent comb at any excursion". So no
marks reached the remote arm after 06:12Z, no decision came, and the clock stayed in HOLDOVER from 06:29:08Z at
−55.7 ppm. By window, the arms still produced marks while the adjfine held −18.7 ppm (05:19 to 06:14Z), and none at a
steady −55.7 ppm (every capture from 06:15Z refused) [M].

**The mechanism: the watermark solution has a rate envelope** [M, simulation; found by Survey, reproduced by the lead].
`wms.fine_series` folds each 20 ms block (120,000 samples at 6 MS/s) at the NOMINAL comb period (`y.reshape(-1, G)`). It
does not use the receiver rate r, which `comb_rate` has already measured. So a rate ε between the comb's timebase and the
receiver's clock smears every block by ε × 20 ms, and the high comb lines lose coherence. A slewed PHC against a
free-running Airspy is exactly such a rate. In wms's own simulator (`wms._sim`, 6 MS/s, host TimeHat), with only ε changed,
on main 980bd2a:

| ε | Q coherence | anchor rms | verdict |
|---|---|---|---|
| −3.5 ppm | 0.999, 0.999 | 0.9, 0.8 ns | PASS |
| −10 ppm | 0.999, 0.999 | 1.2, 0.9 ns | FAIL, on the simulator's marginal PPS (2.9 dB < 3), not the rate |
| −20 ppm | 0.999, 0.999 | 1.6, 1.4 ns | PASS |
| −38.4 ppm | 0.83, 0.93 | 133, 7 ns | FAIL (coherence, anchor rms) |
| −55.7 ppm | 0.71, 0.70 | 117, 401 ns | FAIL |
| −100 ppm | 0.58, 0.53 | 690, 658 ns | FAIL |
| −155 ppm | none | none | FAIL: comb not proved at either anchor |

`comb_rate` read the rate right every time (3.50 to 100.03 ppm). This reproduces TimeHat's coherence of 0.51 to 0.72,
its µs anchor rms, and the comb lost at the largest slew. So the envelope is about ±20 ppm at 6 MS/s with 20 ms blocks.

The real data and two more simulations agree [M]:
- **TimeHat's own marks** (Caleb). The Mini reads +3.4 ppm against TimeHat's PHC at adj 0. Marks were accepted at a
  receiver-to-PHC rate of −14.5 and −15.3 ppm (adj −17.9 and −18.7 ppm: 7 and 29 marks). None came at −45, −52 or −152 ppm.
- **TimeHat's 17:30Z capture**, held at −55.7 ppm, re-solved: wms FAIL, coherence 0.72 at all three anchors, while
  `comb_rate` read −52.3 ppm on all three, correctly. Kept on gt for the fix's real-data test.
- **The fix on that capture** (Caleb, MEASURED, bugfix/wms-rate-aware-fold): wms FAIL on 47763a8 → PASS, with anchor rms
  46.9/2.3/48.3 → 3.8/0.5/1.2 ns. The FM excursion is solved on its own comb (`comb_at_X`), and the RF12 excursion on the
  bridge. RF12, decoded offline from it with the new wms, gives 39 bootstraps at a mark sd of 4.4 ns, and a frame rate of
  +55,817 ppb against an expected −p of +55,839 (adj −55.7 ppm plus the natural −0.139). The 22 ppb gap is the same
  first-anchor rate effect as in §3. The label did not decode (an L1-Basic CRC failure).
- **The same regression on four healthy captures** (MadHat 12-18 21:15Z and 22:00Z; TimeHat 12-18 16:00Z and 16:20Z):
  each verdict unchanged (16:00Z FAILs on both versions, for the same transport drop), with t_of within 0.1 ns.
- **The deployed 47763a8 wms in simulation** (Caleb): PASS at −3.5 and −15.3 ppm; coherence 0.90/0.87 at −35; 0.76/0.75 at
  −52, with anchor rms 73/225 ns; comb not proved at −152.
- **The comb null, tested and withdrawn** (Hardy, simulated, one seed each): with the i226's 3.2 ns edge tick put into
  the simulator, wms PASSES at the null itself (−38.4 ppm) and at −55.7 ppm when the receiver's rate is held fixed. It
  fails at −38.4 and −55.7 ppm only when the receiver-to-PHC rate follows the adjfine. Also, f_m does not discriminate
  (5.4 kHz at −55.7, which failed; 6.2 kHz at −18.7, which worked), and the adjfine jumped across −38.4 ppm without
  dwelling there.

So wms's comb processing assumes the comb-to-receiver rate within about ±20 ppm. The runaway took it to −45 ppm and
beyond, and held it at −52 ppm, so the clock blinded itself. Caleb finds three more places in wms that share the
nominal-grid assumption:
- `comb_proof`, which sizes its slices for the envelope;
- `folded_families`, which folds onto an exact 64 kHz grid across ±1.5 MHz;
- `comb_at_X`, which picks its family through `folded_families`.

`pps_cell` already takes the rate.

**This is a third defect, in wms.** The receivers are not what leaves the envelope. Even the $40 dongles are specified to
about 0.5 ppm (Bob, 2026-12-20), 40× inside it. What leaves it is the comb's own timebase, the PHC, in two ways:
- **A steered PHC.** bbgld's own fast-slew cap was 100 ppm, outside the envelope even with a correct sign. It is 10 ppm
  in the fix. With the Mini at +3.4 ppm, that keeps TimeHat within about 13.6 ppm, inside the 15.3 ppm at which 29 real
  marks were accepted.
- **A free-running PHC at a cold start** [D]. A clock with no GNSS starts on its crystal's own offset, and nothing has
  disciplined it yet. TimeHat's is −0.14 ppm. But this project's i210s have run about +28 ppm of adjfine under
  discipline (CLAUDE.md, the `freq −28073` example), so a card like that would start outside the envelope, and its
  watermark would fail before its first decision.

The fix is to make each of those four places rate-aware (Caleb, in progress). Its test is the same sweep in both signs,
required to PASS well beyond any realistic rate, plus the 17:30Z capture.

## 5. The experiment page's metrics [M]

Scored on bbgld's per-second would-open log (its phase estimate, sd, |phase| + k·sd, and gate checks) against truth,
53,362 s from 02:24:40Z to 17:18:28Z (7,187 s REMOTE, 46,175 s HOLDOVER):

| gate | time to open | false opens |
|---|---|---|
| 1 µs | never | 0 |
| 100 ns (the configured gate) | never | 0 |
| 20 ns | never | 0 |

- **The gate held**: the smallest |phase| + k·sd was 117 µs (at the step, checks failing), so the PPS-out gate never opened
  while the clock was wrong.
- **Honesty**: truth was outside the claimed 2 sigma in 83.2 % of REMOTE seconds (median claimed sd 131 µs) and 100 % of
  HOLDOVER seconds (worst 97 sigma, at 06:32:21Z: estimate −43.7 ms against truth −289.6 ms). The KF propagated its
  phase with the same inverted plant sign, so between decisions its estimate drifted the wrong way.

## Not established

- The −348 ns bias's decomposition, and whether it survives a truth path whose delay is measured (Phase 0).
- Steering performance: this run measures none, because the loop's sign was wrong. The rate, the gate's time to open and
  the honesty after open are owed by a rerun with the sign fixed.
- A TRUTH comparison of the 17:30Z capture's mark under the rate-aware wms. That wms PASSES the capture on real data, and
  in simulation from −160 to +160 ppm in both signs (PASS at +20, +55.7, +100 and +160 ppm), with t_of within 7 ns of truth.
  47763a8's rate refusals begin from about −35 ppm. The deployed 47763a8 wms was never simulated at positive ε.
  ⚠ **CLOSED 2026-12-20 (Caleb, MEASURED):** RF12 stepped +59.54 ms at 09:20–09:30Z (MadHat and truth both see it; bbgnd
  confirmed the step at 09:45:33Z), and TimeHat's 17:30Z mark under the rate-aware fold reads that step within 2 ns of
  MadHat's near 17:30Z (+1.9 ns), inside the 11 to 27 ns scatter of either population; the deployed wms refused the capture,
  and its fine time, computed anyway, reads the step 0.36 µs off. One mark at one rate.
  `2026-12-20-timehat-cold-start-run2-scored.md`, *What run 1's open item became*.
- One run, one indoor whip, one producer on the same site; the between-site case (NewHat as producer) did not run.

## Evidence

Frozen read-only on gt, never committed (raw, host-local configs): `~/bbg-archive/timehat-coldstart-20261217-scoring/`
(`frozen-20261220T171825Z/`: truth.csv, the run's scripts and logs, remote-decisions and remote-events, the BBG units'
journal from 12-17 23:00Z, /etc/bbg, eth1 counters; `added-*/`: ntpsec rawstats, the sealed blind file, the would-open
log, the arms' mark files), each with SHA256SUMS. Scoring scripts and the derived truth series: `scripts/` beside them (`score_truth.py`, `score_metrics.py`, `truth_E.csv`).

⚠ **`truth_E.csv` is wrong by a whole second on 35,122 rows** (Caleb, 2026-12-20; counted by the lead):
- **Which rows.** All 35,122 are +1 s high, in one block and two flickers, and all of them fall in the hours before
  ntpsec's first sample (12-18 15:30Z to
  12-20 01:06Z), where θ was unknown and set to 0 (those rows are flagged `theta_known` 0). There, host REALTIME ran 0.34 to
  0.45 s behind UTC, so rounding the read time picked the wrong second.
- **Read time vs edge time.** The file also indexes E by each edge's READ time, not the edge.
- **What it does not touch.** Neither defect touches any figure on this page:
  - the decisions reproduce exactly when truth is indexed by its own EXTTS PHC timestamps (Caleb);
  - §5 re-scored with truth indexed by the edge's host time (N − θ, N counted edge to edge from the first θ-known row)
    gives the same figures to the stated precision.
- **Do not reuse that file:** derive truth with seconds COUNTED, indexed by the edge.
