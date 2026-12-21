# TimeHat cold-started again, run 2 scored: the steering sign is fixed, and the observations repeat run 1's −0.33 µs

*The lead, 2026-12-20. A one-hour blind on Bob's word ("let's run blind only for an hour"), scored at its end, 19:05:42Z.
Confidence: [M] measured, [D] derived, [A] assumed. Run 1 and the three defects it found are on
`2026-12-20-timehat-cold-start-scored.md`; this run tests the two fixes that were on main by then.*

## The run

Same hardware, site, antenna, receiver plan, producer (MadHat) and truth path as run 1. Software: tag `deploy/2026-12-20b`
(5cf354c) = TimeHat's run-1 checkout 47763a8 plus the five REMOTE-path files from main 0644a0c: the measured steering sign
(bugfix/remote-steer-sign) and the epoch carry (bugfix/coldstart-epoch-carry). The watermark solution stayed at run 1's
version, `2026-12-18-x-fine-time`; the rate-aware fold was not yet reviewed.

- **Truth** [M]: as run 1 (EXTTS of the lab PPS on SDP1, 1 Hz). Whole seconds are COUNTED edge to edge from the first edge
  with ntpsec's offset known, and each edge is indexed by its own host time N − θ (`score_truth2.py`, written after Caleb
  found run 1's `truth_E.csv` a second high in its pre-ntpsec hours). 243,800 edges, 0 disagreements with run 1's rounding
  where θ is known.
