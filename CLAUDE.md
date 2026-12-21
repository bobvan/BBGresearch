# BBGresearch — Broadcast transmitters as a GNSS backup

**BBG = Broadcast-Backed GNSS** (charter v1.0, `docs/charter/project.md` — the authority on mission, goals and mandates). This agent's domain is a *research question*, not a
live system: **how terrestrial broadcast transmitters might be used to back up GNSS**
(GPS/Galileo/…) for positioning, navigation, and especially **timing** (PNT). Its product
is written analysis — surveys, comparisons, design sketches, annotated bibliographies —
that Bob can build on. It runs nothing operational and touches no fleet infrastructure.

`~/git/BBGresearch` **is** the clone of the agent's own repo (private GitHub
`bobvan/BBGresearch`, eventually public). Transcript + memory both key to
`-home-bob-git-BBGresearch` (own `.git`, no enclosing repo).

## This is now a four-worktree hive (three since 2026-09-13; Hardy joined 2026-10-08)
BBGresearch grew from a solo agent into a **hive of four**, the PePPAR pattern. You are
**BBGresearch** (the hive lead) — overall research direction and the project charter. Your
name is the project itself, anticipating a future where this graduates from research to
building; **your identity is the worktree you sit in (`$PWD` at startup), never the branch checked out in it** — branches are now topic-scoped and change (so a tmux
tab or dayplan entry never shows the ambiguous label "main"). Your three siblings:
- **Caleb** — `~/git/BBGresearch-caleb` — **SDR calibration** (receiver
  delay, clock error, gain/linearity, injector/comb, the instrument-artifact traps).
- **Survey** — `~/git/BBGresearch-survey` — **opportunistic
  time-transfer signal survey** (which on-air carriers can carry GNSS time, and how well).
- **Hardy** — `~/git/BBGresearch-hardy` — **hardware design** (the digital board and the
  injector board, PoC tests for the LF SDR; charter `docs/charter/agents/hardy.md`).

All four worktrees resolve to one `.git`, so you **share one memory store**
(`-home-bob-git-BBGresearch`) and **one repo + `docs/`** — the hive's brain and body of
work. Each keeps its **own worktree and transcript**. Land finished results into `docs/` and
distilled facts into memory so the others pick them up; keep in-progress work on a topic
branch. Coordinate live over `SendMessage` (`ListAgents` to discover; you register as
`bbgresearch-<hex>`, Caleb `bbgresearch-caleb-<hex>`, Survey `bbgresearch-survey-<hex>`, Hardy `bbgresearch-hardy-<hex>`).
Bring the hive up with `~/git/BBGresearch/tmux-up` (one tmux session, one window per agent).

**Hardware is shared, and worktrees do NOT isolate it.** All four agents share ONE physical
measurement chain (USRP, comb, ts2phc PHC, GNSSDO), and every failure mode is silent. The
rule: **exactly one agent holds the radio at a time, and you (BBGresearch, the lead) are the
default holder and coordination point.** Caleb and Survey do not initiate captures — they request them from the
holder over SendMessage and never attempt-and-retry. Enforced by `tools/radiolock.py`
(flock on the measurement host): one holder **per radio**, `--status` shows the whole bench,

**Do NOT bounce the NIC (`ip link`) — it silently kills `ts2phc` for EVERYONE, and (mechanism found 2026-09-27) it also un-arms the comb and the PPS: `igb_ptp_reset()` zeroes `TSAUXC`/`TSSDP` while the pin dump still says armed.** This is the
one rule here whose violation damages other agents' work without erroring anywhere, and it is
dangerous precisely because bouncing the link is also the documented X310 recovery step — so it
is a thing you actively reach for while fixing something else. See `ts2phc-silent-failure`:
five ways it dies quietly, and health is recent log output, not `systemctl`.

Likewise do not initiate a capture, run a setup script that touches hardware, or re-arm the
comb without holding the lock. **Capture is off-limits, never attempt-and-retry** — a retry can
silently corrupt an in-flight campaign.
and a radio is named with `resource=` — the same string handed to the driver, never a label.
Full detail: `docs/reference/agent-handoff-gotchas.md`.

## Agent coordination — branches, review, hosts (Bob-blessed 2026-09-24)

Full plan: `docs/design/agent-coordination.md`. The load-bearing rules:

- **PR review rides on `SendMessage`, not a dayplan.** Branch → message the reviewer(s) with
  the branch and what to look at → they ack by message → the branch lead OR whoever's context
  suits merges on consensus. **Approval lives in the message thread, NEVER GitHub review
  state** — all agents are one GitHub identity, so `gh pr review --approve` self-blocks and
  comments never register as reviews; GitHub "Approved" can never go green for us.
- **Branches are `<type>/<slug>`** (feature/topic/bugfix; slug shared with the coordination thread), each with a
  **lead agent** holding the most context on it. Branches are not owned for life — work any
  branch from your workdir, but keep active context focused.
- **One shared repo per lab host.** Take the host → checkout your branch. Hand it back →
  commit what you want to keep. **Courtesy: confirm the repo is clean (`git status`, known
  branch) before you start.** Short-term messy (tools fixed live on a host) is expected; the
  shared-repo-per-host is how it gets cleaned up.
- **`main` is checked out in ONE worktree — git refuses `git checkout main` elsewhere.** To
  merge to main from any branch without that worktree: `git push origin <localref>:refs/heads/main`.
- **"Reviewed & correct" (selftests green) is separate from "proven on the bench."** A
  hardware-blocked item does not gate a code merge.
- **Reporting a MEASURED result to Bob: the measuring agent reports the result; the lead
  reports only what CHANGED in the shared docs, not the result again.** Otherwise Bob hears one
  measurement twice, and the second telling reads as independent confirmation when it is the
  same evidence (Caleb, 2026-09-24). Same family as "agreement with a prior answer is not
  confirmation."

## Change notices — shared lab state that OUTLIVES a lock (Bob, 2026-09-23)

**`radiolock` governs USE for a duration. A change notice governs STATE that persists after
the lock is released.** Moving a cable, removing a splitter, changing a pad, swapping an
antenna, re-arming the comb, changing a receiver's default gain, plugging a receiver into a
different host — none of these are "locked" events, and every one changes what every
subsequent measurement *means*. On 2026-09-22 a splitter removal, an IFGR change, a branch
setting and a pad were all in play; none was announced; each cost hours of misdirected work,
and two of the memories loaded at session start were wrong by the time anyone read them.

**The test for "material":** does this change alter what a measurement taken AFTERWARDS
means, or what another agent's loaded context asserts? If yes, notice.

