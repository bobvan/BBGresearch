# TimeHat cold start, run 3b scored: the right second, observations −0.16 µs, and the clock held within 1.5 µs for three hours

*The lead, 2026-12-21. A four-hour blind on Bob's word ("Start run 3 right after the deploy, 4 hours blind"), restarted as
run 3b after run 3 was lost, and scored at its end, 05:05:16Z. Confidence: [M] measured, [D] derived, [A] assumed. Runs 1
and 2 are `2026-12-20-timehat-cold-start-scored.md` and `2026-12-20-timehat-cold-start-run2-scored.md`.*

## Run 3, lost: the i226's time-sync interrupt died, and nothing said so [M]

Run 3 was prepared at 2026-12-20 19:33:46Z and started at 20:33:39Z on `deploy/2026-12-20c`. It ended at 23:17:41Z with no
decision. Every capture from 20:33:45Z had no PPS in it (best slot 0.00–0.04 dB over the comb edges, where run 2 read 5–7 dB),
so the watermark solution refused every one at its PPS test, correctly.

The cause, measured on the host: the i226's time-sync interrupt (the `eth1` OTHER vector in `/proc/interrupts`) stopped at
**19:27:56Z, during run 2's tail**, with no log line. The truth log's last EXTTS event is that second. On that host's patched
igc the 1 Hz PPS is a **Target Time** output, re-armed from that interrupt at every edge (MEASURED from its registers at
05:16:35Z on 12-21, Hardy, `tools/tsregs.py`, read-only: SDP0 on TargetTime0, TSIM.TT0 unmasked), so a dead interrupt took
both the PPS and the truth with it, while `pins/*` still printed `2 0` / `1 0`. The comb is a clock output there and
survived. The trigger is unknown (68 h clean before it). A reboot cured it; on Bob's word an `igc` unload and reload is now
the first recovery on that host, and it ends any run in progress. The detector and its thresholds are H-SW-12 in
`docs/design/rev-a-requirements-hat.md`: count delivered EXTTS events, and treat the interrupt rate as a liveness band.

Lessons kept: an event source that stops is silent in the direction that keeps the pin dump green, so COUNT events; and
prove the PPS from the RF before trusting a run's start (run 3's prepare armed at 19:33Z and nothing proved the PPS until
20:33Z, an hour later).

## Run 3b

Same hardware, site, antenna, receivers and producer (MadHat) as runs 1 and 2. Software `deploy/2026-12-21a` (44277be): the
SD-write guard and the watermark solution's `2026-12-20-rate-fold`; the REMOTE path as in run 2 plus the epoch carry.

- **Preparation, 01:04:48–01:05:16Z** [M]: gates first (40 time-sync interrupts and 10 truth edges per 10 s), PHC adjfine 0,
  PHC set from system time + 37 s, then the sealed random step. Opened at scoring: **X = +18.317429573 s.** Truth after the
  preparation, less X, is −7.9243 s, within 5 ms of ntpsec's settled host offset (REALTIME 7.929 s behind UTC), as in run 2
  (5.1 ms). Pins established and read back (SDP0 2 0, SDP1 1 0, SDP2 0 0, SDP3 2 1); gates again after the arm (40 and 10).
- **Start, 01:05:16Z** [M]: bbgld "adjfine ESTABLISHED at +0.0"; the probe measured the adjfine sign as +1 (gain 1.1474).
- **Times on this page are TimeHat's REALTIME**, which ran **7.93–7.96 s behind UTC** for the whole run: after the 12-21
  00:39Z reboot ntpsec measured but did not step it (stratum 16, unsynchronised), which is what the truth needs. bbgld's logs
  use the same clock.
- **Truth** [M]: EXTTS of the lab PPS on SDP1, whole seconds counted by `score_truth2.py`. Read latency 5–7 ms on every row
  once anchored correctly (see *The truth scorer was 2 s wrong first*).

## 1. The second, and the observations: right, to −0.16 µs [M]