- **Preparation, 18:05:34Z** [M]: services stopped; PHC adjfine 0 (it had been left at −55.7 ppm by run 1's runaway); PHC set
  from system time + 37 s; then a sealed random step. Opened at scoring: **X = +17.279187971 s**. Truth after the
  preparation, less X, is −452.6 ms, within 5 ms of ntpsec's measured host offset (REALTIME 457.7 ms behind UTC). So the
  clock started +16.83 s from TAI. Both watermark pins established and read back (2 0 / 1 0 / 0 0 / 2 1).
- ⚠ **Blind exposure, found later (the lead, 2026-12-21)** [M]: the sealed step was sealed in its file and NOT in the journal. `blindstep.py` ran `phc_ctl adj X` without `-q`, and phc_ctl writes "adjusted clock by X seconds" to the system journal, so X stood in TimeHat's journal, readable with sudo, for the whole of this run. It was found on 2026-12-20 during run 3, whose X was seen while diagnosing that run's failure, after it had already ended with no decision. No one is known to have read this run's line, and nothing that steers the clock reads the journal, so the scored result does not rest on the blind having held; but for this run the blind was a convention, not a seal. TimeHat's journal is volatile and the reboot at 2026-12-21 00:39Z erased it, so whether the line was ever read cannot now be checked on the host. Fixed 2026-12-21 for run 3b on: `phc_ctl -q` throughout, and `blindstep.py` counts phc_ctl journal lines from the step on and refuses the run if there are any (run 3b's count: 0).
- **Start, 18:05:42Z** [M]: bbgld logged "adjfine ESTABLISHED at +0.0 ppb" (RULE 2) and its start-up probe measured the
  adjfine sign as +1 (gain 1.1552, see §4). The arms were active by 18:06Z.

## 1. The cold start's observation was right again, and so were the eight after it [M]

The first accepted decision (18:09:55Z; NTS + RF12, 6 NTS operators, one owner) put the PHC at +16,826,548,994 ns at its
capture epoch, against truth's +16,826,549,254 ns: an error of **−260 ns**, the right second.

Every later decision, compared with truth at its epoch (decision time minus its age):

| decision | phase (bbgld) | truth | error | claimed sd |
|---|---|---|---|---|
| 18:19:41Z | −56,037 ns | −55,712 ns | −325 ns | 146 ns |
| 18:24:39Z | −87,746 | −87,442 | −304 | 146 |
| 18:39:05Z | +3,020 | +3,340 | −320 | 194 |
| 18:44:05Z | +22,639 | +22,970 | −331 | 146 |
| 18:50:19Z | +17,629 | +17,962 | −333 | 183 |
| 18:55:07Z | +11,133 | +11,432 | −298 | 146 |
| 18:59:05Z | +5,559 | +5,897 | −338 | 146 |
| 19:04:05Z | +1,486 | +1,824 | −338 | 146 |

**Eight of eight, −328 ns median, range −338 to −298, sd 15 ns.** Run 1 gave −348 ns, sd 18 ns, over 17 decisions. The
constant bias reproduces across two runs and two cold starts; its decomposition is still open (run 1's page, *Not
established*).

## 2. The steering converged [M]

Truth's PHC offset after the step, every two minutes (selected):

| time | E (truth) | rate | what bbgld was doing |
|---|---|---|---|
| 18:09:57Z | −8.3 µs | | just stepped; KF re-anchored at 0 with rate −132.7 ppb |
| 18:17:57Z | −77.7 µs | −144.3 ns/s | quiet window, then a decision ignored (its capture straddled the step); adjfine 0 |
| 18:19:57Z | −90.8 µs | | first steer at 18:19:41Z: adjfine +263.3 ppb |
| 18:23:57Z | −62.3 µs | +118.7 ns/s | |
| 18:31:57Z | −16.1 µs | +94.8 ns/s | adjfine +238.4 since 18:24:39Z |
| 18:39:57Z | +23.4 µs | | the overshoot's peak; adjfine +129.4 at 18:39:05Z |
| 18:49:57Z | +12.0 µs | −22.0 ns/s | |
| 18:59:57Z | +2.0 µs | −12.5 ns/s | |
| 19:01:57Z | +1.0 µs | −8.6 ns/s | |
| 19:03:57Z | −0.08 µs | −9.0 ns/s | |
| 19:05:55Z | −0.28 µs | | the blind's end |

- **The sign is right.** Each adjfine change moved truth's rate by its own size: +263.3 ppb → +263.5 ns/s, −24.8 → −24.8,
  −109.0 → −109.3. The plant gain is **1.00**, and the PHC's natural rate at adjfine 0 is −144.4 ns/s (18:10–18:18Z).
- **The first post-step decision read −56.0 µs against truth's −55.7**, nowhere near twice the 16.8 s step, which is what
  an inverted error sign would have produced (alpha's check).
- **The +23.4 µs overshoot is a step response**, not standing under-damping (alpha): the PHC free-ran from −8.3 to −90.8
  µs through the post-step quiet window and an ignored decision, so the first steer answered an 82 µs accumulated error. It
  did not recur as the error shrank.
- **The KF's rate lagged** [M]: its natural rate (f_nat) read 140.5 to 146.4 ppb over the last 30 min against truth's 145 to
  147, and its innovations stayed one-signed (−1.7 and −2.1 µs at the last two decisions). Between decisions its
  per-second estimate drifted 1 to 2 µs from truth. Tuning, not a defect; a longer run is what measures it.

**The step** [M]. Asked −16,826,519,463 ns. Truth: realised −16,826,524,814 ns, **5.35 µs beyond the asked step**; bbgld's
own readback (PHC against MONOTONIC_RAW) said 2.06 µs. Run 1's step also overshot by 5.29 µs: ADJ_SETOFFSET on this card
and kernel lands the PHC about 5 µs behind what was asked [M, two instances]. The asked step was itself 2.76 µs too large:
−260 ns from the observation, and about −3.0 µs from the carry, which moved the phase 222.6 s at the decision's −132.7 ppb
where truth's rate was −145.9. That −13 ppb is the first-anchor rate bias Caleb found in wms (run 1's page, §3), which
`wms.rate_at` removes. **The residual after the step was −8.1 µs: about −2.8 from the carry's rate, −5.35 from ADJ_SETOFFSET.**

## 3. The claims were honest and about five times too wide; the gate never opened [M]

Every one of 3,342 scored seconds after the step had a claim, and **none was outside 2 sd** (the step's own second excluded,
where truth's interpolation straddles the step). The claim was wide:

| 5 min from | claimed sd (median) | error rms | \|E\| median |
|---|---|---|---|
| 18:09Z | 5.8 µs | 9.8 µs | 30.0 µs |
| 18:29Z | 22.1 µs | 6.6 µs | 13.3 µs |
| 18:49Z | 13.3 µs | 0.7 µs | 9.1 µs |
| 18:59Z | 11.1 µs | 1.9 µs | 0.7 µs |

**Why the claim is wide** [M, from the would-open log]: TimeHat's own observation is 220 to 575 s old when used (the
watermark solve takes 99 to 124 s against a 60 s budget, and decisions follow the capture by about 4 min), and bbgld's
correction from bbgnd was 600 to 1,140 s old (MadHat produces every 10 min). The claim grows about 20 ns/s with those ages,
from a rate sd near the decisions' 20 ppb, where truth shows the KF's rate good to 1 to 6 ppb.

**The PPS-out gate** (configured 100 ns) never opened, and in the hypothetical gates at 1 µs, 100 ns and 20 ns it would
never have opened either: **no false opens, and no opens.** Run 3 can test only the first half. Opening needs fresher data
and a measured rate sd in the claim; that is design work, not a defect found here.

## 4. Smaller findings

- **The start-up probe's 1.155 was a read error, not the card** [M]. Truth was running through the probe: over the two
  whole seconds inside its ±10 ppm legs the PHC moved +9,852 and −10,154 ns against a base of −147 ns/s, a gain of 0.9999 and
  1.0007. The journal puts the whole probe at 4.000320 s, so the 2 s sleeps did not overshoot. The probe's own reads (PHC
  minus MONOTONIC_RAW) therefore mis-measured about 6 µs over the 4 s. Whether that is noise or systematic is the subject of
  a pre-registered standalone test (stamped reads and frequency writes, five repetitions) at run 3's preparation. The
  probe gates only the sign, which it got right (alpha raised the question; credit for the stamping design).
- **One decision lost to a stale correction** [M]. 18:35:03Z: "no usable SoOP mark". MadHat's 18:21:02Z capture was
  refused by wms ("retune loss of [2, 10] × 8192 not located"), so RF12's correction aged past `max_age_s` 900 at TimeHat.
  That limit assumed 5-minute confirmations; MadHat produces every 10 minutes with about 5 minutes of decode, so the first
  refused producer capture leaves the consumer without a usable correction by construction. **Fixed for run 3:** 1,500 s,
  by Survey's rule (cadence + decode + one refused capture), with a selftest case that fails at 900 (bugfix/coldstart-max-age).
  The window it opens is already widened: the remote arm propagates each correction's sd by its rate sd over the time in
  this host's hands (Survey).
- **One TimeHat capture lost to wms** [M]: 18:25:00Z, test 3 (transport count against PHC) at −23.8 samples against a 23.4
  tolerance. bbgld's adjfine changes fell about 20 s before captures, never inside one. Cause not identified; one refusal.
- **One decision ignored by design** [M]: 18:15:21Z, its capture straddled the step.
- **The network card stayed clean** (alpha's endpoint snapshot at 19:05:50Z): no TX-timestamp timeouts or skips, no
  adapter resets, `carrier_changes` 2 throughout, ASPM L1 off, no reboot. In alpha's words, recorded as given: the patched
  igc survives ordinary adjfine steering, with ASPM off and PePPAR's Patch 2 absent, across about 16 h and two cold starts,
  with no TX-timestamp event. It says nothing about PePPAR's ptp4l race, which needs ptp4l running and could not occur here.

## What run 1's open item became (Caleb, MEASURED, 2026-12-20)

Run 1's page left open whether the rate-aware wms gets the 17:30Z capture (taken at −55.7 ppm) RIGHT, not just PASSING.
Caleb's double difference against truth answers it: RF12 stepped **+59.54 ms** between 09:20 and 09:30Z on 12-20 (a station
event: MadHat, GNSS-locked, and TimeHat, on truth, both see it; bbgnd raised the step candidate at 09:35:33Z and confirmed it
at 09:45:33Z). TimeHat's 17:30Z mark under the rate-aware fold reads that step **within 2 ns of MadHat's** near 17:30Z
(+1.9 ns; +9.1 ns against all 47 post-step marks), inside the 11 to 27 ns scatter of either population. The watermark
solution TimeHat ran refused the capture (coherence 0.72), and its fine time, computed anyway, reads the step 0.36 µs off
(−365 ns; Caleb re-ran the deployed version on the same sample). One mark at one rate; the simulation sweep covers the rest of the envelope. It is RF12's third step in five weeks (+3.552 s by 12-17,
+38.0 ms on 12-17, +59.54 ms on 12-20), which is the reason a published bias carries its age and a step detector.

## Not established

- The −0.33 µs bias's decomposition (truth path delay, band delay, the stations' sites) — open since run 1.
- Steady-state performance: one hour, most of it the step response. Whether the KF's one-signed innovations settle, and
  where the error sits once they do, needs the longer run.
- Whether the probe's 6 µs read error is noise or systematic (test pending).
- The gate's honesty after opening: it never opened.

## Evidence

Frozen at 19:05:50Z on gt in `~/bbg-archive/timehat-coldstart-20261217-scoring/run2-frozen-20261220T190550Z/` (read-only,
SHA256SUMS): truth.csv, the sealed X, the prepare and start logs, bbgld's remote events, decisions and would-open log, the
arms' marks and records, ntpsec's rawstats and the journal of the bbg units. Scored with `score_truth2.py` and
`score_run2.py` (beside the archive) and run 1's `score_metrics.py` on truth indexed by edge time.
