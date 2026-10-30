# Processing latency: thresholds, monitoring and response for bbgld, bbgad and bbgnd

**Status:** ADOPTED by Bob 2026-10-29 (decisions 1, 2, 3 and 6 below; 5 on HOLD; 4 deferred). Step 1 is BUILT on
`feature/latency-instrumentation`, in review, not deployed. Marks: **[M]** measured, **[D]** derived, **[A]** assumed
and to be measured.

**DESIGN PRINCIPLE (Bob, 2026-10-29): every code path that handles a timestamped stream checks its own latency.** It
applies whether the stream carries its own timestamp (TIM-TM2's edge time, NTP's sample time, an arm's `t_obs`, a peer's
heartbeat) or we stamp it at first touch (`recv_mono` at the read). It applies whatever the source of the delay: user-mode
scheduling, kernel threads, or network congestion outside the box. Only the path itself sees all three. **The stall
detector is a supplement and never the only latency observation**, because a stall that hits one reader (a USB transport
pause, a congested link, a blocked socket) leaves every other thread on time and the detector silent.

## 1. Why now

Bob, 2026-10-29: bbgld and bbgnd are **soft real-time**. Nobody dies at 1 ms or 10 ms of scheduling latency. But the
code very likely assumes it runs within a few hundred ms of real time, and the move from batch capture to contobs made
that assumption more demanding. Scrubbing every freshness assumption out of the code is impractical, and much of the
code's value comes from running close to real time. So we need **explicit latency goals, runtime checks against them,
and a planned response** when they're crossed. Queuing happens somewhere during every latency event, and we must deal
with it. **No amount of latency ends in a failed assertion.**

The last 48 hours supplied the evidence:

| event | what happened | why it matters here |
|---|---|---|
| NewHat 2026-10-29 05:11:45Z **[M]** | whole-host freeze ~31 s (zram thrash, 2 GB): EXTINT gap 31.1 s, ~27 GNSS epochs lost, **bbgld stayed LOCKED** | bbgld could not see its own stall; its HOLDOVER trip is computed by the tick that froze |
| contobs lease handovers **[M]** | EXTINT read pauses of 2.6–6.1 s in LOCKED; the IN handover delayed frames, the OUT handover lost 4 epochs | latency we cause ourselves, below every current threshold |
| bbgld DiskWriter **[M]** | single log writes waited up to 105.6 s behind SD writeback, with 0 drops | a queue that absorbed a stall correctly; its depth was not watched until 10-28 |
| contobs_guard **[M]** | its own once-a-minute scoring took up to 27.8 s on NewHat | the watcher was late too |
| TIM-TM2 late regime **[M]** | report latency ~1,040 ms in one regime, ~40 ms in the other, on the same receiver | a "normal" latency already near a second: the thresholds must sit above it |

## 2. Are the arguments sound?

**Yes, with one refinement: what goes stale is the DECISION, not the data.** Our timing data is timestamped at the source
(TIM-TM2 carries the edge's GPS time; IQ carries sample indices and an epoch fit). So a late sample is still a
*correct* measurement of the past. The harms of lateness are specific:

1. **Acting late.** Steering the PHC on an error measured seconds ago, while the clock has moved since.
2. **Mis-association.** Pairing a stale observation with current state (the KF's current phase, the current `adj`, the
   current PHC regime).
3. **Unbounded growth.** A queue that absorbs a stall without limit grows in memory and in age; the 10-29 freeze was a
   memory event.
4. **Not knowing.** A frozen process cannot notice it froze (05:11:45Z).

Each harm suggests its own check. That's why the thresholds below are written per data path, not as one global number.

**Bob's queue argument is right, and PePPAR-Fix's record agrees** (`~/git/PePPAR-Fix`, consulted 2026-10-29; no
session was live). Its inputs carry `recv_mono` (`time.monotonic()` at the read), `queue_remains` (more data was already
waiting) and `parse_age_s`. Its NAV-SIG store has a freshness gate, `max_age_s = 2.0`. Its correlation gate drains a
startup backlog until a `queue_remains = False` read anchors the stream, matches within a bounded window (0.5–11 s), and
drops rather than waits. And it counts every drop by reason. **bbgld today has none of this: it never calls
`time.monotonic()`, and every age is wall-clock `time.time()`** [M, grep 2026-10-29], so a clock step corrupts every age
it computes.

## 3. Thresholds: two, per path, plus the stall detector

**Two thresholds per data path is the right shape**, plus one detector that sits outside them:

- **WARN (forensics).** We're cutting it close. Log it (rate-limited), count it, raise a health key. **No behavior
  change.** Its job is to make the next incident diagnosable.
- **SHED (sanity).** We can no longer trust that we're current. Drop or drain the stale input, stop acting on it, shed
  low-priority work, and **leave LOCKED for RECOVERING** until we're caught up (Bob's suggestion). Return only after
  latency has stayed under WARN for a hold period (hysteresis), plus a fresh EXTINT validation.