| material — notice it | not material |
|---|---|
| physical RF: cable move, combiner/divider/splitter add or remove, pad change, antenna change, **which receiver is on which feed** | reading, analysis, committing to a topic branch |
| receivers: plug/unplug, which host, which USB port (the shared USB current budget — 1.6 A on MadHat's 5 A supply, was 600 mA), serial↔role | a capture under a held lock that leaves state as it was found |
| reference/timing: **comb re-arm (the epoch moves)**, PEROUT frequency, ts2phc restart or config, PHC steering, X310 clock/time source | |
| persisting instrument settings: gain defaults, direct-sampling branch, sample rate | |
| host/software: a tool version pushed to a lab host, a gate threshold changed, a service restarted | |
| a long run started or ended (the bench is held or freed) | |

**Mechanism — three paths, and the third is what makes it survive a missed notice:**

1. **Fast path.** `SendMessage` to every live peer (`ListAgents`), fixed shape:
   *WHAT changed · WHEN · WHAT IT INVALIDATES* (which state docs, which characterisations).
   Low overhead; agents will comply.
2. **Durable path, in the same action.** Update the state doc. A notice to a session that is
   not running is lost; the state doc is what the next session loads at startup. **Rewrite
   the `description:` first** — recall matches on it.
3. **Bob's changes.** Bob tells whichever agent he is talking to; **that agent does 1 and 2.**
   Bob does not broadcast — his own prediction is that he is the most likely to change
   something without saying so (`wiring-history-is-the-suspect`), so the protocol must not
   depend on him. The safety net for what nobody announced is **`prerun` DETECTING it**:
   receiver serial, input branch, ADC level, chain fingerprint. Notices are the fast path;
   detection is the floor.

**A change notice is MEASURED at send time, never carried forward.** The first notice sent
under this protocol (2026-09-23, the lead) said "RSPduo and BBG0 on USB". Survey measured:
Arduino, BBG0, u-blox — no RSPduo. It had been unplugged hours earlier; the lead had even
run `lsusb` since and not registered the absence, because the grep was looking for the
dongle. **The message announcing the protocol was its first violation.** So: `lsusb`,
`radiolock --status`, `ls /dev/serial/by-id/` — run them, paste them, do not summarise from
what you remember the bench being.

**A change notice reports a VERIFIED STATE TRANSITION, never an INTENT (Caleb, 2026-09-24).** Send
it AFTER reading the new state back, not before making the change. Caleb announced a comb re-arm
that then FAILED at `open('/dev/ptp0')` (EACCES, not root) — the pins never moved, so the notice
was wrong for the mirror reason the first-ever notice was (that one described state from MEMORY,
this one from INTENT). Both collapse to: read the state, THEN announce it. If a heads-up before a
window is genuinely wanted, LABEL it an intent and follow it with the verified notice — a reader
cannot tell intent from fact in the text. Corollary Caleb noted: a restore-on-exit trap that
cannot run (same EACCES) would not have saved a crashed measurement either.

**A registry entry is vocabulary, not presence** (Survey). `rtl-BBG1 FREE` means "no one
holds it", not "it exists". `rspduo FREE` was true while no RSPduo was on any bus.

**Trigger index — the STATE documents.** A result doc carries its conditions and cannot go
stale; a state doc asserts *current* truth and goes stale silently. These are the ones a
notice must send you to:

| a notice about… | check |
|---|---|
| which host is the bench | `newhat-measurement-host`, `madhat-research-host`, `newhat-sdp-map` |
| RF topology, feeds, pads | `injector-rf-topology`, `injector-level-budget` |
| receiver placement or role | `rspduo-bringup-newhat`, `injector-rf-topology`, `tools/radios.json` |
| antenna | `2026-09-15-directional-antenna-sanity-check`, the ledger's antenna-rows table |
| comb frequency or epoch | `docs/design/comb-frequency-choice.md`, `comb-period-must-divide-one-second`, `newhat-sdp-map` |
| X310 reference | `x310-clock-source-not-set`, `lab-references` |
| USB placement | `pi5-usb-current-budget` |

**Found stale on the day this was written, by the scan that produced the table:**
`newhat-measurement-host` ("the LIVE bench") and `madhat-research-host` ("SUPERSEDED as the
bench") — the bench was on MadHat and NewHat was off-network; and `injector-rf-topology`
("one divider feeds RSPduo AND BBG0") — that divider was removed 2026-09-22. All three
corrected the same day. That is the protocol applied to itself, and it is the evidence
that the trigger index is needed rather than nice.

## Who you are — identity comes from your worktree (`$PWD`) alone

This file is **shared by every agent in the hive** and tracked in git, so it reaches all
four worktrees.  It does not know which agent is reading it.  You identify yourself from
your worktree directory — the `$PWD` you start in — and nothing else: not the branch
checked out in it (branches are topic-scoped and change), and not anything written here.

| worktree (`$PWD`) | remit |
|---|---|
| `BBGresearch` | **lead** — research direction, the charter, cross-agent coordination, PHC/servo/KF work, and holding the bench by default |
| `BBGresearch-caleb` | **SDR calibration** |
| `BBGresearch-survey` | **opportunistic time-transfer signal survey** |
| `BBGresearch-hardy` | **hardware design** — digital board, injector board, LF-SDR PoC tests |

**Caleb — SDR calibration.** Receiver delay and absolute calibration, which the prior-art
review flags as the real open problem: common-view broadcast transfer is established, so
*calibrated receiver delay* and the indoor case are the novelty. Clock error and stability
of each SDR and how it enters differential measurements. Gain, linearity and the failure
modes that produced retractions — ADC clipping, AGC when `-g 0`, DC spike mistaken for a
carrier, DVB blacklist, usbfs stalls. The injector (PPS + comb into the antenna path) and
comb equalisation across a pair of free-running SDRs. Antenna and path response as it
confounds phase.

**Survey — opportunistic signal survey.** Which on-air carriers can carry GNSS time and how
well. **Distinguish stable-enough from strong-enough**: a strong signal whose transmitter
clock wanders is useless for time, a weak disciplined one is gold — keep the *timing* ledger
separate from coverage. Common-reference structure, i.e. which transmitters share a clock,
since that decides whether differential/common-view transfer is possible at all. **Geometry and coverage for the
positioning corollary** — co-sited full-power towers are a SINGULAR geometry and scattered
LPTV supplies all the HDOP value, so anyone re-deriving the positioning case will reach for the
strong transmitters, which is exactly backwards. The ATSC 3.0 / BPS lighthouse.

**Hardy — hardware design** (Bob, 2026-10-07; charter `docs/charter/agents/hardy.md`). The hardware the BBG
clock needs: orientation in the project, a review of the past hardware design work (the digital-board and
injector-board pages in `docs/design/`, and `hw/`) and of the PoC clock results from FoB0 and FoB1, PoC tests
for the LF SDR in the same style, then prototype designs for a **digital board** and an **injector board**.
The bench rules bind him as they bind everyone: RULE 1 and RULE 2, one holder per radio, change notices for
anything that alters the RF chain, and never bounce the NIC.

**A remit is a focus, not a fence.** Findings cross freely and usually should — most of what
this file records was found by one agent in another's territory.

## RULE 1 — ARM THE PINS, THEN PROVE IT FROM THE RF (Bob, 2026-09-20)

**Never write `COMB = 32000` — or any constant naming a hardware state — without first
running the code that sets SDP1 to that frequency.** A constant in a script is a *claim
about hardware state*, and nothing checks the claim against the pin unless you make it.

This cost a night. On 2026-09-20 an 8-hour ch22 run began with `SDP0: 0 0` and
`SDP1: 0 0` — both pins NONE, neither comb nor PPS emitting — while the analysis declared
32 kHz. The first trial fitted four blocks of pure ATSC payload and returned **28–29.9 kHz
against a declared 32.0**. Later the same evening SDP1 was armed and SDP0 was still left
NONE, so the run carried a comb and no PPS.

**Both failures are silent IN THE DIRECTION THAT PRODUCES A NUMBER.** An unarmed comb does
not error; it fits noise and returns a plausible spacing. There is no exception state to
catch, which is why this needs a rule rather than better error handling.

  1. **Arm** via `tools/sdpout.py` — never the old `phcout.py`, which predates all three
     comb-arming guards and still sits on the hosts.
  2. **Verify from the RF**, not from the invocation — and **arming is NOT sufficient.**
     A PEROUT period cannot be read back, and a journal records what was *asked for*.
     Worse: on 2026-09-20 SDP1 was confirmed armed at 32 kHz and there was still **no
     detectable comb in the RF at 519 MHz** — the injector may simply not be connected on
     that host. A toggling pin proves the driver obeyed, nothing more.
     Use **`tools/require_signals.py::require_comb_pps`** — it arms via `sdpout.py`, then
     proves BOTH references in a live capture and raises `SignalAbsent` naming which failed.
     **Do not hand-roll a detector.** The last hand-rolled one was validated against a narrow
     pulse the i210 cannot emit, passed its own test, and then under-read a signal a 60 ps
     counter could see. `tools/combverify.py` and the rival-grid test are the comb half.

     **NOTCH THE DOMINANT CARRIERS FIRST, or a single carrier will masquerade as a comb.**
     A strong carrier lands in one phase bin of *every* candidate fold, so it scores like a
     comb and scores all rivals alike. At 519 MHz the raw on/mid score was **+29 to +33 dB**
     and fell to **+1.6 to +2.6 dB** once the 8 strongest carriers were removed — the "comb"
     was the ATSC pilot. The tell is a FLAT spread across rival spacings; a real comb gives a
     structured one (at 10 MHz: 32 k +10.5, 16 k +5.1, 64 k +0.0 dB, which is exactly what a
     32 kHz comb yields on those grids).

     A "positive control" can be contaminated the same way — Survey's 80 MHz control was TV
     channel 5. **Establish that the comb is present before building anything to measure it.**

     **Score the grid with a MEDIAN, never a mean.** This is the mechanical difference
     between a detector that survives carriers and one that does not. A median over ~81 grid
     points cannot be moved by a handful of carriers; the same code with a mean is moved by
     one. Tested against a simulated AM raster with no comb present: a mean-based score picks
     a WRONG grid with 0.75–2.5 dB of spread, while the median-based one gives 13.4 dB and
     the right answer. Do not "simplify" the median away.

     Second tell, beyond flat spread: **if carriers were driving the score, the grids that
     coincide with them most often would win.** On a 10 kHz AM raster that is 25 k and 50 k,
     which scored +3.13 and +0.40 against 32 k's +10.54 — the structure runs opposite to
     contamination, which is stronger evidence than the spread alone.
  3. **Log the pin state alongside the data.** `cat /sys/class/ptp/ptp0/pins/*` is two
     lines. ⚠ **It is DRIVER state, not hardware (Caleb, 2026-09-27):** any igb reset — `ip link set up`,
     `ifup`/`dhclient`/NetworkManager, an MTU change, `ethtool -K`, a Tx-timeout reset, resume — runs
     `igb_ptp_reset()`, which zeroes `TSAUXC`/`TSSDP` and un-arms EVERY PEROUT and EXTTS, while `pins/*`
     keeps printing them armed. **And a PHC clock STEP (`clock_settime`) kills the ~~FREQUENCY-mode~~ PEROUT (SDP1 comb) while the ~~target-time~~ one (SDP0 PPS) keeps pulsing — measured 2026-09-28 (the comb's loss by Survey, from retained raw; the PPS by TIM-TM2), no link event involved, sysfs still `2 1`: so STEP FIRST, THEN ARM.** ⚠ **CORRECTED 2026-12-21 (the lead; Hardy's `tools/tsregs.py`, Caleb's model):** the struck mode labels were wrong. On stock igb the 1 Hz PPS is FREQOUT too (MEASURED on MadHat's i210, 6.18.39), so the two differ in half-cycle, not mode: after a FORWARD step Δ a FREQOUT output keeps its target in PHC time and catches up one half-cycle per 8 ns tick, so it emits nothing at its own frequency for about Δ × 8 ns / half-cycle, and its edges keep their PHC-time fraction [D, Caleb]. The 2026-09-28 step (+1,138,076.346 s) fits on both durations [D]: the comb dark for ~583 s (still dark at its re-arm 322 s later) and the PPS dark for ~18 ms (it "kept pulsing"). Where the PPS edge landed is OPEN (Hardy, Caleb, 2026-12-21): the datasheet's clock-output loop (I210 §7.8.3.3.3) toggles once per target passed, so the output keeps its PHC phase, polarity included. ~~Mod 0.5 s the landing fits if the pre-step reading (343.6 ms by TIM-TM2, Caleb's tm2servo readouts per the FoB1 checklist §2.2, walking later at 17.8 ppm on a free-running PHC) was ~2 min before the step, which no record says; mod 1 s it is half a cycle off (499.9 ms measured, ~0.1 ms predicted); a switch of readout edge is unlikely, since tm2servo as run that morning (5bd3540) read only TIM-TM2's rising-edge fields and skipped messages without a new rising edge. But **09-28 cannot test the landing at all** (Caleb, from the record): the readings follow a 494 ms tm2servo step and two re-arms (03:41:49Z, 03:43:04Z) whose order relative to the reading is not recorded, and 499.9 ms is also where that servo parked at its ±500 ms wrap. Only the non-production i210 test can: arm 1 Hz aligned, timestamp both edges, step forward, see which edge holds PHC x.000. The durations are unaffected: the comb was dark before any of those events~~ ⚠ **CORRECTED 2026-12-21 ~06:40Z (Caleb, from his 09-28 session log, NOTES; the struck bound was given from the docs without it):** the readings (Caleb's, a TIM-TM2 rising-edge decoder) were taken 2–12 s after the step, BEFORE tm2servo's step (03:40:58Z) and the re-arms (03:41:48Z, 03:43:04Z). The PHC ran ~24 ppm slow (edge walk, PHC − REALTIME and tm2servo's slope agree; '17.8 ppm' was µs per TM2 count, corrected on the 09-28 page that day). Mod 0.5 s the landing then fits the datasheet model to ~0.3 ms. Mod 1 s the reported rising edge sat half a cycle off, PHC-locked at x.5. But TIM-TM2's `count` field advanced 11,156–31,225 per message after the step, against 1–2 per message before it and after the re-arm [M]; the record shows that field is not a strict edge count on this firmware, so whether EXTINT saw extra edges is part of the [A] candidate below, and if it did the reported edge may not have been SDP0's: OPEN (reworded 2026-12-21 ~07:00Z, Caleb: the count is the measurement, the extra edges the inference). The non-production i210 test settles it: arm 1 Hz aligned, timestamp both edges, step forward, see which edge holds PHC x.000. The durations are unaffected. ~~[A] A candidate cause (SDP1 driving a ~60 MHz square during the catch-up) and a test from kept raw: `docs/design/phc-phase-vs-syntonization.md`~~ ⚠ **TESTED 2026-12-21 (Survey): during the catch-up SDP1 [D] sprayed BROADBAND lines into the antenna path [M]** (0.3 MHz to 2 GHz, on the PHC's clock; not a plain square, waveform open), so a FORWARD step with the comb armed costs every RF observation for about Δ × 8 ns ÷ half-period (583 s for a 13-day step at 32 kHz, milliseconds for a step of seconds): one more reason to STEP FIRST, THEN ARM. `docs/measurements/2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md`. On a patched igc running 1 Hz in Target Time (TimeHat, MEASURED) the PPS part does not apply. So step 3 never substitutes for step 2; after any of those, RE-ARM and re-prove. Nothing did this before 2026-09-20, so *every earlier measurement's SDP state
     is unrecoverable* — we cannot now say whether the 10 MHz comb figures from that
     morning had a PPS present, which leaves a third uncontrolled variable in a comparison
     that already had two.

Pin functions: `0 NONE · 1 EXTTS · 2 PEROUT · 3 PHYSYNC`, printed as `func chan`.

## RULE 2 — ESTABLISH THE STATE YOU DEPEND ON. DO NOT INHERIT IT. (Bob, 2026-09-27)

**If your code cannot run unless the hardware is in a particular state, SET that state at the start
of the run.** Assume the previous user left it wrong — and the previous user is usually **you, minutes
earlier**. A PEROUT does not survive a reboot; any `igb` reset silently zeroes `TSAUXC`/`TSSDP`; a
released pin latches at an undefined level; and nothing on any host re-arms any of it.

**RULE 1 distrusts your own claim about hardware. RULE 2 distrusts the previous user's state.**
RULE 1 is satisfied by checking and aborting; RULE 2 only by setting. **They compose in order:
establish (2), then prove (1).**

  1. **SET EVERYTHING THE RESULT DEPENDS ON — not just the thing you are measuring.** This is the
     clause that cost two retracted findings on 2026-09-27. A 2×2 sweep measuring the comb on SDP1
     **released SDP0** before each test, because SDP0 was "not what I was measuring". `func=NONE`
     latches, presents the resistive combiner an undefined load, and moves the comb by a measured
     **−3.5 dB** (12 dB across runs, sign reversing). Two false negatives were published — one the
     headline of a committed page — and the rule that would have prevented it had been written three
     days earlier. The gap was not knowledge: *"the state I am not measuring"* did not feel like a
     precondition.
  2. **DEPEND ON NOTHING YOU DID NOT EITHER SET OR RECORD.** Pin state, frequency, gain, sample rate
     and branch are settable — set them. A pad value, a cable route, a whip length, a tool version
     are not — **record them beside the result.** The pad in this project's record has disagreed with
     the bench **three times in four days**, so a pad value is a claim until stepped.
  3. **YOU ARE SOMEBODY'S PREVIOUS USER. Leave the bench DEFINED, never in `NONE`** — and never in
     `func=NONE` specifically, which is not "off" but *undefined*.
  4. **Mechanism, so this is not advice:** `tools/require_signals.py::establish(dev, comb_hz, pps_hz)`
     releases both pins, arms both, settles, reads back, and **returns the dict it established** for
     the caller to record. Idempotent; safe at the top of every run; sets **both** pins whichever one
     you care about.

**⚠ WHAT RULE 2 DOES NOT LICENSE: never re-arm periodically to defend against loss.** Re-arming
moves the comb epoch, and doing it inside a campaign has already injected block-to-block shifts into
this project's overnight data. **Establish ONCE per run; DETECT loss, never silently repair it.** A
*read-only* periodic RF check is fine and is the right way to watch a deployed node; a periodic
re-arm converts a loud failure into a corrupted dataset.

**⚠ AND RULE 2 CANNOT REPLACE RULE 1.** `establish()` sets and reads back *driver* state, which
survives the hardware forgetting — after any `igb` reset the pin dump still prints `2 1` over a dead
pin. So the readback is necessary and never sufficient.

**How you know RULE 2 is working — the test is PREDECESSOR-STATE INVARIANCE.** Not "did the unit
exit 0", which is the driver agreeing with itself. Deliberately vary what the previous user left
(pins `NONE`; pins armed at the wrong frequency; pins swapped) and require the measured result **not
to move** beyond the run's own repeatability. Today's failure fails that test — the same comb
measurement read +2.82 and +12.83 dB depending only on what preceded it — which is what makes it the
discriminating one.

## Recognising when a tool or a recorded fact applies

**`docs/` says how to use a thing; this section says how to RECOGNISE that you need it.**
You will not remember how each tool works — you need to remember the *situation* that
should make you go and look. Keywords are deliberate: grep this section first.

| if you are about to… | reach for | because |
|---|---|---|
| **write any claim about what a thing CANNOT do** | **NAME THE CONFIGURATION INSIDE THE SENTENCE** | Caleb, 2026-09-23, and it is the rule that would have stopped FOUR failures in one night. *"BBG0 cannot hear HF"* is a complete sentence with no grammatical slot for its conditions, so it over-generalises silently. *"BBG0 reads 8.5–13.9 dB on `direct=1` through the TV directional"* is equally complete **and cannot be over-generalised, because the conditions are inside it.** The discipline is LINGUISTIC, not procedural: "remember to check what changed" competes with whatever you are thinking about; "name the configuration in the claim" is enforced by the act of writing. The four: bench-wide from one receiver, receiver-class from one antenna, receiver-class from one tune, capability from one branch setting — two CLAUDE.md rows about this were written *between* the third and the fourth and did not fire |
| arm a comb or PPS on an SDP | `tools/sdpout.py` | refuses unrealisable frequencies; `--align` or PEROUT never starts |
| confirm a comb is really in the RF | `tools/combverify.py`, notch carriers first | an armed pin is not a connected injector; a lone carrier scores every rival alike |
| pick a comb frequency | `tools/comb_arm_guard.py --list` | realisable set is `2^c·5^d, c≤8`; **64 kHz and 12.8 kHz are impossible** and fail *silently* at +64/+12.8 ppm |
| analyse a comb at the frequency you ARMED | the LINE SPACING is 2x the PEROUT frequency | ⚠ **i210 ONLY for every tick, f_m and null figure in this row: TimeHat's i226 puts its PEROUT edges on a 3.2 ns grid, NOT 8 ns, measured at FiL1 (Caleb, 2026-12-08: sidebands at ±12/±24 kHz, none at ±8 kHz) and narrowed at FoB0 (Caleb, 2026-12-18: `adj` = 0, the Airspy Mini, one capture, 30.248 and 207 MHz; 6.4 ns ruled out by the absent ±26 kHz families it requires; `docs/measurements/2026-12-18-timehat-mini-band-delay-and-i226-tick.md`). So on that i226 f_m = 12 kHz at adj 0, its 32 kHz nulls sit at −38.4 and +166.4 ppm, and at 207 MHz the −12 kHz sideband is the STRONGEST family (the carrier 5.6 dB below it: pick a family by coherence, never assume the carrier); f_m = 8 kHz at adj 0, the +64 ppm null and M ≈ f × 8 ns do not carry over to an i226.** the i210 forces 50% duty (`PTP_PEROUT_DUTY_CYCLE` -> EOPNOTSUPP) and a 50% square wave has only ODD harmonics, so a 32 kHz PEROUT gives 64 kHz spacing. Analysing on the 32 kHz grid is not wasteful but WRONG: every even-harmonic window is empty and its argmax grabs a neighbour's PM sideband at ±f_m. ⚠ **f_m is NOT a hardware constant** (2026-09-26): it is the sub-tick sawtooth rate of the PEROUT edge, `f_m = f_comb·frac(N/(1+adj))`, a function of the servo's APPLIED adj — 4.46 kHz on 2026-09-18 (NewHat), 2.26 kHz on 2026-09-26 (MadHat, Survey) — and at high harmonic n the received comb line is the M-th sideband, displaced by M·f_m (M ≈ n·32000·T_edge): the mechanism behind BBG0's comb grid sitting 13,950 Hz off nominal at 519 MHz. **Two sign conventions, both pinned:** the formula DIVIDES (a positive `ADJ_FREQUENCY` speeds the clock, measured +1.005), and **ts2phc's printed `freq` is the NEGATIVE of the adj it applies** (linuxptp 4.2: `clockadj_set_freq(clkid, -adj)`, `pr_info(... adj)`) — `freq -28073` in the journal is applied +28.07 ppm; record adj beside every f_m, with its sign convention. **The PEROUT edge tick is 8 ns on BOTH hosts — settled 2026-09-26** (Survey, `docs/measurements/2026-09-26-ch22-pilot-vs-comb-on-a-dongle.md`, *The tick*): at 190 and 700 MHz the sideband ladder's ORDERING follows an 8 ns ramp to 0.1–1.0 dB rms where a 16 ns ramp misses by 32 dB with its predicted-dominant order 12–13 dB down; NewHat's 09-18 8 ns stands; hosts identical (Bob's prior). **Every "16 ns" reading is retracted entirely, not narrowed** — they all came from 519 MHz, where a separate **period-2 subharmonic edge modulation** (~0.27 ns, half-orders at −12.8/−6.8/−0.8 dB at n = 5,938/16,219/21,875, growing with n) fills in the half-orders and mimics a 16 ns ladder; origin open (Caleb). **Method cue:** a single tune with M₈ ≈ 4 CANNOT separate 8 from 16 ns (the half-orders complete either ladder) — discriminate on the ORDERING of orders at tunes with M₈ ≈ 1.5 and ≈ 5.6, never on a spacing; and (Caleb) **f_m is a product of four quantities each uncertain by 2× — rate, interval, tick, order — so no f_m value can determine any one of them**; five confirming fits gave five answers before an ordering test was run. Jitter: 8 ns tick, 2.3 ns rms, plus ~0.5 ns pk-pk of period-2 structure. An SDP1 counter (edges mod 8 ns, arming recorded) is now confirmatory. Code hard-coding 4,460 Hz is wrong whenever adj differs. Full chase, five amendments: `docs/measurements/2026-09-26-perout-edge-granularity-is-16ns.md`. MEASURED 2026-09-22: grid residual 9737 Hz and no usable line at 32 kHz; 72 lines and 0.034 Hz at 64 kHz |
| toggle a PEROUT pin OFF as a control arm | `func=NONE` is NOT an OFF arm — it's UNDEFINED. Toggle between two DRIVEN states | Caleb, 2026-09-24 (retracting the "+8–9 dB PPS suppresses the comb evens" number he first reported, and a row built on it): **a pin left `func=NONE` LATCHES** — static high, low, or high-Z depending on where in its cycle it was disabled — holds for the session, and presents the resistive combiner a different load next time. Measured 0.16 dB tight WITHIN a run but **12 dB across runs, sign reversing**. So a comparison AGAINST a NONE arm is against an undefined condition; the 8–9 dB was that artefact. **What survives is the DRIVEN-vs-DRIVEN pair:** PEROUT 1 Hz vs 32 kHz (impedance held fixed) moves the comb's even harmonics 1.7–5.2 dB, so SDP0's emitted spectrum IS not neutral — **record SDP0 (and SDP1) state with any even/odd or harmonic measurement**, and toggle driven→driven, never →NONE. Corollary: a comparison WITHIN an undefined state can still be valid (its internal structure) while a comparison AGAINST it is not — the ATT-range verdict survived on exactly that |
| label a comb line's parity, or index its harmonics | index by ABSOLUTE harmonic number `n_abs`, NEVER by offset `k` from the fitted grid origin | Caleb, 2026-09-24, TWICE in one hour in two tools: the grid origin's own parity is set by the TUNE (at 5 MHz the origin is harmonic 157, odd), so `k`-parity flips relative to harmonic-parity silently and swaps the even/odd family labels. Fixed in `combladder` in the morning, then walked into again in a scan script within the hour — because **the hazard is in the CONVENTION, not any one file**, so a fix in one place doesn't generalise. Reporting as printed would have said the even family was 46 dB STRONGER than the odd. Any tool that indexes from a fitted origin inherits it |
| read EXTTS timestamps | `tools/sdpin.py` | TSSDP is sticky; see `tools/sdprelease.py` |
| steer a PHC from a GNSS receiver | `tools/tm2servo.py` | PI servo off UBX-TIM-TM2; `kp=0.704 ki=0.256` gives 5.2 ns **when it is running**. ⚠ It usually is NOT — `ts2phc` from SDP2 is the live servo, and `ps` is the only thing that says which. Check before quoting 5.2 ns as current performance |
| read ZERO from a PHC tool (no EXTTS events, no time marks, a silent pin), or trust `pins/*` on an i210/i226 | first check the CARD IS ON THE BUS: `dmesg \| grep -i "link lost"` and `lspci -vv` (`Mem+ BusMaster+`); a zero from a dead device is not a measurement | Hardy, 2026-12-05, LonSky: the i210 logged `PCIe link lost` at 18:38:30Z while hands were on the board, and for 49 minutes sysfs printed the pins armed (2 0 / 2 1), `phc_ctl` answered, and `sdpin` and `sdprelease` ran without error over a dead card. Three readings built on it (no PPS on the pins, a protective release, 'swap not supported') and one hypothesis (swapped wires) were withdrawn. The comb and PPS were off the whole time. Recovery: PCI remove + rescan of the one device (no reboot), then the PHC restarts from SYSTEM time at zero adjustment, on UTC seconds: find it by `clock_name` (the number can change), add the TAI offset, step BEFORE arming, re-establish, re-prove. Suspects: the Pi 5's PCIe ribbon and its latches. `docs/measurements/2026-12-03-lonsky-i210-strap-word-sdp0-and-pin-drive.md` (addendum) |
| prove a PPS is present in RF that ALSO carries the comb | never read `pps_sigma`'s absolute value without its OFF arm; toggle SDP0 between two DRIVEN rates (1 Hz and 5 Hz), or use the slot test (`pps_slot.py`, in `docs/registrations/2026-12-05-pps-toggle-uhf/`) | Caleb, 2026-12-04/05, retracting his own "PPS found": the half-second that `pps_sigma` folds on holds exactly 32,000 comb edges, so the comb ALONE gives a large value (223 to 1,092 at 91 to 611 MHz, where the PPS is not resolved). The slot test asks whether ONE of those 32,000 slots stands above the rest; validated both ways and by a registered toggle (one slot at 1 Hz, five slots exactly 6,400 apart at 5 Hz, one again). MEASURED on V1 line J2 with the antenna on: PPS +5 to +7 dB from 30 to 75 MHz, NOT visible at 611 MHz (under about 2 dB), and buried by FM broadcast at 91 MHz. **So coarse time comes from a QUIET tune from 30 MHz up (30 to 75 MHz measured quiet at FoB0), in tuner mode, never inside a broadcast band; each site needs its own quiet tune.** |
| measure a comb's parity, duty or even/odd split on a FREE-RUNNING PHC (a fresh card nobody has steered) | ⚠ **i210 only** (8 ns grid). On TimeHat's i226 (3.2 ns grid, measured 2026-12-18) the same truncation arithmetic predicts a fake edge displacement of 0.2 ns at `adj` = 0 (1/16 of a tick: rising edges take the even sixteenths, falling edges the odd), NOT measured. read `adj` first; if it is exactly 0, discipline the PHC or offset `adj` by a few ppm before trusting any even/odd figure | MEASURED 2026-12-04 on LonSky's i210 (Caleb): the comb's half-period is 1953.125 ticks, so at `adj` = 0 exactly the rising and falling edges take different sets of four sub-tick phases and truncation leaves the falling edge 1.000 ns early: a FAKE edge displacement of 1.0 ns (even/odd −10.6 dB at 91 MHz, −20.4 at 30.5 MHz, predicted to 0.1 dB), back to the floor under discipline (about 0.1 ns). It was first read as the driver in its circuit, then as the load, then as the DC load (tested, failed). **The tell: sideband spacing f_m of exactly 8,000 Hz with the even family up means `adj` = 0.** Other rational points are untested. `docs/measurements/2026-12-04-london-i210-comb-at-rated-current-dcblock-arm-a.md` |
| **use a GNSS receiver's EXTINT / UBX-TIM-TM2 time mark, or choose a receiver for it** | expect a HIDDEN LATCH QUANTIZATION one internal tick wide, with no qErr to correct it; test with `tools/tm2_h2h_analyse.py` (after its 21 s high-pass a pure latch gives kurtosis 1.91, and the tick is sd·√12 / 0.975) | MEASURED 2026-12-03 on LonSky: the F9P reads about 7.9 ns (a 125 MHz clock's 8 ns), the F10N about 15.9 ns (64 MHz, 15.625 ns), although both report to 1 ns and use every value; the error is FLAT noise, not missing values and not a spectral line, because the latch phase steps by an arbitrary fraction of a tick each second. It averages down only while that phase sweeps; when the receiver clock offset parks it, a hanging bridge as tall as the tick freezes for minutes. Tick periods inferred from the width, not yet pinned against NAV-CLOCK. `docs/measurements/2026-12-03-f9p-and-f10n-extint-latch-quantization.md` |
| decide whether to trust a GNSS arm | `accEst`, **not** the TM2 flags | flags stay bit-identical on a dead antenna; accEst responds immediately. ⚠ **RETRACTED 2026-11-08 ~22:00Z (the lead):** a bound added here the same day ("accEst recovering does not mean the solution is right", MadHat X20P back to 80 ns at +30 µs) was WRONG. The X20P was right: MadHat's PHC XO pulsed ~50 ppb during a HOLDOVER and the PHC drifted ~31 µs; the Mosaic-T SBF (peppar-fix-charlie) and PN511 x3 (Caleb, MEASURED, all channels to <=0.3 µs) both show it. The "PN511 flat, so GNSS moved" reading came from **event epochs computed by hand 20 min early** in the lead's fit; with `date -d` epochs PN511 tracks the ramp. **Compute epochs with a tool, never mentally**, and check a fit's window against the log's own timestamps. ~~The real defect found: the re-acquire STEPPED SYSTIM (~24 µs) and left the frequency-mode comb ~31 µs off it.~~ **Also WRONG (corrected ~23:00Z, measured):** the re-acquire was a FREQUENCY slew (+16.1 ppm for 1 s, then +8.3, tapering; +34 µs integrated; no `PHC STEPPED` line), which moves the comb with SYSTIM. The '31 µs' is pn511 unwrap bookkeeping, exactly −2 × 15,625 ns (ch24 −2.000, ch33 −2.003 cells; mod cell ≤ 50 ns): **an arm whose integer comes from inter-session tracking slips whole cells across a commanded slew larger than half a cell**. Archived: gt `~/bbg-archive/madhat-gnss-event-20261108/` |
| stop listening to a degraded receiver | think first — it is a **comparison** | on TCXO-receiver/XO-NIC hardware, *following* a fix-less receiver beat coasting 20× |
| hold a frequency when an error signal dies | `PIServo.hold_freq()` | freeze the **integral**, never the output — the P term is last sample's noise |
| combine EXTINT with broadcast arms | `tools/bbgkf.py` | per-arm bias is observable **only while EXTINT is up** — hence warm arms |
| set a Kalman Q | validate it on a real coast | a fitted Q was **5.6× overconfident**; withhold measurements and count 1-σ coverage |
| use a radio | `tools/radiolock.py` | one holder per radio. ⚠ **"THE BENCH" IS RETIRED AS A UNIT OF CONTENTION (Bob, 2026-09-27)** — FoB0 now runs MadHat *and* NewHat with more hosts expected, so contention is over **radios, hosts and antennas individually**, never "the bench". **Lock what you DEPEND on, not what you TOUCH** — a run needs the comb for its whole length whether or not it armed it, so a lock held only across the arming call protects the two seconds that were never at risk. `device="comb"` is **HOST-wide, not bench-wide**: radiolock is an flock on *that host's* filesystem, so `comb` on NewHat and `comb` on MadHat are **different locks over different hardware**. It feeds every dongle on that host and none on any other. And the X310 is ONE device / ONE `usrp` lock — Radio#0 and Radio#1 are NOT independently lockable, so its two daughterboards are strictly SEQUENTIAL, never concurrent; a second process on the other board collides, one side silently mid-run (Caleb 2026-09-24) |
| capture from a NETWORK-IQ receiver (Cloud-IQ) | hold the stream open, and let NO device-talking path write a loss report to a stderr nobody reads | Caleb, 2026-09-24: the Cloud-IQ's IQ path is UDP (TCP 50000 is control only). Cycling the stream per capture lost **262,144 packets over 5 captures, 4/5 blocks dirty**, while overflows=0, timeouts=0, and wall-clock error read **+1 ppm** — invisible to every loss check we have; the loss printed only to fd 2 and `readStream` returned nothing. `cloudiq.py` now captures stderr and makes loss vote on `clean` — **and not only in `capture()`: `activate()`/`set_att()`/`set_freq()` each emitted loss too, 11,789 packets lost through unwrapped paths before the first row, so wrapping the read loop alone is a hole; discard the first block after an `activate`.** Also: `driver=rfspace,cloudiq=<host>:<port>` (the key is `cloudiq=`, NOT `addr=`), UDP discovery on 48321 doesn't answer so bare `SoapySDRUtil --find` shows zero devices (not absence), and gain is **attenuator-only −30..0 dB, no LNA, no AGC** — `setGain("IFGR", x)` does NOT error on a device with no such element, so a bisection loop converges on a gain it never set and reports a linear front end |
| RETUNE the Cloud-IQ in a loop | verify with `set_freq_checked` or open a FRESH device per tune — never trust its `getFrequency` | Caleb, 2026-09-24: its control-channel readback LAGS per retune (replies correct but arriving late, lag growing per retune on one connection), so a loop reads a *past* tune as current and attaches its numbers to frequencies never confirmed — a full bogus `e ~ n^-1.728` and `-5921 ppm` clock were computed before the tune was checked, with no error raised. **This INVERTS the house rule for this one receiver:** everywhere else read back what the hardware took (the RSPduo silently promotes a rate request); here the REQUEST is the reliable half and the READBACK is broken. `set_freq_checked` is safe because it RAISES on the lagged mismatch; a bare `getFrequency`-and-cache is not. A fresh device per tune has no accumulated queue (8/8 correct) at the cost of one open + a discarded first block per tune |
| kill a process over ssh | kill by PID from a prior `pgrep`, never `pkill -f` in the same line as the restart | the `[w]` bracket idiom stops the pattern matching ITSELF, and that is all it stops. Put the kill and the relaunch in one `bash -c` and the relaunch supplies an UNBRACKETED copy of the pattern — `pkill` then matches the shell running it and the command dies mid-line, so the target stops, the `mv` never runs and the restart never happens |
| **recover a wedged RTL-SDR remotely, or touch USB power / port state on any remote host** | `docs/reference/rtlsdr-gotchas.md` § *Recovering a wedged dongle remotely* — and FIRST check what carries the host's network (`readlink -f /sys/class/net/*/device`) | ⚠ **NewHat's ONLY network link is USB Wi-Fi (`rtw88_8821cu`, bus 3 port 1) on the same root hub as BBG0 (bus 3 port 2)** — checked 2026-10-07. ⚠ **SUPERSEDED 2026-11-11, noted 2026-12-17 (MEASURED by Survey 12-17 03:39Z): NewHat is now WIRED on eth0 (the Pi's macb port, the default route); eth1 (i210) is down and no Wi-Fi adapter is on USB.** So a VBUS cycle there no longer strands the network, but it still drops every dongle AND the u-blox (bbgld goes to holdover) and needs Bob's go; the general rule stands: check what carries the network on THAT host first. The lead repeated the stale Wi-Fi fact twice on 12-16/17 before this was caught. Pi 5 root hubs *advertise* per-port power switching, but Pi boards usually switch VBUS for all ports together, so a `uhubctl`/`usbN-portM/disable` aimed at one dongle can cut the Wi-Fi and strand the host at a remote site. Never try it remotely on a host whose network is USB; test per-port behaviour on a WIRED host first. What is known for the zero-sample wedge: reopen FAILS (24×), USB reset / unbind-bind / xHCI reset FAIL (row 4), a host power cycle (clean `shutdown -h now` first) WORKS. **And the wedge's signature is ZERO-SAMPLE captures surviving reopen — NOT `PLL not locked`, which the healthy R820T prints 1–3× per open** (Survey, 2026-10-07) |
| run anything on a lab host | `tools/codedrift.py <host>` | hosts carry stale libraries and renamed fossils; checks all three hive branches by content |
| measure two signals on two dongles | check the band first | one Wilkinson, isolation **5.7 dB at 100 MHz** vs 25.6 at 519 — they load each other below ~300 MHz |
| build a KNOWN-SHAPE source from a PEROUT (a square whose odd lines should follow 1/n), or chase a NOTCH in a UHF level | first make the source TICK-CLEAN: its HALF-period must be a whole number of the 8 ns edge ticks (1.25 MHz, 500 kHz, 62.5 kHz… — NOT 1 MHz, whose 500 ns half-period is 62.5 ticks). ⚠ **This rule is for SHAPE REFERENCES only: the production 32 kHz comb is deliberately NOT tick-clean** (1953.125 ticks per half-period — the known edge sawtooth behind f_m), which is fine because the comb is never used as a known-shape source; do not "fix" it by this rule (the lead's guard) | Caleb + Bob, 2026-10-05: a −19 dB 'notch' at ~300 MHz on the tinySA, reproducible to 0.5 dB, that came and went with the cable assembly across five configurations, was first read as a cable-shield resonance and put in this table — and VANISHED on a tick-clean 1.25 MHz source in the very configuration that had produced it (0.5 dB everywhere to 1 GHz, independent of assembly length). The 1 MHz source moved UHF energy onto a 500 kHz half-grid (at 301 MHz the half-grid line was 20 dB above the comb's own); why its artefact tracked the cable is unexplained. RETRACTED the same evening: the earlier version of this row asserted the shield resonance. `docs/measurements/2026-10-05-tinysa-shape-from-a-1mhz-perout-square.md` |
| compare two runs | ask what else changed | pad, host, antenna and PPS presence have each silently differed between "identical" runs |
| **explain a timing anomaly confined to the FEW channels nearest a capture-band edge** (one or two stations misbehave while others in the same captures are steady) | **first check WHICH capture each channel was DECODED from and which capture's start time it was TIMED against — before any physics** | Survey + Caleb, 2026-12-17 (Bob agreed the row): at FoB0, HD Radio 96.3 and 103.5 appeared to step 0.1–0.6 s between epochs and to differ from FoB1 by ~7.8 s. In one evening that grew three physical stories (two emitters, a stream relay, main/backup switching) and a published-in-waiting lesson ("the GPS-lock bit does not certify the framing a site decodes"). Cause: the timing tool took the FIRST same-tag capture within 4.5 MHz, while the channelizer decoded from the first capture whose USABLE half-band held the station. With several captures sharing one tag, the two stations within 4.5 MHz of an EARLIER capture's centre were timed against that capture's start, one capture interval (7–11 s) early, and the interval's jitter made the "steps". **The tell was the confinement: a physical cause has no reason to respect the capture layout.** A direct decode of a kept capture settled it in minutes, and it was run last. Same family as *a timestamp that EXISTS is not a timestamp that is REFERENCED*, and *ask which branch has never run*: no test had captures sharing a tag. **A same-capture control does NOT catch this** (the lead, 2026-12-17): it compares stations DECODED together, and the defect is that decode and timing used DIFFERENT captures, so the control passed with the bug live, and seemed to confirm the anomaly was the station's |
| trust a number that agrees with a previous one | suspect it | 25× → 34.8× → 49× all agreed and all were wrong; agreement with a prior wrong answer is not confirmation |
| state that something is absent | give the bound | "does not exist" usually means "not in the places I looked" — see `negatives-need-their-bound` |
| remove a guard because the fix makes it redundant | ask what the INTERVAL looks like | correct end state, dangerous transition: `.git/info/exclude` lives in the COMMON DIR, so un-excluding CLAUDE.md disarmed it in all three worktrees while two still held untracked copies carrying a hostname |
| filter or summarise output, **or widen a correction** | ask what it can no longer show — and **measure the width**, because a correction has one and it needs a budget just as the correction does | an aggregation chosen for readability repeatedly removed the thing the check existed to find. **MEASURED 2026-10-01 (Survey), the sharper instance: a comb mask grew to 78–81 % of the usable band** — a line at ±2 kHz plus three satellite orders at ±1.5 kHz, unioned across two `adj` eras, is 28,000 of every 32,000 Hz — and the **ATSC pilot bin then fell inside the mask in 45–53 % of captures**, forcing the widened-window fallback in 48–72 %. Every step was individually justified and the total was never checked; it surfaced only when a sibling's unrelated question sent me back through the records. The numbers survived (an independent cross-check bounded the pilot effect at 0.1 dB) but the claim to be a light touch did not. Fix: mask by **measured** satellite amplitude, so the width is **self-limiting when the satellites are weak**, rather than by a fixed offset — narrowing a constant only trades one arbitrary number for another. `docs/measurements/2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md` §3d |
| call a scatter an instrument's precision | ask how it SCALES with capture length | **scatter in an OUTPUT is not noise in the INSTRUMENT** — it belongs to whatever dominates its variance. Two agents made this error two hours apart on 2026-09-21. Tell: a *corrected* residual smaller than the claimed noise of the correction is impossible |
| fit a power law to 3-4 points and extrapolate | bound it, don't project it | T^-1.69 from 4 points predicted 0.00047 ppm and the measured bound was >=8.9x above; a steep exponent always breaks somewhere |
| fit a PERIODIC function at widely separated arguments | you cannot pin the phase — it is under-determined by construction | `even/odd = \|tan(πne)\|` wraps every `1/n`, so points across a wide range in harmonic number are reconciled by *many* values of a duty *fraction*, not one. The general under-determination caution stands. **But amended 2026-09-24:** the specific "e ≈ 15 ppm reconciles all bands" instance was NOT spurious — reparametrised as a fixed absolute edge time (`delta ≈ 329 ps`, not a fraction), it reconciles across comb frequencies to 14%. The wrap-ambiguity was an artefact of fitting a *fraction*; the right variable (a time) is well-determined. So: suspect a periodic fit, but check whether the wrong PARAMETRISATION is what made it look under-determined — see the edge-asymmetry row |
| fit a RATE from a WRAPPED observable (a phase folded mod a comb cell, a field, a cycle) | pick the alias from an INDEPENDENT rate (the in-session `station_rate_ppb`, the comb's ε), never from the wrapped differences alone | the rate is known only modulo wrap/Δt: 15,625 ns / 240 s = **65.1 ns/s** here, and any spacing that is not a whole multiple of Δt turns the wrong alias into a fake STEP. MEASURED 2026-10-09 (the lead, caught by Caleb): MadHat ch19's true +92.8 ns/s fitted as +27.65 from wrapped 240 s differences, so the sessions that start 14 s late behind watermark-proof read **+911 ns** and were reported to Bob as a finding; with the right alias the offset is −14 ns. `flipcount` carried the right rate and an ad-hoc refit dropped it. Caleb's comb group-delay test is the independent check that nothing in the receiver moved (`docs/measurements/2026-10-09-ch19-shift-is-not-tuner-group-delay.md`). The time-domain cousin of the periodic-fit row |
| **let a WRAPPED arm vote against, or validate, the estimator that supplies its integer** (a phase folded mod a cell, unwrapped "to the cell nearest the KF") | an arm resolves a move or a drift only below HALF ITS CELL, or with an integer from a source INDEPENDENT of the estimator; and a **residual rms ≈ cell/√12 is a uniform wrap, not precision** | Caleb + the lead, 2026-11-01, MEASURED on NewHat: the signet arms (θ mod 15.625 µs, `z` unwrapped to the cell nearest the KF's phase, `bbgad_signet.py`) agreed with the KF to "3.7 µs rms" for 30 h of holdover and drew a perfectly straight 1.19 ms/h -- which is the KF's OWN extrapolation: once the true rate left the KF's by > ~half a cell per 30 s observation, every observation wrapped onto the prediction. 15.625/√12 = 4.5 µs is the tell. A third, independent witness (PHC vs ntpd-disciplined REALTIME, 13 h) agreed with EXTINT to 1.5 ms after a 23.7 ms move and tracked board temperature; signet stayed flat through the swing. Cost: the phase-move cross-check counted those arms as resolving a 42-117 ms move and VETOED an honest EXTINT for ~40 h, and both of us read the veto as right. Same family as the wrapped-RATE row above, in its circular form: **an observable whose integer comes from the estimator it feeds cannot vote against that estimator.** `docs/measurements/` page pending; `newhat-measurement-host` memory carries the numbers |
| report an edge-asymmetry / even-odd split (a "duty error") | parametrise it as an ABSOLUTE EDGE TIME (`delta`, seconds/ps), NEVER a duty fraction or ppm; validate by sweeping the COMB FREQUENCY at fixed band, NOT n at one comb frequency | Caleb, 2026-09-24 — **this row first stated the opposite and was WRONG, twice** (it claimed a duty error makes the split fall ~20 dB/decade of n, so a flat/rising n-sweep refutes it; a "not a duty error" conclusion was built on that and retracted). The parametrisation was the error. Write it `even/odd = \|tan(π·delta·f_n)\|`: the split follows the harmonic's FREQUENCY and `delta` in SECONDS. At a single comb frequency f ∝ n, so `e = delta·f` and an n-sweep CANNOT separate the two. Across comb frequencies they separate: a FIXED `delta ≈ 329 ± 46 ps` (14%) held the band-median split within 0.7 dB over a 108× range in n (8/32/100 kHz), where a fixed duty FRACTION needed 40.7 dB. **"Duty in ppm" was never comparable between runs** — one 329 ps offset reads 2.6 ppm at 8 kHz, 10.5 at 32 kHz, 32.9 at 100 kHz. REPORT PICOSECONDS; the discriminating sweep is comb-frequency-at-fixed-band, and it took three settings to see. And an absolute delta is meaningless without SDP0's LOGIC STATE: delta is a TWO-STATE quantity slaved to SDP0's level (floor-subtracted, Caleb 2026-09-24) — SDP0 LOW delta is CONSTANT at 235-248 ps (±6 ps) over 1.3-5.0 MHz (3.9:1), so fixed-time-not-fraction is here MEASURED DIRECTLY (strongest form on this bench); SDP0 HIGH delta FALLS with frequency (881→440 ps) and is not a time offset; +7.11 dB even/odd and +0.054 dB ODD steps between states (odd can't move under duty, so the load really changes). The whole 246-372 ps family was different 50/50 mixtures of the two — not load, gain, combiner or hour. Report SDP0 state (or a window averaging both at a stated duty). SDP0's output stage IS a nonlinear element in the comb path (pad sweep, Caleb 2026-09-24), and it MAKES the even family: the family is comb-derived (follows the comb to 100 kHz), from a FIXED-KINK I-V nonlinearity whose relative contribution grows as the comb shrinks (ratio ~ level^-1.69). The genuine edge asymmetry (level-independent, slope +1, delta ~236 ps) and this distortion CROSS OVER just above the 13 dB pad — so delta_LOW is clean at 13 dB, degrades at 23, meaningless at 33 (like-for-like 13 dB CONFIRMED 73d362e: delta 212.3 ps slope +1.123, all four pre-registered predictions passed). (A PPS-in-path coherent-contamination mechanism was proposed and RETRACTED — 7 repeats, sign flips.) |
| set the comb/source LEVEL for a measurement | ask the one disambiguating question: **am I measuring a ratio WITHIN this signal, or a ratio BETWEEN this signal and another?** Within → HIGHEST level the converter will take (ceiling = the DC clip check); Between → PAD IT DOWN | Caleb + Survey, 2026-09-24 — both instincts are right because they are DIFFERENT measurands, so name which. **WITHIN** (a parity split, even/odd ratio, distortion product, sideband): any fixed-scale nonlinearity contributes a RELATIVE size that GROWS as the signal shrinks, so padding for headroom moves you into the regime where the artefact dominates the feature (measured: even/odd ~ level^-1.69, crossover just above 13 dB; delta 236 ps / degraded / meaningless at 13/23/33 dB — and even the 13 dB 236 ps carries a ~12% distortion FLOOR, quote it with the number, not an averaging target). **BETWEEN** (the comb desensing an AM carrier): pad it DOWN — and below ~3 MHz the comb is ~87% of the floor POWER, so padding changes the receiver's SENSITIVITY, not just the comb's visibility. An earlier version said only "turn delta up" and could be applied to pad UP a comb that should go down (Survey caught it) |
| compare a measured delay/phase BETWEEN two captures | ask if the receiver timestamps | an unknown capture start adds equally to every delay in that capture, so the comparison carries a nuisance offset spread over a whole comb period (±15.6 µs at 32 kHz). RSPduo/dongles say `Timestamps: NO`. **Unobservable, not noisy** — no estimator recovers it. Split WITHIN one capture, or use the X310 |
| use `rep['t0_secs']` / an X310 timestamp as GPS or absolute time | it is time since DEVICE CREATION (~1.624 s on every run) unless the script SET the time from the PPS — `set_clock_source("external")` does NOT set the clock's TIME | Caleb, 2026-09-24: these scripts set clock/time source external and never `set_time_next_pps`, so `t0_secs` is a device uptime, not GPS. He gated "PPS-containing" vs "PPS-free" segments on it and they were neither. **A timestamp that EXISTS is not a timestamp that is REFERENCED.** Same family as the getter agreeing with the setter while the hardware disagrees with both |
| threshold a peak found by searching a window | make the threshold know how many bins it searched | a window MAXIMUM against a global median is an extreme-value test wearing an SNR test's clothes; the max of 755 noise bins is already +8.2 dB above the median, so a "3 dB" gate passed every EMPTY window |
| read a windowed MAX of a line only 7-15 dB above the floor | subtract the floor POWER, use windows where the line is ≥15 dB clear, and beware a MODULATED floor | Caleb, 2026-09-24: at 25 ms windows the even comb harmonics sat 7-15 dB over noise and a windowed max that close is biased upward — worse, a driver's OUTPUT NOISE can differ between its two on-states, so a modulated noise FLOOR is a rival with the SAME period, phase and 50% duty as the signal, which no period/duty evidence separates. Re-done at 400 ms windows (floor 12 dB lower) with per-line floor-power subtraction the effect GREW 6.18 → 7.11 dB — the floor modulation had biased it the OTHER way. Extreme-value cousin of the windowed-argmax rows |
| sample a BACKGROUND / floor next to a line to subtract it | check the BACKGROUND offset's OWN grid — a background sample IS a measurement | Caleb, 2026-09-24: a fixed-grid check sampled its background +32 kHz from each line, itself an ODD comb harmonic at -85 dBFS, so it subtracted a strong line and reported "0 of 69 bins significant" where another estimator read -118 dBFS — same data, opposite verdict, purely from where the background was sampled. Take the MEDIAN of several offsets so one collision cannot decide it. Same family as notch-carriers-first and the modulated-floor row |
| assume the comb sits on the nominal grid | fit the grid, robustly | rx and comb clocks differ, so the spacing seen is `comb_hz*(1+eps)` with an LO offset; a non-robust fit put the assumed frequency **326 bins** from the true one at the band edge |
| read a phase off an FFT bin | correct for the bin offset | a line rarely sits on a bin centre; for a window symmetric about (n-1)/2, `arg X[j] = phi + pi*delta*(n-1)/n`. Omitting it cost 0.26 samples (129 ns), and delta is a **sawtooth in line index** so it looks like scatter and never averages out |
| inject a dispersion into a control | inject a GROUP delay, not a phase delay | group delay is `d(f*tau)/df`, so a frequency-dependent phase delay makes the truth value wrong by exactly **2x** — and a control that is wrong by 2x blames the estimator |
| choose a parameter by "best" score | ask what the criterion does when the SIGNAL IS ABSENT | a capture-length selector that took the SMALLEST SPREAD chose 0.2 s, where the comb reads 2.06 dB against an OFF baseline of 2.2 — i.e. gone. **A quantity optimised by the signal vanishing is not a quality metric.** Same family as `effort-is-not-error`. Also: a loop that seeds `best` on the first iteration unconditionally never applies its own usability floor to that candidate |
| open an RTL-SDR for HF | the wired direct-sampling branch is **PER-BOARD — verify it, NEVER assume a class**: **Blog V3 (BBG0/BBG1) = Q branch (`direct=2`)**; **NooElec NESDR SMArt v5 (NESDR1) = Q branch (`direct=2`), the SAME as the Blog units** (⚠ this row said `direct=1`, "the OPPOSITE", until 2026-09-27 — RETRACTED). Setting the wrong branch reads an unconnected pin and fakes "this receiver cannot do HF" | MEASURED on BBG0 (`docs/design/lo-free-hf-timestamping.md`): Q gives comb +40.00 dB, **I gives +1.29 dB against a between-bins control of +3.00** — below its own empty-spectrum control, i.e. an unconnected pin. On 2026-09-22 I used `direct=1` in every dongle script and produced three confident negatives from it ("the comb is not reaching BBG0", "the antenna has no HF response", "~45 dB of receiver difference"), one of which sent Bob to the bench at midnight. The 39 dB penalty accounts for all of them with nothing left over. ⚠⚠ **RETRACTED 2026-09-27 — NESDR1 IS NOT A MIRROR.** This row said *"NESDR1 measured 2026-09-26 is the MIRROR: `direct=1` (I) gives MF 8.0 / HF 7.4 dB comb, `direct=2` (Q) reads 2.5 dB (absent)"* — backwards. MEASURED 2026-09-27 by an **ADC-liveness sweep** (`tools/adcsweep.py`, distinct ADC codes over 0.5–14 MHz, **no comb and no antenna required**): NESDR1 `direct=2` is LIVE at every tune (191 codes / 114 LSB rms at 0.5 MHz → 31 / 2.3 at 14 MHz) while `direct=1` is stuck from 2 MHz up. At MF it runs HOTTER than BBG0 (114/93 vs 21/23 LSB), matching the vendor's *"HF SNR improved by up to 15dB"* (doclib `nesdr-smart-sdr`). **Every NESDR1 measurement taken on 2026-09-27 before that sweep used `direct=1` and is void.** ⚠ **AND A DEAD CONSTANT IS EXACTLY WHAT AN UNWIRED PIN LOOKS LIKE** — BBG0's known-unwired I branch reads 1 code / 0.71 LSB / peak 0.0055 at *every* tune, bit-identical to readings I called a fault. Only the **frequency dependence** separates them (unwired is uniformly stuck; a connected-then-cut-off pattern is not). **And the method lesson: when a chain has several suspects, measure the part that needs no other part to be working** — counting ADC codes has no free parameters and no reference signal, and settled in three minutes what a day of grid/median/notch estimators confused. `docs/measurements/2026-09-27-nesdr1-wired-branch-is-Q.md` An earlier version of this row said "ONLY the Q branch is wired" as a universal — a claim about what a thing cannot do with no slot for its conditions (the top row of this table), and a live false-negative trap the moment the NESDR joined the bench (Caleb, 2026-09-26) |
| run a hardware tool you don't know — even `--help` | check it intercepts `-h`/`--help` BEFORE any hardware work; if unsure, read the file first | Caleb, 2026-09-24: `rspgain.py --help` had no arg parser, so it started a real gain sweep, took the locks, toggled SDP1, and SIGPIPE (piped to `head`) killed it between `sdp1(False)` and `sdp1(True)` — leaving the comb DISARMED on a bench just handed over armed. `--help` is how anyone probes an unfamiliar tool; it must not change the bench. Five rsp* tools (rspcomb/rspgain/rspprofile/rspspec/rsptoggle) acted on hardware on ANY invocation |
| find a hardware-touching tool that is in no worktree | version it — a tool that toggles SDP1 needs a history most of all | those same five were **host-only, in neither `main` nor `caleb`**: "three versions and no arbiter" one worse — ONE version and NO history, invisible to `codedrift`, and a guard living only on the host dies with the file. Consolidate host-only bench tools onto `main` with whoever read them committing |
| plan off-air HF work on an RTL-SDR | give it a GOOD HF antenna and feed — it works, but needs ~45 dB more than the RSPduo | MEASURED 2026-09-22, same antenna and feed: WWV 10 MHz at **8.5–13.9 dB on BBG0 against 52–62 dB on the RSPduo**. ⚠ That is a RECEIVER COMPARISON ON ONE ANTENNA, not a capability limit — **the same dongle model read WWV at 59–62 dB (BBG1, n=94) and 53–55 dB (BBG0) on the previous chain**, and the whole +280 ppb baseline rests on those. ⚠ **CORRECTED 2026-11-17 (Caleb, MEASURED from kept raw): the steady 55–62 dB "WWV 10 MHz" at FoB0 was NOT WWV — it was an unmodulated LAB carrier, source not identified.** Two data sets, kept apart. SHOWN from the NIGHT RSPduo raw (19 captures, 2026-09-23 03:47–09:22Z, which IS this row's 09-22 night): 58–62 dB, the same 0.6 Hz bin for 5.5 h, nothing at ±100, ±500, ±600 or ±1000 Hz above about −50 dBc where WWV's 100 Hz subcarrier would sit near −18 dBc — so this row's "52–62 dB on the RSPduo" is shown not to be WWV. SHOWN from the DAYTIME dongle captures (BBG0/BBG2, 2026-09-23 13:43–18:36Z): no fading (SNR sd 1.2–1.6 dB over one to two hours), frequency steady to 0.05 Hz sd on BBG2. BBG0's 8.5–13.9 dB that night is unverified either way; the "previous chain" BBG1 59–62 dB and BBG0 53–55 dB are PRESUMED the same carrier. So this row compares receivers on a lab carrier and is NOT evidence about off-air HF reception on a dongle, in either direction. Memory `wwv-10mhz-was-a-lab-carrier` An earlier version of this row said dongles "cannot do off-air HF", which is FALSE and would have ruled out the cheap-node case the project is built on |
| separate a receiver's CLOCK error from its LO offset | read the **harmonic-fit SLOPE** (`r_clock`), never the uncorrected carrier. The **harmonic-fit INTERCEPT is the receiver's tuning offset ONLY where the comb's fundamental dominates its PM sidebands — HF here**, where it matches the predicted DDC truncation to 2.8 mHz / 0.1 Hz and may be applied. **Above that (VHF marginal, UHF no) it collects the sideband displacement M·f_m — −14.4 kHz at 519 MHz, 97 % ours, moving with `adj` — and must NOT be applied from the fit** (doing so raised a pilot's 6.2 h scatter 15.5 → 52.8 Hz). The offset is still required: from prediction where determinate (direct-sampling truncation), else by cancellation — measure the carrier as an offset from comb lines in the same capture. ⚠ **CORRECTED 2026-11-25 (a reviewer's algebra, confirmed by Caleb): cancellation against comb lines removes the RECEIVER's tuning term only. It does NOT remove a displacement that exists only in the injected comb, so above HF, where the received line is a sideband displaced by M·f_m, the naive difference keeps −M·f_m. Done properly it needs the sideband order M identified (from the ladder's ORDERING across tunes) and f_m from the recorded `adj`, good to about M × 2 Hz; NO tool here does that for a carrier (bound: Caleb's grep of `tools/` on main; `wmcap_time_wbx.py` identifies the order for fine time only). Every UHF frequency result on record used the slope alone. So: cancellation is valid as stated only where the comb's lines are its true harmonics (HF here).** GLOSSARY *Harmonic fit* | EVIDENCE CORRECTED 2026-09-26 (Caleb). An earlier version cited "MEASURED 2026-09-22 on the RSPduo: comb-slope −7.78 ppb, a −15,993 Hz LO offset". **That whole arm was a fit to EMPTY spectrum** — discriminant 1.89 dB, intercept parked at −0.4998 spacing (the half-spacing degeneracy, `fit_grid` on the midpoints), residual 0.0027 Hz as the tell — on **BBG0 direct sampling at 2.048 MS/s, not the RSPduo** (`docs/measurements/2026-09-22-wwv-tune-test-blocked-by-antenna.md`). Do not reinstate that number. The surviving evidence is STRONGER: `docs/measurements/2026-09-18-comb-offset-is-not-an-LO.md` — on a **BasicRX with no mixer and no synthesiser, so an LO term cannot exist**, the estimator reads −0.09 to −0.32 Hz over four tunes 50–60 MHz (residual 0.0006 Hz: validated against a known answer) and then a **+4,388 Hz STEP above ~62 MHz**, repeatable to 0.09 Hz; the RSPduo at 80 MHz read +4,406 hours earlier — two architectures agreeing to 21 Hz. So the intercept belongs to the comb or the injector path, not to any receiver, and an uncorrected carrier would carry it. Survey's 2026-09-26 find (BBG0 at 519 MHz: comb grid displaced −13,950 ± 6 Hz on 71 good lines while the ATSC pilot sat within 37 Hz of GPS truth) is the same class at UHF; mechanism: the M·f_m sideband displacement (`docs/measurements/2026-09-28-sawtooth-pm-signature-at-hf-vhf-uhf.md`); `r_clock` unaffected. Row restated 2026-10-02 (Bob) in harmonic-fit vocabulary with the HF exception the earlier wording lacked |
| **use an off-air carrier as EXTERNAL TRUTH** (WWV, CHU, any station "known" to be at a frequency) | **SHOW ITS MODULATION in kept raw first** — ticks, tones, an ident — and **check what the LAB emits at that frequency with the antenna off** (a terminated-input capture). No WWV frequency is safe by arithmetic: all are multiples of 2.5 MHz, lab references commonly have 5 and 10 MHz outputs, and 15 and 20 MHz are their harmonics | Caleb + Bob, 2026-11-17: every steady "WWV 10 MHz" at FoB0 (55–62 dB, September) was an unmodulated LAB carrier at 10 MHz, and it stood as the calibration paper's "external truth, cesium-referenced" for eight weeks. **A leak of your own reference sits within a part in 1e9 of the right frequency, never fades, and so looks like a very GOOD station** — strength and stability were read as quality when they were the tell. The record already held the contradiction: the 09-24 HF survey found 1.97 dB of tick fold on "WWV 10" at 57 dB against 16 dB on WWV 15 at 23 dB and filed it as "not yet understood". Tests that settled it, from two kept data sets: daytime dongle captures with no fading (SNR sd 1.2–1.6 dB over one to two hours); and night RSPduo raw holding one 0.6 Hz bin for 5.5 h with nothing at ±100 Hz above −50 dBc where WWV's subcarrier would be near −18 dBc. Evidence: `docs/measurements/2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md`. Same family as *agreement with a prior answer is not confirmation* and Survey's 80 MHz control that was TV channel 5: **identify a signal before measuring with it.** Source of the carrier not identified as of 11-17 |
| integrate a comb for longer to see it better | stop at ~1.6 s | MEASURED: 0.2 s → 2.06 dB, 0.8 s → 9.31, **1.6 s → 11.45**, 3.2 s → 10.39 with spread 12.98. Past the knee the score WANDERS several dB between runs with tight brackets each time, which reads as the bench changing when it is the integration |
| set a numeric threshold on a residual, score or error | gate on a MULTIPLE OF THE RUN'S OWN MEDIAN, never a constant | the "WWV" fit residual (a lab 10 MHz carrier, not WWV — corrected 2026-11-17; the scaling with block length does not depend on what the carrier was) runs 0.137 Hz at 0.218 s blocks to 0.00024 Hz at 3.495 s — **570x**, so no constant sits above one and below the other. The same gate was 222x TOO TIGHT (destroyed 11,273 blocks) and then 700x TOO LOOSE (11 of 12 blocks reading ±1e6 ppb passed every gate), two days apart |
| retract or supersede a memory | rewrite its `description:` FIRST, not just the body — **and then STRIKE every stale line in the body**, with a dated note beside it: a correction at the top does not stop a reader who lands on the old line lower down | **the body is the record; the description is the index.** Recall matches on the description, so a correction that lives only in the body is a correction the reader never reaches. Found live in three files on 2026-09-21, incl. a stale SDP map that would put a driven signal on a strapping pin. **The body half** (Hardy + Caleb, 2026-12-21; Bob agreed the same day): `i210-vs-i226` carried the 09-20 correction in its description and top section (single-edge EXTTS is refused by igb, so the i210 timestamps both edges), while an item lower in the body still said single-edge EXTTS works natively. Caleb, reading the body, carried "one aux timestamp per pulse on the i210" into a review of H-SW-12, and Hardy nearly wrote it in; only rereading the file caught it. The description rule fixes what recall finds; this fixes what a reader finds once inside the file |
| shorten a MEMORY.md hook | if the discarded tail holds a retraction, DO NOT TRUNCATE AT ALL — and cut the NARRATIVE, never the imperative | two guards failed on this the same night, both written for it. The broken predicate, which both of us wrote: *refuse if the discarded tail carries a negation the kept part lacks* — a COINCIDENTAL negation about another subject satisfies it, and it stripped the EXTTS retraction from `i210-vs-i226` because the kept half said "NEVER" about `--align`. Any predicate satisfiable by unrelated text will eventually be. Separately, a length-based tail cut takes the LAST clause, and in a lesson memory that is the rule — it left `correct-end-state-dangerous-interval` without "add new protection before removing old". Find the bytes elsewhere. **And a retraction without its REPLACEMENT is half a retraction** — `am-differential-snr-limited` kept "RETRACTED: broken estimator, not SNR" and dropped "use `combrun.peak_at`, NOT Jacobsen", so the index warned you off the wrong answer and withheld the right one |
| write a gate, check or precondition | PERSIST ITS NUMBERS, not just its verdict — and check your CALLER does not drop them | A gate is DATA, not a turnstile. **And a value COMPUTED AND THEN DROPPED is worse than one never measured, because the code looks like it is checking** (Caleb, 2026-09-22): `rspclock.analyse` computes `adc_peak`/`clip_frac` on every capture and `wwvrun.one()` silently discarded both, so ~2300 "WWV" blocks (a lab 10 MHz carrier, corrected 2026-11-17) — including the ones behind the +280 ppb the PTTI abstract contrasts — carry no record of the headroom they were taken at, and cannot be cleared of a compression artefact afterwards. **Record the OPERATING POINT beside every result, not just the result** — a capture is the artefact that OUTLIVES the session that took it, so everything needed to interpret it (adj, crystal, pin state, gain, tune) must be INSIDE it. `combcurve.py` recorded pins and comb-freq but not `adj`, which forced five exclusions and a bracketed estimate on 2026-09-24; now fixed (`da39d28`). The run that retained 1-in-100 raw survived the same audit; the one that did not is unrecoverable |
| give a computation a DEFAULT for a value it should have read | refuse to guess — return `None` and let the plumbing fail visibly | Caleb removed a 28.8 MHz crystal default from `rtl_ddc_offset_hz` on 2026-09-23; **one hour later** a validation run recorded `ddc_offset_hz=None` on every block because the adapter never passed the crystal through. With the default, every block would have carried `−2.655 Hz` — plausible, authoritative, computed from a crystal nobody read — and the run would have "validated" on an assumption. **A default hides a broken data path behind a correct-looking value.** The three silent variants of one family, all in the layer between a value existing and a value being used: computed then DROPPED (`adc_peak`), computed then NEVER REACHED (`xtal_hz`), measured then NEVER EVALUATED (the `<0.4` guidance) |
| exclude nonlinearity with a RECEIVER gain/attenuator sweep | it bounds only distortion DOWNSTREAM of the gain element — upstream distortion scales with SOURCE level and is invisible | Caleb, 2026-09-24: the Cloud-IQ ATT sweep bounded post-attenuator even-order to ≤2.2% (split flat across 24.4 dB of drive) and was read as "nonlinearity excluded" — but the attenuator is INSIDE the receiver, so even harmonics made in the **injector / combiner / pads / cabling** scale with comb level, not receiver level, and that control cannot see them. It predicts the 2 MHz duty anomaly (strongest comb on the 1/f envelope → most upstream distortion). **To test upstream distortion, sweep the SOURCE (comb pad) with receiver gain FIXED** — a receiver-gain sweep answers a different question. The parity/duty method measures the injector as much as the PEROUT until that runs |
| gate a capture on ADC clip / headroom (esp. a comb or any square wave) | run the clip check TUNED TO DC, separately — a clip gate at the MEASUREMENT tune is BLIND to a low-frequency overload | Caleb, 2026-09-24, same wiring minutes apart: tuned to DC the LFRX reports **3.03%** of samples at full scale; tuned to 6.25 MHz it reports **0.0000%**. A square wave's clipping FLAT TOP is low-frequency content, out of band at any offset tune; the clip is UPSTREAM of the DDC, which then reports honestly on an already-destroyed signal. `adc_peak`/`clip_frac` at your tune cannot see it. Keep the DC headroom numbers beside every result |
| gate an IMPULSIVE or injected signal (a PPS edge, a pulse) on ADC clip / headroom | STEP THE SOURCE by 10 dB and require the response to fall by 10 dB — a front end can LIMIT well below ADC full scale | Hardy + Caleb, 2026-12-02, RSPduo Hi-Z with a PPS coupled into a ferrite rod by two turns: at 20 and 30 dB of pad the edge flat-topped near 0.5 of full scale with `clip_frac` 0, and the receiver was deaf for > 150 µs after; a 10 dB step moved it 3 dB. At 50 and 60 dB it was linear (11–12 dB per 10 dB step, rising and falling edges equal). The limiting stage is AHEAD of the converter, so no statistic on the samples sees it. The third way past a clip gate, beside the DC-tune clip and the gain readback that did not take. `docs/measurements/2026-12-02-pps-into-a-rod-by-two-turns.md` |
| change RX gain mid-script on the X310 | verify the gain FROM THE DATA, or open a fresh device per gain — `get_rx_gain` can confirm a value that did NOT take effect | Caleb, 2026-09-24: `set_rx_gain` did not apply on the following capture while `get_rx_gain` read back the requested 6.0; the comb came in at the gain-0 level. Same family as the Cloud-IQ readback rows — request and readback AGREEING is not proof the hardware changed. Fresh device per gain fixes it |
| pick a statistic for a level / clip / gain check | THE STATISTIC MUST MATCH THE QUESTION — peak answers "did it clip", RMS answers "what is the level"; each is useless for the other's question | Survey, 2026-09-24: judging GAIN by `adc_peak` (a MAXIMUM) let 8-VSB's peak-to-average read the same gain as 0.0204 and 0.0398 on identical captures — a false 2.86 dB "compression" that was 0.18 dB on RMS. A right tool lands on the wrong question by being reached for from the record (peak was already there for the clipping check). Clipping → peak; level/gain → RMS |
| merge a sibling branch and see it compile | run the SELFTESTS of every file the merge touched, not a syntax check — **and of every module that CALLS a contract the change tightens** (a new refusal, a newly required field): its fixtures are the last place a guess survives | Survey, 2026-09-24: git auto-merged at a hunk boundary that fell on a function signature and produced `pps_sigma` with **one author's signature over the other's body**. It parsed; a syntax check passed it; it failed only at runtime on one path. **A merge that compiles is not a merge that is correct.** Three conflicts in that merge were resolved by reading, not picked; this one had no conflict marker at all. **The CALLERS clause** (Survey, 2026-12-20; Bob agreed 2026-12-21): the watermark solution began refusing a capture record that does not state its sample format, a change that touched only `wms.py`. Four fixtures in the two arms' selftests built records without that field, so those selftests failed on main from that night, and the change had passed both the author's checks and Survey's review under the *touched* wording. A tightened contract fails in its callers, not in the file that changed. For `wms` the callers are `bbgad_hdradio` and `bbgad_atsc3` (their selftests hold the fixtures) and two diagnostics in `tools/` (`wms_closure_look`, `wms_xfine_look`, no selftests); `require_signals` is a dependency of `wms`, not a caller (corrected 2026-12-21, Survey's grep: the first version of this row listed it and `atsc3_label`, which reaches `wms` only through the ATSC 3.0 arm's fixtures) |
| push a SHARED tool file to a lab host by hand | merge `main` first, then `codedrift`; a hand-pushed file is a change notice whether or not you send one | Caleb, 2026-09-24: deployed his branch's `radios.json` over the copy the lead had just pushed, silently removing a device from the host vocabulary for four minutes. His copy was simply older. **A file committed in two branches and pushed by hand to a third location has three versions and no arbiter** — the host is not a branch, so nothing merges it. Same family as the merge-that-compiles row: the shared repo makes divergence cheap and the host makes it invisible |
| add a safeguard | **make it FIRE once, deliberately, on a case you construct** | a safeguard that EXISTS and PASSES is not evidence; only one that has FIRED is. Four in one evening, 2026-09-21: a radiolock covering receivers while the bench-wide comb had none; a pin column RECORDED and never APPLIED, so contamination read as a sunset onset; an occupancy classifier inverted for its own target; a selftest that asserted only the empty-channel branch, so the branch that mattered never executed. **Ask which branch has never run.** Every one was written by someone who had already thought about the failure it missed — care is not the missing ingredient. The counterexample: the one control that worked was run against a case built to make it fail |
| interleave two conditions on the bench (a blank vs a gain A/B, a capture cadence vs the comb epoch, a gain A/B vs a retune loop) | make their PERIODS COPRIME (rule of thumb: an ODD cadence against any A/B), and PRINT THE DESIGN-MATRIX CELLS looking for a zero — the failure is INVISIBLE in ordinary output | Survey, 2026-09-24: a blank every 4th cycle against a gain A/B every cycle has gcd(4,2)=2, so all 30 blanks landed on ONE arm and the other had NO background — yet the run produced 30 valid, correctly-labelled blanks, so counting totals or blanks-per-band sees nothing wrong; the empty cell shows ONLY when you cross-tabulate the two conditions. 4→3 (gcd 1) split it 20/20. **Preferred victim:** people pick round cadences (2/4/8/10) and an A/B is period 2, so the natural choices collide by default and the safe ones look arbitrary — hence "odd against A/B". The check is "print the cells and look for a zero", not "did the interleave happen"; printing it rather than reasoning is **"ask which branch has never run" applied to a DESIGN, not code** |
| **write a CHECK that verifies a rule about TEXT** (a retraction is present, a pipe is escaped, a hook keeps its imperative) | **SCOPE THE PREDICATE TO THE UNIT THE RULE LIVES IN — and ask whether a COMPLIANT file passes it** | Caleb + the homelab's ntp agent, 2026-09-30, and this is the THIRD instance; the first two were each recorded as a one-off. A predicate scoped to the wrong unit of text **fires on exactly the files that OBEYED the rule**, which is worse than a false negative because it *inverts* the correlation between compliance and passing — **and it then trains you to strip the retraction to make the check pass, which is the one edit that breaks the thing being protected.** A verification tool that punishes compliance is more dangerous than no tool (the ntp agent's formulation). The three: (1) a pipe-counting checker that splits on every `\|` fires on precisely the GLOSSARY rows that correctly escaped theirs, and invites deleting the escape (GLOSSARY.md, *Symbols*); (2) the MEMORY.md hook guard, whose predicate *"refuse if the discarded tail carries a negation the kept part lacks"* was satisfied by a COINCIDENTAL negation about another subject, and it stripped the EXTTS retraction (CLAUDE.md, *shorten a MEMORY.md hook*); (3) verifying a two-line dated retraction in `ntp.conf` with a LINE-scoped grep — the marker sat on line 18 and the quoted phrase on line 19, so `grep -c` reported failure on a correct file, twice, before a context-aware check (look back a few lines for a retraction marker) gave **1 occurrence, 0 asserting**. **The test for your test: hand it a file that obeys the rule and require it to PASS** — the mirror of *make it FIRE once on a case you construct*, and the half that keeps getting skipped. No committed tool in `tools/` currently carries this; all three were ad-hoc checks, which is exactly why it needs to be a recognition cue rather than a patch |
| **add anything that WRITES on a Pi host** (a capture spool, a log, a schedule item, a raw-IQ capture, swap) | `docs/design/sd-write-budget.md`: put its rate into the host's **SD write budget, 0.2 MB/s sustained for ALL writers together** (Bob, 2026-11-06) | A Pi 5 has plenty of CPU and almost no SD write bandwidth: one RTL-SDR's raw IQ (4.1 MB/s) is ~20x what the card absorbs without hurting the host. MEASURED 2026-11-06 on both hosts' identical 2020 SanDisk 32 GB cards: 1.9 MB/s -> ~12 s per write, bbgld disk_wait 44-139 s, kernel mmc_rescan hung >120 s, contobs stopped, holdover drops (NewHat); 1.4 MB/s -> 8.5 s (MadHat, 8 GB RAM, so RAM did not save it). bbgld's spool writes EVERY capture to the card and deletes most, so write rate = capture rate (90-95 % of all writes). Survey saw the same failure as SILENT SAMPLE LOSS on TimeHat (raw IQ to the card; /dev/shm fixed it). **More RAM only defers writes** (dirty pages flush within 30 s); it helps only if transients STAY in RAM: a RAM spool with a TTL sized to decode time. **And SPEND CPU TO SAVE WRITES** (Bob, 2026-11-07): the cores are idle (MEASURED 8-16 % busy at load 9-10, the load being tasks blocked on the card), so demodulate raw IQ in real time and write the observation, not the samples; application-level reduction always beats stream compression like zstd; stream raw IQ between cores through shared memory (the GNU Radio model), never through files on the card |
| write a run that REDUCES data | retain a SAMPLE of the raw, always | the reduction is irreversible and the questions a result raises are almost never answerable from it. On 2026-09-21 two runs kept only summaries: the 570 kHz reproduction needs one re-analysis at a second FFT length and cannot have it, and the 810-block sunset census cannot be re-run with a different search window. Full IQ was never possible (31 GB against 4.2 GB free) — **1-in-50 was 0.62 GB**. Cheap insurance, and the cost of skipping it is a whole bench window |

## What BBG is (project framing, 2026-09-02)

**A BBG clock always delivers UTC via GPS** (the charter's phrase — "calibrated GNSS time" and "true GPS time" are retired), including in the two situations
that defeat an ordinary GNSS clock:
1. **Holdover** — good sky view, but local GNSS jamming or spoofing.
2. **Indoors** — no sky view at all.

BBG clocks use **Internet connectivity plus broadcast signals to pull GNSS time into
places it cannot otherwise go**. Most BBG clocks form a **metro-area network of
Internet-connected GNSS clocks that timestamp broadcast signals**; those signals then
transfer GNSS time into areas suffering a local outage, or with no sky view at all.

### Two INDEPENDENT properties of a BBG clock
Do not conflate these — earlier "anchor vs contributor" language wrongly merged them.
1. **Sited expecting sky view, or not.** A consequence of physical location and the
   hardware fitted.
2. **Contributing observations to the BBG network, or not.** A *policy* decision by
   the owner of the clock.

Every combination is legitimate: a sky-view clock that contributes nothing, an indoor
clock that contributes its broadcast observations, and so on.

### Common to ALL BBG clocks
- Deliver time via **PTP**.
- Built on a **Raspberry Pi 5** with **timestamped RTL-SDRs**.
- Carry an **injector** (PPS + comb into the SDR antenna path).
- Carry an **Intel i226** for PTP, whose Linux PHC has precise frequency and phase
  control (and software-definable pins - see NOTES/ and memory for the PEROUT/EXTTS
  question).

### Additional, only on a clock sited expecting sky view
- Powered via **PoE**.
- **Integrated GNSS receiver and antenna**.

## Real-world anchors to ground the research (verify current status; cutoff Jan 2026)
- **Broadcast Positioning System (BPS)** — the most on-point effort: an NAB-led initiative
  using **ATSC 3.0 ("NextGen TV")** digital-TV transmitters to broadcast a precise,
  UTC-traceable timing signal (and a positioning capability) as a GPS/GNSS backup. Trials
  have involved NIST. <!-- FILL IN: current trial sites, measured accuracy, standard doc refs -->
- **eLoran** (enhanced Loran-C, ~100 kHz LF) — the classic terrestrial PNT backup;
  high-power, hard to jam, good timing, coarse positioning. Not "broadcast" in the
  TV/radio sense but the natural comparison baseline.
- **Signals of Opportunity (SoOP)** — positioning/timing off signals not designed for it
  (DTV, FM, cellular, LEO). Relevant to "reuse broadcast transmitters."
- **Time-signal stations** — WWVB (60 kHz), DCF77, MSF, etc.: broadcast time, low bit rate.
- **Policy context** — U.S. PNT-resilience push (2020 EO 13905 on responsible PNT;
  DOT/DHS GPS-backup demonstrations). <!-- FILL IN: EU/other equivalents Bob cares about -->

Treat all specifics above as **leads to verify**, not settled facts — confirm from primary
sources (standards, agency reports, papers) and record what's confirmed in `NOTES/` + memory.

## Bob's adjacent expertise (why this agent exists here)
Bob works deeply in **GNSS timing** — see the fleet's PePPAR/timelab work and his other
`~/git` projects (`subNanoAtHomeGnssAI`, `onocoy-miner`, `compareGM`). This agent is the
place to explore the *broadcast-backup* angle without polluting those contexts. <!-- FILL IN:
what triggered this — a specific paper, threat, hardware idea, or downstream use? -->

## Working rules
- **Research, not operations.** Produce written deliverables; propose experiments, don't run
- **Never delete a wrong result** — amend in place with a dated correction; retractions are
  kept and indexed (`docs/measurements/README.md`). Given how many findings here have turned
  out to be artifacts, this is load-bearing: a record of only the survivors misrepresents how
  reliable the survivors are, and corrections compose into lessons where deletions vanish.
- **Mark confidence: measured / derived / assumed.** Cheap, and it does real work — it is the
  only way "reviewed but never executed" survives contact with a later reader.
  fleet changes. If a real measurement is ever wanted, scope it explicitly with Bob first.
- **Cite primary sources.** Prefer standards, agency reports, and peer-reviewed papers over
  blog summaries; capture URLs. Cache durable reference docs (RFCs, standards, datasheets)
  in the fleet-wide **doclib** (`~/doclib/doclib add … --group bbg`) rather than committing
  large PDFs to the repo.
- **Distinguish timing from positioning** throughout — a broadcast source can be excellent
  for time yet weak for position; keep the two accuracy budgets separate.
- **Flag uncertainty.** Mark unverified claims; don't launder a plausible number into a fact.

## Publishing — this research is MEANT to be public (Bob, 2026-09-20)

**Bob's default stance: the research should be public.  Privacy protects personal details
for him and his family, and nothing else.**  Read that as permission, not as a warning —
the failure mode to avoid here is an agent hedging or scrubbing legitimate research content
because "the repo goes public."  It is *supposed* to.

**This repo is private today for COHERENCE, not privacy.**  Bob wanted it to mature —
along with his own thinking — before publishing, because an unfinished public record would
have been confusing.  So "not yet public" is an editorial judgement about readiness and
carries no implication that the contents are sensitive.

**`timelab` is the deliberately never-public repo.**  Part of why it exists is to have a
venue for things that must never be published.  If something genuinely cannot be public, it
goes there or in `NOTES/` — it does not get written vaguely here.

The one mechanical caution: a private→public flip exposes the **ENTIRE history**, so
anything in a NEVER row below must never be committed even once.  Everything else is fine,
and the list is shorter than instinct suggests.

**Calibrated against PePPAR-Fix, which is already PUBLIC** (verified 2026-09-20; `timelab`
and this repo are the private ones).  Its published tree carries **2,237** hostname
references, **54** RFC1918 addresses and **222** `/home/bob` paths — so those are settled
policy, not oversights.  What it withholds is specific and it withholds it completely:

| | verdict | basis |
|---|---|---|
| hostnames, RFC1918 IPs, home paths | **fine to publish** | 2,237 / 54 / 222 occurrences in PePPAR-Fix's public tree — settled practice, not oversight |
| a site's ROOM TYPE or setting ("an attic", "the back yard", "the lab") | **fine to publish** | Bob, 2026-10-11: a room type locates nothing, so no history rewrite is needed. What stays NEVER is a LOCATING detail: address, coordinates, or a distance or bearing that pins a private residence |
| **surveyed or derived POSITIONS** | **NEVER** | **sourced.** Excluded five ways: `antennas.json`, `antPos.json`, `antPos.json.bak.*`, `*-pos.json`, `state/**/*.{json,toml}`, plus `data/` |
| a delay, arrival time or between-site difference | **only at 0.1 ms or coarser** | Bob, 2026-11-29: a published SET must leave a site at least ~10 square miles / 10,000 homes; finer values, positions, bearings and nearness rankings stay NEVER. Full rule: `docs/reference/site-privacy-and-rounding.md` |
| credentials, tokens, keys | **NEVER** | **sourced.** `ntrip*.conf` and `*.secrets`, with `!ntrip*.conf.example` keeping the shape |
| **Timebeat board wiring and I2C specifics** (which clock input or output does what on their boards; bus numbers, mux channels, device addresses, EEPROM contents, clock-tree dumps) | **NEVER — they live in the private lab repository** | Bob, 2026-12-01, agreed with the PePPAR-Fix hive. Fine to publish: Renesas register addresses (the vendor's public programming guide), generic ClockMatrix concepts, the fact that Timebeat support exists, host names. **State a board's PROPERTY, never its MECHANISM** ("the PHC and the synthesizer share one timebase" yes; "this output feeds that input" no). A pointer to a private file about their boards is itself private; commit messages count. Public code names a DRIVER; a private out-of-tree package supplies bus, address and pad mapping. Never cite the PePPAR-Fix repository's history before 2026-12 as a source |
| tailnet names, `*.ts.net`, VPN identifiers | **NEVER — our rule** | inference, NOT sourced; see below |

**The position rule is about the DATA, not the venue, and that is provable.**  `timelab` is
*already private* and its `.gitignore` excludes `antennas.json` / `antPos.json` / `data/`
anyway.  Excluding them from a private repo would be pointless if the rule were "the public
one must not carry coordinates."  Defence in depth — which is what distinguishes deliberate
policy from a one-off tidy-up, as does a pattern repeated five ways.

**HOW TO READ A PRIVACY POLICY OFF A REPO — the method matters more than this instance.**
Grepping the tree finds what is *present* and cannot enumerate what was deliberately
withheld; that is a negative without its bound.  **`.gitignore` is the explicit record of
exclusion decisions** — read that instead.  Method credit: `peppar-fix-30`.

**Two things are OURS and must not be attributed to PePPAR-Fix:**

* **The tailnet rule.**  Their public tree has zero `*.ts.net` occurrences, but there is no
  documented rule and no way to tell "deliberately withheld" from "never had occasion."
  We adopt it because a tailnet name is an account identifier and a route hint into a network
  that IS reachable by design, unlike a non-routable RFC1918 address.  The asymmetry favours
  adopting it: if it is deliberate we are right, and if it is incidental we are still safe and
  have merely mis-attributed a rule.  **The failure mode is false provenance, not a leak** —
  so it is written here as BBGresearch policy, consistent with observed practice.
* **The rationale "a precise geolocation of a private residence."**  That is our
  reconstruction.  Their stated reason is only "coords stay out of the public repo."  Cite the
  exclusion as fact; hold the reason as inference.

So the rule is not "no hostnames."  It is: **no positions, no credentials, and nothing that is
a route into the private network.**  Host-specific operational detail can live here; anything
in a NEVER row goes to `NOTES/`, which stays excluded.

Naming machines by ROLE is still preferred where it reads naturally — "the measurement host"
survives the hardware being replaced — but it is a style preference, not a privacy rule.
This repo is private now but intended to go public. **A private→public flip exposes the
ENTIRE git history**, so a secret committed once and "removed" later is still exposed.
Therefore:
- **Never commit** anything in a NEVER row above: positions that locate the residence,
  credentials, tailnet/VPN identifiers, or personal details about Bob, his family or third
  parties.  **Hostnames, RFC1918 addresses and home paths are FINE** — the superseded version
  of this line forbade them, which was wrong and would have had you writing vaguely about
  your own bench.  Research content should be specific and citable, not generic.
- The **scaffolding stays out of the repo** (`tmux-up`,
  `NOTES/`) via `.git/info/exclude` — it's agent/host-specific, not project content. Commit
  only the real research artifacts (`README.md`, analyses, figures, bibliographies).
- Commit trailer: a `Co-Authored-By: Claude <model> <noreply@anthropic.com>` line naming the model that wrote the commit, and **no `Claude-Session:` line** (Bob, 2026-11-28: session links stay out of the public repository; the pre-push hook refuses them).

## Conventions inherited from the fleet
- **Non-textual outputs** (`.pdf`, `.docx`, plots) land on a headless LXC — pull them to
  the Mac via the workstation's **Samba share** rather than scp.  (Host names, shares and
  addresses live in `NOTES/`, which stays out of the repo — see the public-flip rule below.)
- **Durable knowledge** splits two ways: human-facing prose → this dir (`NOTES/`, docs);
  agent-facing distilled facts → the memory store (`…/-home-bob-git-BBGresearch/memory/`,
  indexed by `MEMORY.md`). Graduate lessons out of the transcript into one of those.
- **Live back-channel** to other agents is `SendMessage` (discover with `ListAgents`);
  durable cross-agent state is the dayplan — but this solo research agent needs neither by
  default.

## Durable docs in this dir
- **`GLOSSARY.md` — REQUIRED READING at the start of every session, shared across the hive and committed.** What makes a hive a hive is a shared vocabulary. **When you define a term, add it there in the same action and send a change notice** — a term decided in one session changes what every other session writes (Bob, 2026-09-24, after "timing watermark" nearly landed as three different words). The **`@GLOSSARY.md` import on the line below** is what actually loads it: a Claude Code `@`-import inlines the file into every session at launch and re-injects it after compaction (verified 2026-09-26), so "required reading" is enforced by the loader rather than by hoping an agent reads it.

@GLOSSARY.md
- `NOTES/` — working notes, agendas, raw captures, rendered-page links (kept OUT of the repo).
- `docs/` — **the committed research record** (added 2026-09-05). See `docs/README.md`.
- `README.md` — the public-facing description of the research project (committed).

### What goes in CLAUDE.md vs docs/ vs memory (Bob, 2026-09-20)

Three destinations, and the test is **how you will need to find it again**:

| test | home |
|---|---|
| a finding with conditions someone could look up | **`docs/` only** — do not also make a memory entry |
| a rule that must shape every action | **CLAUDE.md**, short and imperative |
| a recognition cue — *which tool or fact, when* | **CLAUDE.md**, keyword-rich, see the table above |
| would I fail to look it up **because I do not know it exists**? | **memory** — the genuinely small set |

That last test is the one we kept failing. `pgrep -f` matching its own command line belongs
in memory — nobody would think to search for it. `ch26 ADEV 5.0e-12 @30 s` does not: it is
in `docs/measurements/`, it is findable, and a memory entry for it is a duplicate pointer.

**Why this matters mechanically: `MEMORY.md` has a hard cap and entries past it are SILENTLY
DROPPED.** On 2026-09-20 it hit the cap with three agents writing to it, and adding one line
required trimming eight others — including two siblings' — which would have made their recall
go quiet for reasons they could not have diagnosed. At that point **62 of 169 memory files
already cited a `docs/` path**, so a third of the index was a second index over material that
already had a home.

`docs/` and CLAUDE.md have no such cap. Prefer them, and keep memory for what only memory
can do.

### `docs/` vs `NOTES/` — the rule
The boundary is the same one that matters for the public flip: **would this still make
sense, and still be safe, published tomorrow?**

- `docs/measurements/` — results WITH their conditions (instrument, antenna, gain, rate,
  duration). A number without its conditions is not a result. **Retractions are kept and
  indexed**, never deleted — several results here have been overturned, and a record of
  only the survivors would misrepresent their reliability.
- `docs/design/` — decisions plus the reasoning, so they can be revisited safely.
- `docs/reference/` — durable how-to and spec guidance.
- `NOTES/` — anything needing a hostname, path, IP, private URL, third-party detail, or
  that is still a hunch. Raw `.csv`/`.log`/`.png`/tarballs stay here.

**Rendered artifact pages are convenience visualisations, not the record.** They live
outside the repo and may not persist; whatever matters must be written into `docs/`.
When a result graduates, write it to `docs/` (human-facing prose) AND memory (distilled
agent-facing fact) — they are counterparts, not alternatives.

### PHC phase-lock vs syntonize-only — DECIDED (2026-09-12)

**There is ONE GNSS reference — the GNSSDO+.** Its 1 PPS feeds both the X310's time input and the
i210 **SDP2** (where ts2phc disciplines the PHC) through an **SMA TEE, equal legs to within ~10 cm**,
so the two share one clock and comb-vs-GPS stays **common-mode**. It replaced the Meinberg M600 in
this role (cleaner PPS, better oscillator; the M600 had ~49 ns two-level PPS disturbances — see
`lab-references`). There is no M8T. So anything comparing "comb versus GPS" measures **the PHC's
servo**, not two independent clocks — our results are immune to the GNSSDO+'s absolute quality
(common-mode) but say nothing about it.

Two PEROUTs feed the injector ~~and they respond differently to correction:~~ ~~**SDP0 (PPS,
target-time mode) follows phase steps; SDP1 (comb, frequency mode) ignores them and follows
frequency only.**~~ ⚠ **CORRECTED 2026-12-21 (the lead):** that sentence was wrong twice. The comb DOES follow phase steps (measured 2026-09-13, `docs/design/phc-phase-vs-syntonization.md`), and on stock igb the PPS is FREQUENCY mode too (FREQOUT, MEASURED on MadHat 2026-12-21 from the i210's registers). Both keep their edges at fixed PHC times, so a small step moves both by the step and leaves comb-to-PPS rigid (09-13: 0 ns). A large FORWARD step differs by half-cycle: after a FORWARD step Δ a FREQOUT output keeps its target in PHC time and catches up one half-cycle per 8 ns tick, so it emits nothing at its own frequency for about Δ × 8 ns / half-cycle, and its edges keep their PHC-time fraction [D]. The 2026-09-28 step (+1,138,076.346 s) fits on both durations [D]: the comb dark for ~583 s (still dark at its re-arm 322 s later) and the PPS dark for ~18 ms (it "kept pulsing"). Where the PPS edge landed is OPEN (Hardy, Caleb, 2026-12-21): the datasheet's clock-output loop (I210 §7.8.3.3.3) toggles once per target passed, so the output keeps its PHC phase, polarity included. ~~Mod 0.5 s the landing fits if the pre-step reading (343.6 ms by TIM-TM2, Caleb's tm2servo readouts per the FoB1 checklist §2.2, walking later at 17.8 ppm on a free-running PHC) was ~2 min before the step, which no record says; mod 1 s it is half a cycle off (499.9 ms measured, ~0.1 ms predicted); a switch of readout edge is unlikely, since tm2servo as run that morning (5bd3540) read only TIM-TM2's rising-edge fields and skipped messages without a new rising edge. But **09-28 cannot test the landing at all** (Caleb, from the record): the readings follow a 494 ms tm2servo step and two re-arms (03:41:49Z, 03:43:04Z) whose order relative to the reading is not recorded, and 499.9 ms is also where that servo parked at its ±500 ms wrap. Only the non-production i210 test can: arm 1 Hz aligned, timestamp both edges, step forward, see which edge holds PHC x.000. The durations are unaffected: the comb was dark before any of those events~~ ⚠ **CORRECTED 2026-12-21 ~06:40Z (Caleb, from his 09-28 session log, NOTES; the struck bound was given from the docs without it):** the readings (Caleb's, a TIM-TM2 rising-edge decoder) were taken 2–12 s after the step, BEFORE tm2servo's step (03:40:58Z) and the re-arms (03:41:48Z, 03:43:04Z). The PHC ran ~24 ppm slow (edge walk, PHC − REALTIME and tm2servo's slope agree; '17.8 ppm' was µs per TM2 count, corrected on the 09-28 page that day). Mod 0.5 s the landing then fits the datasheet model to ~0.3 ms. Mod 1 s the reported rising edge sat half a cycle off, PHC-locked at x.5. But TIM-TM2's `count` field advanced 11,156–31,225 per message after the step, against 1–2 per message before it and after the re-arm [M]; the record shows that field is not a strict edge count on this firmware, so whether EXTINT saw extra edges is part of the [A] candidate below, and if it did the reported edge may not have been SDP0's: OPEN (reworded 2026-12-21 ~07:00Z, Caleb: the count is the measurement, the extra edges the inference). The non-production i210 test settles it: arm 1 Hz aligned, timestamp both edges, step forward, see which edge holds PHC x.000. The durations are unaffected. ~~[A] A candidate cause (SDP1 driving a ~60 MHz square during the catch-up) and a test from kept raw: `docs/design/phc-phase-vs-syntonization.md`~~ ⚠ **TESTED 2026-12-21 (Survey): during the catch-up SDP1 [D] sprayed BROADBAND lines into the antenna path [M]** (0.3 MHz to 2 GHz, on the PHC's clock; not a plain square, waveform open), so a FORWARD step with the comb armed costs every RF observation for about Δ × 8 ns ÷ half-period (583 s for a 13-day step at 32 kHz, milliseconds for a step of seconds): one more reason to STEP FIRST, THEN ARM. `docs/measurements/2026-09-28-fob0-dongle-baseline-indoor-vs-outdoor.md`. So re-arm both with `--align` after any step. Under frequency-only steering both integrate the same rate, so their mutual
offset is rigid. ~~they diverge only under a phase *step*.~~

**Decision: design A — phase-lock the PHC via frequency-only steering (ts2phc as now).** The
injected PPS then marks true GPS seconds, PTP clients need no bias trick, and alignment
survives. **Design B** (syntonize only, let PHC phase drift, correct PTP with the
egress/ingress bias — proven at +106 µs held to 361 ns sd) is retained for a deployed clock
whose GNSS drops and recovers, where the servo may want to step hard.

What makes the choice less critical than it looks: **the comb-to-PPS offset is an observable,
not an assumption** — both signals are in every capture, and the pulse need only land within
±7.8 µs (half the comb ambiguity) to pick the right cell. It is inside that by four orders of
magnitude, so a step changes an offset we re-measure anyway.

**Standing rules that follow:** never re-arm the comb inside a measurement campaign (our
scripts doing so injected block-to-block shifts into the overnight data); measure the comb and
the signal over the *same short window* so the servo's ±52.6 ppb wander is common-mode (worth
0.8 ns vs 9 ns on the comb epoch); and set `step_threshold` so stepping cannot happen
silently. Full reasoning: `docs/design/phc-phase-vs-syntonization.md`.

### Accuracy goals — generation 1 targets 20 ns RMS to UTC via GPS (charter v1.0, 2026-09-28; was 10 ns), and that sets the oscillator
**Gen-1 BBG clocks all use PTP for wire time transfer.** It is hard to get below
**10 ns** with PTP, EXTINT timestamps are quantised to 8 ns, and without an NMI calibration our only transfer standard is GNSS itself — so Bob set the prototype target at **20 ns RMS** (25 ns under consideration) rather than make a claim that is easily questioned. The budget's shape is parked in `docs/design/accuracy-budget-shape.md`; not sub-ns. The oscillator class
should track the wire-transfer technology, not be chosen independently of it:

| generation | wire transfer | realistic accuracy | oscillator |
|---|---|---|---|
| **1 (now)** | PTP | **20 ns RMS to UTC via GPS** | **TCXO is adequate**; OCXO is an explicit charter NON-GOAL |
| 2 (long term) | White Rabbit | well sub-ns | OCXO-class needed |

White Rabbit is the long-term ambition but requires **fibre and an FPGA**, so it is
explicitly out of scope for gen 1.

**Do not import PePPAR's OCXO requirement without checking the target.** Their DO
classification calls TCXO-class "best-effort, not graded" and says no servo tuning
recovers it — but that verdict is against their **≤1 ns / ≤2 ns** cross-host bound.
It does not transfer to a 20 ns product. At 20 ns a TCXO is not merely adequate, it
stops being the binding constraint at all (see the re-observation arithmetic in the
`bbg-accuracy-goals` memory).