| | value |
|---|---|
| first decision | 01:10:21Z, 5 min after the start: NTS (6 operators) + RF12, claimed sd 145 ns; its estimate −105 ns from truth |
| the step | asked −10,393,101,811 ns; truth needed −10,393,101,928 ns, so **the carried estimate was 117 ns short**; truth across the step −10,393,107,638 ns, so **ADJ_SETOFFSET landed 5.8 µs beyond the ask** (bbgld's own read: 2.0 µs) |
| after the step | E = −5.7 µs, nearly all of it the step's overshoot |
| 44 later decisions | error median **−158 ns**, range −298 to −58 ns, sd 63 ns, against a claimed sd of 145–147 ns (worst 2.03 claimed sd) |
| refused | 02:24:34Z "no SoOP mark agrees with NTS", 02:29:58Z "no usable SoOP mark"; HOLDOVER 02:34:10–02:35:17Z after 900 s with no accepted decision, then back to REMOTE |

The second was also checked directly once the blind ended (05:07Z): PHC − REALTIME read +44.957 s, against 37 s plus
ntpsec's 7.959–7.965 s. That puts the PHC within about 6 ms of TAI, so its second is right independently of the truth
counting.

The bias repeats across three runs: −348 ns (run 1), −328 ns (run 2), −158 ns (run 3b). Its decomposition is still open.
The overshoot of ADJ_SETOFFSET also repeats: run 2 landed about 5.3 µs beyond the ask, run 3b 5.8 µs.

## 2. The steering: 9 minutes lost, then within 1.5 µs [M]

| window (host time) | E mean | rms | range |
|---|---|---|---|
| 01:10:23–01:19:34 (step to the first steer) | −43 µs | 48 µs | −81 to −5.7 µs |
| 01:19:34–01:45:00 (converging) | −25 µs | 34 µs | −81 to −0.7 µs |
| 01:45–02:00 | −1.63 µs | 1.75 µs | −2.5 to −0.7 µs |
| 02:00–03:00 | +45 ns | 824 ns | −2.4 to +0.9 µs |
| 03:00–04:00 | −72 ns | 372 ns | −0.9 to +0.5 µs |
| 04:00–05:05 | +463 ns | 694 ns | −0.8 to +1.1 µs |
| **02:00–05:05** | **+154 ns** | **659 ns** | **−2.4 to +1.1 µs** |

From 02:07:46Z the error stayed within ±1.5 µs to the end.

- **The 9 minutes after the step were a free run at −136 ns/s** to −81 µs. The step decision had measured that rate (its
  carry was −37,705 ns over 274.8 s, −137 ns/s), but nothing applied it at the step: adjfine stayed at RULE 2's 0 until the
  KF's first steer at 01:19:34Z (+251 ppb). Applying the decision's rate at the step would remove this transient [D];
  queued as a code item.
- **The ±1 µs wander after convergence is the decision cadence against the oscillator** [D]: accepted decisions came every
  ~5 min and the PHC's rate moved 1–2 ppb between them (truth's 2-min rates run −2.5 to +2.3 ns/s), which is 0.3–0.6 µs per
  interval. The decisions themselves are about four times better than the clock between them.

## 3. The clock's own claims: honest, and about twenty times too wide; the gate never opened [M]

From bbgld's would-open log, one row a second, against the truth, with `score_metrics.py` from run 1: of 14,087 seconds
with a claim, none had the truth outside the claimed 2 σ, apart from the single second that straddles the step (an artifact
of interpolating truth across it). From 02:00Z the claimed sd was 13.2 µs median (10–19 µs, p10–p90) and the correction's sd
42.8 µs, against a truth rms of 0.66 µs. The gate quantity, |phase| + k × sd, never fell below 81 µs, so a 100 ns gate (and a
1 µs or 20 ns one) never opened, and there were no false opens. `chk_qual` and `chk_kill_n` failed on every row.

## 4. Caleb's interrupt-coincidence prediction: passed [M, the mechanism D]