- **The stall detector** is not a threshold on any input. It's the tick watching the gap since its own previous tick on
  `CLOCK_MONOTONIC`. A frozen tick cannot measure input ages, so on resume it must see the gap and act on it first: any
  gap above SHED forces the SHED path before anything else runs.

Initial values. Every one is **[A]** until step 5 measures it; the derivations are there so they can be redone:

| path | quantity (and its clock) | WARN | SHED | basis |
|---|---|---|---|---|
| executive tick | **excess** of the monotonic gap over the tick period (the stall detector) | +0.5 s (gap 1.5 s) | +2 s (gap 3 s) | the tick runs at ~1 Hz, so the raw gap is ~1 s on EVERY healthy tick (Hardy): measure the EXCESS. SHED stays under `STALE_S` 5 s and the 10.5 s HOLDOVER trip, so it acts first |
| EXTINT / TIM-TM2 → servo: **sample age** | REALTIME read stamp minus the edge's GPS time mapped to REALTIME (⚠ TWO clocks, not monotonic: Hardy. A clock step corrupts exactly this path, so it carries the anomaly flag) | 1.5 s | 3 s | a **health** quantity, NOT an error budget (Caleb): acting on a 3 s-old phase error costs y·a = 15 ps at 5 ppb, and ~3° of loop phase margin at τ_L 60 s [D]. A sample this old means the HOST stalled; the late regime is ~1.04 s and is NORMAL [M], so WARN sits above it. Pairs with the latest-only rule |
| servo: **time since the last VALID correction** | monotonic time since a correction was last applied | ½ of SHED | from the XO's measured step/ramp | the quantity that actually SPENDS the 20 ns budget (Caleb): the free run under `hold_freq` integrates Δy. From the oscillator spec, a 0.36 ppb step spends 10 ns in ~28 s [D]; a fan edge on today's i210 is faster. This is the HOLDOVER trip stated as a budget; derive it from step 2's XO data on both hosts |
| kernel read backlog | bytes pending (FIONREAD) **beyond one epoch's worth**, and how long it has persisted | > 1 epoch pending | > 1 epoch pending across 2 s | `queue_remains` is TRUE in normal operation whenever one epoch's RAWX and TM2 arrive together (Hardy), so "any backlog" fires constantly. PePPAR-Fix's anchor rule uses it only at startup |
| arm observation → KF | `t_obs` to KF update, judged PER ARM | above the arm's routine age: pn511 ~90 s until step 2 measures it (Hardy: the 10 s draft sat BELOW the normal tens-of-seconds and fired every session) | accept while `abs(y)·a ≤ σ_obs/k`, k ≈ 10, with abs(y) the KF's CURRENT frequency uncertainty (larger in HOLDOVER) | Caleb: a fixed 30 s (`ARM_STALE_S`) is the wrong unit. For pn511 (σ ≈ 150 ns) the rule allows MINUTES in any mode (60 s in HOLDOVER at 30 ppb is 1.8 ns, 1/80 σ), and the binding limit is the SigClock's own wander (~12 ppb hourly). For an ns-class arm it's seconds and tightens in HOLDOVER. ⚠ A 30 s window is close to pn511's ROUTINE processing age, so it can shed good data: check step 2's age p99 |
| radio capture spool | oldest unprocessed capture | 60 s | 300 s | captures arrive every 30 s; a growing backlog means the arms can't keep up |
| bbgld DiskWriter | queue depth / slowest write | 1,000 lines / 30 s | 10,000 lines (50%) | measured growth ≤ 5.4 lines/s [M]: ~31 min to SHED |
| bbgnd peer input | observation age at bbgnd | 30 s | per OBSERVABLE actually used (pn511, the pilots), from that observable's own correction-latency budget | ⚠ the GLOSSARY's 66 s AM / 3.2 s FM are CARRIER-phase figures (Hardy). FM carrier phase is unrecoverable and we use the 19 kHz pilot, so size it per observable, not per carrier class |

**THE FEEDBACK LOOP TO DESIGN OUT (Hardy).** SHED → RECOVERING → leases revoked (RECOVERING is not a lease mode) → the
contobs OUT handover → a measured 6.1 s EXTINT pause → SHED again. Then the standing loop's causal rule (recovery ≤ 3 min
after a revoke, 2 of 3) would STOP contobs for good, for a latency its own revoke caused. **DECIDED in this plan: SHED does
NOT revoke leases by itself.** It sheds work INSIDE bbgld (skips arm sessions, defers surveys, drops stale inputs) and keeps
any lease, until the handover latency is fixed (the usbmon test). Only the existing HOLDOVER path revokes, as now. Step 4
FIRES the loop in a selftest: a constructed SHED with a lease held must not revoke, and must not re-enter SHED.

**The response must never make things worse.** Each threshold action only *removes* work. It allocates nothing, adds
no synchronous disk write on the timing thread, retries nothing, and rate-limits its own logging. A response that
writes a log line per stale sample during a stall is a load amplifier.

## 4. Where to queue, and where not

**The rule: queue only where the data stays valid however late it is processed, and the consumer is bursty by design.
Never queue on the control path.** And every queue is bounded by **both count and age**, exports its depth and the age
of its oldest item, and counts its drops by reason.

| path | queue? | policy when behind |
|---|---|---|
| EXTINT / TIM-TM2 → **servo** (control) | **no** | latest-only. On a backlog, drain the kernel queue to `EAGAIN`, keep the newest valid sample, and **steer only on a sample younger than SHED**. Older samples still go to the log, but are never acted on |
| EXTINT → **log** (record) | yes (DiskWriter, exists) | keep everything; bounded; this is history, and durability matters more than latency |
| IQ captures → **arms** (spool) | yes (files) | already bounded by the disk budget. When the oldest capture is past SHED, **skip** to the newest session, and log the skipped ones as skipped, not lost |
| arm observations → **KF** | small, age-bounded | accept per the per-arm rule in §3; beyond it, drop and count. **Delayed-measurement handling** (Caleb): not worth it for pn511 (≤ 1/80 σ even in HOLDOVER), but worth it for any ns-class arm (a pilot carrier, a future comb-tied arm), where y·a reaches σ inside 30 s in HOLDOVER. The cheap form: a short ring of (t, state, F), with the prediction evaluated at `t_obs` from the nearest stored state; gated per arm on σ_obs, so pn511 pays nothing |
| kernel/USB/serial buffers (not ours) | can't avoid | non-blocking read to `EAGAIN`; stamp `recv_mono` and `queue_remains` on every read; drain on start (PePPAR-Fix) |
| network (bbgnd ← peers, NTRIP) | sockets buffer anyway | read to `EAGAIN`; judge each item by its own `t_obs`, not its arrival |

**Bob's question, "when we're already 10 seconds behind, do we process samples or drop them?", answered per data
class:**
- **Control inputs:** drop all but the newest.
- **Records:** process, off the timing thread.
- **Observations:** process if inside the KF's acceptance window, otherwise drop and count.

The 10-29 events say the same: the DiskWriter queue absorbing a 105 s stall with zero loss was a queue earning its
place; bbgld steering, or staying LOCKED, through a 31 s freeze was the opposite.

## 5. The plan

**Step 1: instrument. No behavior change.** Owner: the lead. BUILT 2026-10-29 on `feature/latency-instrumentation`.
- `src/bbg/latency.py`: per-path log2 histograms (1 ms to ~1048 s; under, over and negative counted apart), the plan's
  provisional WARN/SHED **counted only** (rate-limited log at the 1st/10th/100th/every 1000th), a minute roll, gauges, and
  the **StallDetector** (0.25 s monotonic wake; it records the excess, and also counts **CLOCK_REALTIME steps** against
  MONOTONIC, because every two-clock age below is corrupted by exactly that). Fired selftest, plus a compliant case that
  must pass silently.