During the blind the time-sync interrupt count dropped from 40 to 30 per 10 s (last 40 at 01:31:04Z, first 30 at 01:36:05Z).
Caleb read it from the patched driver's source (DERIVED): four causes a second, and 30 when the PHC's whole-second toggle and
the lab PPS edge are pending together and served by one interrupt. His prediction, written before the truth was opened: the
error folded to ±0.25 s falls below about 10 µs inside that window and not before. Truth: −20.4 µs at 01:31:04Z, −7.0 µs at
01:36:05Z, crossing 10 µs at about 01:34:40Z. So on that driver and host the merge window lies between 7 and 20 µs.

## 5. The blind, and what it leaked [M]

- **The interrupt count was a side channel.** The lead's watch logged it every 5 min, and the values reached Caleb and Hardy
  (and H-SW-12 on main) during the blind. By §4 it told them the PHC had reached truth to ~10 µs, mod 0.5 s, between 01:31 and
  01:36Z. Nobody acted on it: nothing steers TimeHat but bbgld, and nothing was changed after 01:05:36Z. From 02:3xZ the watch
  logged it as ok or LOW only. The count is a liveness check, so it stays; future blinds log it as ok or LOW from the start.
- **The step value itself did not leak:** `blindstep.py` now runs `phc_ctl -q` and counts phc_ctl journal lines from the step
  on (run 3b: 0). Runs 1 and 2 carry a dated note: their X stood in the journal (found while diagnosing run 3).
- **bbgld's own decision lines** were read at 01:29:12 and 01:35:20Z while looking for the count's cause, as the blind rules
  allow (bbgld's estimate, not truth).

## The truth scorer was 2 s wrong first, and why [M]

The first score said every decision was **2.000000 s** wrong, with the right fine time. The truth was wrong, not the clock.
The slice began at 00:40:29Z, four seconds after the reboot, and `score_truth2.py` took its one anchor row's whole second from
ntpsec's offset at that row: 6.184 s, a value interpolated across ntpsec's first samples after boot, against a settled 7.927 s
from 00:44Z on. Every counted second inherited the anchor's 2 s. The tells were in the scorer's own output: v1 rounding
disagreed with the count on 15,912 of 15,942 rows, and the implied read latency ran 0.263 to 2.007 s.

Fixed in v3 of the scorer: the count's whole-second offset is now the **mode** of (v1 rounding − count) over every row with a
known offset, and the rows that disagree are printed. On the full slice it finds the +2 s itself (15,851 of 15,942 rows; the
91 others are the boot-transient minutes) and gives the score above. Run 2's record scores the same under v3 (shift 0).

## Not established

- The −0.16 to −0.35 µs bias's decomposition (truth path delay, band delay, the stations' sites), open since run 1.
- Why ADJ_SETOFFSET lands µs beyond the ask, now in two runs.
- What killed the time-sync interrupt in run 3.
- The steering's performance with the rate applied at the step, and with a faster decision cadence.
- ⚠ **Added 2026-12-21 (Caleb, on the lead's call): run 3b's RF12 marks lie wholly inside an episode of five times the usual within-capture scatter** (bootstrap-fit residual ~125 ns rms, mark sd ~20 ns, against 20–35 ns and 3.5–5 ns in runs 1 and 2), with reception unchanged and the cause not identified: `2026-12-21-timehat-rf12-mark-scatter-episodes.md`. It is small beside this run's decision error sd (63 ns) [D]; whether it contributes to the bias's change (−158 ns here against −348 and −328 ns in runs 1 and 2) is not established.

## Evidence

Frozen at 05:06:12Z on gt in `~/bbg-archive/timehat-coldstart-20261217-scoring/run3b-frozen-20261221T050612Z/`
(read-only, SHA256SUMS checked): truth.csv, the sealed X, the prepare and start logs and scripts, blindstep.py and
truthlog.py, bbgld's remote events, decisions, would-open and latency logs, the arms' marks and records, ntpsec's rawstats,
the journal of the bbg units from 01:04Z, the pins and kernel at the freeze, the lead's watch log and the blind-exposure
record. Scored with `score_truth2.py` v3 and `score_run3b.py` (beside the archive) and run 1's `score_metrics.py` on truth
indexed by edge time.