- bbgld paths, each recording its own age (the principle above):

  | path | name | clock |
  |---|---|---|
  | TIM-TM2 sample age | `tm2_sample_age` | GPS edge vs REALTIME read |
  | TM2 reader gap, excess over 1 s | `tm2_read_gap_excess` | mono; spans reopens, so a handover pause is seen by the reader itself |
  | tty bytes pending after the read (`queue_remains` as a count) | `tm2_backlog_bytes` | `tm2_stream` now yields `recv_mono` and the FIONREAD count |
  | read to `on_extint` done | `extint_proc` | mono |
  | executive tick gap excess, and its work | `tick_excess`, `tick_work` | mono |
  | arm observation: capture to send / socket and reader / whole pipeline | `arm:<arm>:proc`, `obs:<observer>:transit`, `arm:<arm>:age` | REALTIME, from the arm's `t_obs` and `t` |
  | capture end to bbgld's read of the worker's report | `radio:<name>:report` | REALTIME |
  | DiskWriter enqueue to write, and write duration | `disk_wait`, `disk_write` | mono |
  | an arm's own first-touch paths, reported in its health message as `"lat": {path: age_s}` | `<observer>:<path>` | the arm's |

- **Where the KF consumes it** (Caleb's review): `arm:<arm>:kf` = t_update − t_obs, the acceptance rule's `a`, which a
  reader-side age under-reads exactly when the KF is behind. Beside it, the rule's other two factors are recorded so step 3
  can score `abs(y)·a ≤ σ_obs/k` offline: `arm:<arm>:sigma_ns` per observation, and the gauge `kf:y_sigma_ppb`
  (√P[1][1], the KF's current frequency sd).
- **Each arm's `t_obs` clock**, read from the code 2026-10-29 (so every `arm:*` age is a REALTIME-on-this-host
  difference, and the StallDetector's clock-step count belongs beside it):

  | arm | `t_obs` source | clock |
  |---|---|---|
  | pn511 | `t_sample0(U)` (the worker's callback-timed first sample) + sample index / fs | host REALTIME |
  | signet | the session's `t_session_start` + sample offset / 2.048 MS/s | host REALTIME |
  | ntp | `now − when_s` from ntpq | host REALTIME (the sample's age as ntpd reports it) |
  | extts | none sent: the KF takes it as describing the clock at receipt | (only `transit` is recorded) |

- The minute row also carries `mode`, `edges_per_s` and the loop state (Hardy): `tm2_read_gap_excess` assumes one TM2 a
  second, so a receiver silence reads as a gap, and the row has to show which it was. `tick_excess` subtracts the previous
  tick's work, because the sleep follows the work. And `tm2_sample_age` is partly self-referential in bring-up, where
  chrony steers REALTIME from this same PHC: a read delay still shows, a common offset does not.
- Exported in `/api/state` (`latency`, refreshed once a minute) and as one JSONL row a minute (`latency-<UTC>.jsonl`
  beside the dense EXTINT log), written through the DiskWriter.
- **Wedge alarm (added from the 10-29 NANO1 wedge):** a rising worker reopen count is now LOGGED (1st/10th/100th/every
  1000th) and raises a bbgld-owned health key `radio:<name>:wedge`. NANO1 accrued 3,701 reopens over six hours with neither.
- **Not yet:** the arms' own `lat` reports (pn511's capture age at processing start, extts's event age, ntp's sample
  age), bbgnd's peer reader, the heartbeat field, and `queue_remains` on the bbgad socket (its reader is a buffered file,
  so FIONREAD undercounts; it needs a raw-socket reader). These are step 1b.
- Reviewed by Caleb and Hardy; **DEPLOYED 2026-10-29 on Bob's go** as `deploy/2026-10-29a` (f3eff68): MadHat 13:40:42Z,
  NewHat 13:45:04Z. Logs `/var/lib/bbgld/latency-<UTC>.jsonl`.
- **First reading, MadHat, its first two minutes (contobs stopped) [M]:** TM2 sample age ≤ 64 ms (p99 bound), reader gap
  excess ≤ 27 ms, tty backlog ≤ 1.75 kB, tick excess ≤ 19 ms, stall ≤ 43 ms, no clock steps. But **`disk_wait` crossed its
  30 s WARN on 236 of 309 DiskWriter jobs (max 55.9 s)** with contobs stopped. That's the SD card, congested by bbgld's own
  writes at ~1.5 MB/s, measured from `/proc/diskstats` at 13:39Z. The persistent journal is not the cause: ~8 MB since its
  initial flush, nothing measurable in a 30 s window. The same morning the contobs guard stopped a MadHat segment at 13:34Z
  on a kernel `mmc_rescan` blocked in `__mmc_claim_host` for > 120 s, the signature of 10-16/17.

**Step 2: measure. Two weeks, both hosts.** Owner: the lead; Hardy for the hardware side.
- Natural load, plus an A/B with contobs running and stopped.
- Deliberate stress tests, DEFERRED by Bob 2026-10-29, each scoped with him first (Hardy's refinements):
  - **S1, memory:** boot MadHat with `mem=2G` on the kernel cmdline. That reproduces NewHat's 2 GB budget on the bench,
    without risking FoB1 (remote, Wi-Fi only). It's the same reboot as enabling the memory cgroup, so batch them.
    (Allocating ~6 GB on MadHat's 8 GB would not reproduce a 2 GB event.)
  - **S2, the simplest constructed stall:** in CALIBRATING, SIGSTOP bbgld for 5 s, then 15 s, then SIGCONT. It fires the
    stall detector, the SHED path, and HAT item 6 requirement 2 (zero lost events or rcvTow at 2 × SHED), with no
    memory or disk games. It also decides whether our stalls were IRQ-blocking, which bears on UART vs USB.
  - **S3, SD write load:** a controlled writer (fio at fixed MB/s, then sync storms) on MadHat; plot EXTINT latency
    against Writeback depth, not just "under load".
  - **S4, confounds:** record temperature (TMP117/DS3231) and fan state beside any CPU or memory stress. Load moves the
    crystal (HAT item 2), so a test that also moves phase must not be read as a latency effect on phase.
  - Lease handovers under usbmon (bus 1 and bus 3, plus EXTTS and dmesg).
  - The PN511 arm with and without its memory fix (now deployed; the A/B is historical data).
- Output: a measurement page with each path's distribution (p50, p99, p99.9, max) and every excursion's cause.

**Step 3: set the thresholds from the data.** WARN goes at the healthy p99.9, so it fires rarely and always means
something. SHED is derived from the decision it protects, and the two kinds are kept apart (Caleb, 2026-10-29):
- **Health quantities** (tick gap, sample age, backlog): SHED means "the host stalled". The basis is the healthy
  distribution plus margin, not an error budget.
- **Budget quantities:** the servo's **time since the last valid correction**, derived from the measured XO step/ramp
  against the 20 ns budget; and each arm's acceptance rule `abs(y)·a ≤ σ_obs/k`.
Every threshold gets its derivation written next to it.

**Step 4: build the responses.** WARN first, then SHED, each with fired selftests on constructed stalls (a sleeping
tick, a backlogged fd, an aged spool, a frozen state snapshot) and a predecessor-state check (RULE 2: the response must
not depend on how we got there). Rule: **never an assertion; always a counted, logged, recoverable state.**

**Step 5: watch.** The contobs guard already watches some of this from outside. It should read these exported latencies
instead of re-deriving them from files (its own CSV read took ~40 s in a stall), and bbgnd should show every peer's
latency, so a slow clock is visible from the network.

## 6. Decisions for Bob

1. Adopt the two-threshold shape (WARN = forensics, SHED = drop, drain and leave LOCKED), with the stall detector beside it.
2. Adopt the queue rule: none on the control path; bounded by count and age everywhere else; drops counted by reason.
3. Approve step 1 (instrumentation only) for build and review, with deploy on his go.
4. Step 2's stress tests: **DEFERRED** (Bob, 2026-10-29). He likes S1 (MadHat as NewHat) and S2 (SIGSTOP), but there is a
   lot to clear first. Step 2 starts with natural load only.
5. **HOLD (Bob, 2026-10-29):** do not enable the cgroup memory controller. "We should be avoiding latency due to memory
   pressure rather than inviting it": a `MemoryMax` cap makes the kernel reclaim inside the capped process, which is
   memory-pressure latency by design. Prevention (the PN511 fix, ≥ 4 GB on the HAT, no SD swap) comes first. PSI on the HAT
   image is unaffected (it observes, it does not cap).
6. Confirm the loop decision: SHED keeps leases until the handover latency is fixed.

**Hardware side:** HAT item 6 now carries the latency classes as requirements (Hardy, 2026-10-29):
- every timing measurement latched in hardware at the source (EXTTS, TM2), so latency delays and never alters;
- every link buffers ≥ 2 × SHED of its data rate, accepted by the S2 SIGSTOP test;
- the GNSS link off the dongles' USB, pending usbmon.

**Related:** `bbgld-queued-work` memory (the self-stall detector, DiskWriter windowed max, `t_mono`, max inter-sample
gap); HAT item 6 (node memory and storage); `docs/reference/pre-public-checklist.md` is unrelated.
